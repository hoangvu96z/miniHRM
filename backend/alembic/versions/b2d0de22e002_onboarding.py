"""onboarding: templates, plans, items

Revision ID: b2d0de22e002
Revises: 5823fcefcd64
Create Date: 2026-12-29 10:01:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "b2d0de22e002"
down_revision: Union[str, Sequence[str], None] = "5823fcefcd64"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _id() -> sa.Column:  # type: ignore[type-arg]
    return sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False)


def _created() -> sa.Column:  # type: ignore[type-arg]
    return sa.Column(
        "created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
    )


def upgrade() -> None:
    op.create_table(
        "onboarding_templates",
        _id(),
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("job_title", sa.String(length=200), server_default="", nullable=False),
        sa.Column("items", postgresql.JSONB(astext_type=sa.Text()), server_default="[]", nullable=False),
        _created(),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_onboarding_templates_company", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_onboarding_templates"),
    )
    op.create_index("ix_onboarding_templates_company_id", "onboarding_templates", ["company_id"])

    op.create_table(
        "onboarding_plans",
        _id(),
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("employee_id", sa.UUID(), nullable=False),
        sa.Column("template_name", sa.String(length=200), server_default="", nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        _created(),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_onboarding_plans_company", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["employee_id"], ["employees.id"], name="fk_onboarding_plans_employee", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_onboarding_plans"),
    )
    op.create_index("ix_onboarding_plans_company_id", "onboarding_plans", ["company_id"])
    op.create_index("ix_onboarding_plans_employee_id", "onboarding_plans", ["employee_id"])

    op.create_table(
        "onboarding_items",
        _id(),
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("plan_id", sa.UUID(), nullable=False),
        sa.Column("day", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("description", sa.Text(), server_default="", nullable=False),
        sa.Column("owner", sa.String(length=20), nullable=False),
        sa.Column("done_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("signed_off_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("signed_off_by", sa.UUID(), nullable=True),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_onboarding_items_company", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["plan_id"], ["onboarding_plans.id"], name="fk_onboarding_items_plan", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["signed_off_by"], ["users.id"], name="fk_onboarding_items_signed_off_by", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name="pk_onboarding_items"),
    )
    op.create_index("ix_onboarding_items_company_id", "onboarding_items", ["company_id"])
    op.create_index("ix_onboarding_items_plan_id", "onboarding_items", ["plan_id"])


def downgrade() -> None:
    op.drop_table("onboarding_items")
    op.drop_table("onboarding_plans")
    op.drop_table("onboarding_templates")
