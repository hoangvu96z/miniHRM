import io
from datetime import timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.features.contracts.jobs import contracts_reminders
from app.models import Company, Employee, Notification
from app.modules.scheduler import today_vn
from tests.conftest import make_client, register

PDF = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"


def _employee(client: Any, name: str = "Lê Thị C", **kw: Any) -> dict[str, Any]:
    r = client.post("/api/employees", json={"full_name": name, **kw})
    assert r.status_code == 201, r.text
    return r.json()


def _contract(client: Any, emp_id: str, **kw: Any) -> dict[str, Any]:
    body = {
        "employee_id": emp_id,
        "type": "fixed",
        "start_date": "2025-01-01",
        "end_date": "2026-01-01",
    }
    r = client.post("/api/contracts", json={**body, **kw})
    assert r.status_code == 201, r.text
    return r.json()


def _staff(client: Any, email: str) -> Any:
    emp = _employee(client, "Nhân viên", work_email=email)
    pw = client.post(f"/api/employees/{emp['id']}/invite", json={"role": "employee"}).json()
    staff = make_client()
    r = staff.post("/api/auth/login", json={"email": email, "password": pw["temporary_password"]})
    assert r.status_code == 200
    return staff


def test_contract_crud_and_validation(client: Any) -> None:
    register(client, "a@example.com")
    emp = _employee(client)
    c = _contract(client, emp["id"], salary=15000000.4)
    assert c["salary"] == 15000000 and c["employee_name"] == "Lê Thị C"
    assert client.get("/api/contracts").json()["total"] == 1
    r = client.put(
        f"/api/contracts/{c['id']}",
        json={"employee_id": emp["id"], "type": "indefinite", "start_date": "2025-01-01"},
    )
    assert r.status_code == 200 and r.json()["end_date"] is None
    bad = {"employee_id": emp["id"], "start_date": "2025-05-01"}
    assert client.post("/api/contracts", json={**bad, "type": "fixed"}).status_code == 400
    assert (
        client.post(
            "/api/contracts", json={**bad, "type": "fixed", "end_date": "2025-04-01"}
        ).status_code
        == 400
    )
    assert client.post("/api/contracts", json={**bad, "type": "weird"}).status_code == 422
    assert client.delete(f"/api/contracts/{c['id']}").status_code == 204
    assert client.get("/api/contracts").json()["total"] == 0


def test_contract_permissions_and_isolation(client: Any) -> None:
    register(client, "a@example.com")
    emp = _employee(client)
    c = _contract(client, emp["id"])
    staff = _staff(client, "s@example.com")
    assert staff.get("/api/contracts").status_code == 403
    assert staff.post("/api/contracts", json={}).status_code in (403, 422)
    assert staff.get("/api/contracts/upcoming").status_code == 403

    other = make_client()
    register(other, "x@example.com", company="Cty X")
    assert other.get("/api/contracts").json()["total"] == 0
    assert (
        other.put(
            f"/api/contracts/{c['id']}",
            json={"employee_id": emp["id"], "type": "indefinite", "start_date": "2025-01-01"},
        ).status_code
        == 404
    )
    assert other.delete(f"/api/contracts/{c['id']}").status_code == 404
    assert other.get(f"/api/contracts/{c['id']}/file").status_code == 404
    assert (
        other.post(f"/api/contracts/{c['id']}/file", files={"file": ("a.pdf", PDF)}).status_code
        == 404
    )
    # cannot attach another company's employee
    r = other.post(
        "/api/contracts",
        json={"employee_id": emp["id"], "type": "indefinite", "start_date": "2025-01-01"},
    )
    assert r.status_code == 404


def test_contract_file_upload(client: Any) -> None:
    register(client, "a@example.com")
    c = _contract(client, _employee(client)["id"])
    r = client.post(f"/api/contracts/{c['id']}/file", files={"file": ("hd.pdf", io.BytesIO(PDF))})
    assert r.status_code == 200 and r.json()["file_name"] == "hd.pdf"
    d = client.get(f"/api/contracts/{c['id']}/file")
    assert d.status_code == 200 and d.content == PDF
    bad = client.post(f"/api/contracts/{c['id']}/file", files={"file": ("x.pdf", b"not a pdf")})
    assert bad.status_code == 400


def test_upcoming_and_reminders_dedupe(client: Any, db: Session) -> None:
    register(client, "a@example.com")
    today = today_vn()
    e1 = _employee(client, "Người A")
    e2 = _employee(client, "Người B", birth_date=today.replace(year=1990).isoformat())
    e3 = _employee(client, "Người C")
    _contract(client, e1["id"], type="probation", end_date=(today + timedelta(days=7)).isoformat())
    _contract(client, e3["id"], end_date=(today + timedelta(days=60)).isoformat())
    # e2 has an old contract that was renewed: must not be reminded
    _contract(
        client, e2["id"], start_date="2024-01-01", end_date=(today + timedelta(days=10)).isoformat()
    )
    _contract(client, e2["id"], type="indefinite", start_date="2024-06-01", end_date=None)

    up = client.get("/api/contracts/upcoming?days=30").json()
    kinds = {(i["employee_name"], i["kind"]) for i in up}
    assert kinds == {("Người A", "probation"), ("Người B", "birthday")}

    cid = db.scalar(select(Company.id))
    assert cid is not None
    contracts_reminders(db, cid)
    contracts_reminders(db, cid)
    notes = list(db.scalars(select(Notification)))
    assert len(notes) == 2  # one email each for the probation and the birthday, once only
    assert {n.recipient for n in notes} == {"a@example.com"}
    assert any("Người A" in n.subject for n in notes)
    assert db.scalar(select(Employee.id).where(Employee.full_name == "Người C")) is not None
