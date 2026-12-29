"""policy

Revision ID: e5a0de55e005
Revises: 5823fcefcd64
"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

revision: str = "e5a0de55e005"
down_revision: Union[str, Sequence[str], None] = "5823fcefcd64"

_NOW = sa.text("now()")
_UUID = sa.text("gen_random_uuid()")


def upgrade() -> None:
    op.create_table(
        "policy_documents",
        sa.Column("id", sa.UUID(), server_default=_UUID, nullable=False),
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("file_path", sa.String(length=500), nullable=True),
        sa.Column("status", sa.String(length=20), server_default="processing", nullable=False),
        sa.Column("error", sa.String(length=100), nullable=True),
        sa.Column("pages", sa.Integer(), server_default="0", nullable=False),
        sa.Column("chunk_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=_NOW, nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_policy_documents_company_id", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_policy_documents"),
    )
    op.create_index("ix_policy_documents_company_id", "policy_documents", ["company_id"])
    op.create_table(
        "policy_chunks",
        sa.Column("id", sa.UUID(), server_default=_UUID, nullable=False),
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("document_id", sa.UUID(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_policy_chunks_company_id", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["document_id"], ["policy_documents.id"], name="fk_policy_chunks_document_id", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name="pk_policy_chunks"),
        sa.UniqueConstraint("document_id", "position", name="uq_policy_chunks_document_position"),
    )
    op.create_index("ix_policy_chunks_company_id", "policy_chunks", ["company_id"])
    op.create_index("ix_policy_chunks_document_id", "policy_chunks", ["document_id"])
    op.create_table(
        "policy_questions",
        sa.Column("id", sa.UUID(), server_default=_UUID, nullable=False),
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("employee_id", sa.UUID(), nullable=True),
        sa.Column("question", sa.String(length=500), nullable=False),
        sa.Column("answer", sa.Text(), nullable=False),
        sa.Column("sources", postgresql.JSONB(astext_type=sa.Text()), server_default="[]", nullable=False),
        sa.Column("answered", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=_NOW, nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_policy_questions_company_id", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["employee_id"], ["employees.id"], name="fk_policy_questions_employee_id", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name="pk_policy_questions"),
    )
    op.create_index("ix_policy_questions_company_id", "policy_questions", ["company_id"])


def downgrade() -> None:
    op.drop_table("policy_questions")
    op.drop_table("policy_chunks")
    op.drop_table("policy_documents")
