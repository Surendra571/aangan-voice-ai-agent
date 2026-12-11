"""SubmissionExport ORM model for tracking scenario recording/transcript exports."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base
from app.models.base import TimestampMixin


class SubmissionExport(TimestampMixin, Base):
    """Tracks export status, filenames, and outcomes for each Retell test call."""

    __tablename__ = "submission_exports"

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
    call_record_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("call_records.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    retell_call_id: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        unique=True,
        index=True,
    )
    scenario_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    expected_outcome: Mapped[str] = mapped_column(String(64), nullable=False)
    actual_outcome: Mapped[str | None] = mapped_column(String(64), nullable=True)
    call_language: Mapped[str] = mapped_column(String(16), nullable=False, default="en")
    call_completion_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="UNKNOWN"
    )
    recording_export_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="PENDING"
    )
    transcript_export_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="PENDING"
    )
    recording_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    transcript_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    recording_format: Mapped[str | None] = mapped_column(String(32), nullable=True)
    recording_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    exported_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
