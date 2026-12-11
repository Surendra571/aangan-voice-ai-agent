"""Unit tests for bilingual FieldExtractor and PostgreSQL-persisted ConversationStateManager."""

from decimal import Decimal

from sqlalchemy.orm import Session

from app.conversation.conversation_state import ConversationStateManager
from app.conversation.field_extractor import FieldConfidence, FieldExtractor
from app.core.enums import (
    ConversationStatus,
    IncomeMode,
    Language,
    Occupation,
    Ownership,
    PropertyType,
)
from app.models import Conversation, Customer, EligibilityApplication


def _create_conversation(db_session: Session) -> Conversation:
    customer = Customer(
        customer_name="State Test Customer",
        phone_number="+919000000501",
        preferred_language=Language.ENGLISH,
    )
    conv = Conversation(customer=customer, language=Language.ENGLISH)
    elig = EligibilityApplication(conversation=conv)
    db_session.add_all([customer, conv, elig])
    db_session.commit()
    db_session.refresh(conv)
    return conv


def test_multiple_answers_and_out_of_order_extraction(db_session: Session) -> None:
    conv = _create_conversation(db_session)
    extractor = FieldExtractor()
    manager = ConversationStateManager(db_session)

    # Answer tenure, occupation, income mode, and property type out of order in one utterance
    extraction = extractor.extract(
        "I am salaried with bank salary, my flat is residential, and I want 12 years tenure."
    )
    snapshot = manager.apply_extraction(conv.id, extraction)

    assert snapshot.field_states["property_type"] == FieldConfidence.CONFIRMED
    assert snapshot.field_states["occupation"] == FieldConfidence.CONFIRMED
    assert snapshot.field_states["income_mode"] == FieldConfidence.CONFIRMED
    assert snapshot.field_states["requested_tenure_years"] == FieldConfidence.CONFIRMED
    # Next question skips already confirmed property_type and asks ownership_status
    assert snapshot.current_question == "ownership_status"

    elig = conv.eligibility_application
    assert elig is not None
    assert elig.property_type == PropertyType.RESIDENTIAL
    assert elig.occupation == Occupation.SALARIED
    assert elig.income_mode == IncomeMode.BANK
    assert elig.requested_tenure_years == 12


def test_corrections_update_confirmed_fields(db_session: Session) -> None:
    conv = _create_conversation(db_session)
    extractor = FieldExtractor()
    manager = ConversationStateManager(db_session)

    manager.apply_extraction(conv.id, extractor.extract("It is a residential house."))
    assert conv.eligibility_application.property_type == PropertyType.RESIDENTIAL

    manager.apply_extraction(
        conv.id, extractor.extract("Actually it is commercial, not residential.")
    )
    db_session.refresh(conv.eligibility_application)
    assert conv.eligibility_application.property_type == PropertyType.COMMERCIAL


def test_uncertain_answers_never_treated_as_confirmed(db_session: Session) -> None:
    conv = _create_conversation(db_session)
    extractor = FieldExtractor()
    manager = ConversationStateManager(db_session)

    # Confirm property_type first
    manager.apply_extraction(conv.id, extractor.extract("Residential house"))

    # Provide uncertain market value
    uncertain_ext = extractor.extract(
        "Maybe around 80 lakh market value, not sure",
        current_question="estimated_market_value",
    )
    assert uncertain_ext.fields["estimated_market_value"].confidence == FieldConfidence.UNCLEAR

    snapshot = manager.apply_extraction(conv.id, uncertain_ext)
    assert snapshot.field_states["estimated_market_value"] == FieldConfidence.UNCLEAR
    # Confirmed property_type remains confirmed
    assert snapshot.field_states["property_type"] == FieldConfidence.CONFIRMED


def test_resume_after_interruption_preserves_state(db_session: Session) -> None:
    conv = _create_conversation(db_session)
    extractor = FieldExtractor()
    manager = ConversationStateManager(db_session)

    manager.apply_extraction(
        conv.id,
        extractor.extract(
            "Sole ownership, original documents are available, loan amount 40 lakh"
        ),
    )
    manager.mark_interrupted(conv.id)
    db_session.refresh(conv)
    assert conv.status == ConversationStatus.INTERRUPTED

    resumed = manager.resume(conv.id)
    assert resumed.status == ConversationStatus.ACTIVE
    assert resumed.field_states["ownership_status"] == FieldConfidence.CONFIRMED
    assert resumed.field_states["original_documents_available"] == FieldConfidence.CONFIRMED
    assert resumed.field_states["requested_loan_amount"] == FieldConfidence.CONFIRMED
    # property_type is still missing so it should be the next question
    assert resumed.current_question == "property_type"

    assert conv.eligibility_application.ownership_status == Ownership.SOLE
    assert conv.eligibility_application.requested_loan_amount == Decimal(4000000)
