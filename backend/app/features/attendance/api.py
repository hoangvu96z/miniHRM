import uuid
from datetime import date, datetime, time
from typing import Annotated

from fastapi import APIRouter, File, Request, UploadFile
from pydantic import BaseModel, Field

from app.api.deps import DbDep, HrDep, UserDep
from app.errors import DomainError, Forbidden
from app.features.attendance import service
from app.features.attendance.models import AttendanceLocation, AttendanceRecord, AttendanceShift
from app.features.employees.service import get_employee

router = APIRouter(prefix="/api/attendance", tags=["attendance"])


# ---------- shifts ----------


class ShiftIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    start_time: time
    end_time: time
    grace_minutes: int = Field(default=0, ge=0, le=240)
    work_days: list[int] = Field(default_factory=lambda: [1, 2, 3, 4, 5])
    is_default: bool = False


class ShiftOut(ShiftIn):
    id: uuid.UUID


def _shift_out(s: AttendanceShift) -> ShiftOut:
    return ShiftOut(
        id=s.id,
        name=s.name,
        start_time=s.start_time,
        end_time=s.end_time,
        grace_minutes=s.grace_minutes,
        work_days=list(s.work_days),
        is_default=s.is_default,
    )


def _apply_shift(db: DbDep, company_id: uuid.UUID, s: AttendanceShift, body: ShiftIn) -> None:
    if not body.work_days or any(d < 1 or d > 7 for d in body.work_days):
        raise DomainError("Ngày làm việc không hợp lệ.")
    if body.end_time <= body.start_time:
        raise DomainError("Giờ kết thúc phải sau giờ bắt đầu.")
    s.name, s.start_time, s.end_time = body.name, body.start_time, body.end_time
    s.grace_minutes, s.work_days = body.grace_minutes, sorted(set(body.work_days))
    s.is_default = body.is_default
    db.add(s)
    db.flush()
    if body.is_default:
        for other in db.query(AttendanceShift).filter(
            AttendanceShift.company_id == company_id, AttendanceShift.id != s.id
        ):
            other.is_default = False


@router.get("/shifts")
def list_shifts(db: DbDep, user: HrDep) -> list[ShiftOut]:
    service.default_shift(db, user.company_id)
    db.commit()
    rows = db.query(AttendanceShift).filter(AttendanceShift.company_id == user.company_id)
    return [_shift_out(s) for s in rows.order_by(AttendanceShift.created_at)]


@router.post("/shifts", status_code=201)
def create_shift(body: ShiftIn, db: DbDep, user: HrDep) -> ShiftOut:
    s = AttendanceShift(company_id=user.company_id)
    _apply_shift(db, user.company_id, s, body)
    db.commit()
    return _shift_out(s)


@router.put("/shifts/{shift_id}")
def update_shift(shift_id: uuid.UUID, body: ShiftIn, db: DbDep, user: HrDep) -> ShiftOut:
    s = service.get_shift(db, user.company_id, shift_id)
    _apply_shift(db, user.company_id, s, body)
    db.commit()
    return _shift_out(s)


class AssignIn(BaseModel):
    employee_ids: list[uuid.UUID] = Field(min_length=1, max_length=500)


@router.post("/shifts/{shift_id}/assign")
def assign(shift_id: uuid.UUID, body: AssignIn, db: DbDep, user: HrDep) -> dict[str, int]:
    s = service.get_shift(db, user.company_id, shift_id)
    n = service.assign_shift(db, user.company_id, s, body.employee_ids)
    db.commit()
    return {"assigned": n}


# ---------- locations ----------


class LocationIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    allowed_ips: list[str] = Field(default_factory=list, max_length=50)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)
    radius_m: int | None = Field(default=None, ge=10, le=100_000)


class LocationOut(LocationIn):
    id: uuid.UUID


def _loc_out(loc: AttendanceLocation) -> LocationOut:
    return LocationOut(
        id=loc.id,
        name=loc.name,
        allowed_ips=list(loc.allowed_ips or []),
        lat=loc.lat,
        lng=loc.lng,
        radius_m=loc.radius_m,
    )


def _apply_loc(loc: AttendanceLocation, body: LocationIn) -> None:
    ips = [i.strip() for i in body.allowed_ips if i.strip()]
    service.validate_location_data(ips, body.lat, body.lng, body.radius_m)
    loc.name, loc.allowed_ips = body.name, ips
    loc.lat, loc.lng, loc.radius_m = body.lat, body.lng, body.radius_m


@router.get("/locations")
def list_locations(db: DbDep, user: HrDep) -> list[LocationOut]:
    rows = db.query(AttendanceLocation).filter(AttendanceLocation.company_id == user.company_id)
    return [_loc_out(x) for x in rows.order_by(AttendanceLocation.created_at)]


@router.post("/locations", status_code=201)
def create_location(body: LocationIn, db: DbDep, user: HrDep) -> LocationOut:
    loc = AttendanceLocation(company_id=user.company_id)
    _apply_loc(loc, body)
    db.add(loc)
    db.commit()
    return _loc_out(loc)


@router.put("/locations/{location_id}")
def update_location(
    location_id: uuid.UUID, body: LocationIn, db: DbDep, user: HrDep
) -> LocationOut:
    loc = service.get_location(db, user.company_id, location_id)
    _apply_loc(loc, body)
    db.commit()
    return _loc_out(loc)


@router.delete("/locations/{location_id}", status_code=204)
def delete_location(location_id: uuid.UUID, db: DbDep, user: HrDep) -> None:
    db.delete(service.get_location(db, user.company_id, location_id))
    db.commit()


# ---------- check-in / out ----------


class CheckBody(BaseModel):
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)


class TodayOut(BaseModel):
    work_date: date
    check_in: datetime | None
    check_out: datetime | None
    method: str | None = None


def _today_out(rec: AttendanceRecord | None) -> TodayOut:
    if rec is None:
        return TodayOut(work_date=service.today_local(), check_in=None, check_out=None)
    return TodayOut(
        work_date=rec.work_date, check_in=rec.check_in, check_out=rec.check_out, method=rec.method
    )


def _own_employee(user_employee_id: uuid.UUID | None) -> uuid.UUID:
    if user_employee_id is None:
        raise DomainError("Tài khoản của bạn chưa gắn với hồ sơ nhân viên.", code="no_employee")
    return user_employee_id


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.get("/today")
def today(db: DbDep, user: UserDep) -> TodayOut:
    emp_id = _own_employee(user.employee_id)
    return _today_out(service.today_record(db, user.company_id, emp_id))


@router.post("/check-in", status_code=201)
def check_in(body: CheckBody, request: Request, db: DbDep, user: UserDep) -> TodayOut:
    emp_id = _own_employee(user.employee_id)
    rec = service.check_in(
        db, user.company_id, emp_id, ip=_client_ip(request), lat=body.lat, lng=body.lng
    )
    db.commit()
    return _today_out(rec)


@router.post("/check-out")
def check_out(body: CheckBody, request: Request, db: DbDep, user: UserDep) -> TodayOut:
    emp_id = _own_employee(user.employee_id)
    rec = service.check_out(
        db, user.company_id, emp_id, ip=_client_ip(request), lat=body.lat, lng=body.lng
    )
    db.commit()
    return _today_out(rec)


# ---------- import ----------


@router.post("/import", max_body_size=10 * 1024 * 1024)
def import_(db: DbDep, user: HrDep, file: Annotated[UploadFile, File()]) -> service.ImportResult:
    return service.import_excel(db, user.company_id, file.file.read())


# ---------- timesheets ----------


class DayOut(BaseModel):
    work_date: date
    check_in: datetime | None
    check_out: datetime | None
    late_minutes: int
    missing_checkout: bool


class MyTimesheet(BaseModel):
    summary: service.Timesheet
    days: list[DayOut]


class TimesheetRow(service.Timesheet):
    code: str
    full_name: str


def _month(value: str | None) -> tuple[int, int]:
    if value is None:
        t = service.today_local()
        return t.year, t.month
    return service.parse_month(value)


@router.get("/timesheet")
def timesheet(db: DbDep, user: HrDep, month: str | None = None) -> list[TimesheetRow]:
    y, m = _month(month)
    return [
        TimesheetRow(code=e.code, full_name=e.full_name, **ts.model_dump())
        for e, ts in service.company_timesheets(db, user.company_id, y, m)
    ]


@router.get("/timesheet/me")
def my_timesheet(db: DbDep, user: UserDep, month: str | None = None) -> MyTimesheet:
    emp_id = _own_employee(user.employee_id)
    y, m = _month(month)
    return _timesheet_of(db, user.company_id, emp_id, y, m)


@router.get("/timesheet/{employee_id}")
def employee_timesheet(
    employee_id: uuid.UUID, db: DbDep, user: UserDep, month: str | None = None
) -> MyTimesheet:
    if user.role == "employee" and user.employee_id != employee_id:
        raise Forbidden()
    emp = get_employee(db, user.company_id, employee_id)
    if user.role == "manager" and emp.id != user.employee_id and emp.manager_id != user.employee_id:
        raise Forbidden()
    y, m = _month(month)
    return _timesheet_of(db, user.company_id, emp.id, y, m)


def _timesheet_of(
    db: DbDep, company_id: uuid.UUID, emp_id: uuid.UUID, y: int, m: int
) -> MyTimesheet:
    days = [
        DayOut(
            work_date=r.work_date,
            check_in=r.check_in,
            check_out=r.check_out,
            late_minutes=r.late_minutes,
            missing_checkout=r.missing_checkout,
        )
        for r in service.day_rows(db, company_id, emp_id, y, m)
    ]
    return MyTimesheet(summary=service.monthly_timesheet(db, company_id, emp_id, y, m), days=days)
