import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Response
from pydantic import BaseModel, Field

from app.api.deps import DbDep, HrDep, UserDep
from app.errors import DomainError, NotFound
from app.features.employees.service import get_employee
from app.features.notifications.service import notify
from app.features.payroll import assistant, service
from app.features.payroll.calc import Line
from app.features.payroll.models import PayrollItem, PayrollProfile, PayrollRun

router = APIRouter(prefix="/api/payroll", tags=["payroll"])


# ---------- profiles ----------


class LineIO(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    amount: int = Field(ge=0, le=100_000_000_000)
    taxable: bool = True


class ProfileIn(BaseModel):
    base_salary: int = Field(ge=0, le=100_000_000_000)
    allowances: list[LineIO] = Field(default_factory=list, max_length=30)
    deductions: list[LineIO] = Field(default_factory=list, max_length=30)
    insurance_salary: int = Field(default=0, ge=0, le=100_000_000_000)
    dependants: int = Field(default=0, ge=0, le=20)


class ProfileOut(ProfileIn):
    employee_id: uuid.UUID
    code: str
    full_name: str
    has_profile: bool


def _profile_out(
    code: str, name: str, employee_id: uuid.UUID, p: PayrollProfile | None
) -> ProfileOut:
    if p is None:
        return ProfileOut(
            employee_id=employee_id,
            code=code,
            full_name=name,
            has_profile=False,
            base_salary=0,
        )
    return ProfileOut(
        employee_id=employee_id,
        code=code,
        full_name=name,
        has_profile=True,
        base_salary=p.base_salary,
        allowances=[LineIO(**a) for a in p.allowances],
        deductions=[LineIO(**d) for d in p.deductions],
        insurance_salary=p.insurance_salary,
        dependants=p.dependants,
    )


@router.get("/profiles")
def list_profiles(db: DbDep, user: HrDep) -> list[ProfileOut]:
    return [
        _profile_out(e.code, e.full_name, e.id, p)
        for e, p in service.list_profiles(db, user.company_id)
    ]


@router.put("/profiles/{employee_id}")
def save_profile(employee_id: uuid.UUID, body: ProfileIn, db: DbDep, user: HrDep) -> ProfileOut:
    p = service.save_profile(
        db,
        user.company_id,
        employee_id,
        base_salary=body.base_salary,
        allowances=[Line(**a.model_dump()) for a in body.allowances],
        deductions=[Line(**d.model_dump()) for d in body.deductions],
        insurance_salary=body.insurance_salary,
        dependants=body.dependants,
    )
    emp = get_employee(db, user.company_id, employee_id)
    db.commit()
    return _profile_out(emp.code, emp.full_name, emp.id, p)


# ---------- runs ----------


class RunIn(BaseModel):
    month: str = Field(pattern=r"^\d{4}-\d{2}$")
    standard_days: Decimal | None = None


class RunOut(BaseModel):
    id: uuid.UUID
    month: str
    standard_days: float
    status: str
    ai_summary: str
    locked_at: datetime | None
    total_net: int
    employees: int


class ItemOut(BaseModel):
    id: uuid.UUID
    employee_id: uuid.UUID
    code: str
    full_name: str
    department: str
    workdays: float
    paid_leave_days: float
    actual_days: float
    late_minutes: int
    missing_checkouts: int
    base_pay: int
    allowances_total: int
    deductions_total: int
    insurance: int
    taxable_income: int
    pit: int
    net_pay: int
    breakdown: dict[str, Any]
    explanation: str


class RunDetail(RunOut):
    items: list[ItemOut]


def _item_out(code: str, name: str, dept: str, i: PayrollItem) -> ItemOut:
    return ItemOut(
        id=i.id,
        employee_id=i.employee_id,
        code=code,
        full_name=name,
        department=dept,
        workdays=i.workdays,
        paid_leave_days=i.paid_leave_days,
        actual_days=i.actual_days,
        late_minutes=i.late_minutes,
        missing_checkouts=i.missing_checkouts,
        base_pay=i.base_pay,
        allowances_total=i.allowances_total,
        deductions_total=i.deductions_total,
        insurance=i.insurance,
        taxable_income=i.taxable_income,
        pit=i.pit,
        net_pay=i.net_pay,
        breakdown=i.breakdown,
        explanation=i.explanation,
    )


def _run_out(db: DbDep, r: PayrollRun) -> RunOut:
    rows = service.items_of(db, r)
    return RunOut(
        id=r.id,
        month=r.month,
        standard_days=r.standard_days,
        status=r.status,
        ai_summary=r.ai_summary,
        locked_at=r.locked_at,
        total_net=int(sum((i.net_pay for _, i in rows), Decimal(0))),
        employees=len(rows),
    )


def _detail(db: DbDep, r: PayrollRun) -> RunDetail:
    rows = service.items_of(db, r)
    base = _run_out(db, r)
    return RunDetail(
        **base.model_dump(),
        items=[_item_out(e.code, e.full_name, e.department, i) for e, i in rows],
    )


@router.get("/runs")
def list_runs(db: DbDep, user: HrDep) -> list[RunOut]:
    return [_run_out(db, r) for r in service.list_runs(db, user.company_id)]


@router.post("/runs", status_code=201)
def create_run(body: RunIn, db: DbDep, user: HrDep) -> RunDetail:
    r = service.create_run(db, user.company_id, body.month, body.standard_days)
    db.commit()
    return _detail(db, r)


@router.get("/runs/{run_id}")
def get_run(run_id: uuid.UUID, db: DbDep, user: HrDep) -> RunDetail:
    return _detail(db, service.get_run(db, user.company_id, run_id))


@router.post("/runs/{run_id}/recalculate")
def recalculate(run_id: uuid.UUID, db: DbDep, user: HrDep) -> RunDetail:
    r = service.get_run(db, user.company_id, run_id)
    service.recalculate(db, r)
    db.commit()
    return _detail(db, r)


@router.post("/runs/{run_id}/lock")
def lock(run_id: uuid.UUID, db: DbDep, user: HrDep) -> RunDetail:
    r = service.get_run(db, user.company_id, run_id)
    service.lock(db, r)
    db.commit()
    return _detail(db, r)


@router.get("/runs/{run_id}/export")
def export(run_id: uuid.UUID, db: DbDep, user: HrDep) -> Response:
    r = service.get_run(db, user.company_id, run_id)
    return Response(
        content=service.export_run(db, r),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="bang-luong-{r.month}.xlsx"'},
    )


# ---------- assistant ----------


class WarningsOut(BaseModel):
    warnings: list[service.Warn]
    summary: str


@router.get("/runs/{run_id}/warnings")
def warnings(run_id: uuid.UUID, db: DbDep, user: HrDep) -> WarningsOut:
    r = service.get_run(db, user.company_id, run_id)
    ws = service.compute_warnings(db, r)
    text = assistant.word_warnings(db, r, ws)
    db.commit()
    return WarningsOut(warnings=ws, summary=text)


class TextResult(BaseModel):
    text: str


@router.post("/runs/{run_id}/summary")
def summary(run_id: uuid.UUID, db: DbDep, user: HrDep) -> TextResult:
    r = service.get_run(db, user.company_id, run_id)
    r.ai_summary = assistant.monthly_summary(db, r)
    db.commit()
    return TextResult(text=r.ai_summary)


class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=500)


@router.post("/runs/{run_id}/ask")
def ask(run_id: uuid.UUID, body: AskIn, db: DbDep, user: HrDep) -> TextResult:
    r = service.get_run(db, user.company_id, run_id)
    text = assistant.answer(db, r, body.question)
    db.commit()
    return TextResult(text=text)


class ExplainIn(BaseModel):
    send: bool = False


@router.post("/runs/{run_id}/items/{item_id}/explain")
def explain(
    run_id: uuid.UUID, item_id: uuid.UUID, body: ExplainIn, db: DbDep, user: HrDep
) -> TextResult:
    r = service.get_run(db, user.company_id, run_id)
    item = service.get_item(db, user.company_id, run_id, item_id)
    item.explanation = assistant.explain_payslip(db, r, item)
    if body.send:
        if r.status != "locked":
            raise DomainError("Chỉ gửi giải trình sau khi đã chốt bảng lương.")
        notify(
            db,
            user.company_id,
            channel="inapp",
            subject=f"Giải trình phiếu lương {r.month}",
            body=item.explanation,
            employee_id=item.employee_id,
            dedupe_key=f"payslip:{item.id}",
        )
    db.commit()
    return TextResult(text=item.explanation)


# ---------- payslips (self-service) ----------


class PayslipOut(BaseModel):
    month: str
    standard_days: float
    item: ItemOut


@router.get("/payslips/me")
def my_payslips(db: DbDep, user: UserDep) -> list[PayslipOut]:
    if user.employee_id is None:
        return []
    emp = get_employee(db, user.company_id, user.employee_id)
    return [
        PayslipOut(
            month=r.month,
            standard_days=r.standard_days,
            item=_item_out(emp.code, emp.full_name, emp.department, i),
        )
        for r, i in service.my_payslips(db, user.company_id, user.employee_id)
    ]


@router.get("/payslips/me/{month}")
def my_payslip(month: str, db: DbDep, user: UserDep) -> PayslipOut:
    for p in my_payslips(db, user):
        if p.month == month:
            return p
    raise NotFound("Không tìm thấy phiếu lương.")
