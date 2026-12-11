"""EligibilityApplication ORM model."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, Text, Uuid
from sqlalchemy import Enum as SqlEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import (
    EligibilityStatus,
    IncomeMode,
    Occupation,
    Ownership,
    PropertyType,
)
from app.database.base import Base
from app.models.base import TimestampMixin

if TYPE_CHECKING:
    from app.models.conversation import Conversation


class EligibilityApplication(TimestampMixin, Base):
    """Structured LAP eligibility application linked to a conversation."""

    __tablename__ = "eligibility_applications"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    property_type: Mapped[PropertyType] = mapped_column(
        SqlEnum(PropertyType, name="property_type_enum", native_enum=False),
        nullable=False,
        default=PropertyType.UNKNOWN,
    )
    ownership_status: Mapped[Ownership] = mapped_column(
        SqlEnum(Ownership, name="ownership_enum", native_enum=False),
        nullable=False,
        default=Ownership.UNKNOWN,
    )
    original_documents_available: Mapped[bool | None] = mapped_column(
        Boolean,
        nullable=True,
    )
    requested_loan_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(14, 2),
        nullable=True,
    )
    occupation: Mapped[Occupation] = mapped_column(
        SqlEnum(Occupation, name="occupation_enum", native_enum=False),
        nullable=False,
        default=Occupation.UNKNOWN,
    )
    income_mode: Mapped[IncomeMode] = mapped_column(
        SqlEnum(IncomeMode, name="income_mode_enum", native_enum=False),
        nullable=False,
        default=IncomeMode.UNKNOWN,
    )
    estimated_market_value: Mapped[Decimal | None] = mapped_column(
        Numeric(14, 2),
        nullable=True,
    )
    requested_tenure_years: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )
    eligibility_status: Mapped[EligibilityStatus] = mapped_column(
        SqlEnum(EligibilityStatus, name="eligibility_status_enum", native_enum=False),
        nullable=False,
        default=EligibilityStatus.IN_PROGRESS,
        index=True,
    )
    disqualification_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    decision_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    conversation: Mapped[Conversation] = relationship(
        back_populates="eligibility_application"
    )
