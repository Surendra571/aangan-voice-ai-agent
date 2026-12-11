"""Conversation request and response schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.core.enums import ConversationStatus, Language


class ConversationCreate(BaseModel):
    """Payload to create a qualification conversation session."""

    customer_id: UUID
    retell_call_id: str | None = Field(default=None, min_length=1, max_length=128)
    language: Language | None = None
    current_question: str | None = Field(default=None, max_length=100)


class ConversationResponse(BaseModel):
    """Conversation session representation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    customer_id: UUID
    retell_call_id: str | None
    status: ConversationStatus
    current_question: str | None
    language: Language
    started_at: datetime | None
    ended_at: datetime | None
    created_at: datetime
    updated_at: datetime
