"""Explicit domain enums for Aangan Voice AI."""

from enum import StrEnum


class Language(StrEnum):
    """Supported conversation languages."""

    ENGLISH = "en"
    HINDI = "hi"


class IdentityVerificationStatus(StrEnum):
    """Customer identity verification state."""

    PENDING = "PENDING"
    VERIFIED = "VERIFIED"
    FAILED = "FAILED"


class PropertyType(StrEnum):
    """Collateral property types for Loan Against Property."""

    RESIDENTIAL = "RESIDENTIAL"
    COMMERCIAL = "COMMERCIAL"
    INDUSTRIAL = "INDUSTRIAL"
    AGRICULTURAL = "AGRICULTURAL"
    UNKNOWN = "UNKNOWN"


class Ownership(StrEnum):
    """Property ownership structure."""

    SOLE = "SOLE"
    JOINT = "JOINT"
    UNKNOWN = "UNKNOWN"


class Occupation(StrEnum):
    """Applicant occupation category."""

    SALARIED = "SALARIED"
    SELF_EMPLOYED = "SELF_EMPLOYED"
    UNKNOWN = "UNKNOWN"


class IncomeMode(StrEnum):
    """Primary mode of income receipt."""

    BANK = "BANK"
    CASH = "CASH"
    UNKNOWN = "UNKNOWN"


class EligibilityStatus(StrEnum):
    """Deterministic eligibility evaluation result."""

    IN_PROGRESS = "IN_PROGRESS"
    QUALIFIED = "QUALIFIED"
    DISQUALIFIED = "DISQUALIFIED"
    LOAN_TRANSFER = "LOAN_TRANSFER"
    PENDING_INFORMATION = "PENDING_INFORMATION"


class ConversationStatus(StrEnum):
    """Voice conversation lifecycle states."""

    CREATED = "CREATED"
    ACTIVE = "ACTIVE"
    COMPLETED = "COMPLETED"
    INTERRUPTED = "INTERRUPTED"
    FAILED = "FAILED"


class CallStatus(StrEnum):
    """Telephony call status."""

    INITIATED = "INITIATED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    NO_ANSWER = "NO_ANSWER"


class CallbackStatus(StrEnum):
    """Callback referral request status."""

    PENDING = "PENDING"
    SCHEDULED = "SCHEDULED"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
