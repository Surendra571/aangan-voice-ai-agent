"""Call record response schemas with transcript and recording privacy controls."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, model_validator

from app.core.enums import CallStatus


class CallRecordResponse(BaseModel):
    """Public call metadata and summary (transcripts and recording URLs withheld)."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    conversation_id: UUID
    retell_call_id: str | None
    call_status: CallStatus
    call_duration: int | None
    has_transcript: bool = False
    has_recording: bool = False
    call_summary: str | None
    created_at: datetime

    @model_validator(mode="before")
    @classmethod
    def redact_sensitive_media(cls, data: object) -> object:
        if hasattr(data, "recording_url"):
            return {
                "id": data.id,
                "conversation_id": data.conversation_id,
                "retell_call_id": data.retell_call_id,
                "call_status": data.call_status,
                "call_duration": data.call_duration,
                "has_transcript": bool(data.transcript),
                "has_recording": bool(data.recording_url),
                "call_summary": data.call_summary,
                "created_at": data.created_at,
            }
        return data


class CallMediaAccessResponse(BaseModel):
    """Authorized-only response containing call transcript and recording URL."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    conversation_id: UUID
    transcript: str | None
    recording_url: str | None
    call_summary: str | None
