"""unificar migraciones de ventas pagos y autenticacion

Revision ID: 7d3029940d02
Revises: ed16fd3f52bc, 6fde54c1ab91
Create Date: 2026-11-28 21:20:25.674919

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '7d3029940d02'
down_revision: Union[str, Sequence[str], None] = ('ed16fd3f52bc', '6fde54c1ab91')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
