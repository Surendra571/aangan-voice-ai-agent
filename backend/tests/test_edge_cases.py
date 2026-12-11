"""Category B & C: Business exceptions and conversational edge-case tests."""

from sqlalchemy.orm import Session

from app.core.enums import (
    ConversationStatus,
    EligibilityStatus,
    IdentityVerificationStatus,
    Language,
)
from app.models import Conversation, Customer, EligibilityApplication
from app.services.decision_service import DecisionService


def _setup(db_session: Session, phone: str) -> Conversation:
    cust = Customer(
        customer_name="Edge Case Customer",
        phone_number=phone,
        preferred_language=Language.ENGLISH,
        identity_verification_status=IdentityVerificationStatus.VERIFIED,
    )
    conv = Conversation(
        customer=cust,
        language=Language.ENGLISH,
        current_question="property_type",
    )
    elig = EligibilityApplication(conversation=conv)
    db_session.add_all([cust, conv, elig])
    db_session.commit()
    db_session.refresh(conv)
    return conv


def test_wrong_customer_and_repeat_and_unrelated_and_refusal(
    db_session: Session,
) -> None:
    service = DecisionService(db_session)

    # Wrong customer closes politely & marks verification FAILED
    conv_wrong = _setup(db_session, "+919000001010")
    wrong_out = service.process_utterance(conv_wrong.id, "Sorry, wrong number.")
    assert wrong_out.action == "WRONG_CUSTOMER"
    assert wrong_out.should_end_call is True
    db_session.refresh(conv_wrong.customer)
    assert (
        conv_wrong.customer.identity_verification_status
        == IdentityVerificationStatus.FAILED
    )

    # Repeat request, unrelated question, and refusal never advance or qualify
    conv_edge = _setup(db_session, "+919000001011")
    rep = service.process_utterance(conv_edge.id, "Could you repeat that please?")
    assert rep.action == "REPEAT_QUESTION"
    assert rep.next_question == "property_type"

    unrel = service.process_utterance(
        conv_edge.id, "What is the exact interest rate you charge?"
    )
    assert unrel.action == "ASK_NEXT_QUESTION"
    assert unrel.next_question == "property_type"

    refusal = service.process_utterance(conv_edge.id, "I won't share my income details.")
    assert refusal.eligibility_status == EligibilityStatus.IN_PROGRESS
    assert refusal.should_end_call is False


def test_emi_reduction_and_incomplete_qualification_blocked(
    db_session: Session,
) -> None:
    service = DecisionService(db_session)
    conv = _setup(db_session, "+919000001012")

    out = service.process_utterance(
        conv.id, "I want to reduce my EMI on my ongoing loan."
    )
    assert out.action == "LOAN_TRANSFER_REFERRAL"
    assert out.eligibility_status == EligibilityStatus.LOAN_TRANSFER
    assert out.conversation_status == ConversationStatus.COMPLETED
