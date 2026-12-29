"""Leave types, yearly balances and the request/approval flow."""

import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import Conflict, DomainError, Forbidden, NotFound
from app.features.employees.service import get_employee
from app.features.notifications.service import notify
from app.models import Employee, User

from .models import LeaveBalance, LeaveRequest, LeaveType

KINDS = ("annual", "sick", "unpaid", "late_early", "other")
DEFAULT_TYPES = [
    ("Nghỉ phép năm", "annual", True, True, Decimal("12")),
    ("Nghỉ ốm", "sick", True, False, Decimal("0")),
    ("Nghỉ không lương", "unpaid", False, False, Decimal("0")),
    ("Đi muộn / về sớm", "late_early", True, False, Decimal("0")),
]
HALF = Decimal("0.5")


def ensure_default_types(db: Session, company_id: uuid.UUID) -> None:
    if db.scalar(select(LeaveType.id).where(LeaveType.company_id == company_id).limit(1)):
        return
    for name, kind, paid, uses_balance, days in DEFAULT_TYPES:
        db.add(
            LeaveType(
                company_id=company_id,
                name=name,
                kind=kind,
                paid=paid,
                uses_balance=uses_balance,
                default_days=days,
            )
        )
    db.flush()


def list_types(db: Session, company_id: uuid.UUID) -> list[LeaveType]:
    ensure_default_types(db, company_id)
    return list(
        db.scalars(
            select(LeaveType)
            .where(LeaveType.company_id == company_id)
            .order_by(LeaveType.created_at, LeaveType.name)
        )
    )


def get_type(db: Session, company_id: uuid.UUID, type_id: uuid.UUID) -> LeaveType:
    t = db.scalar(
        select(LeaveType).where(LeaveType.id == type_id, LeaveType.company_id == company_id)
    )
    if t is None:
        raise NotFound("Không tìm thấy loại nghỉ.")
    return t


def get_request(db: Session, company_id: uuid.UUID, request_id: uuid.UUID) -> LeaveRequest:
    r = db.scalar(
        select(LeaveRequest).where(
            LeaveRequest.id == request_id, LeaveRequest.company_id == company_id
        )
    )
    if r is None:
        raise NotFound("Không tìm thấy đơn.")
    return r


# ---------- balances ----------


def get_balance(
    db: Session, company_id: uuid.UUID, employee_id: uuid.UUID, type_: LeaveType, year: int
) -> LeaveBalance:
    b = db.scalar(
        select(LeaveBalance)
        .where(
            LeaveBalance.company_id == company_id,
            LeaveBalance.employee_id == employee_id,
            LeaveBalance.leave_type_id == type_.id,
            LeaveBalance.year == year,
        )
        # Lock the row so two approvals at the same time cannot overspend the balance.
        .with_for_update()
    )
    if b is None:
        b = LeaveBalance(
            company_id=company_id,
            employee_id=employee_id,
            leave_type_id=type_.id,
            year=year,
            total_days=type_.default_days,
            used_days=Decimal("0"),
        )
        db.add(b)
        db.flush()
    return b


def balances_for(
    db: Session, company_id: uuid.UUID, employee_id: uuid.UUID, year: int
) -> list[tuple[LeaveType, LeaveBalance]]:
    get_employee(db, company_id, employee_id)
    return [
        (t, get_balance(db, company_id, employee_id, t, year))
        for t in list_types(db, company_id)
        if t.uses_balance
    ]


def set_total(
    db: Session,
    company_id: uuid.UUID,
    employee_id: uuid.UUID,
    type_id: uuid.UUID,
    year: int,
    total: Decimal,
) -> LeaveBalance:
    get_employee(db, company_id, employee_id)
    t = get_type(db, company_id, type_id)
    b = get_balance(db, company_id, employee_id, t, year)
    if total < b.used_days:
        raise DomainError("Số ngày phép không được nhỏ hơn số ngày đã dùng.")
    b.total_days = total
    db.flush()
    return b


# ---------- requests ----------


def weekdays_between(start: date, end: date) -> int:
    n, d = 0, start
    while d <= end:
        if d.weekday() < 5:
            n += 1
        d += timedelta(days=1)
    return n


def create_request(
    db: Session,
    company_id: uuid.UUID,
    employee_id: uuid.UUID,
    *,
    type_id: uuid.UUID,
    start: date,
    end: date,
    half_day: bool,
    reason: str,
) -> LeaveRequest:
    t = get_type(db, company_id, type_id)
    get_employee(db, company_id, employee_id)
    if end < start:
        raise DomainError("Ngày kết thúc phải sau hoặc bằng ngày bắt đầu.")
    if t.kind == "late_early":
        days = Decimal("0")
        end = start
    elif half_day:
        if start != end:
            raise DomainError("Nghỉ nửa ngày chỉ chọn trong một ngày.")
        days = HALF
    else:
        days = Decimal(weekdays_between(start, end))
        if days == 0:
            raise DomainError("Khoảng ngày này không có ngày làm việc nào (thứ Bảy, Chủ nhật).")
    if t.kind != "late_early":
        overlap = db.scalar(
            select(LeaveRequest.id)
            .join(LeaveType, LeaveType.id == LeaveRequest.leave_type_id)
            .where(
                LeaveRequest.company_id == company_id,
                LeaveRequest.employee_id == employee_id,
                LeaveType.kind != "late_early",
                LeaveRequest.status.in_(("pending", "approved")),
                LeaveRequest.start_date <= end,
                LeaveRequest.end_date >= start,
            )
            .limit(1)
        )
        if overlap is not None:
            raise Conflict("Bạn đã có đơn nghỉ trong khoảng ngày này.", code="overlap")
    req = LeaveRequest(
        company_id=company_id,
        employee_id=employee_id,
        leave_type_id=t.id,
        start_date=start,
        end_date=end,
        days=days,
        reason=reason.strip(),
    )
    db.add(req)
    db.flush()
    return req


def can_decide(db: Session, user: User, req: LeaveRequest) -> bool:
    if req.employee_id == user.employee_id:
        return False
    if user.role in ("owner", "hr"):
        return True
    if user.role == "manager" and user.employee_id is not None:
        emp = get_employee(db, user.company_id, req.employee_id)
        return emp.manager_id == user.employee_id
    return False


def _notify_employee(db: Session, req: LeaveRequest, text: str) -> None:
    notify(
        db,
        req.company_id,
        channel="inapp",
        subject="Đơn nghỉ phép",
        body=text,
        employee_id=req.employee_id,
        dedupe_key=f"leave:{req.id}:{req.status}",
    )


def decide(
    db: Session, user: User, request_id: uuid.UUID, *, approve: bool, note: str = ""
) -> LeaveRequest:
    req = get_request(db, user.company_id, request_id)
    if not can_decide(db, user, req):
        raise Forbidden("Bạn không có quyền duyệt đơn này.")
    if req.status != "pending":
        raise Conflict("Đơn này đã được xử lý.", code="already_decided")
    if approve:
        t = get_type(db, user.company_id, req.leave_type_id)
        if t.uses_balance:
            b = get_balance(db, user.company_id, req.employee_id, t, req.start_date.year)
            if b.used_days + req.days > b.total_days:
                raise DomainError(
                    "Nhân viên không đủ số ngày phép còn lại.", code="insufficient_balance"
                )
            b.used_days += req.days
    req.status = "approved" if approve else "rejected"
    req.decided_by = user.employee_id
    req.decided_at = datetime.now(UTC)
    req.decision_note = note.strip()
    db.flush()
    _notify_employee(
        db, req, "Đơn nghỉ của bạn đã được duyệt." if approve else "Đơn nghỉ của bạn bị từ chối."
    )
    return req


def cancel(db: Session, user: User, request_id: uuid.UUID) -> LeaveRequest:
    req = get_request(db, user.company_id, request_id)
    if req.employee_id != user.employee_id:
        raise NotFound("Không tìm thấy đơn.")
    if req.status not in ("pending", "approved"):
        raise Conflict("Đơn này không thể hủy.", code="not_cancellable")
    if req.status == "approved":
        if req.start_date <= datetime.now(UTC).date():
            raise DomainError("Không thể hủy đơn đã duyệt khi đã đến ngày nghỉ.")
        t = get_type(db, user.company_id, req.leave_type_id)
        if t.uses_balance:
            b = get_balance(db, user.company_id, req.employee_id, t, req.start_date.year)
            b.used_days = max(Decimal("0"), b.used_days - req.days)
    req.status = "cancelled"
    db.flush()
    return req


def list_requests(
    db: Session,
    user: User,
    *,
    status: str | None = None,
    month: tuple[int, int] | None = None,
    mine: bool = False,
) -> list[LeaveRequest]:
    stmt = select(LeaveRequest).where(LeaveRequest.company_id == user.company_id)
    if mine:
        stmt = stmt.where(LeaveRequest.employee_id == user.employee_id)
    elif user.role == "manager":
        reports = select(Employee.id).where(
            Employee.company_id == user.company_id, Employee.manager_id == user.employee_id
        )
        stmt = stmt.where(LeaveRequest.employee_id.in_(reports))
    elif user.role == "employee":
        raise Forbidden()
    if status:
        stmt = stmt.where(LeaveRequest.status == status)
    if month:
        first = date(month[0], month[1], 1)
        nxt = date(month[0] + (month[1] == 12), month[1] % 12 + 1, 1)
        stmt = stmt.where(LeaveRequest.start_date < nxt, LeaveRequest.end_date >= first)
    return list(
        db.scalars(
            stmt.order_by(LeaveRequest.start_date.desc(), LeaveRequest.created_at.desc()).limit(500)
        )
    )


# ---------- numbers used by payroll ----------


def _overlap_days(req: LeaveRequest, first: date, last: date) -> Decimal:
    if req.days == HALF:
        return HALF if first <= req.start_date <= last else Decimal("0")
    start, end = max(req.start_date, first), min(req.end_date, last)
    if end < start:
        return Decimal("0")
    return Decimal(weekdays_between(start, end))


def paid_leave_days(
    db: Session, company_id: uuid.UUID, employee_id: uuid.UUID, first: date, last: date
) -> Decimal:
    """Approved paid leave (excluding late/early requests) inside [first, last]."""
    rows = db.execute(
        select(LeaveRequest, LeaveType)
        .join(LeaveType, LeaveType.id == LeaveRequest.leave_type_id)
        .where(
            LeaveRequest.company_id == company_id,
            LeaveRequest.employee_id == employee_id,
            LeaveRequest.status == "approved",
            LeaveRequest.start_date <= last,
            LeaveRequest.end_date >= first,
            LeaveType.paid.is_(True),
            LeaveType.kind != "late_early",
        )
    ).all()
    return sum((_overlap_days(r, first, last) for r, _ in rows), Decimal("0"))


def pending_count(db: Session, company_id: uuid.UUID, first: date, last: date) -> int:
    rows = db.scalars(
        select(LeaveRequest.id).where(
            LeaveRequest.company_id == company_id,
            LeaveRequest.status == "pending",
            LeaveRequest.start_date <= last,
            LeaveRequest.end_date >= first,
        )
    )
    return len(list(rows))
