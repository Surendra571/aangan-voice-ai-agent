"""Conversation state manager with PostgreSQL persistence and safe resumption."""

from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy.orm import Session

from app.conversation.field_extractor import ExtractionResult, FieldConfidence
from app.core.context import get_correlation_id
from app.core.enums import (
    ConversationStatus,
    EligibilityStatus,
    IncomeMode,
    Occupation,
    Ownership,
    PropertyType,
)
from app.core.exceptions import ConflictError, ResourceNotFoundError
from app.eligibility.eligibility_engine import REQUIRED_FIELDS, EligibilityInput
from app.models.audit_event import AuditEvent
from app.models.conversation import Conversation
from app.models.eligibility import EligibilityApplication

TERMINAL_ELIGIBILITY_STATUSES = frozenset(
    {
        EligibilityStatus.QUALIFIED,
        EligibilityStatus.DISQUALIFIED,
        EligibilityStatus.LOAN_TRANSFER,
    }
)

# Seven conversational checklist questions mapping to eight stored fields
CONVERSATION_CHECKLIST: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("property_type", ("property_type",)),
    ("ownership_status", ("ownership_status",)),
    ("original_documents_available", ("original_documents_available",)),
    ("requested_loan_amount", ("requested_loan_amount",)),
    ("occupation_and_income_mode", ("occupation", "income_mode")),
    ("estimated_market_value", ("estimated_market_value",)),
    ("requested_tenure_years", ("requested_tenure_years",)),
)


@dataclass
class ConversationSnapshot:
    """In-memory view of the persisted conversation and eligibility state."""

    conversation_id: UUID
    customer_id: UUID
    status: ConversationStatus
    current_question: str | None
    field_states: dict[str, FieldConfidence]
    loan_transfer_detected: bool
    awaiting_loan_cap_confirmation: bool
    loan_cap_accepted: bool | None
    awaiting_callback_time: bool
    busy_detected: bool


class ConversationStateManager:
    """Tracks collected/unclear/missing answers, supports corrections, and persists to DB."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def load(self, conversation_id: UUID) -> tuple[Conversation, EligibilityApplication]:
        """Load conversation and its eligibility application from PostgreSQL."""
        conversation = self._db.get(Conversation, conversation_id)
        if conversation is None:
            raise ResourceNotFoundError(f"Conversation {conversation_id} not found.")
        eligibility = conversation.eligibility_application
        if eligibility is None:
            eligibility = EligibilityApplication(conversation_id=conversation.id)
            self._db.add(eligibility)
            self._db.flush()
        return conversation, eligibility

    def resume(self, conversation_id: UUID) -> ConversationSnapshot:
        """Resume an interrupted or active conversation safely from persisted state."""
        conversation, eligibility = self.load(conversation_id)
        if eligibility.eligibility_status in TERMINAL_ELIGIBILITY_STATUSES:
            raise ConflictError(
                f"Cannot resume conversation with terminal decision {eligibility.eligibility_status.value}."
            )
        was_interrupted = conversation.status == ConversationStatus.INTERRUPTED
        if conversation.status in {
            ConversationStatus.CREATED,
            ConversationStatus.INTERRUPTED,
        }:
            conversation.status = ConversationStatus.ACTIVE
            if conversation.started_at is None:
                conversation.started_at = datetime.now(UTC)

        meta = self._ensure_metadata(conversation, eligibility)
        next_q = self.get_next_question(meta)
        conversation.current_question = next_q
        if was_interrupted:
            self._record_audit(
                conversation.id,
                event_type="CONVERSATION_RECOVERED",
                actor="state_manager",
                details={"resumed_at_question": next_q},
            )
        self._db.commit()
        self._db.refresh(conversation)
        return self._to_snapshot(conversation, meta)

    def apply_extraction(
        self,
        conversation_id: UUID,
        extraction: ExtractionResult,
        *,
        actor: str = "state_manager",
    ) -> ConversationSnapshot:
        """Apply extracted fields, corrections, and flags to DB and advance state."""
        conversation, eligibility = self.load(conversation_id)
        if eligibility.eligibility_status in TERMINAL_ELIGIBILITY_STATUSES:
            raise ConflictError(
                f"Cannot modify answers after terminal decision {eligibility.eligibility_status.value}."
            )
        if conversation.status == ConversationStatus.CREATED:
            conversation.status = ConversationStatus.ACTIVE
            if conversation.started_at is None:
                conversation.started_at = datetime.now(UTC)

        meta = self._ensure_metadata(conversation, eligibility)
        field_states: dict[str, str] = meta["field_states"]

        if extraction.loan_transfer_detected:
            meta["loan_transfer_detected"] = True

        if extraction.busy_detected:
            meta["busy_detected"] = True
            meta["awaiting_callback_time"] = True

        # Handle ₹75 lakh cap consent if we were awaiting it
        if meta.get("awaiting_loan_cap_confirmation") and extraction.yes_no_answer is not None:
            meta["loan_cap_accepted"] = extraction.yes_no_answer
            meta["awaiting_loan_cap_confirmation"] = False
            if extraction.yes_no_answer is True:
                old_amt = eligibility.requested_loan_amount
                eligibility.requested_loan_amount = Decimal(7500000)
                field_states["requested_loan_amount"] = FieldConfidence.CONFIRMED.value
                self._record_audit(
                    conversation.id,
                    event_type="ANSWER_CORRECTED",
                    actor=actor,
                    details={
                        "field": "requested_loan_amount",
                        "old_value": str(old_amt) if old_amt is not None else None,
                        "new_value": "7500000",
                        "reason": "loan_cap_accepted",
                    },
                )

        # Apply all extracted fields (supports multi-field, out-of-order, and corrections)
        for field_name, extracted in extraction.fields.items():
            if field_name not in REQUIRED_FIELDS:
                continue
            if extracted.confidence == FieldConfidence.CONFIRMED:
                old_value = getattr(eligibility, field_name)
                was_confirmed = field_states.get(field_name) == FieldConfidence.CONFIRMED.value
                self._assign_field(eligibility, field_name, extracted.value)
                field_states[field_name] = FieldConfidence.CONFIRMED.value
                if old_value != extracted.value:
                    self._record_audit(
                        conversation.id,
                        event_type="ANSWER_CORRECTED" if was_confirmed else "ANSWER_UPDATED",
                        actor=actor,
                        details={
                            "field": field_name,
                            "old_value": str(old_value) if old_value is not None else None,
                            "new_value": str(extracted.value),
                        },
                    )
                # Reset cap consent if customer corrected requested_loan_amount
                if field_name == "requested_loan_amount":
                    meta["loan_cap_accepted"] = None
                    meta["awaiting_loan_cap_confirmation"] = False
            elif extracted.confidence == FieldConfidence.UNCLEAR:
                # Never overwrite an already confirmed answer with an uncertain one
                if field_states.get(field_name) != FieldConfidence.CONFIRMED.value:
                    field_states[field_name] = FieldConfidence.UNCLEAR.value

        next_q = self.get_next_question(meta)
        conversation.current_question = next_q
        conversation.state_metadata = dict(meta)

        self._db.commit()
        self._db.refresh(conversation)
        self._db.refresh(eligibility)
        return self._to_snapshot(conversation, meta)

    def set_awaiting_loan_cap_confirmation(
        self, conversation_id: UUID, awaiting: bool = True
    ) -> None:
        """Persist whether the conversation is awaiting ₹75 lakh cap confirmation."""
        conversation, eligibility = self.load(conversation_id)
        meta = self._ensure_metadata(conversation, eligibility)
        meta["awaiting_loan_cap_confirmation"] = awaiting
        conversation.state_metadata = dict(meta)
        self._db.commit()

    def mark_interrupted(self, conversation_id: UUID) -> None:
        """Mark conversation as INTERRUPTED so it can be resumed safely later."""
        conversation, _ = self.load(conversation_id)
        conversation.status = ConversationStatus.INTERRUPTED
        self._record_audit(
            conversation.id,
            event_type="CONVERSATION_INTERRUPTED",
            actor="state_manager",
            details={"current_question": conversation.current_question},
        )
        self._db.commit()

    def _record_audit(
        self,
        conversation_id: UUID,
        *,
        event_type: str,
        actor: str,
        details: dict,
    ) -> None:
        self._db.add(
            AuditEvent(
                conversation_id=conversation_id,
                event_type=event_type,
                actor=actor,
                correlation_id=get_correlation_id(),
                details=details,
            )
        )

    def build_eligibility_input(
        self, conversation_id: UUID
    ) -> EligibilityInput:
        """Build a typed EligibilityInput from persisted DB models and field states."""
        conversation, eligibility = self.load(conversation_id)
        meta = self._ensure_metadata(conversation, eligibility)
        field_states = meta["field_states"]

        unclear = frozenset(
            name
            for name in REQUIRED_FIELDS
            if field_states.get(name) == FieldConfidence.UNCLEAR.value
        )
        identity_verified = (
            conversation.customer.identity_verification_status.value == "VERIFIED"
        )

        return EligibilityInput(
            property_type=eligibility.property_type,
            ownership_status=eligibility.ownership_status,
            original_documents_available=eligibility.original_documents_available,
            requested_loan_amount=eligibility.requested_loan_amount,
            occupation=eligibility.occupation,
            income_mode=eligibility.income_mode,
            estimated_market_value=eligibility.estimated_market_value,
            requested_tenure_years=eligibility.requested_tenure_years,
            loan_transfer_detected=bool(meta.get("loan_transfer_detected", False)),
            loan_cap_accepted=meta.get("loan_cap_accepted"),
            identity_verified=identity_verified,
            unclear_fields=unclear,
        )

    @staticmethod
    def get_next_question(meta: dict) -> str | None:
        """Return the next unanswered or unclear question from the 7-question checklist."""
        field_states: dict[str, str] = meta.get("field_states", {})
        for question_key, mapped_fields in CONVERSATION_CHECKLIST:
            for field_name in mapped_fields:
                if field_states.get(field_name) != FieldConfidence.CONFIRMED.value:
                    return question_key
        return None

    @staticmethod
    def _ensure_metadata(
        conversation: Conversation, eligibility: EligibilityApplication
    ) -> dict:
        raw = dict(conversation.state_metadata or {})
        field_states: dict[str, str] = dict(raw.get("field_states") or {})

        # Backfill from EligibilityApplication columns if not yet recorded
        inferred = {
            "property_type": eligibility.property_type != PropertyType.UNKNOWN,
            "ownership_status": eligibility.ownership_status != Ownership.UNKNOWN,
            "original_documents_available": (
                eligibility.original_documents_available is not None
            ),
            "requested_loan_amount": eligibility.requested_loan_amount is not None,
            "occupation": eligibility.occupation != Occupation.UNKNOWN,
            "income_mode": eligibility.income_mode != IncomeMode.UNKNOWN,
            "estimated_market_value": eligibility.estimated_market_value is not None,
            "requested_tenure_years": eligibility.requested_tenure_years is not None,
        }
        for name in REQUIRED_FIELDS:
            if name not in field_states:
                field_states[name] = (
                    FieldConfidence.CONFIRMED.value
                    if inferred[name]
                    else FieldConfidence.MISSING.value
                )

        raw["field_states"] = field_states
        raw.setdefault("loan_transfer_detected", False)
        raw.setdefault("awaiting_loan_cap_confirmation", False)
        raw.setdefault("loan_cap_accepted", None)
        raw.setdefault("awaiting_callback_time", False)
        raw.setdefault("busy_detected", False)
        return raw

    @staticmethod
    def _assign_field(
        eligibility: EligibilityApplication, field_name: str, value: object
    ) -> None:
        setattr(eligibility, field_name, value)

    @staticmethod
    def _to_snapshot(conversation: Conversation, meta: dict) -> ConversationSnapshot:
        return ConversationSnapshot(
            conversation_id=conversation.id,
            customer_id=conversation.customer_id,
            status=conversation.status,
            current_question=conversation.current_question,
            field_states={
                k: FieldConfidence(v) for k, v in meta["field_states"].items()
            },
            loan_transfer_detected=bool(meta.get("loan_transfer_detected", False)),
            awaiting_loan_cap_confirmation=bool(
                meta.get("awaiting_loan_cap_confirmation", False)
            ),
            loan_cap_accepted=meta.get("loan_cap_accepted"),
            awaiting_callback_time=bool(meta.get("awaiting_callback_time", False)),
            busy_detected=bool(meta.get("busy_detected", False)),
        )
