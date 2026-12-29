"""payroll: profiles, runs, items
Revision ID: f3a0de33f003
Revises: 5823fcefcd64
Create Date: 2026-12-29 12:00:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "f3a0de33f003"
down_revision: Union[str, Sequence[str], None] = "5823fcefcd64"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _id() -> sa.Column:  # type: ignore[type-arg]
    return sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False)


def _created() -> sa.Column:  # type: ignore[type-arg]
    return sa.Column(
        "created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
    )


def _company(table: str) -> list:  # type: ignore[type-arg]
    return [
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.ForeignKeyConstraint(
            ["company_id"], ["companies.id"], name=f"fk_{table}_company", ondelete="CASCADE"
        ),
    ]


def _money(name: str) -> sa.Column:  # type: ignore[type-arg]
    return sa.Column(name, sa.Numeric(15, 0), server_default="0", nullable=False)


JSONB = postgresql.JSONB(astext_type=sa.Text())


def upgrade() -> None:
    op.create_table(
        "payroll_profiles",
        _id(),
        sa.Column("employee_id", sa.UUID(), nullable=False),
        _money("base_salary"),
        sa.Column("allowances", JSONB, server_default="[]", nullable=False),
        sa.Column("deductions", JSONB, server_default="[]", nullable=False),
        _money("insurance_salary"),
        sa.Column("dependants", sa.Integer(), server_default="0", nullable=False),
        _created(),
        *_company("payroll_profiles"),
        sa.ForeignKeyConstraint(["employee_id"], ["employees.id"], name="fk_payroll_profiles_employee", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_payroll_profiles"),
        sa.UniqueConstraint("employee_id", name="uq_payroll_profiles_employee"),
    )
    op.create_index("ix_payroll_profiles_company_id", "payroll_profiles", ["company_id"])
    op.create_table(
        "payroll_runs",
        _id(),
        sa.Column("month", sa.String(length=7), nullable=False),
        sa.Column("standard_days", sa.Numeric(4, 1), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="draft", nullable=False),
        sa.Column("ai_summary", sa.Text(), server_default="", nullable=False),
        sa.Column("locked_at", sa.DateTime(timezone=True), nullable=True),
        _created(),
        *_company("payroll_runs"),
        sa.PrimaryKeyConstraint("id", name="pk_payroll_runs"),
        sa.UniqueConstraint("company_id", "month", name="uq_payroll_runs_company_month"),
    )
    op.create_index("ix_payroll_runs_company_id", "payroll_runs", ["company_id"])
    op.create_table(
        "payroll_items",
        _id(),
        sa.Column("run_id", sa.UUID(), nullable=False),
        sa.Column("employee_id", sa.UUID(), nullable=False),
        sa.Column("workdays", sa.Numeric(5, 1), server_default="0", nullable=False),
        sa.Column("paid_leave_days", sa.Numeric(5, 1), server_default="0", nullable=False),
        sa.Column("actual_days", sa.Numeric(5, 1), server_default="0", nullable=False),
        sa.Column("late_minutes", sa.Integer(), server_default="0", nullable=False),
        sa.Column("missing_checkouts", sa.Integer(), server_default="0", nullable=False),
        _money("base_pay"),
        _money("allowances_total"),
        _money("deductions_total"),
        _money("insurance"),
        _money("taxable_income"),
        _money("pit"),
        _money("net_pay"),
        sa.Column("breakdown", JSONB, server_default="{}", nullable=False),
        sa.Column("explanation", sa.Text(), server_default="", nullable=False),
        *_company("payroll_items"),
        sa.ForeignKeyConstraint(["run_id"], ["payroll_runs.id"], name="fk_payroll_items_run", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["employee_id"], ["employees.id"], name="fk_payroll_items_employee", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_payroll_items"),
        sa.UniqueConstraint("run_id", "employee_id", name="uq_payroll_items_run_employee"),
    )
    op.create_index("ix_payroll_items_company_id", "payroll_items", ["company_id"])
    op.create_index("ix_payroll_items_run_id", "payroll_items", ["run_id"])


def downgrade() -> None:
    for t in ("payroll_items", "payroll_runs", "payroll_profiles"):
        op.drop_table(t)
