import uuid
from datetime import date, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.features.analytics import service
from app.features.analytics.models import PulseResponse
from app.features.analytics.service import ThemesOut
from app.features.performance.models import PerformanceCycle, PerformanceReview
from tests.conftest import make_client, register
from tests.features.test_performance import add_staff


def test_dashboard_headcount(client: TestClient) -> None:
    register(client, "hr@example.com")
    client.post(
        "/api/employees", json={"full_name": "A", "department": "Sales", "join_date": "2026-01-10"}
    )
    client.post(
        "/api/employees", json={"full_name": "B", "department": "Sales", "status": "probation"}
    )
    client.post(
        "/api/employees", json={"full_name": "C", "department": "Kế toán", "status": "inactive"}
    )
    r = client.get("/api/analytics/dashboard")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["headcount"] == 2
    assert d["by_status"] == {"active": 1, "probation": 1, "inactive": 1}
    assert d["by_department"] == [{"department": "Sales", "count": 2}]
    assert len(d["joins_leaves"]) == 12
    assert sum(m["joins"] for m in d["joins_leaves"]) <= 1

    _, staff = add_staff(client, "s@example.com", "Nhân Viên")
    assert staff.get("/api/analytics/dashboard").status_code == 403
    assert staff.get("/api/analytics/risks").status_code == 403
    other = make_client()
    register(other, "x@example.com", company="Cty X")
    assert other.get("/api/analytics/dashboard").json()["headcount"] == 0
    assert other.get("/api/analytics/risks").json() == []


def test_risk_low_review_score_and_isolation(client: TestClient, db: Session) -> None:
    me = register(client, "hr@example.com")
    company_id = uuid.UUID(str(me["company_id"]))
    e = client.post("/api/employees", json={"full_name": "Điểm Thấp"}).json()
    cycle = PerformanceCycle(
        company_id=company_id,
        name="T1",
        period_type="monthly",
        start_date=date(2026, 1, 1),
        end_date=date(2026, 1, 31),
    )
    db.add(cycle)
    db.flush()
    db.add(
        PerformanceReview(
            company_id=company_id,
            cycle_id=cycle.id,
            employee_id=uuid.UUID(e["id"]),
            manager_score=2.0,
        )
    )
    db.commit()
    risks = client.get("/api/analytics/risks").json()
    assert len(risks) == 1 and risks[0]["level"] == "low"
    assert "thấp" in risks[0]["reasons"][0]
    other = make_client()
    register(other, "x@example.com", company="Cty X")
    assert other.get("/api/analytics/risks").json() == []


def test_risk_rules_with_other_feature_tables(
    client: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Attendance/leave/contracts tables belong to other features: use stand-in tables."""
    me = register(client, "hr@example.com")
    company_id = uuid.UUID(str(me["company_id"]))
    e = uuid.UUID(client.post("/api/employees", json={"full_name": "Rủi Ro"}).json()["id"])
    today = date(2026, 5, 20)
    for ddl in (
        "create table zz_att (company_id uuid, employee_id uuid, work_date date, late_minutes int)",
        "create table zz_leave (company_id uuid, employee_id uuid, start_date date, "
        "end_date date, days numeric, status text)",
        "create table zz_ct (company_id uuid, employee_id uuid, end_date date)",
    ):
        db.execute(text(ddl))
    try:
        monkeypatch.setattr(service, "ATTENDANCE", ("zz_att", service.ATTENDANCE[1]))
        monkeypatch.setattr(service, "LEAVE", ("zz_leave", service.LEAVE[1]))
        monkeypatch.setattr(service, "CONTRACTS", ("zz_ct", service.CONTRACTS[1]))
        p = {"c": company_id, "e": e}
        for d in (date(2026, 4, 3), date(2026, 5, 4), date(2026, 5, 5), date(2026, 5, 6)):
            db.execute(text("insert into zz_att values (:c, :e, :d, 15)"), {**p, "d": d})
        for i in range(3):
            d = today - timedelta(days=5 + i)
            db.execute(
                text("insert into zz_leave values (:c, :e, :d, :d, 1, 'approved')"), {**p, "d": d}
            )
        db.execute(
            text("insert into zz_ct values (:c, :e, :d)"), {**p, "d": today + timedelta(days=10)}
        )
        db.commit()

        risks = service.turnover_risks(db, company_id, today=today)
        assert len(risks) == 1 and risks[0]["level"] == "high"
        assert len(risks[0]["reasons"]) == 3
        dash = service.dashboard(db, company_id, today=today)
        assert dash["available"] == {"attendance": True, "leave": True}
        assert dash["late_trend"][-1] == {"month": "2026-05", "late_count": 3, "late_employees": 1}
        assert dash["leave_usage"][-1]["days"] == 3.0
        # a different company sees nothing from these tables
        assert service.turnover_risks(db, uuid.uuid4(), today=today) == []
    finally:
        db.rollback()
        for t in ("zz_att", "zz_leave", "zz_ct"):
            db.execute(text(f"drop table if exists {t}"))
        db.commit()


def make_survey(hr: TestClient) -> dict[str, Any]:
    r = hr.post(
        "/api/analytics/surveys",
        json={
            "title": "Quý 1",
            "questions": [
                {"text": "Bạn hài lòng với công việc?", "kind": "scale"},
                {"text": "Điều gì cần cải thiện?", "kind": "text"},
            ],
        },
    )
    assert r.status_code == 201, r.text
    return r.json()


def test_pulse_survey_anonymity_and_threshold(
    client: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    register(client, "hr@example.com")
    survey = make_survey(client)
    sid = survey["id"]
    voters = [add_staff(client, f"e{i}@example.com", f"Nhân Viên {i}")[1] for i in range(3)]

    for i, v in enumerate(voters):
        listed = v.get("/api/analytics/my-surveys").json()
        assert listed[0]["answered"] is False
        r = v.post(
            f"/api/analytics/surveys/{sid}/respond",
            json={
                "answers": [
                    {"question_id": "q1", "value": 3 + (i % 3)},
                    {"question_id": "q2", "text": "Duyệt chi phí chậm" if i < 2 else "Lương thấp"},
                ]
            },
        )
        assert r.status_code == 201, r.text
        assert v.get("/api/analytics/my-surveys").json()[0]["answered"] is True
        if i < 2:
            res = client.get(f"/api/analytics/surveys/{sid}/results").json()
            assert res["hidden"] is True and res["response_count"] == i + 1 and res["scales"] == []
            assert client.post(f"/api/analytics/surveys/{sid}/summarize").status_code == 400

    # double vote blocked
    again = voters[0].post(
        f"/api/analytics/surveys/{sid}/respond",
        json={"answers": [{"question_id": "q1", "value": 5}]},
    )
    assert again.status_code == 409
    assert db.scalar(select(text("count(*)")).select_from(PulseResponse)) == 3

    res = client.get(f"/api/analytics/surveys/{sid}/results").json()
    assert res["hidden"] is False and res["response_count"] == 3
    assert res["scales"][0]["average"] == 4.0 and res["text_answers"] == 3

    seen: list[str] = []

    def fake(ctx: Any, system: str, user: str, schema: Any) -> Any:
        seen.append(user)
        return ThemesOut.model_validate(
            {
                "themes": [
                    {"theme": "Duyệt chi phí chậm", "count": 2},
                    {"theme": "Lương", "count": 9},
                ]
            }
        ), "fake"

    monkeypatch.setattr("app.features.analytics.service.complete_json", fake)
    r = client.post(f"/api/analytics/surveys/{sid}/summarize")
    assert r.status_code == 200, r.text
    themes = r.json()["themes"]
    assert themes[0]["percent"] == 67 and themes[1]["count"] == 3 and themes[1]["percent"] == 100
    assert len(seen[0].splitlines()) == 3
    assert (
        client.get(f"/api/analytics/surveys/{sid}/results").json()["summary"]["text_answers"] == 3
    )

    # anonymity: the response table has no link to a person
    cols = {c.name for c in PulseResponse.__table__.columns}
    assert cols == {"id", "company_id", "survey_id", "answers"}


def test_survey_permissions_isolation_and_bad_input(client: TestClient) -> None:
    register(client, "hr@example.com")
    sid = make_survey(client)["id"]
    _, staff = add_staff(client, "s@example.com", "Nhân Viên")
    assert (
        staff.post(
            "/api/analytics/surveys", json={"title": "x", "questions": [{"text": "q"}]}
        ).status_code
        == 403
    )
    assert staff.get(f"/api/analytics/surveys/{sid}/results").status_code == 403
    # owner without an employee record cannot vote
    r = client.post(
        f"/api/analytics/surveys/{sid}/respond",
        json={"answers": [{"question_id": "q1", "value": 4}]},
    )
    assert r.status_code == 403
    # bad input
    six = {"title": "x", "questions": [{"text": f"q{i}"} for i in range(6)]}
    assert client.post("/api/analytics/surveys", json=six).status_code == 422
    assert (
        staff.post(
            f"/api/analytics/surveys/{sid}/respond",
            json={"answers": [{"question_id": "q1", "value": 9}]},
        ).status_code
        == 422
    )
    assert (
        staff.post(f"/api/analytics/surveys/{sid}/respond", json={"answers": []}).status_code == 400
    )
    assert (
        staff.post(
            f"/api/analytics/surveys/{sid}/respond",
            json={
                "answers": [{"question_id": "q9", "value": 3}, {"question_id": "q1", "value": 3}]
            },
        ).status_code
        == 400
    )
    # closed survey
    client.post(f"/api/analytics/surveys/{sid}/close")
    assert (
        staff.post(
            f"/api/analytics/surveys/{sid}/respond",
            json={"answers": [{"question_id": "q1", "value": 3}]},
        ).status_code
        == 400
    )

    other = make_client()
    register(other, "x@example.com", company="Cty X")
    assert other.get(f"/api/analytics/surveys/{sid}/results").status_code == 404
    assert other.post(f"/api/analytics/surveys/{sid}/summarize").status_code == 404
    assert other.post(f"/api/analytics/surveys/{sid}/close").status_code == 404
    assert (
        other.post(f"/api/analytics/surveys/{sid}/respond", json={"answers": []}).status_code == 404
    )
    assert other.get("/api/analytics/surveys").json() == []
    assert other.get("/api/analytics/my-surveys").json() == []
