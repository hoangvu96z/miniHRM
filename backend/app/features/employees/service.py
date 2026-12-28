"""Employee records shared by all HR features. Other features import get_employee/list_employees."""

import io
import secrets
import uuid
from datetime import date, datetime

from openpyxl import load_workbook
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import Conflict, DomainError, NotFound
from app.models import Employee, User
from app.security import decrypt, encrypt, hash_password, normalize_email


def get_employee(db: Session, company_id: uuid.UUID, employee_id: uuid.UUID) -> Employee:
    e = db.scalar(
        select(Employee).where(Employee.id == employee_id, Employee.company_id == company_id)
    )
    if e is None:
        raise NotFound("Không tìm thấy nhân viên.")
    return e


def list_employees(
    db: Session,
    company_id: uuid.UUID,
    *,
    q: str = "",
    status: str | None = None,
    department: str | None = None,
    limit: int = 200,
    offset: int = 0,
) -> tuple[list[Employee], int]:
    stmt = select(Employee).where(Employee.company_id == company_id)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Employee.full_name.ilike(like),
                Employee.code.ilike(like),
                Employee.work_email.ilike(like),
            )
        )
    if status:
        stmt = stmt.where(Employee.status == status)
    if department:
        stmt = stmt.where(Employee.department == department)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = list(db.scalars(stmt.order_by(Employee.full_name).limit(limit).offset(offset)))
    return rows, int(total)


def next_code(db: Session, company_id: uuid.UUID) -> str:
    n = (
        db.scalar(
            select(func.count()).select_from(Employee).where(Employee.company_id == company_id)
        )
        or 0
    )
    return f"NV{n + 1:04d}"


def phone_of(e: Employee) -> str | None:
    return decrypt(e.phone_enc)


def upsert(
    db: Session, company_id: uuid.UUID, data: dict[str, object], employee: Employee | None = None
) -> Employee:
    e = employee or Employee(
        company_id=company_id, code=str(data.get("code") or next_code(db, company_id))
    )
    for field in (
        "full_name",
        "work_email",
        "department",
        "job_title",
        "join_date",
        "birth_date",
        "status",
    ):
        if field in data and data[field] is not None:
            setattr(e, field, data[field])
    if "code" in data and data["code"]:
        e.code = str(data["code"])
    if "phone" in data:
        e.phone_enc = encrypt(str(data["phone"])) if data["phone"] else None
    if "manager_id" in data:
        mid = data["manager_id"]
        if mid is not None:
            get_employee(db, company_id, uuid.UUID(str(mid)))
            if employee is not None and str(mid) == str(employee.id):
                raise DomainError("Nhân viên không thể là quản lý của chính mình.")
        e.manager_id = uuid.UUID(str(mid)) if mid else None
    if "extra" in data and isinstance(data["extra"], dict):
        e.extra = {**(e.extra or {}), **data["extra"]}
    db.add(e)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise Conflict("Mã nhân viên đã tồn tại.", code="employee_code_taken") from exc
    return e


def invite_login(
    db: Session, company_id: uuid.UUID, employee: Employee, role: str
) -> tuple[User, str]:
    """Create a login for an employee. Returns (user, temporary password shown once to HR)."""
    if not employee.work_email:
        raise DomainError("Nhân viên cần có email công việc để tạo tài khoản.", code="no_email")
    temp = secrets.token_urlsafe(9)
    user = User(
        company_id=company_id,
        email=normalize_email(employee.work_email),
        password_hash=hash_password(temp),
        full_name=employee.full_name,
        role=role,
        employee_id=employee.id,
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise Conflict("Email này đã có tài khoản.", code="email_taken") from exc
    return user, temp


HEADERS = {
    "mã nv": "code",
    "mã nhân viên": "code",
    "code": "code",
    "họ tên": "full_name",
    "họ và tên": "full_name",
    "tên": "full_name",
    "full name": "full_name",
    "email": "work_email",
    "sđt": "phone",
    "số điện thoại": "phone",
    "phone": "phone",
    "phòng ban": "department",
    "bộ phận": "department",
    "chức danh": "job_title",
    "vị trí": "job_title",
    "ngày vào làm": "join_date",
    "ngày sinh": "birth_date",
}


def _to_date(v: object) -> date | None:
    if v is None or v == "":
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = str(v).strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    raise DomainError(f"Ngày không hợp lệ: {s}")


def import_excel(db: Session, company_id: uuid.UUID, content: bytes) -> tuple[int, int, list[str]]:
    """Import from the first sheet, matching existing rows by code.

    Returns (created, updated, errors).
    """
    wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    ws = wb.worksheets[0]
    rows = ws.iter_rows(values_only=True)
    header = [str(h or "").strip().lower() for h in next(rows, [])]
    cols = {i: HEADERS[h] for i, h in enumerate(header) if h in HEADERS}
    if "full_name" not in cols.values():
        raise DomainError("File cần có cột 'Họ tên'.", code="bad_template")
    created = updated = 0
    errors: list[str] = []
    for n, row in enumerate(rows, start=2):
        data = {f: row[i] for i, f in cols.items() if i < len(row)}
        if not data.get("full_name"):
            continue
        try:
            for f in ("join_date", "birth_date"):
                if f in data:
                    data[f] = _to_date(data[f])
            existing = None
            if data.get("code"):
                existing = db.scalar(
                    select(Employee).where(
                        Employee.company_id == company_id, Employee.code == str(data["code"])
                    )
                )
            upsert(db, company_id, data, existing)
            created += existing is None
            updated += existing is not None
        except DomainError as exc:
            errors.append(f"Dòng {n}: {exc.message}")
    db.commit()
    return created, updated, errors
