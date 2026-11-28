"""merge migraciones de ventas y pagos

Revision ID: ed16fd3f52bc
Revises: a1b2c3d4e5f6, a1f2c3d4e5b6
Create Date: 2026-11-28 17:52:26.521209

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'ed16fd3f52bc'
down_revision: Union[str, Sequence[str], None] = ('a1b2c3d4e5f6', 'a1f2c3d4e5b6')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
