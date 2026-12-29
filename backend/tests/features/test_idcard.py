import io
import uuid
from pathlib import Path
from typing import Any

import pytest
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import PipelineError
from app.features.idcard import service
from app.features.idcard.models import IdCardRecord
from app.features.idcard.parser import parse_card_text
from tests.conftest import make_client, register

OCR_FRONT = """CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM
CĂN CƯỚC CÔNG DÂN
Số / No.: 079090123456
Họ và tên / Full name:
NGUYỄN VĂN AN
Ngày sinh / Date of birth: 15/08/1990
Giới tính / Sex: Nam    Quốc tịch / Nationality: Việt Nam
Quê quán / Place of origin:
Xã Hòa Bình, Huyện Thanh Chương, Nghệ An
Nơi thường trú / Place of residence:
12 Lê Lợi, Phường Bến Nghé, Quận 1, TP Hồ Chí Minh
Có giá trị đến: 15/08/2030
"""
OCR_BACK = "Ngày, tháng, năm / Date, month, year: 20/05/2021\nĐẶC ĐIỂM NHẬN DẠNG"


def _png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (60, 40), "white").save(buf, format="PNG")
    return buf.getvalue()


def _fake_ocr(text: str) -> Any:
    def fake(ctx: Any, images: list[bytes]) -> str:
        assert images and all(i.startswith(b"\xff\xd8") for i in images)  # JPEG
        return text

    return fake


def _scan(client: Any, back: bool = False) -> dict[str, Any]:
    files: dict[str, Any] = {"front": ("f.png", _png())}
    if back:
        files["back"] = ("b.png", _png())
    r = client.post("/api/idcard/scan", files=files)
    assert r.status_code == 202, r.text
    return r.json()


def _run(db: Session, record_id: str) -> None:
    rid = uuid.UUID(record_id)
    row = db.scalar(select(IdCardRecord).where(IdCardRecord.id == rid))
    assert row is not None
    service.process_scan(db, row.company_id, rid)
    db.expire_all()


def test_parser_reads_front_and_back() -> None:
    f = parse_card_text(OCR_FRONT + OCR_BACK)
    assert f.id_number == "079090123456"
    assert f.full_name == "NGUYỄN VĂN AN"
    assert str(f.birth_date) == "1990-08-15" and f.sex == "Nam" and f.nationality == "Việt Nam"
    assert f.hometown and "Nghệ An" in f.hometown
    assert f.address and "Quận 1" in f.address
    assert str(f.issue_date) == "2021-05-20"


def test_scan_review_apply(client: Any, db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    register(client, "a@example.com")
    emp = client.post("/api/employees", json={"full_name": "An"}).json()
    monkeypatch.setattr("app.features.idcard.service.ocr_images", _fake_ocr(OCR_FRONT + OCR_BACK))
    rec = _scan(client, back=True)
    assert rec["status"] == "processing"
    _run(db, rec["id"])
    got = client.get(f"/api/idcard/{rec['id']}").json()
    assert got["status"] == "review" and got["data"]["id_number"] == "079090123456"

    # id number is encrypted at rest
    row = db.scalar(select(IdCardRecord))
    assert row is not None and row.id_number_enc is not None
    assert b"079090123456" not in row.id_number_enc

    r = client.put(f"/api/idcard/{rec['id']}", json={**got["data"], "full_name": "NGUYỄN VĂN ANH"})
    assert r.status_code == 200 and r.json()["data"]["full_name"] == "NGUYỄN VĂN ANH"
    assert client.put(f"/api/idcard/{rec['id']}", json={"id_number": "12ab"}).status_code == 400

    r = client.post(f"/api/idcard/{rec['id']}/apply", json={"employee_id": emp["id"]})
    assert r.status_code == 200 and r.json()["status"] == "saved"
    e = client.get(f"/api/employees/{emp['id']}").json()
    assert e["birth_date"] == "1990-08-15" and e["extra"]["sex"] == "Nam"
    assert "079090123456" not in str(e)
    assert len(client.get(f"/api/idcard?employee_id={emp['id']}").json()) == 1

    assert client.get(f"/api/idcard/{rec['id']}/image/front").status_code == 200
    path = Path(row.front_path or "")
    assert path.exists()
    assert client.delete(f"/api/idcard/{rec['id']}/images").status_code == 204
    assert not path.exists()
    assert client.get(f"/api/idcard/{rec['id']}/image/front").status_code == 404
    assert client.delete(f"/api/idcard/{rec['id']}").status_code == 204
    assert client.get(f"/api/idcard/{rec['id']}").status_code == 404


def test_ocr_failure_marks_record_failed(
    client: Any, db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    register(client, "a@example.com")

    def boom(ctx: Any, images: list[bytes]) -> str:
        raise PipelineError("ocr_unavailable", file_fault=False)

    monkeypatch.setattr("app.features.idcard.service.ocr_images", boom)
    rec = _scan(client)
    _run(db, rec["id"])
    got = client.get(f"/api/idcard/{rec['id']}").json()
    assert got["status"] == "failed" and got["error"] == "ocr_unavailable"


def test_bad_upload(client: Any) -> None:
    register(client, "a@example.com")
    r = client.post("/api/idcard/scan", files={"front": ("f.pdf", b"%PDF-1.4 hello")})
    assert r.status_code == 400
    r = client.post("/api/idcard/scan", files={"front": ("f.png", b"\x89PNG\r\n\x1a\nbroken")})
    assert r.status_code == 400
    assert client.get("/api/idcard").json() == []


def test_permissions_and_isolation(
    client: Any, db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    register(client, "a@example.com")
    monkeypatch.setattr("app.features.idcard.service.ocr_images", _fake_ocr(OCR_FRONT))
    emp = client.post(
        "/api/employees", json={"full_name": "An", "work_email": "s@example.com"}
    ).json()
    rec = _scan(client)
    _run(db, rec["id"])

    pw = client.post(f"/api/employees/{emp['id']}/invite", json={"role": "employee"}).json()
    staff = make_client()
    staff.post(
        "/api/auth/login", json={"email": "s@example.com", "password": pw["temporary_password"]}
    )
    assert staff.get("/api/idcard").status_code == 403
    assert staff.get(f"/api/idcard/{rec['id']}").status_code == 403
    assert staff.post("/api/idcard/scan", files={"front": ("f.png", _png())}).status_code == 403

    other = make_client()
    register(other, "x@example.com", company="Cty X")
    oemp = other.post("/api/employees", json={"full_name": "Z"}).json()
    assert other.get("/api/idcard").json() == []
    assert other.get(f"/api/idcard/{rec['id']}").status_code == 404
    assert other.put(f"/api/idcard/{rec['id']}", json={}).status_code == 404
    assert (
        other.post(f"/api/idcard/{rec['id']}/apply", json={"employee_id": oemp["id"]}).status_code
        == 404
    )
    assert other.get(f"/api/idcard/{rec['id']}/image/front").status_code == 404
    assert other.delete(f"/api/idcard/{rec['id']}/images").status_code == 404
    assert other.delete(f"/api/idcard/{rec['id']}").status_code == 404
    # own record, foreign employee
    monkeypatch.setattr("app.features.idcard.service.ocr_images", _fake_ocr(OCR_FRONT))
    mine = _scan(other)
    _run(db, mine["id"])
    assert (
        other.post(f"/api/idcard/{mine['id']}/apply", json={"employee_id": emp["id"]}).status_code
        == 404
    )
