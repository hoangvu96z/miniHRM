import io
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook

from app.errors import PipelineError
from app.features.payroll import assistant
from app.features.payroll.calc import Line, PayInput, compute, progressive_pit, vnd
from tests.conftest import make_client, register


def make_staff(
    owner: TestClient, email: str, role: str = "employee", **extra: Any
) -> tuple[TestClient, dict[str, Any]]:
    emp = owner.post(
        "/api/employees", json={"full_name": f"Nguyễn {email[:2]}", "work_email": email, **extra}
    ).json()
    inv = owner.post(f"/api/employees/{emp['id']}/invite", json={"role": role}).json()
    c = make_client()
    r = c.post("/api/auth/login", json={"email": email, "password": inv["temporary_password"]})
    assert r.status_code == 200, r.text
    return c, emp


def attendance_file(rows: list[list[Any]]) -> bytes:
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.append(["Mã NV", "Ngày", "Giờ vào", "Giờ ra"])
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


@pytest.fixture(autouse=True)
def _no_real_llm(monkeypatch: pytest.MonkeyPatch) -> None:
    def off(*a: Any, **k: Any) -> Any:
        raise PipelineError("llm_unavailable", file_fault=False)

    monkeypatch.setattr("app.features.payroll.assistant.complete_json", off)


def D(n: int | str) -> Decimal:
    return Decimal(n)


# ---------- pure calculation: worked examples ----------


def test_pit_brackets() -> None:
    assert progressive_pit(D(0)) == 0
    assert progressive_pit(D(-5)) == 0
    assert progressive_pit(D(2_400_000)) == 120_000
    assert progressive_pit(D(10_000_000)) == 500_000
    # 10M*5% + 15M*10%
    assert progressive_pit(D(25_000_000)) == 2_000_000
    # 0.5M + 2M + 30M*20%... up to 60M: 0.5 + 2 + 6 = 8.5M, then 10M*30% = 3M
    assert progressive_pit(D(70_000_000)) == 11_500_000
    # 0.5 + 2 + 6 + 12 = 20.5M, then 20M*35% = 7M
    assert progressive_pit(D(120_000_000)) == 27_500_000


def test_example_single_employee_full_month() -> None:
    r = compute(
        PayInput(
            base_salary=D(20_000_000),
            standard_days=D(22),
            actual_days=D(22),
            insurance_salary=D(20_000_000),
        )
    )
    assert r.insurance == 2_100_000
    assert r.taxable_income == 2_400_000  # 20M - 2.1M - 15.5M
    assert r.pit == 120_000
    assert r.net_pay == 17_780_000


def test_example_allowances_dependant_and_tax_free_allowance() -> None:
    r = compute(
        PayInput(
            base_salary=D(40_000_000),
            standard_days=D(22),
            actual_days=D(22),
            allowances=[
                Line(name="Ăn trưa", amount=D(2_000_000)),
                Line(name="Xăng xe", amount=D(1_000_000), taxable=False),
            ],
            deductions=[Line(name="Tạm ứng", amount=D(500_000))],
            insurance_salary=D(30_000_000),
            dependants=1,
        )
    )
    assert r.allowances_total == 3_000_000
    assert r.insurance == 3_150_000
    # 40M + 2M taxable - 3.15M - 15.5M - 6.2M = 17.15M
    assert r.taxable_income == 17_150_000
    assert r.pit == 1_215_000  # 0.5M + 7.15M * 10%
    assert r.net_pay == 38_135_000  # 40 + 3 - 0.5 - 3.15 - 1.215 (millions)


def test_example_partial_month_below_tax_threshold() -> None:
    r = compute(
        PayInput(
            base_salary=D(15_000_000),
            standard_days=D(22),
            actual_days=D(11),
            insurance_salary=D(15_000_000),
        )
    )
    assert r.base_pay == 7_500_000
    assert r.insurance == 1_575_000
    assert r.taxable_income == 0 and r.pit == 0
    assert r.net_pay == 5_925_000


def test_rounding_half_up_whole_vnd() -> None:
    r = compute(
        PayInput(
            base_salary=D(10_000_000), standard_days=D(26), actual_days=D(20), insurance_salary=D(0)
        )
    )
    assert r.base_pay == 7_692_308  # 7,692,307.69...
    assert vnd("0.5") == 1 and vnd("1.5") == 2 and vnd("2.5") == 3


def test_compute_rejects_zero_standard_days() -> None:
    with pytest.raises(ValueError):
        compute(
            PayInput(base_salary=D(1), standard_days=D(0), actual_days=D(0), insurance_salary=D(0))
        )


# ---------- API flow ----------


def setup_company(client: TestClient) -> tuple[TestClient, dict[str, Any]]:
    register(client, "a@example.com")
    staff, emp = make_staff(client, "s@example.com", code="E01", department="Kế toán")
    r = client.put(
        f"/api/payroll/profiles/{emp['id']}",
        json={
            "base_salary": 20_000_000,
            "allowances": [{"name": "Ăn trưa", "amount": 1_000_000}],
            "insurance_salary": 20_000_000,
            "dependants": 0,
        },
    )
    assert r.status_code == 200, r.text
    return staff, emp


def two_workdays(client: TestClient, month: str = "2026-03") -> None:
    rows = [["E01", f"{d:02d}/{month[5:]}/{month[:4]}", "08:30", "17:30"] for d in range(2, 12)]
    rows.append(["E01", f"12/{month[5:]}/{month[:4]}", "09:00", None])
    r = client.post("/api/attendance/import", files={"file": ("a.xlsx", attendance_file(rows))})
    assert r.status_code == 200, r.text


def fake_llm(captured: list[str], text: str = "Bản tin AI") -> Any:
    def fake(ctx: Any, system: str, user: str, schema: Any) -> Any:
        captured.append(user)
        return schema(text=text), "fake-model"

    return fake


def test_run_flow_lock_export_and_payslip(client: TestClient) -> None:
    staff, emp = setup_company(client)
    two_workdays(client)
    r = client.post("/api/payroll/runs", json={"month": "2026-03", "standard_days": 20})
    assert r.status_code == 201, r.text
    run = r.json()
    assert run["status"] == "draft" and len(run["items"]) == 1
    item = run["items"][0]
    # 11 days worked (one with a missing check-out), standard 20.
    assert item["actual_days"] == 11 and item["missing_checkouts"] == 1
    assert item["base_pay"] == 11_000_000
    assert item["insurance"] == 2_100_000
    assert item["net_pay"] == item["base_pay"] + 1_000_000 - 2_100_000 - item["pit"]
    assert client.post("/api/payroll/runs", json={"month": "2026-03"}).status_code == 409
    # Employees cannot see payslips before the lock, nor HR endpoints.
    assert staff.get("/api/payroll/payslips/me").json() == []
    assert staff.get("/api/payroll/runs").status_code == 403
    assert staff.get(f"/api/payroll/runs/{run['id']}").status_code == 403
    locked = client.post(f"/api/payroll/runs/{run['id']}/lock")
    assert locked.status_code == 200 and locked.json()["status"] == "locked"
    assert client.post(f"/api/payroll/runs/{run['id']}/lock").status_code == 409
    assert client.post(f"/api/payroll/runs/{run['id']}/recalculate").status_code == 409
    slips = staff.get("/api/payroll/payslips/me").json()
    assert len(slips) == 1 and slips[0]["item"]["net_pay"] == item["net_pay"]
    assert staff.get("/api/payroll/payslips/me/2026-03").status_code == 200
    assert staff.get("/api/payroll/payslips/me/2025-01").status_code == 404

    x = client.get(f"/api/payroll/runs/{run['id']}/export")
    assert x.status_code == 200 and "spreadsheetml" in x.headers["content-type"]
    ws = load_workbook(io.BytesIO(x.content)).worksheets[0]
    assert ws["A2"].value == "E01" and ws["O2"].value == item["net_pay"]
    assert emp["id"] == slips[0]["item"]["employee_id"]


def test_paid_leave_counts_toward_actual_days(client: TestClient) -> None:
    staff, _ = setup_company(client)
    two_workdays(client)
    types = staff.get("/api/leave/types").json()
    annual = next(t["id"] for t in types if t["kind"] == "annual")
    req = staff.post(
        "/api/leave/requests",
        json={"leave_type_id": annual, "start_date": "2026-03-16", "end_date": "2026-03-17"},
    ).json()
    # Pending leave is flagged; approving it adds 2 paid days.
    run = client.post("/api/payroll/runs", json={"month": "2026-03", "standard_days": 20}).json()
    assert run["items"][0]["actual_days"] == 11
    w = client.get(f"/api/payroll/runs/{run['id']}/warnings").json()
    assert "pending_leave" in {x["code"] for x in w["warnings"]}
    client.post(f"/api/leave/requests/{req['id']}/approve", json={})
    run = client.post(f"/api/payroll/runs/{run['id']}/recalculate").json()
    assert run["items"][0]["paid_leave_days"] == 2 and run["items"][0]["actual_days"] == 13


def test_actual_days_capped_at_standard(client: TestClient) -> None:
    setup_company(client)
    two_workdays(client)
    run = client.post("/api/payroll/runs", json={"month": "2026-03", "standard_days": 5}).json()
    assert run["items"][0]["actual_days"] == 5
    assert run["items"][0]["base_pay"] == 20_000_000


def test_warnings_rules_and_ai_wording(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    _, emp = setup_company(client)
    # A second employee without a salary profile.
    make_staff(client, "t@example.com", code="E02")
    two_workdays(client, "2026-02")
    # Fewer days in February so March is more than 20% higher.
    client.post(
        "/api/attendance/import",
        files={
            "file": (
                "a.xlsx",
                attendance_file(
                    [["E01", f"{d:02d}/03/2026", "08:30", "17:30"] for d in range(2, 22)]
                ),
            )
        },
    )
    feb = client.post("/api/payroll/runs", json={"month": "2026-02", "standard_days": 20}).json()
    mar = client.post("/api/payroll/runs", json={"month": "2026-03", "standard_days": 20}).json()
    assert feb["id"] != mar["id"]
    captured: list[str] = []
    monkeypatch.setattr(
        "app.features.payroll.assistant.complete_json", fake_llm(captured, "Cần xem E01")
    )
    w = client.get(f"/api/payroll/runs/{mar['id']}/warnings").json()
    codes = {(x["code"], x["employee_code"]) for x in w["warnings"]}
    assert ("big_change", "E01") in codes
    assert ("no_profile", "E02") in codes
    assert ("missing_checkout", "E01") in {
        (x["code"], x["employee_code"])
        for x in client.get(f"/api/payroll/runs/{feb['id']}/warnings").json()["warnings"]
    }
    assert w["summary"] == "Cần xem E01"
    assert all("Nguyễn" not in c and "s@example.com" not in c for c in captured)


def test_ai_failure_falls_back_to_rule_text(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    setup_company(client)
    two_workdays(client)

    def boom(*a: Any, **k: Any) -> Any:
        raise PipelineError("llm_unavailable", file_fault=False)

    monkeypatch.setattr("app.features.payroll.assistant.complete_json", boom)
    run = client.post("/api/payroll/runs", json={"month": "2026-03", "standard_days": 20}).json()
    w = client.get(f"/api/payroll/runs/{run['id']}/warnings").json()
    assert "E01" in w["summary"]
    s = client.post(f"/api/payroll/runs/{run['id']}/summary").json()
    assert "2026-03" in s["text"]


def test_summary_qa_and_explain_send_only_codes(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    staff, emp = setup_company(client)
    two_workdays(client)
    run = client.post("/api/payroll/runs", json={"month": "2026-03", "standard_days": 20}).json()
    captured: list[str] = []
    monkeypatch.setattr(
        "app.features.payroll.assistant.complete_json", fake_llm(captured, "Trả lời mẫu")
    )
    assert client.post(f"/api/payroll/runs/{run['id']}/summary").json()["text"] == "Trả lời mẫu"
    name = emp["full_name"]
    q = client.post(
        f"/api/payroll/runs/{run['id']}/ask",
        json={"question": f"Lương của {name} là bao nhiêu? Gọi 0912345678 hoặc a@b.com"},
    )
    assert q.status_code == 200 and q.json()["text"] == "Trả lời mẫu"
    ask_prompt = captured[-1]
    assert name not in ask_prompt and "0912345678" not in ask_prompt and "a@b.com" not in ask_prompt
    assert "E01" in ask_prompt
    # Explanation can only be sent after the lock.
    item_id = run["items"][0]["id"]
    assert (
        client.post(
            f"/api/payroll/runs/{run['id']}/items/{item_id}/explain", json={"send": True}
        ).status_code
        == 400
    )
    client.post(f"/api/payroll/runs/{run['id']}/lock")
    e = client.post(f"/api/payroll/runs/{run['id']}/items/{item_id}/explain", json={"send": True})
    assert e.status_code == 200 and e.json()["text"] == "Trả lời mẫu"
    assert all(name not in c and emp["work_email"] not in c for c in captured)
    inbox = staff.get("/api/notifications").json()
    assert any("Trả lời mẫu" in n["body"] for n in inbox)
    assert staff.get("/api/payroll/payslips/me").json()[0]["item"]["explanation"] == "Trả lời mẫu"
    assert (
        client.post(f"/api/payroll/runs/{run['id']}/ask", json={"question": "a"}).status_code == 422
    )


def test_bad_input(client: TestClient) -> None:
    _, emp = setup_company(client)
    assert client.post("/api/payroll/runs", json={"month": "2026-13"}).status_code == 400
    assert client.post("/api/payroll/runs", json={"month": "march"}).status_code == 422
    assert (
        client.post("/api/payroll/runs", json={"month": "2026-03", "standard_days": 0}).status_code
        == 400
    )
    bad = client.put(f"/api/payroll/profiles/{emp['id']}", json={"base_salary": -1})
    assert bad.status_code == 422
    bad = client.put(
        f"/api/payroll/profiles/{emp['id']}", json={"base_salary": 1, "dependants": 99}
    )
    assert bad.status_code == 422


def test_tenant_isolation(client: TestClient) -> None:
    _, emp = setup_company(client)
    two_workdays(client)
    run = client.post("/api/payroll/runs", json={"month": "2026-03", "standard_days": 20}).json()
    item_id = run["items"][0]["id"]
    other = make_client()
    register(other, "x@example.com", company="Cty X")
    rid = run["id"]
    assert other.get("/api/payroll/runs").json() == []
    for method, url in [
        ("get", f"/api/payroll/runs/{rid}"),
        ("get", f"/api/payroll/runs/{rid}/export"),
        ("get", f"/api/payroll/runs/{rid}/warnings"),
        ("post", f"/api/payroll/runs/{rid}/lock"),
        ("post", f"/api/payroll/runs/{rid}/recalculate"),
        ("post", f"/api/payroll/runs/{rid}/summary"),
    ]:
        assert getattr(other, method)(url).status_code == 404, url
    assert (
        other.post(f"/api/payroll/runs/{rid}/ask", json={"question": "tổng lương?"}).status_code
        == 404
    )
    assert (
        other.post(f"/api/payroll/runs/{rid}/items/{item_id}/explain", json={}).status_code == 404
    )
    assert (
        other.put(f"/api/payroll/profiles/{emp['id']}", json={"base_salary": 1}).status_code == 404
    )
    assert other.get("/api/payroll/profiles").json() == []
    # Same month in another company is independent.
    assert other.post("/api/payroll/runs", json={"month": "2026-03"}).status_code == 201


def test_default_standard_days() -> None:
    from app.features.payroll.service import default_standard_days

    assert default_standard_days(2026, 3) == 22
    assert isinstance(date.today() - timedelta(days=1), date)
    assert assistant.fallback_summary(
        {
            "month": "2026-03",
            "employees": 2,
            "total_net": 1000,
            "previous_total_net": 900,
            "on_time_rate_pct": 90.0,
        }
    ).startswith("Tháng 2026-03")


def test_insurance_is_capped_at_20x_base_salary() -> None:
    from decimal import Decimal

    from app.features.payroll import calc

    r = calc.compute(
        calc.PayInput(
            base_salary=Decimal("100000000"),
            standard_days=Decimal("26"),
            actual_days=Decimal("26"),
            insurance_salary=Decimal("100000000"),
        )
    )
    assert calc.BASE_SALARY_REFERENCE is not None
    cap = calc.BASE_SALARY_REFERENCE * calc.INSURANCE_CAP_MULTIPLIER
    assert r.insurance == calc.vnd(cap * calc.EMPLOYEE_INSURANCE_RATE) == Decimal("4914000")


def test_base_pay_multiplies_before_dividing() -> None:
    from decimal import Decimal

    from app.features.payroll import calc

    r = calc.compute(
        calc.PayInput(
            base_salary=Decimal("10000000"),
            standard_days=Decimal("26"),
            actual_days=Decimal("13"),
            insurance_salary=Decimal("0"),
        )
    )
    assert r.base_pay == Decimal("5000000")
