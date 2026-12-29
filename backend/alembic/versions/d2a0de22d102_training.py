"""training

Revision ID: d2a0de22d102
Revises: 5823fcefcd64
"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None
revision: str = "d2a0de22d102"
down_revision: Union[str, Sequence[str], None] = "5823fcefcd64"


def upgrade() -> None:
    op.create_table(
        "training_courses",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("filename", sa.String(length=300), nullable=False),
        sa.Column("file_path", sa.String(length=500), nullable=False),
        sa.Column("mime", sa.String(length=100), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="generating", nullable=False),
        sa.Column("error", sa.String(length=300), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_training_courses_company_id", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_training_courses"),
    )
    op.create_index("ix_training_courses_company_id", "training_courses", ["company_id"])
    op.create_table(
        "training_questions",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("course_id", sa.UUID(), nullable=False),
        sa.Column("position", sa.Integer(), server_default="0", nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("options", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("correct_index", sa.Integer(), nullable=False),
        sa.Column("source_quote", sa.Text(), server_default="", nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_training_questions_company_id", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["course_id"], ["training_courses.id"], name="fk_training_questions_course", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_training_questions"),
    )
    op.create_index("ix_training_questions_company_id", "training_questions", ["company_id"])
    op.create_index("ix_training_questions_course_id", "training_questions", ["course_id"])
    op.create_table(
        "training_assignments",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("course_id", sa.UUID(), nullable=False),
        sa.Column("employee_id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_training_assignments_company_id", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["course_id"], ["training_courses.id"], name="fk_training_assignments_course", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["employee_id"], ["employees.id"], name="fk_training_assignments_employee", ondelete="CASCADE"),
        sa.UniqueConstraint("course_id", "employee_id", name="uq_training_assignments_course_employee"),
        sa.PrimaryKeyConstraint("id", name="pk_training_assignments"),
    )
    op.create_index("ix_training_assignments_company_id", "training_assignments", ["company_id"])
    op.create_index("ix_training_assignments_course_id", "training_assignments", ["course_id"])
    op.create_index("ix_training_assignments_employee_id", "training_assignments", ["employee_id"])
    op.create_table(
        "training_attempts",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("course_id", sa.UUID(), nullable=False),
        sa.Column("employee_id", sa.UUID(), nullable=False),
        sa.Column("answers", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column("total", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_training_attempts_company_id", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["course_id"], ["training_courses.id"], name="fk_training_attempts_course", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["employee_id"], ["employees.id"], name="fk_training_attempts_employee", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_training_attempts"),
    )
    op.create_index("ix_training_attempts_company_id", "training_attempts", ["company_id"])
    op.create_index("ix_training_attempts_course_id", "training_attempts", ["course_id"])
    op.create_index("ix_training_attempts_employee_id", "training_attempts", ["employee_id"])


def downgrade() -> None:
    for t in ("training_attempts", "training_assignments", "training_questions", "training_courses"):
        op.drop_table(t)
