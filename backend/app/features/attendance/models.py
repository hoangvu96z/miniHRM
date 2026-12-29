import uuid
from datetime import date, datetime, time

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Time,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models import _company_fk, _created, _uuid_pk


class AttendanceShift(Base):
    __tablename__ = "attendance_shifts"
    id: Mapped[uuid.UUID] = _uuid_pk()
    company_id: Mapped[uuid.UUID] = _company_fk()
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    grace_minutes: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    # ISO weekdays: 1 = Monday ... 7 = Sunday
    work_days: Mapped[list[int]] = mapped_column(
        JSONB, nullable=False, server_default="[1,2,3,4,5]"
    )
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    created_at: Mapped[datetime] = _created()


class AttendanceLocation(Base):
    __tablename__ = "attendance_locations"
    id: Mapped[uuid.UUID] = _uuid_pk()
    company_id: Mapped[uuid.UUID] = _company_fk()
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    allowed_ips: Mapped[list[str]] = mapped_column(JSONB, nullable=False, server_default="[]")
    lat: Mapped[float | None] = mapped_column()
    lng: Mapped[float | None] = mapped_column()
    radius_m: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = _created()


class AttendanceAssignment(Base):
    """Employee -> shift. Employees without a row use the company default shift."""

    __tablename__ = "attendance_assignments"
    __table_args__ = (UniqueConstraint("employee_id", name="uq_attendance_assignments_employee"),)
    id: Mapped[uuid.UUID] = _uuid_pk()
    company_id: Mapped[uuid.UUID] = _company_fk()
    employee_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("employees.id", ondelete="CASCADE", name="fk_attendance_assignments_employee"),
        nullable=False,
    )
    shift_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(
            "attendance_shifts.id", ondelete="CASCADE", name="fk_attendance_assignments_shift"
        ),
        nullable=False,
    )


class AttendanceRecord(Base):
    __tablename__ = "attendance_records"
    __table_args__ = (
        UniqueConstraint("employee_id", "work_date", name="uq_attendance_records_employee_date"),
        Index("ix_attendance_records_company_date", "company_id", "work_date"),
    )
    id: Mapped[uuid.UUID] = _uuid_pk()
    company_id: Mapped[uuid.UUID] = _company_fk()
    employee_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("employees.id", ondelete="CASCADE", name="fk_attendance_records_employee"),
        nullable=False,
    )
    work_date: Mapped[date] = mapped_column(Date, nullable=False)
    check_in: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    check_out: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # web | import
    source: Mapped[str] = mapped_column(String(20), nullable=False, server_default="web")
    # ip | gps | open | import
    method: Mapped[str] = mapped_column(String(20), nullable=False, server_default="open")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
