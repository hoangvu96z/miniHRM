"""leave: types, balances, requests
Revision ID: f2a0de22f002
Revises: 5823fcefcd64
Create Date: 2026-12-29 12:00:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "f2a0de22f002"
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
        "leave_types",
        _id(),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("paid", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("uses_balance", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("default_days", sa.Numeric(5, 1), server_default="0", nullable=False),
        _created(),
        *_company("leave_types"),
        sa.PrimaryKeyConstraint("id", name="pk_leave_types"),
        sa.UniqueConstraint("company_id", "name", name="uq_leave_types_company_name"),
    )
    op.create_index("ix_leave_types_company_id", "leave_types", ["company_id"])
    op.create_table(
        "leave_balances",
        _id(),
        sa.Column("employee_id", sa.UUID(), nullable=False),
        sa.Column("leave_type_id", sa.UUID(), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("total_days", sa.Numeric(5, 1), server_default="0", nullable=False),
        sa.Column("used_days", sa.Numeric(5, 1), server_default="0", nullable=False),
        *_company("leave_balances"),
        sa.ForeignKeyConstraint(["employee_id"], ["employees.id"], name="fk_leave_balances_employee", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["leave_type_id"], ["leave_types.id"], name="fk_leave_balances_type", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_leave_balances"),
        sa.UniqueConstraint("employee_id", "leave_type_id", "year", name="uq_leave_balances_employee_type_year"),
    )
    op.create_index("ix_leave_balances_company_id", "leave_balances", ["company_id"])
    op.create_table(
        "leave_requests",
        _id(),
        sa.Column("employee_id", sa.UUID(), nullable=False),
        sa.Column("leave_type_id", sa.UUID(), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("days", sa.Numeric(5, 1), nullable=False),
        sa.Column("reason", sa.Text(), server_default="", nullable=False),
        sa.Column("status", sa.String(length=20), server_default="pending", nullable=False),
        sa.Column("decided_by", sa.UUID(), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decision_note", sa.Text(), server_default="", nullable=False),
        _created(),
        *_company("leave_requests"),
        sa.ForeignKeyConstraint(["employee_id"], ["employees.id"], name="fk_leave_requests_employee", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["leave_type_id"], ["leave_types.id"], name="fk_leave_requests_type", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["decided_by"], ["employees.id"], name="fk_leave_requests_decider", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name="pk_leave_requests"),
    )
    op.create_index("ix_leave_requests_company_id", "leave_requests", ["company_id"])
    op.create_index("ix_leave_requests_employee_id", "leave_requests", ["employee_id"])
    op.create_index("ix_leave_requests_company_dates", "leave_requests", ["company_id", "start_date"])


def downgrade() -> None:
    for t in ("leave_requests", "leave_balances", "leave_types"):
        op.drop_table(t)
