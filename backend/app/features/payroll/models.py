import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models import _company_fk, _created, _uuid_pk


def _money() -> Mapped[Decimal]:
    return mapped_column(Numeric(15, 0), nullable=False, server_default="0")


class PayrollProfile(Base):
    __tablename__ = "payroll_profiles"
    __table_args__ = (UniqueConstraint("employee_id", name="uq_payroll_profiles_employee"),)
    id: Mapped[uuid.UUID] = _uuid_pk()
    company_id: Mapped[uuid.UUID] = _company_fk()
    employee_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("employees.id", ondelete="CASCADE", name="fk_payroll_profiles_employee"),
        nullable=False,
    )
    base_salary: Mapped[Decimal] = _money()
    # [{"name": str, "amount": int, "taxable": bool}]
    allowances: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, server_default="[]"
    )
    # Recurring deductions taken from net pay: [{"name": str, "amount": int}]
    deductions: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, server_default="[]"
    )
    insurance_salary: Mapped[Decimal] = _money()
    dependants: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    created_at: Mapped[datetime] = _created()


class PayrollRun(Base):
    __tablename__ = "payroll_runs"
    __table_args__ = (
        UniqueConstraint("company_id", "month", name="uq_payroll_runs_company_month"),
    )
    id: Mapped[uuid.UUID] = _uuid_pk()
    company_id: Mapped[uuid.UUID] = _company_fk()
    month: Mapped[str] = mapped_column(String(7), nullable=False)  # YYYY-MM
    standard_days: Mapped[Decimal] = mapped_column(Numeric(4, 1), nullable=False)
    # draft | locked
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="draft")
    ai_summary: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _created()


class PayrollItem(Base):
    __tablename__ = "payroll_items"
    __table_args__ = (
        UniqueConstraint("run_id", "employee_id", name="uq_payroll_items_run_employee"),
    )
    id: Mapped[uuid.UUID] = _uuid_pk()
    company_id: Mapped[uuid.UUID] = _company_fk()
    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("payroll_runs.id", ondelete="CASCADE", name="fk_payroll_items_run"),
        nullable=False,
        index=True,
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("employees.id", ondelete="CASCADE", name="fk_payroll_items_employee"),
        nullable=False,
    )
    workdays: Mapped[Decimal] = mapped_column(Numeric(5, 1), nullable=False, server_default="0")
    paid_leave_days: Mapped[Decimal] = mapped_column(
        Numeric(5, 1), nullable=False, server_default="0"
    )
    actual_days: Mapped[Decimal] = mapped_column(Numeric(5, 1), nullable=False, server_default="0")
    late_minutes: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    missing_checkouts: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    base_pay: Mapped[Decimal] = _money()
    allowances_total: Mapped[Decimal] = _money()
    deductions_total: Mapped[Decimal] = _money()
    insurance: Mapped[Decimal] = _money()
    taxable_income: Mapped[Decimal] = _money()
    pit: Mapped[Decimal] = _money()
    net_pay: Mapped[Decimal] = _money()
    # Full breakdown (allowance lines, deduction lines, inputs) for the payslip.
    breakdown: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, server_default="{}")
    explanation: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
