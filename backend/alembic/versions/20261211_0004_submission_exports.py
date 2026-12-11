"""Add submission_exports table.

Revision ID: 20261211_0004
Revises: 20261211_0003
Create Date: 2026-12-11 21:40:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20261211_0004"
down_revision: str | Sequence[str] | None = "20261211_0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create submission_exports table."""
    op.create_table(
        "submission_exports",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("call_record_id", sa.Uuid(), nullable=True),
        sa.Column("retell_call_id", sa.String(length=128), nullable=False),
        sa.Column("scenario_id", sa.String(length=64), nullable=False),
        sa.Column("expected_outcome", sa.String(length=64), nullable=False),
        sa.Column("actual_outcome", sa.String(length=64), nullable=True),
        sa.Column("call_language", sa.String(length=16), nullable=False),
        sa.Column("call_completion_status", sa.String(length=32), nullable=False),
        sa.Column("recording_export_status", sa.String(length=32), nullable=False),
        sa.Column("transcript_export_status", sa.String(length=32), nullable=False),
        sa.Column("recording_filename", sa.String(length=255), nullable=True),
        sa.Column("transcript_filename", sa.String(length=255), nullable=True),
        sa.Column("recording_format", sa.String(length=32), nullable=True),
        sa.Column("recording_size_bytes", sa.Integer(), nullable=True),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("exported_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["call_record_id"], ["call_records.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["conversation_id"], ["conversations.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_submission_exports_call_record_id"),
        "submission_exports",
        ["call_record_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_submission_exports_conversation_id"),
        "submission_exports",
        ["conversation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_submission_exports_retell_call_id"),
        "submission_exports",
        ["retell_call_id"],
        unique=True,
    )
    op.create_index(
        op.f("ix_submission_exports_scenario_id"),
        "submission_exports",
        ["scenario_id"],
        unique=False,
    )


def downgrade() -> None:
    """Drop submission_exports table."""
    op.drop_index(
        op.f("ix_submission_exports_scenario_id"), table_name="submission_exports"
    )
    op.drop_index(
        op.f("ix_submission_exports_retell_call_id"), table_name="submission_exports"
    )
    op.drop_index(
        op.f("ix_submission_exports_conversation_id"), table_name="submission_exports"
    )
    op.drop_index(
        op.f("ix_submission_exports_call_record_id"), table_name="submission_exports"
    )
    op.drop_table("submission_exports")
