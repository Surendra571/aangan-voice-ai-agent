"""Category B & D: Hindi, Hinglish code-switching, and transliteration tests."""

from decimal import Decimal

from sqlalchemy.orm import Session

from app.conversation.field_extractor import FieldExtractor
from app.core.enums import (
    EligibilityStatus,
    IdentityVerificationStatus,
    IncomeMode,
    Language,
    Occupation,
    Ownership,
    PropertyType,
)
from app.models import Conversation, Customer, EligibilityApplication
from app.services.decision_service import DecisionService


def test_hindi_and_hinglish_extraction() -> None:
    ext = FieldExtractor()

    # Devanagari Hindi
    hi = ext.extract(
        "मेरा घर रेजिडेंशियल है, सिंगल ओनरशिप, ओरिजिनल दस्तावेज़ हैं, 50 लाख लोन चाहिए, "
        "सैलरीड हूँ, बैंक खाते में सैलरी आती है, मार्केट वैल्यू 1 करोड़, 10 साल"
    )
    assert hi.fields["property_type"].value == PropertyType.RESIDENTIAL
    assert hi.fields["ownership_status"].value == Ownership.SOLE
    assert hi.fields["original_documents_available"].value is True
    assert hi.fields["requested_loan_amount"].value == Decimal(5000000)
    assert hi.fields["occupation"].value == Occupation.SALARIED
    assert hi.fields["income_mode"].value == IncomeMode.BANK
    assert hi.fields["estimated_market_value"].value == Decimal(10000000)
    assert hi.fields["requested_tenure_years"].value == 10

    # Hinglish / transliteration
    hinglish = ext.extract(
        "Mera makaan apne naam par hai, pachas lakh loan chahiye, "
        "vyapar hai aur nakad income hai, paanch saal"
    )
    assert hinglish.fields["property_type"].value == PropertyType.RESIDENTIAL
    assert hinglish.fields["ownership_status"].value == Ownership.SOLE
    assert hinglish.fields["requested_loan_amount"].value == Decimal(5000000)
    assert hinglish.fields["occupation"].value == Occupation.SELF_EMPLOYED
    assert hinglish.fields["income_mode"].value == IncomeMode.CASH
    assert hinglish.fields["requested_tenure_years"].value == 5


def test_hindi_end_to_end_qualification_and_loan_transfer(
    db_session: Session,
) -> None:
    cust = Customer(
        customer_name="Hindi QA Customer",
        phone_number="+919000001020",
        preferred_language=Language.HINDI,
        identity_verification_status=IdentityVerificationStatus.VERIFIED,
    )
    conv = Conversation(customer=cust, language=Language.HINDI)
    elig = EligibilityApplication(conversation=conv)
    db_session.add_all([cust, conv, elig])
    db_session.commit()

    service = DecisionService(db_session)
    out = service.process_utterance(
        conv.id,
        "कमर्शियल दुकान है, जॉइंट ओनरशिप, ओरिजिनल कागज़ हैं, 60 लाख लोन चाहिए, "
        "व्यापार है, बैंक खाते में इनकम है, मार्केट वैल्यू 2 करोड़, 12 साल।",
    )
    assert out.eligibility_status == EligibilityStatus.QUALIFIED
    assert out.callback_created is True
