"""Conversation ORM model."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import JSON, DateTime, ForeignKey, String, Uuid
from sqlalchemy import Enum as SqlEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import ConversationStatus, Language
from app.database.base import Base
from app.models.base import TimestampMixin

if TYPE_CHECKING:
    from app.models.call_record import CallRecord
    from app.models.callback_request import CallbackRequest
    from app.models.customer import Customer
    from app.models.eligibility import EligibilityApplication


class Conversation(TimestampMixin, Base):
    """Voice qualification conversation session with a customer."""

    __tablename__ = "conversations"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("customers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    retell_call_id: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        unique=True,
        index=True,
    )
    status: Mapped[ConversationStatus] = mapped_column(
        SqlEnum(ConversationStatus, name="conversation_status_enum", native_enum=False),
        nullable=False,
        default=ConversationStatus.CREATED,
        index=True,
    )
    current_question: Mapped[str | None] = mapped_column(String(100), nullable=True)
    language: Mapped[Language] = mapped_column(
        SqlEnum(
            Language,
            name="language_enum",
            native_enum=False,
            values_callable=lambda enum_cls: [e.value for e in enum_cls],
        ),
        nullable=False,
        default=Language.ENGLISH,
    )
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    state_metadata: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
    )

    customer: Mapped[Customer] = relationship(back_populates="conversations")
    eligibility_application: Mapped[EligibilityApplication | None] = relationship(
        back_populates="conversation",
        uselist=False,
        cascade="all, delete-orphan",
    )
    call_records: Mapped[list[CallRecord]] = relationship(
        back_populates="conversation",
        cascade="all, delete-orphan",
    )
    callback_requests: Mapped[list[CallbackRequest]] = relationship(
        back_populates="conversation",
        cascade="all, delete-orphan",
    )
