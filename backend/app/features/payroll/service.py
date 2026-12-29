"""Payroll runs: profiles, computation from attendance + leave, locking, warnings, Excel export.

Every number comes from code (calc.py). AI only words numbers already computed (assistant.py).
"""

import io
import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.errors import Conflict, DomainError, NotFound
from app.features.attendance import service as attendance
from app.features.employees.service import get_employee
from app.features.leave import service as leave
from app.models import Employee

from .calc import Line, PayInput, vnd
from .calc import compute as compute_pay
from .models import PayrollItem, PayrollProfile, PayrollRun

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
CHANGE_THRESHOLD = Decimal("0.20")


# ---------- profiles ----------


def get_profile(
    db: Session, company_id: uuid.UUID, employee_id: uuid.UUID
) -> PayrollProfile | None:
    get_employee(db, company_id, employee_id)
    return db.scalar(
        select(PayrollProfile).where(
            PayrollProfile.company_id == company_id, PayrollProfile.employee_id == employee_id
        )
    )


def save_profile(
    db: Session,
    company_id: uuid.UUID,
    employee_id: uuid.UUID,
    *,
    base_salary: Decimal | int,
    allowances: list[Line],
    deductions: list[Line],
    insurance_salary: Decimal | int,
    dependants: int,
) -> PayrollProfile:
    p = get_profile(db, company_id, employee_id)
    if p is None:
        p = PayrollProfile(company_id=company_id, employee_id=employee_id)
        db.add(p)
    p.base_salary = vnd(base_salary)
    p.insurance_salary = vnd(insurance_salary)
    p.dependants = dependants
    p.allowances = [_line_json(a) for a in allowances]
    p.deductions = [_line_json(d) for d in deductions]
    db.flush()
    return p


def _line_json(line: Line) -> dict[str, Any]:
    return {"name": line.name, "amount": int(vnd(line.amount)), "taxable": line.taxable}


def list_profiles(
    db: Session, company_id: uuid.UUID
) -> list[tuple[Employee, PayrollProfile | None]]:
    emps = list(
        db.scalars(
            select(Employee)
            .where(Employee.company_id == company_id, Employee.status != "inactive")
            .order_by(Employee.code)
        )
    )
    profiles = {
        p.employee_id: p
        for p in db.scalars(select(PayrollProfile).where(PayrollProfile.company_id == company_id))
    }
    return [(e, profiles.get(e.id)) for e in emps]


# ---------- runs ----------


def get_run(db: Session, company_id: uuid.UUID, run_id: uuid.UUID) -> PayrollRun:
    r = db.scalar(
        select(PayrollRun).where(PayrollRun.id == run_id, PayrollRun.company_id == company_id)
    )
    if r is None:
        raise NotFound("Không tìm thấy kỳ lương.")
    return r


def get_item(
    db: Session, company_id: uuid.UUID, run_id: uuid.UUID, item_id: uuid.UUID
) -> PayrollItem:
    i = db.scalar(
        select(PayrollItem).where(
            PayrollItem.id == item_id,
            PayrollItem.run_id == run_id,
            PayrollItem.company_id == company_id,
        )
    )
    if i is None:
        raise NotFound("Không tìm thấy phiếu lương.")
    return i


def list_runs(db: Session, company_id: uuid.UUID) -> list[PayrollRun]:
    return list(
        db.scalars(
            select(PayrollRun)
            .where(PayrollRun.company_id == company_id)
            .order_by(PayrollRun.month.desc())
        )
    )


def items_of(db: Session, run: PayrollRun) -> list[tuple[Employee, PayrollItem]]:
    rows = db.execute(
        select(Employee, PayrollItem)
        .join(PayrollItem, PayrollItem.employee_id == Employee.id)
        .where(PayrollItem.run_id == run.id, PayrollItem.company_id == run.company_id)
        .order_by(Employee.code)
    ).all()
    return [(e, i) for e, i in rows]


def default_standard_days(year: int, month: int) -> Decimal:
    first, last = attendance.month_bounds(year, month)
    n, d = 0, first
    while d <= last:
        n += d.weekday() < 5
        d += timedelta(days=1)
    return Decimal(n)


def create_run(
    db: Session, company_id: uuid.UUID, month: str, standard_days: Decimal | None
) -> PayrollRun:
    year, mon = attendance.parse_month(month)
    if standard_days is not None and not (Decimal(1) <= standard_days <= Decimal(31)):
        raise DomainError("Công chuẩn phải từ 1 đến 31 ngày.")
    run = PayrollRun(
        company_id=company_id,
        month=f"{year:04d}-{mon:02d}",
        standard_days=standard_days or default_standard_days(year, mon),
    )
    db.add(run)
    try:
        db.flush()
    except Exception as exc:
        db.rollback()
        raise Conflict("Tháng này đã có bảng lương.", code="run_exists") from exc
    recalculate(db, run)
    return run


def recalculate(db: Session, run: PayrollRun) -> None:
    if run.status != "draft":
        raise Conflict("Bảng lương đã chốt, không thể tính lại.", code="run_locked")
    year, mon = attendance.parse_month(run.month)
    first, last = attendance.month_bounds(year, mon)
    db.execute(
        delete(PayrollItem).where(
            PayrollItem.run_id == run.id, PayrollItem.company_id == run.company_id
        )
    )
    for emp, prof in list_profiles(db, run.company_id):
        if prof is None:
            continue
        ts = attendance.monthly_timesheet(db, run.company_id, emp.id, year, mon)
        paid_leave = leave.paid_leave_days(db, run.company_id, emp.id, first, last)
        actual = min(Decimal(ts.workdays) + paid_leave, run.standard_days)
        allowances = [Line(**a) for a in prof.allowances]
        deductions = [Line(**d) for d in prof.deductions]
        res = compute_pay(
            PayInput(
                base_salary=prof.base_salary,
                standard_days=run.standard_days,
                actual_days=actual,
                allowances=allowances,
                deductions=deductions,
                insurance_salary=prof.insurance_salary,
                dependants=prof.dependants,
            )
        )
        db.add(
            PayrollItem(
                company_id=run.company_id,
                run_id=run.id,
                employee_id=emp.id,
                workdays=Decimal(ts.workdays),
                paid_leave_days=paid_leave,
                actual_days=actual,
                late_minutes=ts.late_minutes,
                missing_checkouts=ts.missing_checkouts,
                base_pay=res.base_pay,
                allowances_total=res.allowances_total,
                deductions_total=res.deductions_total,
                insurance=res.insurance,
                taxable_income=res.taxable_income,
                pit=res.pit,
                net_pay=res.net_pay,
                breakdown={
                    "base_salary": int(prof.base_salary),
                    "standard_days": float(run.standard_days),
                    "insurance_salary": int(prof.insurance_salary),
                    "dependants": prof.dependants,
                    "allowances": [_line_json(a) for a in allowances],
                    "deductions": [_line_json(d) for d in deductions],
                    "late_count": ts.late_count,
                },
            )
        )
    db.flush()


def lock(db: Session, run: PayrollRun) -> None:
    if run.status == "locked":
        raise Conflict("Bảng lương đã được chốt.", code="run_locked")
    run.status = "locked"
    run.locked_at = datetime.now(UTC)
    db.flush()


def previous_run(db: Session, run: PayrollRun) -> PayrollRun | None:
    y, m = attendance.parse_month(run.month)
    prev = date(y - (m == 1), 12 if m == 1 else m - 1, 1)
    return db.scalar(
        select(PayrollRun).where(
            PayrollRun.company_id == run.company_id, PayrollRun.month == prev.strftime("%Y-%m")
        )
    )


# ---------- warnings (code rules) ----------


class Warn(BaseModel):
    code: str
    severity: str  # warning | info
    employee_code: str | None = None
    message: str


def compute_warnings(db: Session, run: PayrollRun) -> list[Warn]:
    """Rule-based checks before locking. Messages contain employee codes, never names."""
    out: list[Warn] = []
    year, mon = attendance.parse_month(run.month)
    first, last = attendance.month_bounds(year, mon)
    rows = items_of(db, run)
    prev = previous_run(db, run)
    prev_net = {i.employee_id: i.net_pay for _, i in items_of(db, prev)} if prev else {}
    in_run = {e.id for e, _ in rows}
    for emp, prof in list_profiles(db, run.company_id):
        if prof is None and emp.id not in in_run:
            out.append(
                Warn(
                    code="no_profile",
                    severity="warning",
                    employee_code=emp.code,
                    message=f"{emp.code} chưa có hồ sơ lương nên không được tính.",
                )
            )
    for emp, item in rows:
        if item.missing_checkouts:
            out.append(
                Warn(
                    code="missing_checkout",
                    severity="warning",
                    employee_code=emp.code,
                    message=f"{emp.code} quên chấm công ra {item.missing_checkouts} ngày.",
                )
            )
        if item.workdays == 0 and item.paid_leave_days == 0:
            out.append(
                Warn(
                    code="no_attendance",
                    severity="warning",
                    employee_code=emp.code,
                    message=f"{emp.code} không có ngày công nào trong tháng.",
                )
            )
        if item.net_pay < 0:
            out.append(
                Warn(
                    code="negative_net",
                    severity="warning",
                    employee_code=emp.code,
                    message=f"{emp.code} có lương thực nhận âm.",
                )
            )
        before = prev_net.get(emp.id)
        if before is not None and before > 0:
            change = (item.net_pay - before) / before
            if abs(change) > CHANGE_THRESHOLD:
                pct = int(vnd(change * 100))
                out.append(
                    Warn(
                        code="big_change",
                        severity="warning",
                        employee_code=emp.code,
                        message=f"{emp.code} có lương thực nhận thay đổi {pct:+d}% so với tháng trước.",  # noqa: E501
                    )
                )
    pending = leave.pending_count(db, run.company_id, first, last)
    if pending:
        out.append(
            Warn(
                code="pending_leave",
                severity="warning",
                message=f"Còn {pending} đơn nghỉ chưa duyệt trong tháng {run.month}.",
            )
        )
    return out


# ---------- aggregates for AI (codes only, no names) ----------


def _num(v: Decimal) -> int | float:
    return int(v) if v == v.to_integral_value() else float(v)


def aggregate(db: Session, run: PayrollRun) -> dict[str, Any]:
    rows = items_of(db, run)
    prev = previous_run(db, run)
    prev_rows = items_of(db, prev) if prev else []
    year = int(run.month[:4])
    low_leave: list[dict[str, Any]] = []
    for emp, _ in rows:
        for t, b in leave.balances_for(db, run.company_id, emp.id, year):
            if t.kind == "annual" and b.total_days - b.used_days <= 2:
                low_leave.append(
                    {"code": emp.code, "annual_leave_left": _num(b.total_days - b.used_days)}
                )
    workdays = float(sum((i.workdays for _, i in rows), Decimal(0)))
    late_count = sum(int(i.breakdown.get("late_count", 0)) for _, i in rows)
    return {
        "month": run.month,
        "status": run.status,
        "standard_days": _num(run.standard_days),
        "employees": len(rows),
        "total_net": int(sum((i.net_pay for _, i in rows), Decimal(0))),
        "total_pit": int(sum((i.pit for _, i in rows), Decimal(0))),
        "total_insurance": int(sum((i.insurance for _, i in rows), Decimal(0))),
        "previous_month": prev.month if prev else None,
        "previous_total_net": int(sum((i.net_pay for _, i in prev_rows), Decimal(0)))
        if prev
        else None,
        "on_time_rate_pct": round(100 * (1 - late_count / workdays), 1) if workdays else None,
        "rows": [
            {
                "code": e.code,
                "department": e.department,
                "actual_days": _num(i.actual_days),
                "paid_leave_days": _num(i.paid_leave_days),
                "late_minutes": i.late_minutes,
                "missing_checkouts": i.missing_checkouts,
                "net_pay": int(i.net_pay),
                "pit": int(i.pit),
            }
            for e, i in rows
        ],
        "low_annual_leave": low_leave,
    }


# ---------- payslips ----------


def my_payslips(
    db: Session, company_id: uuid.UUID, employee_id: uuid.UUID
) -> list[tuple[PayrollRun, PayrollItem]]:
    rows = db.execute(
        select(PayrollRun, PayrollItem)
        .join(PayrollItem, PayrollItem.run_id == PayrollRun.id)
        .where(
            PayrollRun.company_id == company_id,
            PayrollItem.company_id == company_id,
            PayrollItem.employee_id == employee_id,
            PayrollRun.status == "locked",
        )
        .order_by(PayrollRun.month.desc())
    ).all()
    return [(r, i) for r, i in rows]


# ---------- Excel export ----------


def _safe(v: object) -> object:
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@"):
        return "'" + v
    return v


def export_run(db: Session, run: PayrollRun) -> bytes:
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = f"Luong {run.month}"
    headers = [
        "Mã NV",
        "Họ tên",
        "Phòng ban",
        "Công chuẩn",
        "Ngày đi làm",
        "Nghỉ phép có lương",
        "Công thực tế",
        "Phút đi muộn",
        "Lương theo công",
        "Phụ cấp",
        "Khoản trừ",
        "BHXH/BHYT/BHTN (10,5%)",
        "Thu nhập tính thuế",
        "Thuế TNCN",
        "Thực nhận",
    ]
    ws.append(headers)
    for c in ws[1]:
        c.font = Font(bold=True)
        c.alignment = Alignment(wrap_text=True, vertical="center")
    for e, i in items_of(db, run):
        ws.append(
            [
                _safe(e.code),
                _safe(e.full_name),
                _safe(e.department),
                float(run.standard_days),
                float(i.workdays),
                float(i.paid_leave_days),
                float(i.actual_days),
                i.late_minutes,
                int(i.base_pay),
                int(i.allowances_total),
                int(i.deductions_total),
                int(i.insurance),
                int(i.taxable_income),
                int(i.pit),
                int(i.net_pay),
            ]
        )
    for n in range(1, len(headers) + 1):
        ws.column_dimensions[get_column_letter(n)].width = 16
        if n >= 9:
            for cell in ws[get_column_letter(n)][1:]:
                cell.number_format = "#,##0"
    ws.freeze_panes = "C2"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
