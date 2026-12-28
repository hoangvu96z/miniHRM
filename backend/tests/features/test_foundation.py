import io
import uuid
from typing import Any

from openpyxl import Workbook
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.features import feature_names
from app.features.notifications import service as notif
from app.models import Company, Notification, ScheduledRun
from app.modules import scheduler
from app.registry import DAILY
from tests.conftest import make_client, register


def test_features_discovered() -> None:
    assert {"employees", "notifications"} <= set(feature_names())


def test_employee_crud_and_isolation(client: Any) -> None:
    register(client, "a@example.com")
    r = client.post(
        "/api/employees",
        json={
            "full_name": "Trần Văn B",
            "work_email": "b@example.com",
            "phone": "0912345678",
            "department": "Kế toán",
        },
    )
    assert r.status_code == 201, r.text
    emp = r.json()
    assert emp["code"] == "NV0001" and emp["phone"] == "0912345678"
    assert client.get("/api/employees").json()["total"] == 1
    other = make_client()
    register(other, "x@example.com", company="Cty X")
    assert other.get(f"/api/employees/{emp['id']}").status_code == 404
    assert other.get("/api/employees").json()["total"] == 0


def test_invite_employee_role_limits(client: Any) -> None:
    register(client, "a@example.com")
    emp = client.post(
        "/api/employees", json={"full_name": "C", "work_email": "c@example.com"}
    ).json()
    r = client.post(f"/api/employees/{emp['id']}/invite", json={"role": "employee"})
    assert r.status_code == 201
    staff = make_client()
    assert (
        staff.post(
            "/api/auth/login",
            json={"email": "c@example.com", "password": r.json()["temporary_password"]},
        ).status_code
        == 200
    )
    assert staff.get("/api/employees").status_code == 403
    assert staff.get("/api/employees/me").json()["id"] == emp["id"]
    assert staff.post("/api/employees", json={"full_name": "Z"}).status_code == 403


def test_import_excel(client: Any) -> None:
    register(client, "a@example.com")
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.append(["Mã NV", "Họ tên", "Email", "Phòng ban", "Ngày vào làm"])
    ws.append(["A01", "Nguyễn A", "a1@example.com", "Sales", "01/03/2025"])
    ws.append(["A02", "Lê B", None, "Sales", "bad-date"])
    buf = io.BytesIO()
    wb.save(buf)
    r = client.post("/api/employees/import", files={"file": ("nv.xlsx", buf.getvalue())})
    assert r.status_code == 200, r.text
    assert r.json()["created"] == 1 and len(r.json()["errors"]) == 1


def test_notify_dedupe_and_skip_without_smtp(db: Session) -> None:
    c = Company(name="x")
    db.add(c)
    db.flush()
    assert notif.notify(
        db, c.id, channel="email", recipient="a@example.com", body="hi", dedupe_key="k1"
    )
    assert not notif.notify(
        db, c.id, channel="email", recipient="a@example.com", body="hi", dedupe_key="k1"
    )
    db.commit()
    n = db.scalar(select(Notification))
    assert n is not None
    notif.deliver(db, c.id, n.id)
    db.refresh(n)
    assert n.status == "skipped"


def test_scheduler_runs_once_per_day(db: Session) -> None:
    c = Company(name="x")
    db.add(c)
    db.commit()
    calls: list[uuid.UUID] = []
    DAILY["_test_job"] = lambda _db, cid: calls.append(cid)
    try:
        scheduler.tick(db)
        scheduler.tick(db)
    finally:
        DAILY.pop("_test_job")
    assert calls.count(c.id) == 1
    assert db.scalar(select(ScheduledRun).where(ScheduledRun.job == "_test_job")) is not None
