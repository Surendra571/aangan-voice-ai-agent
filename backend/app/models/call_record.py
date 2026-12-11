"""CallRecord ORM model."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, Uuid, func
from sqlalchemy import Enum as SqlEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import CallStatus
from app.database.base import Base

if TYPE_CHECKING:
    from app.models.conversation import Conversation


class CallRecord(Base):
    """Telephony call metadata, transcript, recording URL, and summary."""

    __tablename__ = "call_records"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    retell_call_id: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
        index=True,
    )
    call_status: Mapped[CallStatus] = mapped_column(
        SqlEnum(CallStatus, name="call_status_enum", native_enum=False),
        nullable=False,
        default=CallStatus.INITIATED,
        index=True,
    )
    call_duration: Mapped[int | None] = mapped_column(Integer, nullable=True)
    transcript: Mapped[str | None] = mapped_column(Text, nullable=True)
    recording_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    call_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    conversation: Mapped[Conversation] = relationship(back_populates="call_records")
