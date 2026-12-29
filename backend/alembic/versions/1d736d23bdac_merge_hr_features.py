"""merge hr features

Revision ID: 1d736d23bdac
Revises: a1c0de11e001, b2d0de22e002, c3a0de33c003, d1a0de11d101, d2a0de22d102, d3a0de33d103, d4a0de44d004, e5a0de55e005, f1a0de11f001, f2a0de22f002, f3a0de33f003
Create Date: 2026-12-29 07:10:37.338668

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '1d736d23bdac'
down_revision: Union[str, Sequence[str], None] = ('a1c0de11e001', 'b2d0de22e002', 'c3a0de33c003', 'd1a0de11d101', 'd2a0de22d102', 'd3a0de33d103', 'd4a0de44d004', 'e5a0de55e005', 'f1a0de11f001', 'f2a0de22f002', 'f3a0de33f003')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
