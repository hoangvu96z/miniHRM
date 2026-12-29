import logging
import re
import shutil
import uuid
from datetime import date
from pathlib import Path
from typing import IO

from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.client import CallContext, ocr_images
from app.config import get_settings
from app.errors import DomainError, NotFound, PipelineError
from app.features.employees.service import get_employee
from app.modules import ingest, tasks
from app.modules.extract import _to_jpeg
from app.security import decrypt, encrypt

from .models import IdCardRecord
from .parser import CardFields, parse_card_text

log = logging.getLogger(__name__)

MAX_IMAGE_BYTES = 8 * 1024 * 1024
IMAGE_TYPES = {ingest.JPEG, ingest.PNG, ingest.WEBP}


class CardData(BaseModel):
    id_number: str | None = None
    full_name: str | None = None
    birth_date: date | None = None
    sex: str | None = None
    nationality: str | None = None
    hometown: str | None = None
    address: str | None = None
    issue_date: date | None = None


def _dir(company_id: uuid.UUID) -> Path:
    d = get_settings().data_dir / "idcard" / str(company_id)
    d.mkdir(parents=True, exist_ok=True)
    return d


def get_record(db: Session, company_id: uuid.UUID, record_id: uuid.UUID) -> IdCardRecord:
    r = db.scalar(
        select(IdCardRecord).where(
            IdCardRecord.id == record_id, IdCardRecord.company_id == company_id
        )
    )
    if r is None:
        raise NotFound("Không tìm thấy hồ sơ CCCD.")
    return r


def list_records(
    db: Session, company_id: uuid.UUID, employee_id: uuid.UUID | None, limit: int, offset: int
) -> list[IdCardRecord]:
    stmt = select(IdCardRecord).where(IdCardRecord.company_id == company_id)
    if employee_id:
        stmt = stmt.where(IdCardRecord.employee_id == employee_id)
    return list(
        db.scalars(stmt.order_by(IdCardRecord.created_at.desc()).limit(limit).offset(offset))
    )


def read(r: IdCardRecord) -> CardData:
    def d(v: bytes | None) -> str | None:
        return decrypt(v)

    def dt(v: bytes | None) -> date | None:
        s = decrypt(v)
        return date.fromisoformat(s) if s else None

    return CardData(
        id_number=d(r.id_number_enc),
        full_name=d(r.full_name_enc),
        birth_date=dt(r.birth_date_enc),
        sex=r.sex,
        nationality=r.nationality,
        hometown=d(r.hometown_enc),
        address=d(r.address_enc),
        issue_date=dt(r.issue_date_enc),
    )


def write(r: IdCardRecord, data: CardData | CardFields) -> None:
    r.id_number_enc = encrypt(data.id_number)
    r.full_name_enc = encrypt(data.full_name)
    r.birth_date_enc = encrypt(data.birth_date.isoformat() if data.birth_date else None)
    r.hometown_enc = encrypt(data.hometown)
    r.address_enc = encrypt(data.address)
    r.issue_date_enc = encrypt(data.issue_date.isoformat() if data.issue_date else None)
    r.sex = data.sex
    r.nationality = data.nationality


def validate_id_number(value: str | None) -> None:
    if value and not re.fullmatch(r"\d{9}|\d{12}", value):
        raise DomainError("Số CCCD gồm 12 chữ số (CMND cũ 9 chữ số).", code="bad_id_number")


def _store_image(company_id: uuid.UUID, record_id: uuid.UUID, side: str, stream: IO[bytes]) -> str:
    stored = ingest.save_stream(stream, MAX_IMAGE_BYTES)
    try:
        if stored.mime not in IMAGE_TYPES:
            raise DomainError("Ảnh CCCD phải là JPG, PNG hoặc WEBP.", code="unsupported_type")
        try:
            with Image.open(stored.path) as img:
                img.verify()
        except (UnidentifiedImageError, OSError) as exc:
            raise DomainError("Không đọc được file ảnh.", code="corrupt_file") from exc
    except BaseException:
        stored.path.unlink(missing_ok=True)
        raise
    target = _dir(company_id) / f"{record_id}-{side}"
    shutil.move(stored.path, target)
    return str(target)


def start_scan(
    db: Session, company_id: uuid.UUID, front: IO[bytes], back: IO[bytes] | None
) -> IdCardRecord:
    r = IdCardRecord(company_id=company_id, status="processing")
    db.add(r)
    db.flush()
    try:
        r.front_path = _store_image(company_id, r.id, "front", front)
        if back is not None:
            r.back_path = _store_image(company_id, r.id, "back", back)
    except BaseException:
        remove_images(r)
        raise
    tasks.enqueue(db, company_id, "idcard_scan", {"record_id": str(r.id)})
    return r


def process_scan(db: Session, company_id: uuid.UUID, record_id: uuid.UUID) -> None:
    """Worker step: OCR the images, parse in code, leave the record for HR review."""
    r = get_record(db, company_id, record_id)
    if r.status != "processing":
        return
    ctx = CallContext(db=db, company_id=company_id, ref_id=r.id, purpose="idcard_ocr")
    try:
        images: list[bytes] = []
        for p in (r.front_path, r.back_path):
            if p:
                with Image.open(p) as img:
                    images.append(_to_jpeg(img))
        text = ocr_images(ctx, images)
        write(r, parse_card_text(text))
        r.status = "review"
    except PipelineError as exc:
        r.status = "failed"
        r.error = exc.code
    except (OSError, UnidentifiedImageError) as exc:
        r.status = "failed"
        r.error = "corrupt_file"
        log.warning("idcard image unreadable id=%s err=%s", r.id, type(exc).__name__)
    db.commit()


def update(db: Session, r: IdCardRecord, data: CardData) -> None:
    validate_id_number(data.id_number)
    write(r, data)
    if r.status in ("processing", "failed"):
        r.status = "review"
        r.error = None
    db.flush()


def apply_to_employee(
    db: Session, company_id: uuid.UUID, r: IdCardRecord, employee_id: uuid.UUID
) -> None:
    """Link the record to an employee and copy the non-sensitive fields onto the employee."""
    if r.status == "processing":
        raise DomainError("Ảnh CCCD đang được đọc, vui lòng chờ.", code="still_processing")
    e = get_employee(db, company_id, employee_id)
    data = read(r)
    if data.birth_date:
        e.birth_date = data.birth_date
    extra = dict(e.extra or {})
    if data.sex:
        extra["sex"] = data.sex
    if data.nationality:
        extra["nationality"] = data.nationality
    extra["has_id_card"] = True  # the number itself stays in idcard_records (encrypted)
    e.extra = extra
    r.employee_id = e.id
    r.status = "saved"
    db.flush()


def remove_images(r: IdCardRecord) -> None:
    for p in (r.front_path, r.back_path):
        if p:
            Path(p).unlink(missing_ok=True)
    r.front_path = None
    r.back_path = None


def image_path(r: IdCardRecord, side: str) -> Path:
    p = r.front_path if side == "front" else r.back_path
    if not p or not Path(p).exists():
        raise NotFound("Không có ảnh.")
    return Path(p)


def sniff_mime(path: Path) -> str:
    with path.open("rb") as fh:
        return ingest.sniff(fh.read(16)) or "application/octet-stream"
