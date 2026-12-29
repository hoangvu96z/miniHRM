"""performance

Revision ID: d1a0de11d101
Revises: 5823fcefcd64
"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None
revision: str = "d1a0de11d101"
down_revision: Union[str, Sequence[str], None] = "5823fcefcd64"


def upgrade() -> None:
    op.create_table(
        "performance_templates",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("industry", sa.String(length=200), server_default="", nullable=False),
        sa.Column("job_title", sa.String(length=200), nullable=False),
        sa.Column("kpis", postgresql.JSONB(astext_type=sa.Text()), server_default="[]", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_performance_templates_company_id", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_performance_templates"),
    )
    op.create_index("ix_performance_templates_company_id", "performance_templates", ["company_id"])
    op.create_table(
        "performance_cycles",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("period_type", sa.String(length=20), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="open", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_performance_cycles_company_id", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_performance_cycles"),
    )
    op.create_index("ix_performance_cycles_company_id", "performance_cycles", ["company_id"])
    op.create_table(
        "performance_reviews",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("cycle_id", sa.UUID(), nullable=False),
        sa.Column("employee_id", sa.UUID(), nullable=False),
        sa.Column("kpis", postgresql.JSONB(astext_type=sa.Text()), server_default="[]", nullable=False),
        sa.Column("self_bullets", sa.Text(), server_default="", nullable=False),
        sa.Column("manager_comment", sa.Text(), server_default="", nullable=False),
        sa.Column("self_score", sa.Float(), nullable=True),
        sa.Column("manager_score", sa.Float(), nullable=True),
        sa.Column("ai_summary", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("status", sa.String(length=20), server_default="assigned", nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_performance_reviews_company_id", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["cycle_id"], ["performance_cycles.id"], name="fk_performance_reviews_cycle", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["employee_id"], ["employees.id"], name="fk_performance_reviews_employee", ondelete="CASCADE"),
        sa.UniqueConstraint("cycle_id", "employee_id", name="uq_performance_reviews_cycle_employee"),
        sa.PrimaryKeyConstraint("id", name="pk_performance_reviews"),
    )
    op.create_index("ix_performance_reviews_company_id", "performance_reviews", ["company_id"])
    op.create_index("ix_performance_reviews_cycle_id", "performance_reviews", ["cycle_id"])
    op.create_index("ix_performance_reviews_employee_id", "performance_reviews", ["employee_id"])


def downgrade() -> None:
    op.drop_table("performance_reviews")
    op.drop_table("performance_cycles")
    op.drop_table("performance_templates")
