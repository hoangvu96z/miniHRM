import shutil
import uuid
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import IO

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.errors import DomainError, NotFound
from app.features.employees.service import get_employee
from app.models import Employee, User
from app.modules import ingest

from .models import Contract

TYPES = ("probation", "fixed", "indefinite")
MAX_FILE_BYTES = 10 * 1024 * 1024
TYPE_LABEL = {"probation": "thử việc", "fixed": "xác định thời hạn", "indefinite": "không thời hạn"}


def _dir(company_id: uuid.UUID) -> Path:
    d = get_settings().data_dir / "contracts" / str(company_id)
    d.mkdir(parents=True, exist_ok=True)
    return d


def validate(type_: str, start: date, end: date | None) -> None:
    if type_ not in TYPES:
        raise DomainError("Loại hợp đồng không hợp lệ.", code="bad_contract_type")
    if type_ == "indefinite":
        if end is not None:
            raise DomainError("Hợp đồng không thời hạn không có ngày kết thúc.")
    elif end is None:
        raise DomainError("Cần nhập ngày kết thúc cho loại hợp đồng này.")
    if end is not None and end < start:
        raise DomainError("Ngày kết thúc phải sau ngày bắt đầu.")


def employee_name(db: Session, company_id: uuid.UUID, employee_id: uuid.UUID) -> str:
    return get_employee(db, company_id, employee_id).full_name


def get_contract(db: Session, company_id: uuid.UUID, contract_id: uuid.UUID) -> Contract:
    c = db.scalar(
        select(Contract).where(Contract.id == contract_id, Contract.company_id == company_id)
    )
    if c is None:
        raise NotFound("Không tìm thấy hợp đồng.")
    return c


def list_contracts(
    db: Session,
    company_id: uuid.UUID,
    *,
    employee_id: uuid.UUID | None,
    limit: int,
    offset: int,
) -> tuple[list[tuple[Contract, str]], int]:
    stmt = (
        select(Contract, Employee.full_name)
        .join(Employee, Employee.id == Contract.employee_id)
        .where(Contract.company_id == company_id, Employee.company_id == company_id)
    )
    if employee_id:
        stmt = stmt.where(Contract.employee_id == employee_id)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.execute(stmt.order_by(Contract.start_date.desc()).limit(limit).offset(offset)).all()
    return [(c, n) for c, n in rows], int(total)


def save(
    db: Session,
    company_id: uuid.UUID,
    data: dict[str, object],
    contract: Contract | None = None,
) -> Contract:
    employee_id = uuid.UUID(str(data["employee_id"]))
    get_employee(db, company_id, employee_id)
    start = data["start_date"]
    end = data.get("end_date")
    assert isinstance(start, date) and (end is None or isinstance(end, date))
    validate(str(data["type"]), start, end)
    c = contract or Contract(company_id=company_id)
    c.employee_id = employee_id
    c.type = str(data["type"])
    c.start_date = start
    c.end_date = end
    salary = data.get("salary")
    c.salary = (
        Decimal(str(salary)).quantize(Decimal(1), rounding=ROUND_HALF_UP)
        if salary is not None
        else None
    )
    c.note = str(data.get("note") or "")
    db.add(c)
    db.flush()
    return c


def attach_file(
    db: Session, company_id: uuid.UUID, contract: Contract, stream: IO[bytes], filename: str
) -> None:
    stored = ingest.save_stream(stream, MAX_FILE_BYTES)
    if stored.mime != ingest.PDF:
        stored.path.unlink(missing_ok=True)
        raise DomainError("Chỉ nhận file PDF.", code="unsupported_type")
    target = _dir(company_id) / f"{contract.id}.pdf"
    shutil.move(stored.path, target)
    contract.file_path = str(target)
    contract.file_name = filename[:255] or "hop-dong.pdf"
    db.flush()


def delete_contract(db: Session, contract: Contract) -> None:
    if contract.file_path:
        Path(contract.file_path).unlink(missing_ok=True)
    db.delete(contract)
    db.flush()


def _is_latest(db: Session, c: Contract) -> bool:
    """False when the employee already has a contract starting later (renewed)."""
    later = db.scalar(
        select(func.count())
        .select_from(Contract)
        .where(
            Contract.company_id == c.company_id,
            Contract.employee_id == c.employee_id,
            Contract.start_date > c.start_date,
        )
    )
    return not later


def upcoming(
    db: Session, company_id: uuid.UUID, today: date, days: int
) -> tuple[list[tuple[Contract, str, int]], list[tuple[Employee, date]]]:
    """Contracts ending in the next `days` days, and birthdays in the same window."""
    horizon = today + timedelta(days=days)
    rows = db.execute(
        select(Contract, Employee.full_name)
        .join(Employee, Employee.id == Contract.employee_id)
        .where(
            Contract.company_id == company_id,
            Employee.company_id == company_id,
            Employee.status != "inactive",
            Contract.end_date >= today,
            Contract.end_date <= horizon,
        )
        .order_by(Contract.end_date)
    ).all()
    ending = [
        (c, name, (c.end_date - today).days)  # type: ignore[operator]
        for c, name in rows
        if _is_latest(db, c)
    ]
    birthdays: list[tuple[Employee, date]] = []
    emps = db.scalars(
        select(Employee).where(
            Employee.company_id == company_id,
            Employee.status != "inactive",
            Employee.birth_date.isnot(None),
        )
    )
    for e in emps:
        assert e.birth_date is not None
        nxt = next_birthday(e.birth_date, today)
        if nxt <= horizon:
            birthdays.append((e, nxt))
    birthdays.sort(key=lambda t: t[1])
    return ending, birthdays


def next_birthday(born: date, today: date) -> date:
    for year in (today.year, today.year + 1):
        try:
            d = born.replace(year=year)
        except ValueError:  # 29 Feb in a non-leap year
            d = date(year, 2, 28)
        if d >= today:
            return d
    raise AssertionError("unreachable")


def hr_users(db: Session, company_id: uuid.UUID) -> list[User]:
    return list(
        db.scalars(
            select(User).where(User.company_id == company_id, User.role.in_(("hr", "owner")))
        )
    )
