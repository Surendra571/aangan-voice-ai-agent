"""Decision service coordinating extraction, state management, eligibility, and callbacks."""

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.orm import Session

from app.conversation.conversation_state import (
    TERMINAL_ELIGIBILITY_STATUSES,
    ConversationStateManager,
)
from app.conversation.field_extractor import FieldExtractor
from app.core.context import get_correlation_id
from app.core.enums import (
    CallbackStatus,
    ConversationStatus,
    EligibilityStatus,
    IdentityVerificationStatus,
)
from app.core.exceptions import ConflictError
from app.core.logging import get_logger
from app.eligibility.eligibility_engine import EligibilityEngine
from app.models.audit_event import AuditEvent
from app.models.callback_request import CallbackRequest

logger = get_logger(__name__)


@dataclass(frozen=True)
class DecisionOutcome:
    """Result of processing a customer utterance in a qualification conversation."""

    action: str
    eligibility_status: EligibilityStatus
    conversation_status: ConversationStatus
    next_question: str | None = None
    disqualification_reason: str | None = None
    needs_loan_cap_confirmation: bool = False
    identity_verification_pending: bool = False
    callback_created: bool = False
    should_end_call: bool = False
    response_message: str = ""


class DecisionService:
    """Orchestrates the deterministic LAP qualification decision priority pipeline."""

    def __init__(
        self,
        db: Session,
        *,
        extractor: FieldExtractor | None = None,
        state_manager: ConversationStateManager | None = None,
        engine: EligibilityEngine | None = None,
    ) -> None:
        self._db = db
        self._extractor = extractor or FieldExtractor()
        self._state_manager = state_manager or ConversationStateManager(db)
        self._engine = engine or EligibilityEngine()

    def process_utterance(
        self,
        conversation_id: UUID,
        utterance: str,
        *,
        preferred_callback_time: datetime | None = None,
    ) -> DecisionOutcome:
        """Process a customer utterance according to the critical decision priority."""
        conversation, eligibility = self._state_manager.load(conversation_id)
        if eligibility.eligibility_status in TERMINAL_ELIGIBILITY_STATUSES:
            raise ConflictError(
                f"Conversation already finalized with {eligibility.eligibility_status.value}."
            )
        meta = dict(conversation.state_metadata or {})

        # Handle follow-up callback time response if customer previously said they were busy
        if meta.get("awaiting_callback_time"):
            extraction_check = self._extractor.extract(utterance)
            if not extraction_check.loan_transfer_detected:
                return self._finalize_callback(
                    conversation_id=conversation_id,
                    notes=utterance.strip(),
                    preferred_callback_time=preferred_callback_time,
                )

        extraction = self._extractor.extract(
            utterance,
            current_question=conversation.current_question,
        )

        # Wrong customer / repeat request handling before advancing state
        if extraction.wrong_customer_detected:
            now = datetime.now(UTC)
            conversation.customer.identity_verification_status = (
                IdentityVerificationStatus.FAILED
            )
            conversation.status = ConversationStatus.COMPLETED
            conversation.ended_at = now
            self._db.commit()
            return DecisionOutcome(
                action="WRONG_CUSTOMER",
                eligibility_status=eligibility.eligibility_status,
                conversation_status=ConversationStatus.COMPLETED,
                should_end_call=True,
                response_message=(
                    "Apologies for the inconvenience. We will not proceed further. Have a good day."
                ),
            )

        if extraction.repeat_requested:
            return DecisionOutcome(
                action="REPEAT_QUESTION",
                eligibility_status=eligibility.eligibility_status,
                conversation_status=conversation.status,
                next_question=conversation.current_question,
                should_end_call=False,
                response_message=f"Sure, let me repeat: please share {conversation.current_question}.",
            )

        snapshot = self._state_manager.apply_extraction(conversation_id, extraction)

        # Priority 1: Loan transfer detection (works at any point)
        if snapshot.loan_transfer_detected:
            now = datetime.now(UTC)
            conversation, eligibility = self._state_manager.load(conversation_id)
            eligibility.eligibility_status = EligibilityStatus.LOAN_TRANSFER
            eligibility.decision_at = now
            conversation.status = ConversationStatus.COMPLETED
            conversation.ended_at = now

            callback = CallbackRequest(
                customer_id=conversation.customer_id,
                conversation_id=conversation.id,
                callback_type="LOAN_TRANSFER_SPECIALIST",
                status=CallbackStatus.PENDING,
                notes="Loan transfer / EMI reduction intent detected.",
            )
            self._db.add(callback)
            self._db.add(
                AuditEvent(
                    conversation_id=conversation.id,
                    event_type="DECISION_MADE",
                    actor="decision_service",
                    correlation_id=get_correlation_id(),
                    details={
                        "eligibility_status": EligibilityStatus.LOAN_TRANSFER.value,
                        "decision_at": now.isoformat(),
                    },
                )
            )
            self._db.commit()

            logger.info(
                "decision.loan_transfer_detected",
                conversation_id=str(conversation.id),
            )
            return DecisionOutcome(
                action="LOAN_TRANSFER_REFERRAL",
                eligibility_status=EligibilityStatus.LOAN_TRANSFER,
                conversation_status=ConversationStatus.COMPLETED,
                callback_created=True,
                should_end_call=True,
                response_message=(
                    "I understand you have an existing loan against this property. "
                    "I am connecting you with our loan transfer specialist who will reach out shortly."
                ),
            )

        # Callback / Busy handling
        if extraction.busy_detected:
            if preferred_callback_time is not None or extraction.callback_time_hint:
                return self._finalize_callback(
                    conversation_id=conversation_id,
                    notes=extraction.callback_time_hint or utterance.strip(),
                    preferred_callback_time=preferred_callback_time,
                )
            return DecisionOutcome(
                action="ASK_CALLBACK_TIME",
                eligibility_status=eligibility.eligibility_status,
                conversation_status=snapshot.status,
                next_question="preferred_callback_time",
                should_end_call=False,
                response_message=(
                    "No problem at all. When would be a convenient time for us to call you back?"
                ),
            )

        # Priority 2-5: Deterministic eligibility evaluation
        elig_input = self._state_manager.build_eligibility_input(conversation_id)
        result = self._engine.evaluate(elig_input)

        conversation, eligibility = self._state_manager.load(conversation_id)

        if result.status == EligibilityStatus.DISQUALIFIED:
            now = datetime.now(UTC)
            eligibility.eligibility_status = EligibilityStatus.DISQUALIFIED
            eligibility.disqualification_reason = result.disqualification_reason
            eligibility.decision_at = now
            conversation.status = ConversationStatus.COMPLETED
            conversation.ended_at = now
            self._db.add(
                AuditEvent(
                    conversation_id=conversation.id,
                    event_type="DECISION_MADE",
                    actor="decision_service",
                    correlation_id=get_correlation_id(),
                    details={
                        "eligibility_status": EligibilityStatus.DISQUALIFIED.value,
                        "disqualification_reason": result.disqualification_reason,
                        "decision_at": now.isoformat(),
                    },
                )
            )
            self._db.commit()

            logger.info(
                "decision.disqualified",
                conversation_id=str(conversation.id),
                reason=result.disqualification_reason,
            )
            return DecisionOutcome(
                action="DISQUALIFIED",
                eligibility_status=EligibilityStatus.DISQUALIFIED,
                conversation_status=ConversationStatus.COMPLETED,
                disqualification_reason=result.disqualification_reason,
                should_end_call=True,
                response_message=(
                    "Thank you for your time. Unfortunately, this application does not meet "
                    "our current Loan Against Property criteria."
                ),
            )

        if result.needs_loan_cap_confirmation:
            self._state_manager.set_awaiting_loan_cap_confirmation(conversation_id, True)
            eligibility.eligibility_status = EligibilityStatus.IN_PROGRESS
            self._db.commit()
            return DecisionOutcome(
                action="CONFIRM_LOAN_CAP",
                eligibility_status=EligibilityStatus.IN_PROGRESS,
                conversation_status=snapshot.status,
                next_question="requested_loan_amount_cap_consent",
                needs_loan_cap_confirmation=True,
                should_end_call=False,
                response_message=(
                    "Our current Loan Against Property offer is available up to ₹75 lakh. "
                    "Would you like to proceed with ₹75 lakh?"
                ),
            )

        if result.status == EligibilityStatus.QUALIFIED:
            now = datetime.now(UTC)
            if result.adjusted_loan_amount is not None:
                eligibility.requested_loan_amount = result.adjusted_loan_amount
            eligibility.eligibility_status = EligibilityStatus.QUALIFIED
            eligibility.decision_at = now
            conversation.status = ConversationStatus.COMPLETED
            conversation.ended_at = now

            callback = CallbackRequest(
                customer_id=conversation.customer_id,
                conversation_id=conversation.id,
                callback_type="SENIOR_LOAN_EXPERT",
                status=CallbackStatus.PENDING,
                notes="Customer verified and qualified for LAP offer.",
            )
            self._db.add(callback)
            self._db.add(
                AuditEvent(
                    conversation_id=conversation.id,
                    event_type="DECISION_MADE",
                    actor="decision_service",
                    correlation_id=get_correlation_id(),
                    details={
                        "eligibility_status": EligibilityStatus.QUALIFIED.value,
                        "decision_at": now.isoformat(),
                    },
                )
            )
            self._db.commit()

            logger.info(
                "decision.qualified_handoff",
                conversation_id=str(conversation.id),
            )
            return DecisionOutcome(
                action="QUALIFIED_HANDOFF",
                eligibility_status=EligibilityStatus.QUALIFIED,
                conversation_status=ConversationStatus.COMPLETED,
                callback_created=True,
                should_end_call=True,
                response_message=(
                    "Great news, you are eligible for our Loan Against Property offer. "
                    "A senior loan expert will contact you shortly."
                ),
            )

        # Missing / unclear / identity verification pending
        eligibility.eligibility_status = result.status
        self._db.commit()

        if result.identity_verification_pending:
            return DecisionOutcome(
                action="VERIFY_IDENTITY",
                eligibility_status=result.status,
                conversation_status=snapshot.status,
                identity_verification_pending=True,
                should_end_call=False,
                response_message=(
                    "Before we finalize your qualification, could you please confirm your identity?"
                ),
            )

        return DecisionOutcome(
            action="ASK_NEXT_QUESTION",
            eligibility_status=result.status,
            conversation_status=snapshot.status,
            next_question=snapshot.current_question,
            should_end_call=False,
            response_message=f"Please provide {snapshot.current_question}.",
        )

    def _finalize_callback(
        self,
        *,
        conversation_id: UUID,
        notes: str,
        preferred_callback_time: datetime | None,
    ) -> DecisionOutcome:
        conversation, eligibility = self._state_manager.load(conversation_id)
        if eligibility.eligibility_status in TERMINAL_ELIGIBILITY_STATUSES:
            raise ConflictError(
                f"Conversation already finalized with {eligibility.eligibility_status.value}."
            )
        meta = dict(conversation.state_metadata or {})
        meta["awaiting_callback_time"] = False
        conversation.state_metadata = meta
        conversation.status = ConversationStatus.COMPLETED
        conversation.ended_at = datetime.now(UTC)

        callback = CallbackRequest(
            customer_id=conversation.customer_id,
            conversation_id=conversation.id,
            callback_type="CUSTOMER_REQUESTED_CALLBACK",
            preferred_callback_time=preferred_callback_time,
            status=CallbackStatus.PENDING,
            notes=notes,
        )
        self._db.add(callback)
        self._db.commit()

        logger.info(
            "decision.callback_scheduled",
            conversation_id=str(conversation.id),
        )
        return DecisionOutcome(
            action="CALLBACK_SCHEDULED",
            eligibility_status=eligibility.eligibility_status,
            conversation_status=ConversationStatus.COMPLETED,
            callback_created=True,
            should_end_call=True,
            response_message=(
                "Thank you, we have noted your preferred callback time and will reach out then."
            ),
        )
