import uuid
from datetime import date
from typing import Annotated, Any, Literal

from fastapi import APIRouter, File, Query, UploadFile
from pydantic import BaseModel, EmailStr, Field

from app.api.deps import DbDep, HrDep, LimitDep, OffsetDep, UserDep
from app.errors import Forbidden
from app.features.employees import service
from app.models import Employee

router = APIRouter(prefix="/api/employees", tags=["employees"])
Status = Literal["active", "probation", "inactive"]


class EmployeeIn(BaseModel):
    code: str | None = Field(default=None, max_length=30)
    full_name: str = Field(min_length=1, max_length=200)
    work_email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=30)
    department: str = Field(default="", max_length=100)
    job_title: str = Field(default="", max_length=150)
    manager_id: uuid.UUID | None = None
    join_date: date | None = None
    birth_date: date | None = None
    status: Status = "active"
    extra: dict[str, Any] = Field(default_factory=dict)


class EmployeeOut(BaseModel):
    id: uuid.UUID
    code: str
    full_name: str
    work_email: str | None
    phone: str | None
    department: str
    job_title: str
    manager_id: uuid.UUID | None
    join_date: date | None
    birth_date: date | None
    status: str
    extra: dict[str, Any]


class EmployeeList(BaseModel):
    items: list[EmployeeOut]
    total: int


def out(e: Employee) -> EmployeeOut:
    return EmployeeOut(
        id=e.id,
        code=e.code,
        full_name=e.full_name,
        work_email=e.work_email,
        phone=service.phone_of(e),
        department=e.department,
        job_title=e.job_title,
        manager_id=e.manager_id,
        join_date=e.join_date,
        birth_date=e.birth_date,
        status=e.status,
        extra=e.extra or {},
    )


@router.get("")
def list_(
    db: DbDep,
    user: HrDep,
    q: str = "",
    status: Status | None = None,
    department: str | None = None,
    limit: LimitDep = 200,
    offset: OffsetDep = 0,
) -> EmployeeList:
    rows, total = service.list_employees(
        db, user.company_id, q=q, status=status, department=department, limit=limit, offset=offset
    )
    return EmployeeList(items=[out(e) for e in rows], total=total)


@router.get("/me")
def me(db: DbDep, user: UserDep) -> EmployeeOut | None:
    if user.employee_id is None:
        return None
    return out(service.get_employee(db, user.company_id, user.employee_id))


@router.post("", status_code=201)
def create(body: EmployeeIn, db: DbDep, user: HrDep) -> EmployeeOut:
    e = service.upsert(db, user.company_id, body.model_dump())
    db.commit()
    return out(e)


@router.get("/{employee_id}")
def get(employee_id: uuid.UUID, db: DbDep, user: UserDep) -> EmployeeOut:
    if user.role == "employee" and user.employee_id != employee_id:
        raise Forbidden()
    return out(service.get_employee(db, user.company_id, employee_id))


@router.put("/{employee_id}")
def update(employee_id: uuid.UUID, body: EmployeeIn, db: DbDep, user: HrDep) -> EmployeeOut:
    e = service.get_employee(db, user.company_id, employee_id)
    service.upsert(db, user.company_id, body.model_dump(), e)
    db.commit()
    return out(e)


class InviteIn(BaseModel):
    role: Literal["employee", "manager", "hr"] = "employee"


class InviteOut(BaseModel):
    email: str
    temporary_password: str


@router.post("/{employee_id}/invite", status_code=201)
def invite(employee_id: uuid.UUID, body: InviteIn, db: DbDep, user: HrDep) -> InviteOut:
    e = service.get_employee(db, user.company_id, employee_id)
    u, temp = service.invite_login(db, user.company_id, e, body.role)
    db.commit()
    return InviteOut(email=u.email, temporary_password=temp)


class ImportOut(BaseModel):
    created: int
    updated: int
    errors: list[str]


@router.post("/import", max_body_size=10 * 1024 * 1024)
def import_(db: DbDep, user: HrDep, file: Annotated[UploadFile, File()]) -> ImportOut:
    c, u, errs = service.import_excel(db, user.company_id, file.file.read())
    return ImportOut(created=c, updated=u, errors=errs)


@router.get("/departments/list")
def departments(db: DbDep, user: HrDep, q: Annotated[str, Query(max_length=50)] = "") -> list[str]:
    from sqlalchemy import distinct, select

    stmt = select(distinct(Employee.department)).where(
        Employee.company_id == user.company_id, Employee.department != ""
    )
    return sorted(d for d in db.scalars(stmt) if q.lower() in d.lower())
