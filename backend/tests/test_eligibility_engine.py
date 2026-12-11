"""Unit tests for the deterministic LAP eligibility engine."""

from decimal import Decimal

import pytest

from app.core.enums import (
    EligibilityStatus,
    IncomeMode,
    Occupation,
    Ownership,
    PropertyType,
)
from app.eligibility.eligibility_engine import (
    MAX_LOAN_AMOUNT,
    EligibilityEngine,
    EligibilityInput,
)


def _valid_input(**overrides) -> EligibilityInput:
    base = {
        "property_type": PropertyType.RESIDENTIAL,
        "ownership_status": Ownership.SOLE,
        "original_documents_available": True,
        "requested_loan_amount": Decimal(5000000),
        "occupation": Occupation.SALARIED,
        "income_mode": IncomeMode.BANK,
        "estimated_market_value": Decimal(9000000),
        "requested_tenure_years": 10,
        "loan_transfer_detected": False,
        "loan_cap_accepted": None,
        "identity_verified": True,
    }
    base.update(overrides)
    return EligibilityInput(**base)


@pytest.mark.parametrize(
    "property_type",
    [PropertyType.RESIDENTIAL, PropertyType.COMMERCIAL, PropertyType.INDUSTRIAL],
)
def test_eligible_property_types(property_type: PropertyType) -> None:
    result = EligibilityEngine().evaluate(_valid_input(property_type=property_type))
    assert result.status == EligibilityStatus.QUALIFIED


def test_agricultural_property_immediate_disqualification() -> None:
    # Even with incomplete other fields, agricultural property disqualifies immediately
    result = EligibilityEngine().evaluate(
        EligibilityInput(property_type=PropertyType.AGRICULTURAL)
    )
    assert result.status == EligibilityStatus.DISQUALIFIED
    assert "Agricultural" in (result.disqualification_reason or "")


@pytest.mark.parametrize("ownership", [Ownership.SOLE, Ownership.JOINT])
def test_ownership_types_eligible(ownership: Ownership) -> None:
    result = EligibilityEngine().evaluate(_valid_input(ownership_status=ownership))
    assert result.status == EligibilityStatus.QUALIFIED


def test_missing_original_documents_immediate_disqualification() -> None:
    result = EligibilityEngine().evaluate(
        EligibilityInput(original_documents_available=False)
    )
    assert result.status == EligibilityStatus.DISQUALIFIED
    assert "Original property documents" in (result.disqualification_reason or "")


@pytest.mark.parametrize("occupation", [Occupation.SALARIED, Occupation.SELF_EMPLOYED])
def test_occupation_types_eligible(occupation: Occupation) -> None:
    result = EligibilityEngine().evaluate(_valid_input(occupation=occupation))
    assert result.status == EligibilityStatus.QUALIFIED


def test_cash_income_immediate_disqualification() -> None:
    result = EligibilityEngine().evaluate(EligibilityInput(income_mode=IncomeMode.CASH))
    assert result.status == EligibilityStatus.DISQUALIFIED
    assert "cash income" in (result.disqualification_reason or "").lower()


def test_loan_amount_cap_negotiation() -> None:
    engine = EligibilityEngine()

    pending = engine.evaluate(
        _valid_input(requested_loan_amount=Decimal(9000000), loan_cap_accepted=None)
    )
    assert pending.status == EligibilityStatus.IN_PROGRESS
    assert pending.needs_loan_cap_confirmation is True

    accepted = engine.evaluate(
        _valid_input(requested_loan_amount=Decimal(9000000), loan_cap_accepted=True)
    )
    assert accepted.status == EligibilityStatus.QUALIFIED
    assert accepted.adjusted_loan_amount == MAX_LOAN_AMOUNT

    declined = engine.evaluate(
        _valid_input(requested_loan_amount=Decimal(9000000), loan_cap_accepted=False)
    )
    assert declined.status == EligibilityStatus.DISQUALIFIED


@pytest.mark.parametrize(
    "market_value",
    [Decimal(500000), Decimal(2500000), Decimal(100000000)],
)
def test_market_value_has_no_invented_threshold(market_value: Decimal) -> None:
    result = EligibilityEngine().evaluate(
        _valid_input(estimated_market_value=market_value)
    )
    assert result.status == EligibilityStatus.QUALIFIED


@pytest.mark.parametrize("tenure", [3, 10, 15])
def test_tenure_within_valid_range(tenure: int) -> None:
    result = EligibilityEngine().evaluate(_valid_input(requested_tenure_years=tenure))
    assert result.status == EligibilityStatus.QUALIFIED


@pytest.mark.parametrize("tenure", [0, 2, 16, 25])
def test_tenure_outside_range_disqualifies(tenure: int) -> None:
    result = EligibilityEngine().evaluate(
        EligibilityInput(requested_tenure_years=tenure)
    )
    assert result.status == EligibilityStatus.DISQUALIFIED


def test_handoff_gate_requires_identity_verification() -> None:
    result = EligibilityEngine().evaluate(_valid_input(identity_verified=False))
    assert result.status == EligibilityStatus.PENDING_INFORMATION
    assert result.identity_verification_pending is True


def test_missing_or_unclear_fields_never_qualify() -> None:
    engine = EligibilityEngine()

    incomplete = engine.evaluate(_valid_input(requested_tenure_years=None))
    assert incomplete.status == EligibilityStatus.IN_PROGRESS
    assert "requested_tenure_years" in incomplete.missing_fields

    unclear = engine.evaluate(
        _valid_input(unclear_fields=frozenset({"estimated_market_value"}))
    )
    assert unclear.status == EligibilityStatus.PENDING_INFORMATION


def test_loan_transfer_takes_highest_priority() -> None:
    result = EligibilityEngine().evaluate(
        EligibilityInput(
            property_type=PropertyType.AGRICULTURAL,
            loan_transfer_detected=True,
        )
    )
    assert result.status == EligibilityStatus.LOAN_TRANSFER
