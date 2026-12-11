"""Integration tests for DecisionService priority pipeline, handoff gate, and callbacks."""

from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.enums import (
    ConversationStatus,
    EligibilityStatus,
    IdentityVerificationStatus,
    Language,
)
from app.models import CallbackRequest, Conversation, Customer, EligibilityApplication
from app.services.decision_service import DecisionService


def _setup_conversation(
    db_session: Session,
    *,
    verified: bool = True,
    phone: str = "+919000000601",
) -> Conversation:
    customer = Customer(
        customer_name="Decision Test Customer",
        phone_number=phone,
        preferred_language=Language.ENGLISH,
        identity_verification_status=(
            IdentityVerificationStatus.VERIFIED
            if verified
            else IdentityVerificationStatus.PENDING
        ),
    )
    conv = Conversation(customer=customer, language=Language.ENGLISH)
    elig = EligibilityApplication(conversation=conv)
    db_session.add_all([customer, conv, elig])
    db_session.commit()
    db_session.refresh(conv)
    return conv


def test_full_qualification_and_handoff_gate(db_session: Session) -> None:
    conv = _setup_conversation(db_session, verified=False, phone="+919000000602")
    service = DecisionService(db_session)

    # Provide all 7 questions / 8 fields across two utterances
    outcome_1 = service.process_utterance(
        conv.id,
        "It is a residential sole owned flat, I have original documents, and need 50 lakh loan.",
    )
    assert outcome_1.action == "ASK_NEXT_QUESTION"
    assert outcome_1.next_question == "occupation_and_income_mode"

    outcome_2 = service.process_utterance(
        conv.id,
        "I am salaried with bank salary, market value is 1.2 crore, tenure 10 years.",
    )
    # Blocked by identity verification gate!
    assert outcome_2.action == "VERIFY_IDENTITY"
    assert outcome_2.identity_verification_pending is True
    assert outcome_2.eligibility_status == EligibilityStatus.PENDING_INFORMATION
    assert outcome_2.should_end_call is False

    # Mark customer verified and re-evaluate
    conv.customer.identity_verification_status = IdentityVerificationStatus.VERIFIED
    db_session.commit()

    outcome_3 = service.process_utterance(conv.id, "Yes, confirmed.")
    assert outcome_3.action == "QUALIFIED_HANDOFF"
    assert outcome_3.eligibility_status == EligibilityStatus.QUALIFIED
    assert outcome_3.conversation_status == ConversationStatus.COMPLETED
    assert outcome_3.callback_created is True
    assert outcome_3.should_end_call is True

    callbacks = db_session.query(CallbackRequest).filter_by(conversation_id=conv.id).all()
    assert len(callbacks) == 1
    assert callbacks[0].callback_type == "SENIOR_LOAN_EXPERT"


def test_loan_transfer_detection_any_point(db_session: Session) -> None:
    conv = _setup_conversation(db_session, verified=True, phone="+919000000603")
    service = DecisionService(db_session)

    service.process_utterance(conv.id, "Residential property, sole owner.")
    outcome = service.process_utterance(
        conv.id, "Actually I already have an existing loan and want to reduce my EMI."
    )

    assert outcome.action == "LOAN_TRANSFER_REFERRAL"
    assert outcome.eligibility_status == EligibilityStatus.LOAN_TRANSFER
    assert outcome.conversation_status == ConversationStatus.COMPLETED
    assert outcome.callback_created is True
    assert outcome.should_end_call is True

    callbacks = db_session.query(CallbackRequest).filter_by(conversation_id=conv.id).all()
    assert len(callbacks) == 1
    assert callbacks[0].callback_type == "LOAN_TRANSFER_SPECIALIST"


def test_loan_amount_cap_accept_and_decline(db_session: Session) -> None:
    conv_accept = _setup_conversation(db_session, verified=True, phone="+919000000604")
    service = DecisionService(db_session)

    cap_prompt = service.process_utterance(
        conv_accept.id,
        "Residential, sole, original documents available, need 95 lakh loan, salaried, bank, market value 2 crore, 10 years.",
    )
    assert cap_prompt.action == "CONFIRM_LOAN_CAP"
    assert cap_prompt.needs_loan_cap_confirmation is True

    accepted = service.process_utterance(conv_accept.id, "Yes, I agree to proceed.")
    assert accepted.action == "QUALIFIED_HANDOFF"
    assert accepted.eligibility_status == EligibilityStatus.QUALIFIED
    db_session.refresh(conv_accept.eligibility_application)
    assert conv_accept.eligibility_application.requested_loan_amount == Decimal(7500000)

    conv_decline = _setup_conversation(db_session, verified=True, phone="+919000000605")
    service.process_utterance(conv_decline.id, "Need 90 lakh loan.")
    declined = service.process_utterance(conv_decline.id, "No, I don't want 75 lakh.")
    assert declined.action == "DISQUALIFIED"
    assert declined.eligibility_status == EligibilityStatus.DISQUALIFIED
    assert declined.should_end_call is True


def test_busy_callback_flow(db_session: Session) -> None:
    conv = _setup_conversation(db_session, verified=True, phone="+919000000606")
    service = DecisionService(db_session)

    busy_resp = service.process_utterance(conv.id, "I am busy right now in a meeting.")
    assert busy_resp.action == "ASK_CALLBACK_TIME"
    assert busy_resp.should_end_call is False

    scheduled_resp = service.process_utterance(conv.id, "Tomorrow at 5 PM.")
    assert scheduled_resp.action == "CALLBACK_SCHEDULED"
    assert scheduled_resp.callback_created is True
    assert scheduled_resp.should_end_call is True
    assert scheduled_resp.conversation_status == ConversationStatus.COMPLETED

    callbacks = db_session.query(CallbackRequest).filter_by(conversation_id=conv.id).all()
    assert len(callbacks) == 1
    assert callbacks[0].callback_type == "CUSTOMER_REQUESTED_CALLBACK"
    assert "Tomorrow at 5 PM" in (callbacks[0].notes or "")
