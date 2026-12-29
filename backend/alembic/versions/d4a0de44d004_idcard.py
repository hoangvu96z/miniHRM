"""idcard

Revision ID: d4a0de44d004
Revises: 5823fcefcd64
"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

revision: str = "d4a0de44d004"
down_revision: Union[str, Sequence[str], None] = "5823fcefcd64"


def upgrade() -> None:
    op.create_table(
        "idcard_records",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("employee_id", sa.UUID(), nullable=True),
        sa.Column("status", sa.String(length=20), server_default="processing", nullable=False),
        sa.Column("error", sa.String(length=100), nullable=True),
        sa.Column("front_path", sa.String(length=500), nullable=True),
        sa.Column("back_path", sa.String(length=500), nullable=True),
        sa.Column("id_number_enc", sa.LargeBinary(), nullable=True),
        sa.Column("full_name_enc", sa.LargeBinary(), nullable=True),
        sa.Column("birth_date_enc", sa.LargeBinary(), nullable=True),
        sa.Column("hometown_enc", sa.LargeBinary(), nullable=True),
        sa.Column("address_enc", sa.LargeBinary(), nullable=True),
        sa.Column("issue_date_enc", sa.LargeBinary(), nullable=True),
        sa.Column("sex", sa.String(length=10), nullable=True),
        sa.Column("nationality", sa.String(length=60), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_idcard_records_company_id", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["employee_id"], ["employees.id"], name="fk_idcard_records_employee_id", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name="pk_idcard_records"),
    )
    op.create_index("ix_idcard_records_company_id", "idcard_records", ["company_id"])
    op.create_index("ix_idcard_records_employee_id", "idcard_records", ["employee_id"])


def downgrade() -> None:
    op.drop_table("idcard_records")
