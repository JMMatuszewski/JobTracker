"""Keep absolute expiry and default historical sessions to nonpersistent."""

import sqlalchemy as sa
from alembic import op

revision = "91dc120abef1"
down_revision = "aba1d9a3839b"


def upgrade() -> None:
    op.add_column(
        "auth_sessions", sa.Column("remember_me", sa.Boolean(), nullable=False, server_default="0")
    )


def downgrade() -> None:
    op.drop_column("auth_sessions", "remember_me")
