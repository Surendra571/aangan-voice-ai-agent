"""Category B: Conversation state management tests."""

from sqlalchemy.orm import Session

from app.conversation.conversation_state import ConversationStateManager
from app.conversation.field_extractor import FieldConfidence, FieldExtractor
from app.core.enums import ConversationStatus, Language, PropertyType
from app.models import Conversation, Customer, EligibilityApplication


def _new_conv(db_session: Session) -> Conversation:
    cust = Customer(
        customer_name="State QA Customer",
        phone_number="+919000001001",
        preferred_language=Language.ENGLISH,
    )
    conv = Conversation(customer=cust, language=Language.ENGLISH)
    elig = EligibilityApplication(conversation=conv)
    db_session.add_all([cust, conv, elig])
    db_session.commit()
    db_session.refresh(conv)
    return conv


def test_multi_answer_out_of_order_and_no_duplicate_questions(
    db_session: Session,
) -> None:
    conv = _new_conv(db_session)
    ext = FieldExtractor()
    mgr = ConversationStateManager(db_session)

    # Answer Q1, Q2, Q7 out of order
    snap1 = mgr.apply_extraction(
        conv.id,
        ext.extract("It is a residential house, sole owner, 10 years tenure."),
    )
    assert snap1.field_states["property_type"] == FieldConfidence.CONFIRMED
    assert snap1.field_states["ownership_status"] == FieldConfidence.CONFIRMED
    assert snap1.field_states["requested_tenure_years"] == FieldConfidence.CONFIRMED
    # Should never re-ask property_type or ownership_status; asks Q3 next
    assert snap1.current_question == "original_documents_available"


def test_answer_correction_and_ambiguous_never_confirmed(db_session: Session) -> None:
    conv = _new_conv(db_session)
    ext = FieldExtractor()
    mgr = ConversationStateManager(db_session)

    mgr.apply_extraction(conv.id, ext.extract("Residential flat"))
    mgr.apply_extraction(conv.id, ext.extract("Actually commercial shop, not residential"))
    db_session.refresh(conv.eligibility_application)
    assert conv.eligibility_application.property_type == PropertyType.COMMERCIAL

    snap = mgr.apply_extraction(
        conv.id,
        ext.extract("Maybe around 50 lakh loan", current_question="requested_loan_amount"),
    )
    assert snap.field_states["requested_loan_amount"] == FieldConfidence.UNCLEAR


def test_interruption_and_safe_recovery(db_session: Session) -> None:
    conv = _new_conv(db_session)
    ext = FieldExtractor()
    mgr = ConversationStateManager(db_session)

    mgr.apply_extraction(conv.id, ext.extract("Industrial warehouse, joint ownership"))
    mgr.mark_interrupted(conv.id)
    resumed = mgr.resume(conv.id)
    assert resumed.status == ConversationStatus.ACTIVE
    assert resumed.current_question == "original_documents_available"
