"""Callback request schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.core.enums import CallbackStatus


class CallbackRequestResponse(BaseModel):
    """Callback referral record."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    customer_id: UUID
    conversation_id: UUID
    callback_type: str
    preferred_callback_time: datetime | None
    status: CallbackStatus
    notes: str | None
    created_at: datetime


class CallbackStatusUpdate(BaseModel):
    """Update callback status."""

    status: CallbackStatus
    notes: str | None = None
