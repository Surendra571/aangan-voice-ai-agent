"""Eligibility application response schemas."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.core.enums import (
    EligibilityStatus,
    IncomeMode,
    Occupation,
    Ownership,
    PropertyType,
)


class EligibilityApplicationResponse(BaseModel):
    """Structured LAP eligibility application state."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    conversation_id: UUID
    property_type: PropertyType
    ownership_status: Ownership
    original_documents_available: bool | None
    requested_loan_amount: Decimal | None
    occupation: Occupation
    income_mode: IncomeMode
    estimated_market_value: Decimal | None
    requested_tenure_years: int | None
    eligibility_status: EligibilityStatus
    disqualification_reason: str | None
    created_at: datetime
    updated_at: datetime
