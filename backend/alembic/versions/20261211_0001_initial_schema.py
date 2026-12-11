"""Initial schema for customers, conversations, eligibility, calls, and callbacks.

Revision ID: 20261211_0001
Revises:
Create Date: 2026-12-11 20:45:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20261211_0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create initial domain tables."""
    op.create_table(
        "customers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("customer_name", sa.String(length=120), nullable=False),
        sa.Column("phone_number", sa.String(length=20), nullable=False),
        sa.Column(
            "preferred_language",
            sa.Enum("en", "hi", name="language_enum", native_enum=False),
            nullable=False,
        ),
        sa.Column(
            "identity_verification_status",
            sa.Enum(
                "PENDING",
                "VERIFIED",
                "FAILED",
                name="identity_verification_status_enum",
                native_enum=False,
            ),
            nullable=False,
        ),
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
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_customers_phone_number"),
        "customers",
        ["phone_number"],
        unique=True,
    )

    op.create_table(
        "conversations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("customer_id", sa.Uuid(), nullable=False),
        sa.Column("retell_call_id", sa.String(length=128), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "CREATED",
                "ACTIVE",
                "COMPLETED",
                "INTERRUPTED",
                "FAILED",
                name="conversation_status_enum",
                native_enum=False,
            ),
            nullable=False,
        ),
        sa.Column("current_question", sa.String(length=100), nullable=True),
        sa.Column(
            "language",
            sa.Enum("en", "hi", name="language_enum", native_enum=False),
            nullable=False,
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_conversations_customer_id"),
        "conversations",
        ["customer_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_conversations_retell_call_id"),
        "conversations",
        ["retell_call_id"],
        unique=True,
    )
    op.create_index(
        op.f("ix_conversations_status"),
        "conversations",
        ["status"],
        unique=False,
    )

    op.create_table(
        "eligibility_applications",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column(
            "property_type",
            sa.Enum(
                "RESIDENTIAL",
                "COMMERCIAL",
                "INDUSTRIAL",
                "AGRICULTURAL",
                "UNKNOWN",
                name="property_type_enum",
                native_enum=False,
            ),
            nullable=False,
        ),
        sa.Column(
            "ownership_status",
            sa.Enum("SOLE", "JOINT", "UNKNOWN", name="ownership_enum", native_enum=False),
            nullable=False,
        ),
        sa.Column("original_documents_available", sa.Boolean(), nullable=True),
        sa.Column(
            "requested_loan_amount",
            sa.Numeric(precision=14, scale=2),
            nullable=True,
        ),
        sa.Column(
            "occupation",
            sa.Enum(
                "SALARIED",
                "SELF_EMPLOYED",
                "UNKNOWN",
                name="occupation_enum",
                native_enum=False,
            ),
            nullable=False,
        ),
        sa.Column(
            "income_mode",
            sa.Enum("BANK", "CASH", "UNKNOWN", name="income_mode_enum", native_enum=False),
            nullable=False,
        ),
        sa.Column(
            "estimated_market_value",
            sa.Numeric(precision=14, scale=2),
            nullable=True,
        ),
        sa.Column("requested_tenure_years", sa.Integer(), nullable=True),
        sa.Column(
            "eligibility_status",
            sa.Enum(
                "IN_PROGRESS",
                "QUALIFIED",
                "DISQUALIFIED",
                "LOAN_TRANSFER",
                "PENDING_INFORMATION",
                name="eligibility_status_enum",
                native_enum=False,
            ),
            nullable=False,
        ),
        sa.Column("disqualification_reason", sa.Text(), nullable=True),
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
            ["conversation_id"], ["conversations.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_eligibility_applications_conversation_id"),
        "eligibility_applications",
        ["conversation_id"],
        unique=True,
    )
    op.create_index(
        op.f("ix_eligibility_applications_eligibility_status"),
        "eligibility_applications",
        ["eligibility_status"],
        unique=False,
    )

    op.create_table(
        "call_records",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("retell_call_id", sa.String(length=128), nullable=True),
        sa.Column(
            "call_status",
            sa.Enum(
                "INITIATED",
                "IN_PROGRESS",
                "COMPLETED",
                "FAILED",
                "NO_ANSWER",
                name="call_status_enum",
                native_enum=False,
            ),
            nullable=False,
        ),
        sa.Column("call_duration", sa.Integer(), nullable=True),
        sa.Column("transcript", sa.Text(), nullable=True),
        sa.Column("recording_url", sa.String(length=512), nullable=True),
        sa.Column("call_summary", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["conversation_id"], ["conversations.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_call_records_call_status"),
        "call_records",
        ["call_status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_call_records_conversation_id"),
        "call_records",
        ["conversation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_call_records_retell_call_id"),
        "call_records",
        ["retell_call_id"],
        unique=False,
    )

    op.create_table(
        "callback_requests",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("customer_id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("callback_type", sa.String(length=64), nullable=False),
        sa.Column("preferred_callback_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "PENDING",
                "SCHEDULED",
                "COMPLETED",
                "CANCELLED",
                name="callback_status_enum",
                native_enum=False,
            ),
            nullable=False,
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["conversation_id"], ["conversations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_callback_requests_conversation_id"),
        "callback_requests",
        ["conversation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_callback_requests_customer_id"),
        "callback_requests",
        ["customer_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_callback_requests_status"),
        "callback_requests",
        ["status"],
        unique=False,
    )


def downgrade() -> None:
    """Drop initial domain tables."""
    op.drop_index(op.f("ix_callback_requests_status"), table_name="callback_requests")
    op.drop_index(op.f("ix_callback_requests_customer_id"), table_name="callback_requests")
    op.drop_index(
        op.f("ix_callback_requests_conversation_id"),
        table_name="callback_requests",
    )
    op.drop_table("callback_requests")

    op.drop_index(op.f("ix_call_records_retell_call_id"), table_name="call_records")
    op.drop_index(op.f("ix_call_records_conversation_id"), table_name="call_records")
    op.drop_index(op.f("ix_call_records_call_status"), table_name="call_records")
    op.drop_table("call_records")

    op.drop_index(
        op.f("ix_eligibility_applications_eligibility_status"),
        table_name="eligibility_applications",
    )
    op.drop_index(
        op.f("ix_eligibility_applications_conversation_id"),
        table_name="eligibility_applications",
    )
    op.drop_table("eligibility_applications")

    op.drop_index(op.f("ix_conversations_status"), table_name="conversations")
    op.drop_index(op.f("ix_conversations_retell_call_id"), table_name="conversations")
    op.drop_index(op.f("ix_conversations_customer_id"), table_name="conversations")
    op.drop_table("conversations")

    op.drop_index(op.f("ix_customers_phone_number"), table_name="customers")
    op.drop_table("customers")
