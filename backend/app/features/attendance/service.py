"""Attendance: shifts, locations, check-in/out, fingerprint import and monthly timesheet.

All numbers are computed in code. Local time is Asia/Ho_Chi_Minh.
"""

import io
import ipaddress
import math
import uuid
from calendar import monthrange
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from openpyxl import load_workbook
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import Conflict, DomainError, NotFound
from app.features.attendance.models import (
    AttendanceAssignment,
    AttendanceLocation,
    AttendanceRecord,
    AttendanceShift,
)
from app.models import Employee

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
DEFAULT_SHIFT = (time(8, 30), time(17, 30), 10, [1, 2, 3, 4, 5])


def today_local() -> date:
    return datetime.now(VN_TZ).date()


def month_bounds(year: int, month: int) -> tuple[date, date]:
    return date(year, month, 1), date(year, month, monthrange(year, month)[1])


def parse_month(value: str) -> tuple[int, int]:
    try:
        y, m = value.split("-")
        year, month = int(y), int(m)
        date(year, month, 1)
    except ValueError as exc:
        raise DomainError("Tháng không hợp lệ, dùng định dạng YYYY-MM.") from exc
    return year, month


# ---------- shifts and locations ----------


def get_shift(db: Session, company_id: uuid.UUID, shift_id: uuid.UUID) -> AttendanceShift:
    s = db.scalar(
        select(AttendanceShift).where(
            AttendanceShift.id == shift_id, AttendanceShift.company_id == company_id
        )
    )
    if s is None:
        raise NotFound("Không tìm thấy ca làm việc.")
    return s


def get_location(db: Session, company_id: uuid.UUID, location_id: uuid.UUID) -> AttendanceLocation:
    loc = db.scalar(
        select(AttendanceLocation).where(
            AttendanceLocation.id == location_id, AttendanceLocation.company_id == company_id
        )
    )
    if loc is None:
        raise NotFound("Không tìm thấy địa điểm chấm công.")
    return loc


def validate_location_data(
    allowed_ips: list[str], lat: float | None, lng: float | None, radius_m: int | None
) -> None:
    for item in allowed_ips:
        try:
            ipaddress.ip_network(item.strip(), strict=False)
        except ValueError as exc:
            raise DomainError(f"Địa chỉ IP không hợp lệ: {item}") from exc
    gps = [lat is not None, lng is not None, radius_m is not None]
    if any(gps) and not all(gps):
        raise DomainError("Cần nhập đủ vĩ độ, kinh độ và bán kính.")
    if not allowed_ips and not all(gps):
        raise DomainError("Cần ít nhất một địa chỉ IP hoặc một vị trí GPS.")


def default_shift(db: Session, company_id: uuid.UUID) -> AttendanceShift:
    s = db.scalar(
        select(AttendanceShift)
        .where(AttendanceShift.company_id == company_id)
        .order_by(AttendanceShift.is_default.desc(), AttendanceShift.created_at)
        .limit(1)
    )
    if s is not None:
        return s
    start, end, grace, days = DEFAULT_SHIFT
    s = AttendanceShift(
        company_id=company_id,
        name="Ca hành chính",
        start_time=start,
        end_time=end,
        grace_minutes=grace,
        work_days=days,
        is_default=True,
    )
    db.add(s)
    db.flush()
    return s


def shift_for(db: Session, company_id: uuid.UUID, employee_id: uuid.UUID) -> AttendanceShift:
    a = db.scalar(
        select(AttendanceAssignment).where(
            AttendanceAssignment.company_id == company_id,
            AttendanceAssignment.employee_id == employee_id,
        )
    )
    if a is not None:
        return get_shift(db, company_id, a.shift_id)
    return default_shift(db, company_id)


def assign_shift(
    db: Session, company_id: uuid.UUID, shift: AttendanceShift, employee_ids: list[uuid.UUID]
) -> int:
    emps = list(
        db.scalars(
            select(Employee).where(Employee.company_id == company_id, Employee.id.in_(employee_ids))
        )
    )
    if len(emps) != len(set(employee_ids)):
        raise NotFound("Không tìm thấy nhân viên.")
    for e in emps:
        a = db.scalar(select(AttendanceAssignment).where(AttendanceAssignment.employee_id == e.id))
        if a is None:
            db.add(AttendanceAssignment(company_id=company_id, employee_id=e.id, shift_id=shift.id))
        else:
            a.shift_id = shift.id
    db.flush()
    return len(emps)


# ---------- check-in validation ----------


def haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6_371_000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def ip_allowed(ip: str | None, allowed: list[str]) -> bool:
    if not ip:
        return False
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return False
    for item in allowed:
        try:
            if addr in ipaddress.ip_network(item.strip(), strict=False):
                return True
        except ValueError:
            continue
    return False


def validate_location(
    db: Session, company_id: uuid.UUID, ip: str | None, lat: float | None, lng: float | None
) -> str:
    """Return the method that matched (ip | gps | open). Raise DomainError when outside."""
    locations = list(
        db.scalars(select(AttendanceLocation).where(AttendanceLocation.company_id == company_id))
    )
    if not locations:
        return "open"
    for loc in locations:
        if ip_allowed(ip, list(loc.allowed_ips or [])):
            return "ip"
    for loc in locations:
        if (
            lat is not None
            and lng is not None
            and loc.lat is not None
            and loc.lng is not None
            and loc.radius_m is not None
            and haversine_m(lat, lng, loc.lat, loc.lng) <= loc.radius_m
        ):
            return "gps"
    raise DomainError(
        "Bạn đang ở ngoài khu vực chấm công. Hãy kết nối WiFi công ty hoặc bật định vị.",
        code="outside_location",
    )


# ---------- check-in / check-out ----------


def _record(
    db: Session, company_id: uuid.UUID, employee_id: uuid.UUID, d: date
) -> AttendanceRecord | None:
    return db.scalar(
        select(AttendanceRecord).where(
            AttendanceRecord.company_id == company_id,
            AttendanceRecord.employee_id == employee_id,
            AttendanceRecord.work_date == d,
        )
    )


def check_in(
    db: Session,
    company_id: uuid.UUID,
    employee_id: uuid.UUID,
    *,
    ip: str | None,
    lat: float | None,
    lng: float | None,
    now: datetime | None = None,
) -> AttendanceRecord:
    now = now or datetime.now(UTC)
    d = now.astimezone(VN_TZ).date()
    method = validate_location(db, company_id, ip, lat, lng)
    if _record(db, company_id, employee_id, d) is not None:
        raise Conflict("Hôm nay bạn đã chấm công vào rồi.", code="already_checked_in")
    rec = AttendanceRecord(
        company_id=company_id,
        employee_id=employee_id,
        work_date=d,
        check_in=now,
        source="web",
        method=method,
    )
    db.add(rec)
    db.flush()
    return rec


def check_out(
    db: Session,
    company_id: uuid.UUID,
    employee_id: uuid.UUID,
    *,
    ip: str | None,
    lat: float | None,
    lng: float | None,
    now: datetime | None = None,
) -> AttendanceRecord:
    now = now or datetime.now(UTC)
    d = now.astimezone(VN_TZ).date()
    validate_location(db, company_id, ip, lat, lng)
    rec = _record(db, company_id, employee_id, d)
    if rec is None or rec.check_in is None:
        raise DomainError("Bạn chưa chấm công vào hôm nay.", code="not_checked_in")
    if rec.check_out is not None:
        raise Conflict("Hôm nay bạn đã chấm công ra rồi.", code="already_checked_out")
    rec.check_out = now
    db.flush()
    return rec


def today_record(
    db: Session, company_id: uuid.UUID, employee_id: uuid.UUID
) -> AttendanceRecord | None:
    return _record(db, company_id, employee_id, today_local())


# ---------- fingerprint Excel import ----------

IMPORT_HEADERS = {
    "mã nv": "code",
    "mã nhân viên": "code",
    "ngày": "date",
    "giờ vào": "in",
    "giờ ra": "out",
}


class ImportResult(BaseModel):
    created: int
    updated: int
    errors: list[str]


def _to_date(v: object) -> date:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = str(v or "").strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    raise DomainError(f"Ngày không hợp lệ: {s}")


def _to_time(v: object) -> time | None:
    if v is None or v == "":
        return None
    if isinstance(v, datetime):
        return v.time().replace(second=0, microsecond=0)
    if isinstance(v, time):
        return v.replace(second=0, microsecond=0)
    s = str(v).strip()
    for fmt in ("%H:%M", "%H:%M:%S"):
        try:
            return datetime.strptime(s, fmt).time()
        except ValueError:
            continue
    raise DomainError(f"Giờ không hợp lệ: {s}")


def _local_dt(d: date, t: time) -> datetime:
    return datetime.combine(d, t, tzinfo=VN_TZ).astimezone(UTC)


def import_excel(db: Session, company_id: uuid.UUID, content: bytes) -> ImportResult:
    try:
        wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except Exception as exc:
        raise DomainError("Không đọc được file Excel.", code="bad_file") from exc
    rows = wb.worksheets[0].iter_rows(values_only=True)
    header = [str(h or "").strip().lower() for h in next(rows, [])]
    cols = {i: IMPORT_HEADERS[h] for i, h in enumerate(header) if h in IMPORT_HEADERS}
    if not {"code", "date", "in"} <= set(cols.values()):
        raise DomainError("File cần có các cột: Mã NV, Ngày, Giờ vào, Giờ ra.", code="bad_template")
    by_code = {
        e.code: e.id for e in db.scalars(select(Employee).where(Employee.company_id == company_id))
    }
    created = updated = 0
    errors: list[str] = []
    for n, row in enumerate(rows, start=2):
        data = {f: row[i] for i, f in cols.items() if i < len(row)}
        if not data.get("code") and not data.get("date"):
            continue
        try:
            emp_id = by_code.get(str(data.get("code") or "").strip())
            if emp_id is None:
                raise DomainError(f"không có nhân viên mã {data.get('code')}")
            d = _to_date(data.get("date"))
            t_in, t_out = _to_time(data.get("in")), _to_time(data.get("out"))
            if t_in is None:
                raise DomainError("thiếu giờ vào")
            if t_out is not None and t_out < t_in:
                raise DomainError("giờ ra trước giờ vào")
        except DomainError as exc:
            errors.append(f"Dòng {n}: {exc.message}")
            continue
        rec = _record(db, company_id, emp_id, d)
        in_dt = _local_dt(d, t_in)
        out_dt = _local_dt(d, t_out) if t_out else None
        if rec is None:
            db.add(
                AttendanceRecord(
                    company_id=company_id,
                    employee_id=emp_id,
                    work_date=d,
                    check_in=in_dt,
                    check_out=out_dt,
                    source="import",
                    method="import",
                )
            )
            created += 1
        else:
            rec.check_in, rec.check_out = in_dt, out_dt
            rec.source, rec.method = "import", "import"
            updated += 1
    db.commit()
    return ImportResult(created=created, updated=updated, errors=errors)


# ---------- timesheet ----------


@dataclass
class DayRow:
    work_date: date
    check_in: datetime | None
    check_out: datetime | None
    late_minutes: int
    missing_checkout: bool


class Timesheet(BaseModel):
    employee_id: uuid.UUID
    month: str
    workdays: int
    late_minutes: int
    late_count: int
    missing_checkouts: int


def late_minutes_for(check_in: datetime, shift: AttendanceShift) -> int:
    local = check_in.astimezone(VN_TZ)
    limit = datetime.combine(local.date(), shift.start_time, tzinfo=VN_TZ) + timedelta(
        minutes=shift.grace_minutes
    )
    if local <= limit:
        return 0
    start = datetime.combine(local.date(), shift.start_time, tzinfo=VN_TZ)
    return int((local - start).total_seconds() // 60)


def records_in_month(
    db: Session, company_id: uuid.UUID, year: int, month: int, employee_id: uuid.UUID | None = None
) -> list[AttendanceRecord]:
    first, last = month_bounds(year, month)
    stmt = select(AttendanceRecord).where(
        AttendanceRecord.company_id == company_id,
        AttendanceRecord.work_date >= first,
        AttendanceRecord.work_date <= last,
    )
    if employee_id is not None:
        stmt = stmt.where(AttendanceRecord.employee_id == employee_id)
    return list(db.scalars(stmt.order_by(AttendanceRecord.work_date)))


def day_rows(
    db: Session, company_id: uuid.UUID, employee_id: uuid.UUID, year: int, month: int
) -> list[DayRow]:
    shift = shift_for(db, company_id, employee_id)
    out: list[DayRow] = []
    for r in records_in_month(db, company_id, year, month, employee_id):
        late = late_minutes_for(r.check_in, shift) if r.check_in else 0
        out.append(DayRow(r.work_date, r.check_in, r.check_out, late, r.check_out is None))
    return out


def monthly_timesheet(
    db: Session, company_id: uuid.UUID, employee_id: uuid.UUID, year: int, month: int
) -> Timesheet:
    """A day counts as worked when there is a check-in; missing check-outs are counted apart."""
    rows = [r for r in day_rows(db, company_id, employee_id, year, month) if r.check_in]
    today = today_local()
    return Timesheet(
        employee_id=employee_id,
        month=f"{year:04d}-{month:02d}",
        workdays=len(rows),
        late_minutes=sum(r.late_minutes for r in rows),
        late_count=sum(1 for r in rows if r.late_minutes > 0),
        # Today's open day is not "missing" yet.
        missing_checkouts=sum(1 for r in rows if r.missing_checkout and r.work_date < today),
    )


def company_timesheets(
    db: Session, company_id: uuid.UUID, year: int, month: int
) -> list[tuple[Employee, Timesheet]]:
    emps = list(
        db.scalars(
            select(Employee)
            .where(Employee.company_id == company_id, Employee.status != "inactive")
            .order_by(Employee.code)
        )
    )
    return [(e, monthly_timesheet(db, company_id, e.id, year, month)) for e in emps]
