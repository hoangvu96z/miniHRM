"""attendance: shifts, locations, assignments, records
Revision ID: f1a0de11f001
Revises: 5823fcefcd64
Create Date: 2026-12-29 12:00:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "f1a0de11f001"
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
        "attendance_shifts",
        _id(),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column("grace_minutes", sa.Integer(), server_default="0", nullable=False),
        sa.Column("work_days", JSONB, server_default="[1,2,3,4,5]", nullable=False),
        sa.Column("is_default", sa.Boolean(), server_default="false", nullable=False),
        _created(),
        *_company("attendance_shifts"),
        sa.PrimaryKeyConstraint("id", name="pk_attendance_shifts"),
    )
    op.create_index("ix_attendance_shifts_company_id", "attendance_shifts", ["company_id"])
    op.create_table(
        "attendance_locations",
        _id(),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("allowed_ips", JSONB, server_default="[]", nullable=False),
        sa.Column("lat", sa.Float(), nullable=True),
        sa.Column("lng", sa.Float(), nullable=True),
        sa.Column("radius_m", sa.Integer(), nullable=True),
        _created(),
        *_company("attendance_locations"),
        sa.PrimaryKeyConstraint("id", name="pk_attendance_locations"),
    )
    op.create_index("ix_attendance_locations_company_id", "attendance_locations", ["company_id"])
    op.create_table(
        "attendance_assignments",
        _id(),
        sa.Column("employee_id", sa.UUID(), nullable=False),
        sa.Column("shift_id", sa.UUID(), nullable=False),
        *_company("attendance_assignments"),
        sa.ForeignKeyConstraint(["employee_id"], ["employees.id"], name="fk_attendance_assignments_employee", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shift_id"], ["attendance_shifts.id"], name="fk_attendance_assignments_shift", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_attendance_assignments"),
        sa.UniqueConstraint("employee_id", name="uq_attendance_assignments_employee"),
    )
    op.create_index("ix_attendance_assignments_company_id", "attendance_assignments", ["company_id"])
    op.create_table(
        "attendance_records",
        _id(),
        sa.Column("employee_id", sa.UUID(), nullable=False),
        sa.Column("work_date", sa.Date(), nullable=False),
        sa.Column("check_in", sa.DateTime(timezone=True), nullable=True),
        sa.Column("check_out", sa.DateTime(timezone=True), nullable=True),
        sa.Column("source", sa.String(length=20), server_default="web", nullable=False),
        sa.Column("method", sa.String(length=20), server_default="open", nullable=False),
        _created(),
        *_company("attendance_records"),
        sa.ForeignKeyConstraint(["employee_id"], ["employees.id"], name="fk_attendance_records_employee", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_attendance_records"),
        sa.UniqueConstraint("employee_id", "work_date", name="uq_attendance_records_employee_date"),
    )
    op.create_index("ix_attendance_records_company_id", "attendance_records", ["company_id"])
    op.create_index("ix_attendance_records_company_date", "attendance_records", ["company_id", "work_date"])


def downgrade() -> None:
    for t in ("attendance_records", "attendance_assignments", "attendance_locations", "attendance_shifts"):
        op.drop_table(t)
