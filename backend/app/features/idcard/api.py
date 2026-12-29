import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, File, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.api.deps import DbDep, HrDep, LimitDep, OffsetDep

from . import service
from .models import IdCardRecord
from .service import CardData

router = APIRouter(prefix="/api/idcard", tags=["idcard"])


class RecordOut(BaseModel):
    id: uuid.UUID
    status: str
    error: str | None
    employee_id: uuid.UUID | None
    has_front: bool
    has_back: bool
    created_at: datetime
    data: CardData


def out(r: IdCardRecord) -> RecordOut:
    return RecordOut(
        id=r.id,
        status=r.status,
        error=r.error,
        employee_id=r.employee_id,
        has_front=bool(r.front_path),
        has_back=bool(r.back_path),
        created_at=r.created_at,
        data=service.read(r),
    )


class ApplyIn(BaseModel):
    employee_id: uuid.UUID


class CardIn(BaseModel):
    id_number: str | None = Field(default=None, max_length=12)
    full_name: str | None = Field(default=None, max_length=200)
    birth_date: date | None = None
    sex: Literal["Nam", "Nữ"] | None = None
    nationality: str | None = Field(default=None, max_length=60)
    hometown: str | None = Field(default=None, max_length=300)
    address: str | None = Field(default=None, max_length=300)
    issue_date: date | None = None


_UPLOAD_LIMIT = 2 * service.MAX_IMAGE_BYTES + 1024 * 1024


@router.post("/scan", status_code=202, max_body_size=_UPLOAD_LIMIT)
def scan(
    db: DbDep,
    user: HrDep,
    front: Annotated[UploadFile, File()],
    back: Annotated[UploadFile | None, File()] = None,
) -> RecordOut:
    r = service.start_scan(db, user.company_id, front.file, back.file if back else None)
    db.commit()
    return out(r)


@router.get("")
def list_(
    db: DbDep,
    user: HrDep,
    employee_id: uuid.UUID | None = None,
    limit: LimitDep = 50,
    offset: OffsetDep = 0,
) -> list[RecordOut]:
    return [out(r) for r in service.list_records(db, user.company_id, employee_id, limit, offset)]


@router.get("/{record_id}")
def get(record_id: uuid.UUID, db: DbDep, user: HrDep) -> RecordOut:
    return out(service.get_record(db, user.company_id, record_id))


@router.put("/{record_id}")
def update(record_id: uuid.UUID, body: CardIn, db: DbDep, user: HrDep) -> RecordOut:
    r = service.get_record(db, user.company_id, record_id)
    service.update(db, r, CardData(**body.model_dump()))
    db.commit()
    return out(r)


@router.post("/{record_id}/apply")
def apply(record_id: uuid.UUID, body: ApplyIn, db: DbDep, user: HrDep) -> RecordOut:
    r = service.get_record(db, user.company_id, record_id)
    service.apply_to_employee(db, user.company_id, r, body.employee_id)
    db.commit()
    return out(r)


@router.get("/{record_id}/image/{side}")
def image(
    record_id: uuid.UUID, side: Literal["front", "back"], db: DbDep, user: HrDep
) -> FileResponse:
    r = service.get_record(db, user.company_id, record_id)
    p = service.image_path(r, side)
    return FileResponse(
        p, media_type=service.sniff_mime(p), headers={"Cache-Control": "private, no-store"}
    )


@router.delete("/{record_id}/images", status_code=204)
def delete_images(record_id: uuid.UUID, db: DbDep, user: HrDep) -> None:
    service.remove_images(service.get_record(db, user.company_id, record_id))
    db.commit()


@router.delete("/{record_id}", status_code=204)
def delete(record_id: uuid.UUID, db: DbDep, user: HrDep) -> None:
    r = service.get_record(db, user.company_id, record_id)
    service.remove_images(r)
    db.delete(r)
    db.commit()
