from datetime import date, timedelta
from typing import Any

from fastapi.testclient import TestClient

from app.features.leave import service
from tests.conftest import make_client, register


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


def type_id(c: TestClient, kind: str) -> str:
    return next(t["id"] for t in c.get("/api/leave/types").json() if t["kind"] == kind)


def next_monday() -> date:
    d = date.today() + timedelta(days=14)
    return d + timedelta(days=(7 - d.weekday()) % 7)


def test_default_types_and_permissions(client: TestClient) -> None:
    register(client, "a@example.com")
    staff, _ = make_staff(client, "s@example.com")
    kinds = {t["kind"] for t in staff.get("/api/leave/types").json()}
    assert {"annual", "sick", "unpaid", "late_early"} <= kinds
    body = {"name": "Nghỉ cưới", "kind": "other", "paid": True, "uses_balance": False}
    assert staff.post("/api/leave/types", json=body).status_code == 403
    assert client.post("/api/leave/types", json=body).status_code == 201
    assert staff.get("/api/leave/requests").status_code == 403


def test_request_approval_and_balance(client: TestClient) -> None:
    register(client, "a@example.com")
    mgr, mgr_emp = make_staff(client, "m@example.com", role="manager")
    staff, emp = make_staff(client, "s@example.com", manager_id=mgr_emp["id"])
    annual = type_id(staff, "annual")
    start = next_monday()
    r = staff.post(
        "/api/leave/requests",
        json={
            "leave_type_id": annual,
            "start_date": str(start),
            "end_date": str(start + timedelta(days=2)),
        },
    )
    assert r.status_code == 201, r.text
    req = r.json()
    assert req["days"] == 3 and req["status"] == "pending"
    # Overlapping request is refused.
    again = staff.post(
        "/api/leave/requests",
        json={"leave_type_id": annual, "start_date": str(start), "end_date": str(start)},
    )
    assert again.status_code == 409
    # The employee cannot approve their own request.
    assert staff.post(f"/api/leave/requests/{req['id']}/approve", json={}).status_code == 403
    assert len(mgr.get("/api/leave/requests").json()) == 1
    ok = mgr.post(f"/api/leave/requests/{req['id']}/approve", json={})
    assert ok.status_code == 200 and ok.json()["status"] == "approved"
    bal = staff.get(f"/api/leave/balances/me?year={start.year}").json()
    assert bal[0]["used_days"] == 3 and bal[0]["remaining_days"] == 9
    assert mgr.post(f"/api/leave/requests/{req['id']}/reject", json={}).status_code == 409
    # Cancelling an approved future request restores the balance.
    assert staff.post(f"/api/leave/requests/{req['id']}/cancel").status_code == 200
    bal = staff.get(f"/api/leave/balances/me?year={start.year}").json()
    assert bal[0]["used_days"] == 0
    assert staff.get("/api/leave/requests/me").json()[0]["status"] == "cancelled"
    notes = staff.get("/api/notifications").json()
    assert any("duyệt" in n["body"] for n in notes)
    assert emp["id"]


def test_other_manager_cannot_decide_hr_can(client: TestClient) -> None:
    register(client, "a@example.com")
    mgr, mgr_emp = make_staff(client, "m@example.com", role="manager")
    other_mgr, _ = make_staff(client, "m2@example.com", role="manager")
    staff, _ = make_staff(client, "s@example.com", manager_id=mgr_emp["id"])
    start = next_monday()
    req = staff.post(
        "/api/leave/requests",
        json={
            "leave_type_id": type_id(staff, "sick"),
            "start_date": str(start),
            "end_date": str(start),
        },
    ).json()
    assert other_mgr.get("/api/leave/requests").json() == []
    assert other_mgr.post(f"/api/leave/requests/{req['id']}/approve", json={}).status_code == 403
    assert (
        client.post(f"/api/leave/requests/{req['id']}/reject", json={"note": "Bận"}).json()[
            "status"
        ]
        == "rejected"
    )


def test_insufficient_balance_and_set_total(client: TestClient) -> None:
    register(client, "a@example.com")
    staff, emp = make_staff(client, "s@example.com")
    annual = type_id(client, "annual")
    start = next_monday()
    assert (
        client.put(
            "/api/leave/balances",
            json={
                "employee_id": emp["id"],
                "leave_type_id": annual,
                "year": start.year,
                "total_days": 1,
            },
        ).status_code
        == 200
    )
    req = staff.post(
        "/api/leave/requests",
        json={
            "leave_type_id": annual,
            "start_date": str(start),
            "end_date": str(start + timedelta(days=1)),
        },
    ).json()
    r = client.post(f"/api/leave/requests/{req['id']}/approve", json={})
    assert r.status_code == 400 and r.json()["error"]["code"] == "insufficient_balance"
    assert (
        client.get(f"/api/leave/balances?employee_id={emp['id']}&year={start.year}").json()[0][
            "total_days"
        ]
        == 1
    )


def test_half_day_late_early_and_bad_input(client: TestClient) -> None:
    register(client, "a@example.com")
    staff, _ = make_staff(client, "s@example.com")
    start = next_monday()
    annual = type_id(staff, "annual")
    half = staff.post(
        "/api/leave/requests",
        json={
            "leave_type_id": annual,
            "start_date": str(start),
            "end_date": str(start),
            "half_day": True,
        },
    )
    assert half.json()["days"] == 0.5
    late = staff.post(
        "/api/leave/requests",
        json={
            "leave_type_id": type_id(staff, "late_early"),
            "start_date": str(start),
            "end_date": str(start),
        },
    )
    assert late.status_code == 201 and late.json()["days"] == 0
    back = staff.post(
        "/api/leave/requests",
        json={
            "leave_type_id": annual,
            "start_date": str(start + timedelta(days=3)),
            "end_date": str(start),
        },
    )
    assert back.status_code == 400
    saturday = start + timedelta(days=5)
    weekend = staff.post(
        "/api/leave/requests",
        json={
            "leave_type_id": annual,
            "start_date": str(saturday),
            "end_date": str(saturday + timedelta(days=1)),
        },
    )
    assert weekend.status_code == 400
    multi_half = staff.post(
        "/api/leave/requests",
        json={
            "leave_type_id": annual,
            "start_date": str(start),
            "end_date": str(start + timedelta(days=1)),
            "half_day": True,
        },
    )
    assert multi_half.status_code in (400, 409)


def test_isolation(client: TestClient) -> None:
    register(client, "a@example.com")
    staff, emp = make_staff(client, "s@example.com")
    start = next_monday()
    req = staff.post(
        "/api/leave/requests",
        json={
            "leave_type_id": type_id(staff, "sick"),
            "start_date": str(start),
            "end_date": str(start),
        },
    ).json()
    other = make_client()
    register(other, "x@example.com", company="Cty X")
    assert other.get("/api/leave/requests").json() == []
    assert other.post(f"/api/leave/requests/{req['id']}/approve", json={}).status_code == 404
    assert other.post(f"/api/leave/requests/{req['id']}/cancel").status_code == 404
    assert other.get(f"/api/leave/balances?employee_id={emp['id']}").status_code == 404
    foreign_type = type_id(client, "annual")
    assert (
        other.put(
            "/api/leave/types/" + foreign_type,
            json={"name": "x", "kind": "other"},
        ).status_code
        == 404
    )
    # Another company's leave type cannot be used for a request.
    mine, _ = make_staff(other, "y@example.com")
    r = mine.post(
        "/api/leave/requests",
        json={"leave_type_id": foreign_type, "start_date": str(start), "end_date": str(start)},
    )
    assert r.status_code == 404


def test_paid_leave_days_for_payroll(client: TestClient, db: Any) -> None:
    register(client, "a@example.com")
    staff, emp = make_staff(client, "s@example.com")
    start = next_monday()
    req = staff.post(
        "/api/leave/requests",
        json={
            "leave_type_id": type_id(staff, "annual"),
            "start_date": str(start),
            "end_date": str(start + timedelta(days=1)),
        },
    ).json()
    client.post(f"/api/leave/requests/{req['id']}/approve", json={})
    from sqlalchemy import select

    from app.models import Employee

    e = db.scalar(select(Employee).where(Employee.code == emp["code"]))
    n = service.paid_leave_days(db, e.company_id, e.id, start, start + timedelta(days=30))
    assert n == 2
    assert (
        service.paid_leave_days(
            db, e.company_id, e.id, start + timedelta(days=10), start + timedelta(days=20)
        )
        == 0
    )
