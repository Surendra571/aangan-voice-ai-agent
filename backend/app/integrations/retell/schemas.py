"""Pydantic schemas for Retell AI outbound calls, webhooks, and custom functions."""

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.core.enums import (
    IncomeMode,
    Language,
    Occupation,
    Ownership,
    PropertyType,
)


class OutboundCallRequest(BaseModel):
    """Request to initiate an outbound Retell AI qualification call."""

    customer_id: UUID
    language: Language | None = None
    authorized: bool = True
    scenario_id: str | None = Field(default=None, max_length=64)


class OutboundCallResponse(BaseModel):
    """Result of an initiated outbound Retell AI call."""

    conversation_id: UUID
    call_record_id: UUID
    customer_id: UUID
    retell_call_id: str
    call_status: str
    language: Language


class RetellCustomFunctionRequest(BaseModel):
    """Standard Retell custom function invocation payload."""

    name: str | None = None
    call_id: str | None = None
    args: dict[str, Any] = Field(default_factory=dict)


class VerifyCustomerArgs(BaseModel):
    customer_id: UUID | None = None
    conversation_id: UUID | None = None
    verified: bool


class ConversationIdArgs(BaseModel):
    conversation_id: UUID


class UpdateEligibilityAnswerArgs(BaseModel):
    conversation_id: UUID
    utterance: str | None = None
    property_type: PropertyType | None = None
    ownership_status: Ownership | None = None
    original_documents_available: bool | None = None
    requested_loan_amount: Decimal | None = Field(default=None, gt=0)
    occupation: Occupation | None = None
    income_mode: IncomeMode | None = None
    estimated_market_value: Decimal | None = Field(default=None, gt=0)
    requested_tenure_years: int | None = Field(default=None, ge=0, le=50)
    loan_cap_accepted: bool | None = None


class CreateCallbackArgs(BaseModel):
    conversation_id: UUID
    preferred_callback_time: datetime | None = None
    notes: str | None = Field(default=None, max_length=500)
    callback_type: str = Field(default="CUSTOMER_REQUESTED_CALLBACK", max_length=64)


class LoanTransferArgs(BaseModel):
    conversation_id: UUID
    notes: str | None = Field(default=None, max_length=500)


class RetellCallPayload(BaseModel):
    """Subset of Retell call object delivered in webhook events."""

    call_id: str
    call_status: str | None = None
    start_timestamp: int | None = None
    end_timestamp: int | None = None
    duration_ms: int | None = None
    transcript: str | None = None
    recording_url: str | None = None
    call_analysis: dict[str, Any] | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class RetellWebhookEvent(BaseModel):
    """Retell webhook event envelope."""

    event: Literal[
        "call_started",
        "call_ended",
        "call_analyzed",
        "transcript_updated",
    ]
    call: RetellCallPayload
