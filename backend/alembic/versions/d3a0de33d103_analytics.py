"""analytics

Revision ID: d3a0de33d103
Revises: 5823fcefcd64
"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None
revision: str = "d3a0de33d103"
down_revision: Union[str, Sequence[str], None] = "5823fcefcd64"


def upgrade() -> None:
    op.create_table(
        "analytics_surveys",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("questions", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="open", nullable=False),
        sa.Column("summary", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_analytics_surveys_company_id", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_analytics_surveys"),
    )
    op.create_index("ix_analytics_surveys_company_id", "analytics_surveys", ["company_id"])
    op.create_table(
        "analytics_survey_responses",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("survey_id", sa.UUID(), nullable=False),
        sa.Column("answers", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_analytics_survey_responses_company_id", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["survey_id"], ["analytics_surveys.id"], name="fk_analytics_responses_survey", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_analytics_survey_responses"),
    )
    op.create_index("ix_analytics_survey_responses_company_id", "analytics_survey_responses", ["company_id"])
    op.create_index("ix_analytics_survey_responses_survey_id", "analytics_survey_responses", ["survey_id"])
    op.create_table(
        "analytics_survey_participation",
        sa.Column("survey_id", sa.UUID(), nullable=False),
        sa.Column("employee_id", sa.UUID(), nullable=False),
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_analytics_survey_participation_company_id", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["survey_id"], ["analytics_surveys.id"], name="fk_analytics_part_survey", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["employee_id"], ["employees.id"], name="fk_analytics_part_employee", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("survey_id", "employee_id", name="pk_analytics_participation"),
    )
    op.create_index("ix_analytics_survey_participation_company_id", "analytics_survey_participation", ["company_id"])


def downgrade() -> None:
    for t in ("analytics_survey_participation", "analytics_survey_responses", "analytics_surveys"):
        op.drop_table(t)
