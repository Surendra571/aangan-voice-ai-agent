"""Conversation and eligibility lookup service layer."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import ConversationStatus, EligibilityStatus
from app.core.exceptions import ConflictError, ResourceNotFoundError
from app.core.logging import get_logger
from app.models.conversation import Conversation
from app.models.customer import Customer
from app.models.eligibility import EligibilityApplication
from app.schemas.conversation import ConversationCreate

logger = get_logger(__name__)


class ConversationService:
    """Manages qualification conversation sessions and linked eligibility state."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def create_conversation(self, payload: ConversationCreate) -> Conversation:
        """Create a conversation for an existing customer and initialize its eligibility record."""
        customer = self._db.get(Customer, payload.customer_id)
        if customer is None:
            raise ResourceNotFoundError(f"Customer {payload.customer_id} not found.")

        if payload.retell_call_id is not None:
            existing = self._db.scalar(
                select(Conversation).where(
                    Conversation.retell_call_id == payload.retell_call_id
                )
            )
            if existing is not None:
                raise ConflictError(
                    "A conversation with this retell_call_id already exists."
                )

        conversation = Conversation(
            customer_id=customer.id,
            retell_call_id=payload.retell_call_id,
            status=ConversationStatus.CREATED,
            current_question=payload.current_question,
            language=payload.language or customer.preferred_language,
            started_at=datetime.now(UTC),
        )
        eligibility = EligibilityApplication(
            conversation=conversation,
            eligibility_status=EligibilityStatus.IN_PROGRESS,
        )

        self._db.add(conversation)
        self._db.add(eligibility)
        self._db.commit()
        self._db.refresh(conversation)

        logger.info(
            "conversation.created",
            conversation_id=str(conversation.id),
            customer_id=str(customer.id),
            language=conversation.language.value,
        )
        return conversation

    def get_conversation(self, conversation_id: UUID) -> Conversation:
        """Fetch a conversation by ID or raise ResourceNotFoundError."""
        conversation = self._db.get(Conversation, conversation_id)
        if conversation is None:
            raise ResourceNotFoundError(f"Conversation {conversation_id} not found.")
        return conversation

    def get_eligibility_for_conversation(
        self, conversation_id: UUID
    ) -> EligibilityApplication:
        """Fetch the EligibilityApplication for a conversation."""
        self.get_conversation(conversation_id)
        eligibility = self._db.scalar(
            select(EligibilityApplication).where(
                EligibilityApplication.conversation_id == conversation_id
            )
        )
        if eligibility is None:
            raise ResourceNotFoundError(
                f"Eligibility application for conversation {conversation_id} not found."
            )
        return eligibility
