"""Customer ORM model."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Enum as SqlEnum
from sqlalchemy import String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import IdentityVerificationStatus, Language
from app.database.base import Base
from app.models.base import TimestampMixin

if TYPE_CHECKING:
    from app.models.callback_request import CallbackRequest
    from app.models.conversation import Conversation


class Customer(TimestampMixin, Base):
    """Existing Aangan Capital customer contacted for LAP qualification."""

    __tablename__ = "customers"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    customer_name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone_number: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        unique=True,
        index=True,
    )
    preferred_language: Mapped[Language] = mapped_column(
        SqlEnum(
            Language,
            name="language_enum",
            native_enum=False,
            values_callable=lambda enum_cls: [e.value for e in enum_cls],
        ),
        nullable=False,
        default=Language.ENGLISH,
    )
    identity_verification_status: Mapped[IdentityVerificationStatus] = mapped_column(
        SqlEnum(
            IdentityVerificationStatus,
            name="identity_verification_status_enum",
            native_enum=False,
        ),
        nullable=False,
        default=IdentityVerificationStatus.PENDING,
    )

    conversations: Mapped[list[Conversation]] = relationship(
        back_populates="customer",
        cascade="all, delete-orphan",
    )
    callback_requests: Mapped[list[CallbackRequest]] = relationship(
        back_populates="customer",
        cascade="all, delete-orphan",
    )
