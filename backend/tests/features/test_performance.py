from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.features.performance.service import AiReview, KpiSuggestion
from tests.conftest import make_client, register


def add_staff(
    hr: TestClient, email: str, name: str, role: str = "employee", **extra: Any
) -> tuple[str, TestClient]:
    emp = hr.post(
        "/api/employees",
        json={"full_name": name, "work_email": email, "phone": "0912345678", **extra},
    ).json()
    inv = hr.post(f"/api/employees/{emp['id']}/invite", json={"role": role}).json()
    c = make_client()
    r = c.post("/api/auth/login", json={"email": email, "password": inv["temporary_password"]})
    assert r.status_code == 200, r.text
    return emp["id"], c


def fake_suggest(ctx: Any, system: str, user: str, schema: Any) -> Any:
    kpis = [{"name": f"KPI {i}", "weight": 30, "measure": "m", "target": "t"} for i in range(3)]
    return KpiSuggestion.model_validate({"kpis": kpis}), "fake"


def test_kpi_suggest_normalizes_and_requires_hr(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.features.performance.service.complete_json", fake_suggest)
    register(client, "hr@example.com")
    r = client.post(
        "/api/performance/kpi-suggest", json={"industry": "Bán lẻ", "job_title": "Cửa hàng trưởng"}
    )
    assert r.status_code == 200, r.text
    assert sum(k["weight"] for k in r.json()["kpis"]) == 100
    _, staff = add_staff(client, "s@example.com", "Nhân Viên")
    assert (
        staff.post(
            "/api/performance/kpi-suggest", json={"industry": "x", "job_title": "y"}
        ).status_code
        == 403
    )


def test_review_flow_and_pii_redaction(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    register(client, "hr@example.com")
    emp_id, staff = add_staff(client, "s@example.com", "Nguyễn Văn Test")
    tpl = client.post(
        "/api/performance/templates",
        json={
            "industry": "Bán lẻ",
            "job_title": "Nhân viên",
            "kpis": [
                {"name": "Doanh số", "weight": 60, "measure": "VND", "target": "100tr"},
                {"name": "Chăm sóc khách", "weight": 40, "measure": "NPS", "target": "8"},
            ],
        },
    )
    assert tpl.status_code == 201
    cyc = client.post(
        "/api/performance/cycles",
        json={
            "name": "Quý 1",
            "period_type": "quarterly",
            "start_date": "2026-01-01",
            "end_date": "2026-03-31",
        },
    ).json()
    r = client.post(
        f"/api/performance/cycles/{cyc['id']}/assign",
        json={"employee_ids": [emp_id], "template_id": tpl.json()["id"]},
    )
    assert r.status_code == 201 and r.json()["assigned"] == 1
    again = client.post(
        f"/api/performance/cycles/{cyc['id']}/assign",
        json={"employee_ids": [emp_id], "template_id": tpl.json()["id"]},
    )
    assert again.json()["assigned"] == 0

    mine = staff.get("/api/performance/my-reviews").json()
    assert len(mine) == 1
    rid = mine[0]["id"]
    r = staff.put(
        f"/api/performance/reviews/{rid}/self",
        json={
            "bullets": "Nguyễn Văn Test đạt doanh số, liên hệ test@example.com hoặc 0987654321",
            "scores": {"0": 4, "1": 5},
        },
    )
    assert r.status_code == 200, r.text
    assert r.json()["self_score"] == 4.4 and r.json()["status"] == "self_done"
    assert (
        staff.put(
            f"/api/performance/reviews/{rid}/manager", json={"comment": "ok", "scores": {}}
        ).status_code
        == 403
    )

    r = client.put(
        f"/api/performance/reviews/{rid}/manager",
        json={"comment": "Làm việc chăm chỉ", "scores": {"0": 3, "1": 4}},
    )
    assert r.status_code == 200 and r.json()["manager_score"] == 3.4

    seen: list[str] = []

    def fake_review(ctx: Any, system: str, user: str, schema: Any) -> Any:
        seen.append(user)
        return AiReview(
            strengths=["Đạt doanh số"], improvements=["Kỹ năng báo cáo"], overall="Tốt"
        ), "fake"

    monkeypatch.setattr("app.features.performance.service.complete_json", fake_review)
    r = client.post(f"/api/performance/reviews/{rid}/summarize")
    assert r.status_code == 200, r.text
    assert r.json()["ai_summary"]["strengths"] == ["Đạt doanh số"]
    sent = seen[0]
    assert "Nguyễn Văn Test" not in sent
    assert "test@example.com" not in sent and "0987654321" not in sent
    assert "[NAME]" in sent and "[EMAIL]" in sent and "[PHONE]" in sent


def test_manager_scope_and_other_employee_404(client: TestClient) -> None:
    register(client, "hr@example.com")
    mgr_id, mgr = add_staff(client, "m@example.com", "Quản Lý", role="manager")
    e1, s1 = add_staff(client, "e1@example.com", "E Một", manager_id=mgr_id)
    e2, s2 = add_staff(client, "e2@example.com", "E Hai")
    cyc = client.post(
        "/api/performance/cycles",
        json={
            "name": "T1",
            "period_type": "monthly",
            "start_date": "2026-01-01",
            "end_date": "2026-01-31",
        },
    ).json()
    client.post(
        f"/api/performance/cycles/{cyc['id']}/assign",
        json={
            "employee_ids": [e1, e2],
            "kpis": [{"name": "A", "weight": 1, "measure": "", "target": ""}],
        },
    )
    rows = mgr.get(f"/api/performance/cycles/{cyc['id']}/reviews").json()
    assert [r["employee_id"] for r in rows] == [e1]
    r2 = s2.get("/api/performance/my-reviews").json()[0]
    assert s1.get(f"/api/performance/reviews/{r2['id']}").status_code == 404
    assert mgr.get(f"/api/performance/reviews/{r2['id']}").status_code == 404
    assert s1.get(f"/api/performance/cycles/{cyc['id']}/reviews").status_code == 403


def test_tenant_isolation(client: TestClient) -> None:
    register(client, "a@example.com")
    emp_id, _ = add_staff(client, "s@example.com", "Nhân Viên")
    tpl = client.post(
        "/api/performance/templates",
        json={"job_title": "X", "kpis": [{"name": "A", "weight": 10, "measure": "", "target": ""}]},
    ).json()
    cyc = client.post(
        "/api/performance/cycles",
        json={
            "name": "T1",
            "period_type": "monthly",
            "start_date": "2026-01-01",
            "end_date": "2026-01-31",
        },
    ).json()
    client.post(
        f"/api/performance/cycles/{cyc['id']}/assign",
        json={"employee_ids": [emp_id], "template_id": tpl["id"]},
    )
    rid = client.get(f"/api/performance/cycles/{cyc['id']}/reviews").json()[0]["id"]

    other = make_client()
    register(other, "x@example.com", company="Cty X")
    assert other.get(f"/api/performance/reviews/{rid}").status_code == 404
    assert other.post(f"/api/performance/reviews/{rid}/summarize").status_code == 404
    assert (
        other.put(
            f"/api/performance/reviews/{rid}/manager", json={"comment": "", "scores": {}}
        ).status_code
        == 404
    )
    assert other.get(f"/api/performance/cycles/{cyc['id']}/reviews").status_code == 404
    assert other.post(f"/api/performance/cycles/{cyc['id']}/close").status_code == 404
    assert other.delete(f"/api/performance/templates/{tpl['id']}").status_code == 404
    assert other.get("/api/performance/templates").json() == []
    own_cycle = other.post(
        "/api/performance/cycles",
        json={
            "name": "C",
            "period_type": "monthly",
            "start_date": "2026-01-01",
            "end_date": "2026-01-31",
        },
    ).json()
    r = other.post(
        f"/api/performance/cycles/{own_cycle['id']}/assign",
        json={"employee_ids": [emp_id], "template_id": tpl["id"]},
    )
    assert r.status_code == 404


def test_bad_input(client: TestClient) -> None:
    register(client, "a@example.com")
    emp_id, staff = add_staff(client, "s@example.com", "Nhân Viên")
    bad = client.post(
        "/api/performance/cycles",
        json={
            "name": "C",
            "period_type": "weekly",
            "start_date": "2026-01-01",
            "end_date": "2026-01-31",
        },
    )
    assert bad.status_code == 422
    rev = client.post(
        "/api/performance/cycles",
        json={
            "name": "C",
            "period_type": "monthly",
            "start_date": date(2026, 2, 1).isoformat(),
            "end_date": "2026-01-01",
        },
    )
    assert rev.status_code == 400
    cyc = client.post(
        "/api/performance/cycles",
        json={
            "name": "C",
            "period_type": "monthly",
            "start_date": "2026-01-01",
            "end_date": "2026-01-31",
        },
    ).json()
    client.post(
        f"/api/performance/cycles/{cyc['id']}/assign",
        json={
            "employee_ids": [emp_id],
            "kpis": [{"name": "A", "weight": 5, "measure": "", "target": ""}],
        },
    )
    rid = staff.get("/api/performance/my-reviews").json()[0]["id"]
    assert (
        staff.put(
            f"/api/performance/reviews/{rid}/self", json={"bullets": "", "scores": {"0": 9}}
        ).status_code
        == 422
    )
    assert (
        staff.put(
            f"/api/performance/reviews/{rid}/self", json={"bullets": "", "scores": {"5": 3}}
        ).status_code
        == 400
    )
    assert client.post(f"/api/performance/reviews/{rid}/summarize").status_code == 400
