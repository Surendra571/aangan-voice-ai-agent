"""Retell AI custom function handlers with idempotency and terminal state guards."""

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.conversation.conversation_state import (
    TERMINAL_ELIGIBILITY_STATUSES,
    ConversationStateManager,
)
from app.conversation.field_extractor import (
    ExtractedField,
    ExtractionResult,
    FieldConfidence,
    FieldExtractor,
)
from app.core.context import get_correlation_id
from app.core.enums import (
    CallbackStatus,
    ConversationStatus,
    EligibilityStatus,
    IdentityVerificationStatus,
)
from app.core.exceptions import ConflictError, ResourceNotFoundError
from app.core.logging import get_logger
from app.eligibility.eligibility_engine import MAX_LOAN_AMOUNT, EligibilityEngine
from app.integrations.retell.schemas import (
    ConversationIdArgs,
    CreateCallbackArgs,
    LoanTransferArgs,
    UpdateEligibilityAnswerArgs,
    VerifyCustomerArgs,
)
from app.models.audit_event import AuditEvent
from app.models.callback_request import CallbackRequest
from app.models.customer import Customer

logger = get_logger(__name__)


class RetellFunctionHandler:
    """Executes Retell custom function calls safely and idempotently."""

    def __init__(self, db: Session) -> None:
        self._db = db
        self._state = ConversationStateManager(db)
        self._extractor = FieldExtractor()
        self._engine = EligibilityEngine()

    def dispatch(self, function_name: str, args: dict[str, Any]) -> dict[str, Any]:
        """Route a named Retell custom function invocation."""
        handlers = {
            "verify_customer": self.verify_customer,
            "get_conversation_state": self.get_conversation_state,
            "update_eligibility_answer": self.update_eligibility_answer,
            "get_next_question": self.get_next_question,
            "evaluate_eligibility": self.evaluate_eligibility,
            "create_callback_request": self.create_callback_request,
            "create_loan_transfer_referral": self.create_loan_transfer_referral,
            "complete_qualification": self.complete_qualification,
        }
        handler = handlers.get(function_name)
        if handler is None:
            raise ResourceNotFoundError(f"Unknown Retell function: {function_name}")
        return handler(args)

    def verify_customer(self, raw_args: dict[str, Any]) -> dict[str, Any]:
        """Update customer identity verification status."""
        args = VerifyCustomerArgs.model_validate(raw_args)
        customer: Customer | None = None
        if args.conversation_id is not None:
            conv, _ = self._state.load(args.conversation_id)
            customer = conv.customer
        elif args.customer_id is not None:
            customer = self._db.get(Customer, args.customer_id)

        if customer is None:
            raise ResourceNotFoundError("Customer or conversation not found for verification.")

        customer.identity_verification_status = (
            IdentityVerificationStatus.VERIFIED
            if args.verified
            else IdentityVerificationStatus.FAILED
        )
        self._db.commit()
        logger.info(
            "retell.verify_customer",
            customer_id=str(customer.id),
            status=customer.identity_verification_status.value,
        )
        return {
            "customer_id": str(customer.id),
            "identity_verification_status": customer.identity_verification_status.value,
            "verified": args.verified,
        }

    def get_conversation_state(self, raw_args: dict[str, Any]) -> dict[str, Any]:
        """Return current conversation state, field statuses, and next question."""
        args = ConversationIdArgs.model_validate(raw_args)
        conv, elig = self._state.load(args.conversation_id)
        meta = self._state._ensure_metadata(conv, elig)
        return {
            "conversation_id": str(conv.id),
            "status": conv.status.value,
            "language": conv.language.value,
            "identity_verification_status": conv.customer.identity_verification_status.value,
            "current_question": self._state.get_next_question(meta),
            "eligibility_status": elig.eligibility_status.value,
            "field_states": meta["field_states"],
            "loan_transfer_detected": bool(meta.get("loan_transfer_detected", False)),
        }

    def update_eligibility_answer(self, raw_args: dict[str, Any]) -> dict[str, Any]:
        """Record or correct eligibility fields (blocked once terminal decision is reached)."""
        args = UpdateEligibilityAnswerArgs.model_validate(raw_args)
        conv, _ = self._state.load(args.conversation_id)

        if args.utterance:
            extraction = self._extractor.extract(
                args.utterance,
                current_question=conv.current_question,
            )
            snapshot = self._state.apply_extraction(
                args.conversation_id, extraction, actor="retell_function"
            )
        else:
            explicit_fields: dict[str, ExtractedField] = {}
            for field_name in (
                "property_type",
                "ownership_status",
                "original_documents_available",
                "requested_loan_amount",
                "occupation",
                "income_mode",
                "estimated_market_value",
                "requested_tenure_years",
            ):
                val = getattr(args, field_name)
                if val is not None:
                    explicit_fields[field_name] = ExtractedField(
                        value=val,
                        confidence=FieldConfidence.CONFIRMED,
                    )
            extraction = ExtractionResult(
                fields=explicit_fields,
                yes_no_answer=args.loan_cap_accepted,
            )
            snapshot = self._state.apply_extraction(
                args.conversation_id, extraction, actor="retell_function"
            )

        return {
            "conversation_id": str(snapshot.conversation_id),
            "current_question": snapshot.current_question,
            "field_states": {k: v.value for k, v in snapshot.field_states.items()},
            "loan_transfer_detected": snapshot.loan_transfer_detected,
        }

    def get_next_question(self, raw_args: dict[str, Any]) -> dict[str, Any]:
        """Return the next unanswered or unclear question in the 7-question checklist."""
        args = ConversationIdArgs.model_validate(raw_args)
        conv, elig = self._state.load(args.conversation_id)
        meta = self._state._ensure_metadata(conv, elig)
        next_q = self._state.get_next_question(meta)
        return {
            "conversation_id": str(conv.id),
            "next_question": next_q,
            "all_questions_answered": next_q is None,
        }

    def evaluate_eligibility(self, raw_args: dict[str, Any]) -> dict[str, Any]:
        """Run deterministic eligibility engine; never overwrites an existing terminal decision."""
        args = ConversationIdArgs.model_validate(raw_args)
        conv, elig = self._state.load(args.conversation_id)

        if elig.eligibility_status in TERMINAL_ELIGIBILITY_STATUSES:
            return {
                "conversation_id": str(conv.id),
                "eligibility_status": elig.eligibility_status.value,
                "disqualification_reason": elig.disqualification_reason,
                "needs_loan_cap_confirmation": False,
                "max_loan_amount": int(MAX_LOAN_AMOUNT),
                "missing_fields": [],
                "identity_verification_pending": False,
                "finalized": True,
            }

        elig_input = self._state.build_eligibility_input(args.conversation_id)
        result = self._engine.evaluate(elig_input)

        elig.eligibility_status = result.status
        elig.disqualification_reason = result.disqualification_reason
        if result.needs_loan_cap_confirmation:
            self._state.set_awaiting_loan_cap_confirmation(args.conversation_id, True)
        if result.adjusted_loan_amount is not None:
            elig.requested_loan_amount = result.adjusted_loan_amount

        if result.status in TERMINAL_ELIGIBILITY_STATUSES:
            now = datetime.now(UTC)
            elig.decision_at = now
            self._db.add(
                AuditEvent(
                    conversation_id=conv.id,
                    event_type="DECISION_MADE",
                    actor="retell_function",
                    correlation_id=get_correlation_id(),
                    details={
                        "eligibility_status": result.status.value,
                        "disqualification_reason": result.disqualification_reason,
                        "decision_at": now.isoformat(),
                    },
                )
            )
        self._db.commit()

        return {
            "conversation_id": str(conv.id),
            "eligibility_status": result.status.value,
            "disqualification_reason": result.disqualification_reason,
            "needs_loan_cap_confirmation": result.needs_loan_cap_confirmation,
            "max_loan_amount": int(MAX_LOAN_AMOUNT),
            "missing_fields": result.missing_fields,
            "identity_verification_pending": result.identity_verification_pending,
        }

    def create_callback_request(self, raw_args: dict[str, Any]) -> dict[str, Any]:
        """Idempotently save a customer callback request and mark conversation completed."""
        args = CreateCallbackArgs.model_validate(raw_args)
        conv, _ = self._state.load(args.conversation_id)

        existing = self._db.scalar(
            select(CallbackRequest).where(
                CallbackRequest.conversation_id == conv.id,
                CallbackRequest.callback_type == args.callback_type,
            )
        )
        if existing is not None:
            return {
                "callback_request_id": str(existing.id),
                "status": existing.status.value,
                "callback_type": existing.callback_type,
                "idempotent_replay": True,
            }

        callback = CallbackRequest(
            customer_id=conv.customer_id,
            conversation_id=conv.id,
            callback_type=args.callback_type,
            preferred_callback_time=args.preferred_callback_time,
            status=CallbackStatus.PENDING,
            notes=args.notes,
        )
        conv.status = ConversationStatus.COMPLETED
        if conv.ended_at is None:
            conv.ended_at = datetime.now(UTC)
        self._db.add(callback)
        self._db.commit()
        self._db.refresh(callback)

        return {
            "callback_request_id": str(callback.id),
            "status": callback.status.value,
            "callback_type": callback.callback_type,
        }

    def create_loan_transfer_referral(self, raw_args: dict[str, Any]) -> dict[str, Any]:
        """Idempotently mark LOAN_TRANSFER and create a specialist referral."""
        args = LoanTransferArgs.model_validate(raw_args)
        conv, elig = self._state.load(args.conversation_id)

        if elig.eligibility_status in {
            EligibilityStatus.DISQUALIFIED,
            EligibilityStatus.QUALIFIED,
        }:
            raise ConflictError(
                f"Cannot mark LOAN_TRANSFER; conversation already finalized as {elig.eligibility_status.value}."
            )

        existing = self._db.scalar(
            select(CallbackRequest).where(
                CallbackRequest.conversation_id == conv.id,
                CallbackRequest.callback_type == "LOAN_TRANSFER_SPECIALIST",
            )
        )
        if existing is not None and elig.eligibility_status == EligibilityStatus.LOAN_TRANSFER:
            return {
                "conversation_id": str(conv.id),
                "eligibility_status": EligibilityStatus.LOAN_TRANSFER.value,
                "callback_request_id": str(existing.id),
                "callback_type": existing.callback_type,
                "idempotent_replay": True,
            }

        now = datetime.now(UTC)
        elig.eligibility_status = EligibilityStatus.LOAN_TRANSFER
        elig.decision_at = now
        conv.status = ConversationStatus.COMPLETED
        if conv.ended_at is None:
            conv.ended_at = now
        meta = dict(conv.state_metadata or {})
        meta["loan_transfer_detected"] = True
        conv.state_metadata = meta

        callback = CallbackRequest(
            customer_id=conv.customer_id,
            conversation_id=conv.id,
            callback_type="LOAN_TRANSFER_SPECIALIST",
            status=CallbackStatus.PENDING,
            notes=args.notes or "Loan transfer referral requested.",
        )
        self._db.add(callback)
        self._db.add(
            AuditEvent(
                conversation_id=conv.id,
                event_type="DECISION_MADE",
                actor="retell_function",
                correlation_id=get_correlation_id(),
                details={
                    "eligibility_status": EligibilityStatus.LOAN_TRANSFER.value,
                    "decision_at": now.isoformat(),
                },
            )
        )
        self._db.commit()
        self._db.refresh(callback)

        return {
            "conversation_id": str(conv.id),
            "eligibility_status": EligibilityStatus.LOAN_TRANSFER.value,
            "callback_request_id": str(callback.id),
            "callback_type": callback.callback_type,
        }

    def complete_qualification(self, raw_args: dict[str, Any]) -> dict[str, Any]:
        """Enforce the handoff gate idempotently and prevent conflicting terminal decisions."""
        args = ConversationIdArgs.model_validate(raw_args)
        conv, elig = self._state.load(args.conversation_id)

        if elig.eligibility_status in {
            EligibilityStatus.LOAN_TRANSFER,
            EligibilityStatus.DISQUALIFIED,
        }:
            raise ConflictError(
                f"Cannot qualify conversation; already finalized as {elig.eligibility_status.value}."
            )

        existing = self._db.scalar(
            select(CallbackRequest).where(
                CallbackRequest.conversation_id == conv.id,
                CallbackRequest.callback_type == "SENIOR_LOAN_EXPERT",
            )
        )
        if existing is not None and elig.eligibility_status == EligibilityStatus.QUALIFIED:
            return {
                "qualified": True,
                "eligibility_status": EligibilityStatus.QUALIFIED.value,
                "callback_request_id": str(existing.id),
                "callback_type": existing.callback_type,
                "idempotent_replay": True,
            }

        elig_input = self._state.build_eligibility_input(args.conversation_id)
        result = self._engine.evaluate(elig_input)

        if result.status != EligibilityStatus.QUALIFIED:
            return {
                "qualified": False,
                "eligibility_status": result.status.value,
                "disqualification_reason": result.disqualification_reason,
                "missing_fields": result.missing_fields,
                "identity_verification_pending": result.identity_verification_pending,
            }

        now = datetime.now(UTC)
        if result.adjusted_loan_amount is not None:
            elig.requested_loan_amount = result.adjusted_loan_amount
        elif elig.requested_loan_amount and elig.requested_loan_amount > Decimal(7500000):
            elig.requested_loan_amount = Decimal(7500000)

        elig.eligibility_status = EligibilityStatus.QUALIFIED
        elig.decision_at = now
        conv.status = ConversationStatus.COMPLETED
        if conv.ended_at is None:
            conv.ended_at = now

        callback = CallbackRequest(
            customer_id=conv.customer_id,
            conversation_id=conv.id,
            callback_type="SENIOR_LOAN_EXPERT",
            status=CallbackStatus.PENDING,
            notes="Qualified via Retell voice agent handoff gate.",
        )
        self._db.add(callback)
        self._db.add(
            AuditEvent(
                conversation_id=conv.id,
                event_type="DECISION_MADE",
                actor="retell_function",
                correlation_id=get_correlation_id(),
                details={
                    "eligibility_status": EligibilityStatus.QUALIFIED.value,
                    "decision_at": now.isoformat(),
                },
            )
        )
        self._db.commit()
        self._db.refresh(callback)

        return {
            "qualified": True,
            "eligibility_status": EligibilityStatus.QUALIFIED.value,
            "callback_request_id": str(callback.id),
            "callback_type": callback.callback_type,
        }
