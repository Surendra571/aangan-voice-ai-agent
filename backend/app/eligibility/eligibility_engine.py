"""Deterministic Loan Against Property (LAP) eligibility evaluation engine."""

from dataclasses import dataclass, field
from decimal import Decimal

from app.core.enums import (
    EligibilityStatus,
    IncomeMode,
    Occupation,
    Ownership,
    PropertyType,
)

MAX_LOAN_AMOUNT = Decimal(7500000)
MIN_TENURE_YEARS = 3
MAX_TENURE_YEARS = 15

REQUIRED_FIELDS: tuple[str, ...] = (
    "property_type",
    "ownership_status",
    "original_documents_available",
    "requested_loan_amount",
    "occupation",
    "income_mode",
    "estimated_market_value",
    "requested_tenure_years",
)


@dataclass(frozen=True)
class EligibilityInput:
    """Typed input snapshot for deterministic eligibility evaluation."""

    property_type: PropertyType = PropertyType.UNKNOWN
    ownership_status: Ownership = Ownership.UNKNOWN
    original_documents_available: bool | None = None
    requested_loan_amount: Decimal | None = None
    occupation: Occupation = Occupation.UNKNOWN
    income_mode: IncomeMode = IncomeMode.UNKNOWN
    estimated_market_value: Decimal | None = None
    requested_tenure_years: int | None = None
    loan_transfer_detected: bool = False
    loan_cap_accepted: bool | None = None
    identity_verified: bool = False
    unclear_fields: frozenset[str] = field(default_factory=frozenset)


@dataclass(frozen=True)
class EligibilityResult:
    """Deterministic eligibility decision output."""

    status: EligibilityStatus
    disqualification_reason: str | None = None
    needs_loan_cap_confirmation: bool = False
    adjusted_loan_amount: Decimal | None = None
    missing_fields: list[str] = field(default_factory=list)
    identity_verification_pending: bool = False


class EligibilityEngine:
    """Stateless, deterministic LAP eligibility evaluator.

    Business rules are strictly enforced in Python code:
    - Loan transfer detection takes top priority at any point.
    - Immediate disqualifications: agricultural property, missing original documents,
      cash income, tenure outside 3-15 years, or declining the ₹75 lakh cap.
    - Market value is collected without imposing any eligibility threshold.
    - Qualification requires all 8 fields valid/confirmed, all rules passing,
      and customer identity verification complete.
    """

    def evaluate(self, data: EligibilityInput) -> EligibilityResult:
        """Evaluate eligibility deterministically according to decision priority."""
        # Priority 1: Loan transfer detection
        if data.loan_transfer_detected:
            return EligibilityResult(status=EligibilityStatus.LOAN_TRANSFER)

        # Priority 2: Immediate disqualifications
        if data.property_type == PropertyType.AGRICULTURAL:
            return EligibilityResult(
                status=EligibilityStatus.DISQUALIFIED,
                disqualification_reason=(
                    "Agricultural property is not eligible for Loan Against Property."
                ),
            )

        if data.original_documents_available is False:
            return EligibilityResult(
                status=EligibilityStatus.DISQUALIFIED,
                disqualification_reason=(
                    "Original property documents are required for Loan Against Property."
                ),
            )

        if data.income_mode == IncomeMode.CASH:
            return EligibilityResult(
                status=EligibilityStatus.DISQUALIFIED,
                disqualification_reason=(
                    "Income must be received through a bank account; cash income is not eligible."
                ),
            )

        if data.requested_tenure_years is not None and (
            data.requested_tenure_years < MIN_TENURE_YEARS
            or data.requested_tenure_years > MAX_TENURE_YEARS
        ):
            return EligibilityResult(
                status=EligibilityStatus.DISQUALIFIED,
                disqualification_reason=(
                    f"Requested tenure must be between {MIN_TENURE_YEARS} and "
                    f"{MAX_TENURE_YEARS} years."
                ),
            )

        adjusted_amount: Decimal | None = data.requested_loan_amount
        needs_cap_confirmation = False

        if (
            data.requested_loan_amount is not None
            and data.requested_loan_amount > MAX_LOAN_AMOUNT
        ):
            if data.loan_cap_accepted is False:
                return EligibilityResult(
                    status=EligibilityStatus.DISQUALIFIED,
                    disqualification_reason=(
                        "Requested loan amount exceeds the maximum ₹75,00,000 offer limit."
                    ),
                )
            if data.loan_cap_accepted is True:
                adjusted_amount = MAX_LOAN_AMOUNT
            else:
                needs_cap_confirmation = True

        # Priority 3: Missing or unclear information collection
        missing_fields = self._find_missing_fields(data)

        if needs_cap_confirmation:
            return EligibilityResult(
                status=EligibilityStatus.IN_PROGRESS,
                needs_loan_cap_confirmation=True,
                missing_fields=missing_fields,
            )

        if missing_fields or data.unclear_fields:
            status = (
                EligibilityStatus.PENDING_INFORMATION
                if not missing_fields and data.unclear_fields
                else EligibilityStatus.IN_PROGRESS
            )
            return EligibilityResult(
                status=status,
                adjusted_loan_amount=adjusted_amount,
                missing_fields=missing_fields,
            )

        # Priority 4 & 5: Handoff gate — identity verification must be complete
        if not data.identity_verified:
            return EligibilityResult(
                status=EligibilityStatus.PENDING_INFORMATION,
                adjusted_loan_amount=adjusted_amount,
                identity_verification_pending=True,
            )

        return EligibilityResult(
            status=EligibilityStatus.QUALIFIED,
            adjusted_loan_amount=adjusted_amount,
        )

    @staticmethod
    def _find_missing_fields(data: EligibilityInput) -> list[str]:
        """Return ordered list of missing or invalid required fields."""
        missing: list[str] = []
        if data.property_type == PropertyType.UNKNOWN:
            missing.append("property_type")
        if data.ownership_status == Ownership.UNKNOWN:
            missing.append("ownership_status")
        if data.original_documents_available is None:
            missing.append("original_documents_available")
        if data.requested_loan_amount is None or data.requested_loan_amount <= 0:
            missing.append("requested_loan_amount")
        if data.occupation == Occupation.UNKNOWN:
            missing.append("occupation")
        if data.income_mode == IncomeMode.UNKNOWN:
            missing.append("income_mode")
        if data.estimated_market_value is None or data.estimated_market_value <= 0:
            missing.append("estimated_market_value")
        if data.requested_tenure_years is None:
            missing.append("requested_tenure_years")
        return missing
