"""Customer request and response schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.enums import IdentityVerificationStatus, Language
from app.core.security import mask_phone_number, normalize_phone_number


class CustomerCreate(BaseModel):
    """Payload to register an existing customer for qualification outreach."""

    customer_name: str = Field(min_length=2, max_length=120)
    phone_number: str = Field(min_length=10, max_length=20)
    preferred_language: Language = Language.ENGLISH
    identity_verification_status: IdentityVerificationStatus = (
        IdentityVerificationStatus.PENDING
    )

    @field_validator("customer_name")
    @classmethod
    def strip_customer_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Customer name must be at least 2 characters.")
        return cleaned

    @field_validator("phone_number")
    @classmethod
    def validate_phone_number(cls, value: str) -> str:
        return normalize_phone_number(value)


class CustomerResponse(BaseModel):
    """Customer representation with masked phone number for PII protection."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    customer_name: str
    phone_number_masked: str = ""
    preferred_language: Language
    identity_verification_status: IdentityVerificationStatus
    created_at: datetime
    updated_at: datetime

    @model_validator(mode="before")
    @classmethod
    def mask_phone_from_orm(cls, data: object) -> object:
        if hasattr(data, "phone_number"):
            return {
                "id": data.id,
                "customer_name": data.customer_name,
                "phone_number_masked": mask_phone_number(data.phone_number),
                "preferred_language": data.preferred_language,
                "identity_verification_status": data.identity_verification_status,
                "created_at": data.created_at,
                "updated_at": data.updated_at,
            }
        return data
