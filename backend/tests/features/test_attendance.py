import io
from datetime import UTC, datetime
from typing import Any

from fastapi.testclient import TestClient
from openpyxl import Workbook
from sqlalchemy.orm import Session

from app.features.attendance import service
from app.features.attendance.models import AttendanceShift
from app.main import app
from tests.conftest import HEADERS, make_client, register


def make_staff(
    owner: TestClient, email: str, role: str = "employee", **extra: Any
) -> tuple[TestClient, dict[str, Any]]:
    emp = owner.post(
        "/api/employees", json={"full_name": f"NV {email}", "work_email": email, **extra}
    ).json()
    inv = owner.post(f"/api/employees/{emp['id']}/invite", json={"role": role}).json()
    c = make_client()
    r = c.post("/api/auth/login", json={"email": email, "password": inv["temporary_password"]})
    assert r.status_code == 200, r.text
    return c, emp


def xlsx(rows: list[list[Any]]) -> bytes:
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_shift_crud_and_permissions(client: TestClient) -> None:
    register(client, "a@example.com")
    shifts = client.get("/api/attendance/shifts").json()
    assert len(shifts) == 1 and shifts[0]["is_default"]
    r = client.post(
        "/api/attendance/shifts",
        json={
            "name": "Ca sáng",
            "start_time": "07:00:00",
            "end_time": "11:00:00",
            "grace_minutes": 5,
        },
    )
    assert r.status_code == 201, r.text
    bad = client.post(
        "/api/attendance/shifts",
        json={"name": "Sai", "start_time": "10:00:00", "end_time": "09:00:00"},
    )
    assert bad.status_code == 400
    staff, _ = make_staff(client, "s@example.com")
    assert staff.get("/api/attendance/shifts").status_code == 403
    assert staff.post("/api/attendance/shifts", json={"name": "x"}).status_code in (403, 422)


def test_location_validation_and_isolation(client: TestClient) -> None:
    register(client, "a@example.com")
    assert (
        client.post(
            "/api/attendance/locations", json={"name": "VP", "allowed_ips": ["not-an-ip"]}
        ).status_code
        == 400
    )
    assert client.post("/api/attendance/locations", json={"name": "VP"}).status_code == 400
    loc = client.post(
        "/api/attendance/locations", json={"name": "VP", "allowed_ips": ["10.0.0.0/24"]}
    ).json()
    other = make_client()
    register(other, "x@example.com", company="Cty X")
    assert (
        other.put(
            f"/api/attendance/locations/{loc['id']}", json={"name": "H", "allowed_ips": ["1.1.1.1"]}
        ).status_code
        == 404
    )
    assert other.delete(f"/api/attendance/locations/{loc['id']}").status_code == 404
    assert other.get("/api/attendance/locations").json() == []
    shift = client.get("/api/attendance/shifts").json()[0]
    assert (
        other.put(
            f"/api/attendance/shifts/{shift['id']}",
            json={"name": "x", "start_time": "08:00:00", "end_time": "17:00:00"},
        ).status_code
        == 404
    )


def test_check_in_out_open_when_no_location(client: TestClient) -> None:
    register(client, "a@example.com")
    staff, _ = make_staff(client, "s@example.com")
    r = staff.post("/api/attendance/check-in", json={})
    assert r.status_code == 201, r.text
    assert r.json()["method"] == "open"
    assert staff.post("/api/attendance/check-in", json={}).status_code == 409
    r = staff.post("/api/attendance/check-out", json={})
    assert r.status_code == 200 and r.json()["check_out"] is not None
    assert staff.post("/api/attendance/check-out", json={}).status_code == 409
    assert staff.get("/api/attendance/today").json()["check_in"] is not None


def test_owner_without_employee_cannot_check_in(client: TestClient) -> None:
    register(client, "a@example.com")
    assert client.post("/api/attendance/check-in", json={}).status_code == 400


def test_check_in_by_gps_and_ip(client: TestClient) -> None:
    register(client, "a@example.com")
    client.post(
        "/api/attendance/locations",
        json={
            "name": "VP",
            "allowed_ips": ["10.0.0.0/24"],
            "lat": 10.7769,
            "lng": 106.7009,
            "radius_m": 100,
        },
    )
    staff, _ = make_staff(client, "s@example.com")
    far = staff.post("/api/attendance/check-in", json={"lat": 21.0285, "lng": 105.8542})
    assert far.status_code == 400 and far.json()["error"]["code"] == "outside_location"
    assert staff.post("/api/attendance/check-in", json={}).status_code == 400
    near = staff.post("/api/attendance/check-in", json={"lat": 10.7771, "lng": 106.7011})
    assert near.status_code == 201 and near.json()["method"] == "gps"

    staff2, _ = make_staff(client, "s2@example.com")
    wifi = TestClient(app, client=("10.0.0.7", 5000))
    wifi.headers.update(HEADERS)
    wifi.cookies.update(staff2.cookies)
    r = wifi.post("/api/attendance/check-in", json={})
    assert r.status_code == 201 and r.json()["method"] == "ip"


def test_ip_and_haversine_helpers() -> None:
    assert service.ip_allowed("10.0.0.5", ["10.0.0.0/24"])
    assert service.ip_allowed("1.2.3.4", ["1.2.3.4"])
    assert not service.ip_allowed("10.0.1.5", ["10.0.0.0/24"])
    assert not service.ip_allowed(None, ["10.0.0.0/24"])
    # Hanoi to Ho Chi Minh City is about 1,140 km.
    d = service.haversine_m(21.0285, 105.8542, 10.8231, 106.6297)
    assert 1_100_000 < d < 1_180_000
    assert service.haversine_m(10.0, 106.0, 10.0, 106.0) == 0


def test_late_minutes(db: Session) -> None:
    shift = AttendanceShift(
        start_time=datetime(2026, 1, 1, 8, 30).time(),
        end_time=datetime(2026, 1, 1, 17, 30).time(),
        grace_minutes=10,
    )
    local = lambda h, m: datetime(2026, 3, 2, h, m, tzinfo=service.VN_TZ).astimezone(UTC)  # noqa: E731
    assert service.late_minutes_for(local(8, 40), shift) == 0  # inside grace
    assert service.late_minutes_for(local(8, 41), shift) == 11
    assert service.late_minutes_for(local(9, 0), shift) == 30


def test_import_and_timesheet(client: TestClient) -> None:
    register(client, "a@example.com")
    _, emp = make_staff(client, "s@example.com", code="E01")
    content = xlsx(
        [
            ["Mã NV", "Ngày", "Giờ vào", "Giờ ra"],
            ["E01", "02/03/2026", "08:25", "17:35"],
            ["E01", "03/03/2026", "09:00", None],
            ["E01", "04/03/2026", "08:30", "17:30"],
            ["ZZZ", "04/03/2026", "08:30", "17:30"],
            ["E01", "xx", "08:30", "17:30"],
        ]
    )
    r = client.post("/api/attendance/import", files={"file": ("cc.xlsx", content)})
    assert r.status_code == 200, r.text
    assert r.json()["created"] == 3 and len(r.json()["errors"]) == 2
    # Re-import updates instead of duplicating.
    r = client.post("/api/attendance/import", files={"file": ("cc.xlsx", content)})
    assert r.json()["created"] == 0 and r.json()["updated"] == 3

    rows = client.get("/api/attendance/timesheet?month=2026-03").json()
    row = next(x for x in rows if x["code"] == "E01")
    assert row["workdays"] == 3
    assert row["late_minutes"] == 30 and row["late_count"] == 1
    assert row["missing_checkouts"] == 1
    detail = client.get(f"/api/attendance/timesheet/{emp['id']}?month=2026-03").json()
    assert len(detail["days"]) == 3


def test_import_bad_file(client: TestClient) -> None:
    register(client, "a@example.com")
    assert (
        client.post("/api/attendance/import", files={"file": ("x.xlsx", b"junk")}).status_code
        == 400
    )
    bad = xlsx([["Tên", "Ngày"], ["a", "b"]])
    r = client.post("/api/attendance/import", files={"file": ("x.xlsx", bad)})
    assert r.status_code == 400 and r.json()["error"]["code"] == "bad_template"
    assert client.get("/api/attendance/timesheet?month=2026-13").status_code == 400


def test_timesheet_access_and_isolation(client: TestClient) -> None:
    register(client, "a@example.com")
    staff, emp = make_staff(client, "s@example.com")
    staff2, emp2 = make_staff(client, "s2@example.com")
    staff.post("/api/attendance/check-in", json={})
    assert staff.get("/api/attendance/timesheet/me").json()["summary"]["workdays"] == 1
    assert staff.get(f"/api/attendance/timesheet/{emp2['id']}").status_code == 403
    assert staff.get("/api/attendance/timesheet").status_code == 403
    assert staff.post("/api/attendance/import", files={"file": ("a.xlsx", b"x")}).status_code == 403
    other = make_client()
    register(other, "x@example.com", company="Cty X")
    assert other.get(f"/api/attendance/timesheet/{emp['id']}").status_code == 404
    assert other.get("/api/attendance/timesheet").json() == []


def test_assign_shift(client: TestClient) -> None:
    register(client, "a@example.com")
    _, emp = make_staff(client, "s@example.com")
    shift = client.post(
        "/api/attendance/shifts",
        json={"name": "Ca đêm", "start_time": "20:00:00", "end_time": "23:00:00"},
    ).json()
    r = client.post(
        f"/api/attendance/shifts/{shift['id']}/assign", json={"employee_ids": [emp["id"]]}
    )
    assert r.status_code == 200 and r.json()["assigned"] == 1
    other = make_client()
    register(other, "x@example.com", company="Cty X")
    assert (
        other.post(
            f"/api/attendance/shifts/{shift['id']}/assign", json={"employee_ids": [emp["id"]]}
        ).status_code
        == 404
    )
