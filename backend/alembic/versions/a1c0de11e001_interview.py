"""interview: question sets, schedules, templates, offers

Revision ID: a1c0de11e001
Revises: 5823fcefcd64
Create Date: 2026-12-29 10:00:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "a1c0de11e001"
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
        "interview_question_sets",
        _id(),
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("job_id", sa.UUID(), nullable=False),
        sa.Column("candidate_id", sa.UUID(), nullable=False),
        sa.Column("questions", postgresql.JSONB(astext_type=sa.Text()), server_default="[]", nullable=False),
        sa.Column("model", sa.String(length=100), server_default="", nullable=False),
        _created(),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_interview_qsets_company", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], name="fk_interview_qsets_job", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["candidate_id"], ["candidates.id"], name="fk_interview_qsets_candidate", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_interview_question_sets"),
        sa.UniqueConstraint("company_id", "candidate_id", name="uq_interview_qsets_candidate"),
    )
    op.create_index("ix_interview_question_sets_company_id", "interview_question_sets", ["company_id"])
    op.create_index("ix_interview_question_sets_job_id", "interview_question_sets", ["job_id"])

    op.create_table(
        "interview_schedules",
        _id(),
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("job_id", sa.UUID(), nullable=False),
        sa.Column("candidate_id", sa.UUID(), nullable=False),
        sa.Column("interviewer_id", sa.UUID(), nullable=True),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("location", sa.String(length=500), server_default="", nullable=False),
        sa.Column("status", sa.String(length=20), server_default="scheduled", nullable=False),
        sa.Column("invite_sent_at", sa.DateTime(timezone=True), nullable=True),
        _created(),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_interview_schedules_company", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], name="fk_interview_schedules_job", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["candidate_id"], ["candidates.id"], name="fk_interview_schedules_candidate", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["interviewer_id"], ["employees.id"], name="fk_interview_schedules_interviewer", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name="pk_interview_schedules"),
    )
    op.create_index("ix_interview_schedules_company_id", "interview_schedules", ["company_id"])
    op.create_index("ix_interview_schedules_job_id", "interview_schedules", ["job_id"])

    op.create_table(
        "interview_templates",
        _id(),
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("kind", sa.String(length=30), nullable=False),
        sa.Column("subject", sa.String(length=300), server_default="", nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        _created(),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_interview_templates_company", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_interview_templates"),
        sa.UniqueConstraint("company_id", "kind", name="uq_interview_templates_kind"),
    )
    op.create_index("ix_interview_templates_company_id", "interview_templates", ["company_id"])

    op.create_table(
        "interview_offers",
        _id(),
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("job_id", sa.UUID(), nullable=False),
        sa.Column("candidate_id", sa.UUID(), nullable=False),
        sa.Column("position", sa.String(length=300), nullable=False),
        sa.Column("salary", sa.String(length=200), server_default="", nullable=False),
        sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("location", sa.String(length=500), server_default="", nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        _created(),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_interview_offers_company", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], name="fk_interview_offers_job", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["candidate_id"], ["candidates.id"], name="fk_interview_offers_candidate", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_interview_offers"),
    )
    op.create_index("ix_interview_offers_company_id", "interview_offers", ["company_id"])
    op.create_index("ix_interview_offers_job_id", "interview_offers", ["job_id"])


def downgrade() -> None:
    op.drop_table("interview_offers")
    op.drop_table("interview_templates")
    op.drop_table("interview_schedules")
    op.drop_table("interview_question_sets")
