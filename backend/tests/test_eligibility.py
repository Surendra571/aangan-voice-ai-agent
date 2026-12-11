"""Category A: Comprehensive eligibility rule tests."""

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


def _valid(**overrides) -> EligibilityInput:
    data = {
        "property_type": PropertyType.RESIDENTIAL,
        "ownership_status": Ownership.SOLE,
        "original_documents_available": True,
        "requested_loan_amount": Decimal(5000000),
        "occupation": Occupation.SALARIED,
        "income_mode": IncomeMode.BANK,
        "estimated_market_value": Decimal(9000000),
        "requested_tenure_years": 10,
        "identity_verified": True,
    }
    data.update(overrides)
    return EligibilityInput(**data)


@pytest.mark.parametrize(
    "prop",
    [PropertyType.RESIDENTIAL, PropertyType.COMMERCIAL, PropertyType.INDUSTRIAL],
)
def test_category_a_eligible_properties(prop: PropertyType) -> None:
    res = EligibilityEngine().evaluate(_valid(property_type=prop))
    assert res.status == EligibilityStatus.QUALIFIED


def test_category_a_agricultural_disqualified() -> None:
    res = EligibilityEngine().evaluate(_valid(property_type=PropertyType.AGRICULTURAL))
    assert res.status == EligibilityStatus.DISQUALIFIED


@pytest.mark.parametrize("own", [Ownership.SOLE, Ownership.JOINT])
def test_category_a_ownership(own: Ownership) -> None:
    res = EligibilityEngine().evaluate(_valid(ownership_status=own))
    assert res.status == EligibilityStatus.QUALIFIED


def test_category_a_documents_available_and_unavailable() -> None:
    assert (
        EligibilityEngine().evaluate(_valid(original_documents_available=True)).status
        == EligibilityStatus.QUALIFIED
    )
    assert (
        EligibilityEngine().evaluate(_valid(original_documents_available=False)).status
        == EligibilityStatus.DISQUALIFIED
    )


def test_category_a_loan_amount_below_equal_above_75_lakh() -> None:
    engine = EligibilityEngine()
    assert (
        engine.evaluate(_valid(requested_loan_amount=Decimal(2500000))).status
        == EligibilityStatus.QUALIFIED
    )
    assert (
        engine.evaluate(_valid(requested_loan_amount=MAX_LOAN_AMOUNT)).status
        == EligibilityStatus.QUALIFIED
    )
    above = engine.evaluate(
        _valid(requested_loan_amount=Decimal(8500000), loan_cap_accepted=None)
    )
    assert above.needs_loan_cap_confirmation is True
    assert above.status == EligibilityStatus.IN_PROGRESS


@pytest.mark.parametrize("occ", [Occupation.SALARIED, Occupation.SELF_EMPLOYED])
def test_category_a_occupation(occ: Occupation) -> None:
    assert (
        EligibilityEngine().evaluate(_valid(occupation=occ)).status
        == EligibilityStatus.QUALIFIED
    )


def test_category_a_income_bank_and_cash() -> None:
    assert (
        EligibilityEngine().evaluate(_valid(income_mode=IncomeMode.BANK)).status
        == EligibilityStatus.QUALIFIED
    )
    assert (
        EligibilityEngine().evaluate(_valid(income_mode=IncomeMode.CASH)).status
        == EligibilityStatus.DISQUALIFIED
    )


@pytest.mark.parametrize(
    "tenure,expected",
    [
        (1, EligibilityStatus.DISQUALIFIED),
        (2, EligibilityStatus.DISQUALIFIED),
        (3, EligibilityStatus.QUALIFIED),
        (15, EligibilityStatus.QUALIFIED),
        (16, EligibilityStatus.DISQUALIFIED),
    ],
)
def test_category_a_tenure_boundaries(tenure: int, expected: EligibilityStatus) -> None:
    assert (
        EligibilityEngine().evaluate(_valid(requested_tenure_years=tenure)).status
        == expected
    )


def test_category_a_missing_market_value_cannot_qualify() -> None:
    res = EligibilityEngine().evaluate(_valid(estimated_market_value=None))
    assert res.status == EligibilityStatus.IN_PROGRESS
    assert "estimated_market_value" in res.missing_fields
