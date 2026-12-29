from datetime import timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.features.onboarding import service
from app.features.onboarding.service import Suggestion
from app.models import Company, Notification
from app.modules.scheduler import today_vn
from app.registry import DAILY
from tests.conftest import make_client, register

ITEMS = [
    {"day": 1, "title": "Nhận laptop", "description": "", "owner": "employee"},
    {"day": 1, "title": "Giới thiệu đồng nghiệp", "description": "", "owner": "manager"},
    {"day": 2, "title": "Đọc nội quy", "description": "", "owner": "employee"},
]


def login(
    c: Any, owner: Any, name: str, email: str, role: str, manager_id: str | None = None
) -> Any:
    emp = owner.post(
        "/api/employees", json={"full_name": name, "work_email": email, "manager_id": manager_id}
    ).json()
    temp = owner.post(f"/api/employees/{emp['id']}/invite", json={"role": role}).json()
    c.post("/api/auth/login", json={"email": email, "password": temp["temporary_password"]})
    return emp


def setup(client: Any) -> tuple[Any, Any, Any, dict[str, Any], dict[str, Any]]:
    register(client, "a@example.com")
    mgr_c, emp_c = make_client(), make_client()
    mgr = login(mgr_c, client, "Quản lý", "m@example.com", "manager")
    emp = login(emp_c, client, "Nhân viên mới", "n@example.com", "employee", mgr["id"])
    return mgr_c, emp_c, client, mgr, emp


def make_plan(client: Any, emp_id: str, start: Any = None) -> dict[str, Any]:
    tpl = client.post("/api/onboarding/templates", json={"name": "Kế toán", "items": ITEMS}).json()
    r = client.post(
        "/api/onboarding/plans",
        json={
            "employee_id": emp_id,
            "template_id": tpl["id"],
            "start_date": str(start or today_vn()),
        },
    )
    assert r.status_code == 201, r.text
    return r.json()


def test_template_suggest_and_crud(client: Any, monkeypatch: Any) -> None:
    register(client, "a@example.com")

    def fake(ctx: Any, system: str, user: str, schema: Any) -> Any:
        assert "Kế toán" in user
        return Suggestion.model_validate({"items": ITEMS}), "fake"

    monkeypatch.setattr("app.features.onboarding.service.complete_json", fake)
    items = client.post("/api/onboarding/templates/suggest", json={"job_title": "Kế toán"}).json()
    assert len(items) == 3
    t = client.post("/api/onboarding/templates", json={"name": "T", "items": items}).json()
    r = client.put(f"/api/onboarding/templates/{t['id']}", json={"name": "T2", "items": items[:1]})
    assert r.json()["name"] == "T2" and len(r.json()["items"]) == 1
    assert len(client.get("/api/onboarding/templates").json()) == 1
    assert client.delete(f"/api/onboarding/templates/{t['id']}").status_code == 204
    # bad input: day out of range
    bad = [{"day": 9, "title": "x", "owner": "employee"}]
    assert (
        client.post("/api/onboarding/templates", json={"name": "T", "items": bad}).status_code
        == 422
    )


def test_full_flow(client: Any, db: Session) -> None:
    mgr_c, emp_c, owner, mgr, emp = setup(client)
    plan = make_plan(owner, emp["id"])
    assert plan["total"] == 3 and plan["employee_name"] == "Nhân viên mới"

    mine = emp_c.get("/api/onboarding/plans/mine").json()
    assert len(mine) == 1
    items = {i["title"]: i for i in mine[0]["items"]}
    # employee ticks own item, cannot tick manager's, cannot sign off
    assert (
        emp_c.post(
            f"/api/onboarding/items/{items['Nhận laptop']['id']}/done", json={"done": True}
        ).status_code
        == 200
    )
    assert (
        emp_c.post(
            f"/api/onboarding/items/{items['Giới thiệu đồng nghiệp']['id']}/done",
            json={"done": True},
        ).status_code
        == 403
    )
    assert (
        emp_c.post(
            f"/api/onboarding/items/{items['Nhận laptop']['id']}/signoff", json={}
        ).status_code
        == 403
    )
    # manager: sign off done item; not-done item conflicts
    assert (
        mgr_c.post(
            f"/api/onboarding/items/{items['Đọc nội quy']['id']}/signoff", json={}
        ).status_code
        == 409
    )
    r = mgr_c.post(f"/api/onboarding/items/{items['Nhận laptop']['id']}/signoff", json={})
    assert r.status_code == 200 and r.json()["signed_off_at"]
    # signed-off item is locked
    assert (
        emp_c.post(
            f"/api/onboarding/items/{items['Nhận laptop']['id']}/done", json={"done": False}
        ).status_code
        == 409
    )
    # manager sees the plan of a report, with progress
    lst = mgr_c.get("/api/onboarding/plans").json()
    assert lst[0]["done"] == 1 and lst[0]["signed_off"] == 1
    # employees cannot list all plans
    assert emp_c.get("/api/onboarding/plans").status_code == 403


def test_daily_reminders_dedupe(client: Any, db: Session) -> None:
    _, _, owner, mgr, emp = setup(client)
    make_plan(owner, emp["id"])
    cid = db.scalars(select(Company.id)).one()
    DAILY["onboarding_reminders"](db, cid)
    db.commit()
    DAILY["onboarding_reminders"](db, cid)
    db.commit()
    notes = list(
        db.scalars(select(Notification).where(Notification.dedupe_key.like("onboarding:%")))
    )
    # day 1: employee gets inapp+email, manager gets inapp+email, no duplicates
    assert len(notes) == 4
    emp_note = next(n for n in notes if str(n.employee_id) == emp["id"] and n.channel == "inapp")
    assert "Nhận laptop" in emp_note.body and "Đọc nội quy" not in emp_note.body
    mgr_note = next(n for n in notes if str(n.employee_id) == mgr["id"] and n.channel == "inapp")
    assert "Giới thiệu đồng nghiệp" in mgr_note.body
    # outside the 7-day window nothing is sent
    assert service.send_daily(db, cid, today_vn() + timedelta(days=30)) == 0


def test_tenant_isolation(client: Any) -> None:
    _, _, owner, _, emp = setup(client)
    plan = make_plan(owner, emp["id"])
    tpl_id = owner.get("/api/onboarding/templates").json()[0]["id"]
    item_id = owner.get(f"/api/onboarding/plans/{plan['id']}").json()["items"][0]["id"]
    other = make_client()
    register(other, "x@example.com", company="Cty X")
    assert other.get(f"/api/onboarding/plans/{plan['id']}").status_code == 404
    assert other.get("/api/onboarding/plans").json() == []
    assert (
        other.put(
            f"/api/onboarding/templates/{tpl_id}", json={"name": "x", "items": []}
        ).status_code
        == 404
    )
    assert other.delete(f"/api/onboarding/templates/{tpl_id}").status_code == 404
    assert (
        other.post(f"/api/onboarding/items/{item_id}/done", json={"done": True}).status_code == 404
    )
    assert other.post(f"/api/onboarding/items/{item_id}/signoff", json={}).status_code == 404
    r = other.post(
        "/api/onboarding/plans",
        json={"employee_id": emp["id"], "template_id": tpl_id, "start_date": "2030-01-01"},
    )
    assert r.status_code == 404
