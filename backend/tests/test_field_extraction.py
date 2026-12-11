"""Category B & D: Field extraction, unexpected formats, and transcription error tests."""

from decimal import Decimal

from app.conversation.field_extractor import FieldConfidence, FieldExtractor
from app.core.enums import IncomeMode, Occupation, Ownership, PropertyType


def test_unexpected_number_and_currency_formats() -> None:
    ext = FieldExtractor()

    r1 = ext.extract("I need a 50L loan and market value is 1.2Cr")
    assert r1.fields["requested_loan_amount"].value == Decimal(5000000)
    assert r1.fields["estimated_market_value"].value == Decimal(12000000)

    r2 = ext.extract("Need fifty lakh loan, ten years tenure")
    assert r2.fields["requested_loan_amount"].value == Decimal(5000000)
    assert r2.fields["requested_tenure_years"].value == 10

    r3 = ext.extract("50,00,000", current_question="requested_loan_amount")
    assert r3.fields["requested_loan_amount"].value == Decimal(5000000)


def test_transcription_errors_and_noisy_transcripts() -> None:
    ext = FieldExtractor()

    # ASR transliteration / misrecognition of property names
    assert (
        ext.extract("It is a residenshal flat").fields["property_type"].value
        == PropertyType.RESIDENTIAL
    )
    assert (
        ext.extract("My komarshal shop").fields["property_type"].value
        == PropertyType.COMMERCIAL
    )
    assert (
        ext.extract("Indastrial godown").fields["property_type"].value
        == PropertyType.INDUSTRIAL
    )
    assert (
        ext.extract("Agrikalchar land").fields["property_type"].value
        == PropertyType.AGRICULTURAL
    )

    # Partial / noise-related incomplete transcripts must remain UNCLEAR or empty
    noisy = ext.extract("uhh... resi [inaudible]")
    assert noisy.fields == {} or all(
        f.confidence == FieldConfidence.UNCLEAR for f in noisy.fields.values()
    )

    uncertain_amt = ext.extract(
        "around 60 lakh [noise]", current_question="requested_loan_amount"
    )
    assert (
        uncertain_amt.fields["requested_loan_amount"].confidence
        == FieldConfidence.UNCLEAR
    )


def test_multi_field_single_utterance() -> None:
    ext = FieldExtractor()
    res = ext.extract(
        "Commercial office, joint ownership, original documents available, "
        "self-employed, bank account, 65 lakh loan, market value 1.5 crore, 8 years"
    )
    assert res.fields["property_type"].value == PropertyType.COMMERCIAL
    assert res.fields["ownership_status"].value == Ownership.JOINT
    assert res.fields["original_documents_available"].value is True
    assert res.fields["occupation"].value == Occupation.SELF_EMPLOYED
    assert res.fields["income_mode"].value == IncomeMode.BANK
    assert res.fields["requested_loan_amount"].value == Decimal(6500000)
    assert res.fields["estimated_market_value"].value == Decimal(15000000)
    assert res.fields["requested_tenure_years"].value == 8
