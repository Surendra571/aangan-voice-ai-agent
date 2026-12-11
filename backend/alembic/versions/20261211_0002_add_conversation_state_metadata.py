"""Add state_metadata JSON column to conversations.

Revision ID: 20261211_0002
Revises: 20261211_0001
Create Date: 2026-12-11 21:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20261211_0002"
down_revision: str | Sequence[str] | None = "20261211_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add state_metadata column to conversations."""
    op.add_column(
        "conversations",
        sa.Column(
            "state_metadata",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
    )


def downgrade() -> None:
    """Drop state_metadata column from conversations."""
    op.drop_column("conversations", "state_metadata")
