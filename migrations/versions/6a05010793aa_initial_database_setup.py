"""initial database setup

Revision ID: 6a05010793aa
Revises:
Create Date: 2026-12-13 17:49:02.599795

"""

from collections.abc import Sequence

# revision identifiers, used by Alembic.
revision: str = "6a05010793aa"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
