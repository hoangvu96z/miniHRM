import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.api.deps import DbDep, HrDep, ManagerDep, UserDep
from app.errors import DomainError
from app.features.employees.service import get_employee
from app.features.leave import service
from app.features.leave.models import LeaveBalance, LeaveRequest, LeaveType
from app.models import Employee

router = APIRouter(prefix="/api/leave", tags=["leave"])
Kind = Literal["annual", "sick", "unpaid", "late_early", "other"]
Status = Literal["pending", "approved", "rejected", "cancelled"]


# ---------- types ----------


class TypeIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    kind: Kind
    paid: bool = True
    uses_balance: bool = False
    default_days: float = Field(default=0, ge=0, le=60)


class TypeOut(TypeIn):
    id: uuid.UUID


def _type_out(t: LeaveType) -> TypeOut:
    return TypeOut(
        id=t.id,
        name=t.name,
        kind=t.kind,
        paid=t.paid,
        uses_balance=t.uses_balance,
        default_days=t.default_days,
    )


@router.get("/types")
def list_types(db: DbDep, user: UserDep) -> list[TypeOut]:
    rows = service.list_types(db, user.company_id)
    db.commit()
    return [_type_out(t) for t in rows]


@router.post("/types", status_code=201)
def create_type(body: TypeIn, db: DbDep, user: HrDep) -> TypeOut:
    service.ensure_default_types(db, user.company_id)
    t = LeaveType(company_id=user.company_id, **body.model_dump())
    db.add(t)
    db.commit()
    return _type_out(t)


@router.put("/types/{type_id}")
def update_type(type_id: uuid.UUID, body: TypeIn, db: DbDep, user: HrDep) -> TypeOut:
    t = service.get_type(db, user.company_id, type_id)
    for k, v in body.model_dump().items():
        setattr(t, k, v)
    db.commit()
    return _type_out(t)


# ---------- balances ----------


class BalanceOut(BaseModel):
    leave_type_id: uuid.UUID
    leave_type: str
    year: int
    total_days: float
    used_days: float
    remaining_days: float


def _balance_out(t: LeaveType, b: LeaveBalance) -> BalanceOut:
    return BalanceOut(
        leave_type_id=t.id,
        leave_type=t.name,
        year=b.year,
        total_days=b.total_days,
        used_days=b.used_days,
        remaining_days=float(b.total_days - b.used_days),
    )


def _year(year: int | None) -> int:
    return year or datetime.now().year


@router.get("/balances/me")
def my_balances(db: DbDep, user: UserDep, year: int | None = None) -> list[BalanceOut]:
    if user.employee_id is None:
        return []
    rows = service.balances_for(db, user.company_id, user.employee_id, _year(year))
    db.commit()
    return [_balance_out(t, b) for t, b in rows]


@router.get("/balances")
def balances(
    employee_id: uuid.UUID, db: DbDep, user: HrDep, year: int | None = None
) -> list[BalanceOut]:
    rows = service.balances_for(db, user.company_id, employee_id, _year(year))
    db.commit()
    return [_balance_out(t, b) for t, b in rows]


class BalanceIn(BaseModel):
    employee_id: uuid.UUID
    leave_type_id: uuid.UUID
    year: int = Field(ge=2000, le=2100)
    total_days: float = Field(ge=0, le=365)


@router.put("/balances")
def set_balance(body: BalanceIn, db: DbDep, user: HrDep) -> BalanceOut:
    b = service.set_total(
        db,
        user.company_id,
        body.employee_id,
        body.leave_type_id,
        body.year,
        Decimal(str(body.total_days)),
    )
    t = service.get_type(db, user.company_id, body.leave_type_id)
    db.commit()
    return _balance_out(t, b)


# ---------- requests ----------


class RequestIn(BaseModel):
    leave_type_id: uuid.UUID
    start_date: date
    end_date: date
    half_day: bool = False
    reason: str = Field(default="", max_length=1000)


class RequestOut(BaseModel):
    id: uuid.UUID
    employee_id: uuid.UUID
    employee_code: str
    employee_name: str
    leave_type_id: uuid.UUID
    leave_type: str
    start_date: date
    end_date: date
    days: float
    reason: str
    status: Status
    decision_note: str
    created_at: datetime
    can_decide: bool = False


def _out_many(db: DbDep, user: UserDep, rows: list[LeaveRequest]) -> list[RequestOut]:
    emps = {
        e.id: e
        for e in db.scalars(
            select(Employee).where(
                Employee.company_id == user.company_id,
                Employee.id.in_({r.employee_id for r in rows}),
            )
        )
    }
    types = {t.id: t for t in service.list_types(db, user.company_id)}
    out: list[RequestOut] = []
    for r in rows:
        e = emps[r.employee_id]
        out.append(
            RequestOut(
                id=r.id,
                employee_id=r.employee_id,
                employee_code=e.code,
                employee_name=e.full_name,
                leave_type_id=r.leave_type_id,
                leave_type=types[r.leave_type_id].name,
                start_date=r.start_date,
                end_date=r.end_date,
                days=r.days,
                reason=r.reason,
                status=r.status,
                decision_note=r.decision_note,
                created_at=r.created_at,
                can_decide=r.status == "pending" and service.can_decide(db, user, r),
            )
        )
    return out


@router.post("/requests", status_code=201)
def create_request(body: RequestIn, db: DbDep, user: UserDep) -> RequestOut:
    if user.employee_id is None:
        raise DomainError("Tài khoản của bạn chưa gắn với hồ sơ nhân viên.", code="no_employee")
    get_employee(db, user.company_id, user.employee_id)
    req = service.create_request(
        db,
        user.company_id,
        user.employee_id,
        type_id=body.leave_type_id,
        start=body.start_date,
        end=body.end_date,
        half_day=body.half_day,
        reason=body.reason,
    )
    db.commit()
    return _out_many(db, user, [req])[0]


@router.get("/requests/me")
def my_requests(db: DbDep, user: UserDep) -> list[RequestOut]:
    if user.employee_id is None:
        return []
    return _out_many(db, user, service.list_requests(db, user, mine=True))


@router.get("/requests")
def list_requests(
    db: DbDep, user: ManagerDep, status: Status | None = None, month: str | None = None
) -> list[RequestOut]:
    m = None
    if month:
        try:
            y, mm = month.split("-")
            m = (int(y), int(mm))
            date(m[0], m[1], 1)
        except ValueError as exc:
            raise DomainError("Tháng không hợp lệ, dùng định dạng YYYY-MM.") from exc
    return _out_many(db, user, service.list_requests(db, user, status=status, month=m))


class DecisionIn(BaseModel):
    note: str = Field(default="", max_length=500)


@router.post("/requests/{request_id}/approve")
def approve(request_id: uuid.UUID, body: DecisionIn, db: DbDep, user: ManagerDep) -> RequestOut:
    req = service.decide(db, user, request_id, approve=True, note=body.note)
    db.commit()
    return _out_many(db, user, [req])[0]


@router.post("/requests/{request_id}/reject")
def reject(request_id: uuid.UUID, body: DecisionIn, db: DbDep, user: ManagerDep) -> RequestOut:
    req = service.decide(db, user, request_id, approve=False, note=body.note)
    db.commit()
    return _out_many(db, user, [req])[0]


@router.post("/requests/{request_id}/cancel")
def cancel(request_id: uuid.UUID, db: DbDep, user: UserDep) -> RequestOut:
    req = service.cancel(db, user, request_id)
    db.commit()
    return _out_many(db, user, [req])[0]
