"""Idempotent synthetic seed script for local demo environments ONLY.

Contains clearly labelled fictional placeholder data—never real customer data.
"""

from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select

from app.core.enums import (
    CallbackStatus,
    CallStatus,
    ConversationStatus,
    EligibilityStatus,
    IdentityVerificationStatus,
    IncomeMode,
    Language,
    Occupation,
    Ownership,
    PropertyType,
)
from app.database.session import get_session_factory
from app.models import (
    AuditEvent,
    CallbackRequest,
    CallRecord,
    Conversation,
    Customer,
    EligibilityApplication,
)


def seed_demo_data() -> None:
    """Populate synthetic demo records if not already present."""
    session_factory = get_session_factory()
    with session_factory() as db:
        existing = db.scalar(
            select(Customer).where(Customer.phone_number == "+919000009001")
        )
        if existing is not None:
            print("Synthetic demo data already present.")
            return

        now = datetime.now(UTC)

        c1 = Customer(
            customer_name="[DEMO] Aarav Sample",
            phone_number="+919000009001",
            preferred_language=Language.ENGLISH,
            identity_verification_status=IdentityVerificationStatus.VERIFIED,
        )
        c2 = Customer(
            customer_name="[DEMO] Priya Sample",
            phone_number="+919000009002",
            preferred_language=Language.HINDI,
            identity_verification_status=IdentityVerificationStatus.VERIFIED,
        )
        c3 = Customer(
            customer_name="[DEMO] Vikram Sample",
            phone_number="+919000009003",
            preferred_language=Language.ENGLISH,
            identity_verification_status=IdentityVerificationStatus.VERIFIED,
        )
        db.add_all([c1, c2, c3])
        db.flush()

        conv1 = Conversation(
            customer_id=c1.id,
            retell_call_id="demo_call_001",
            status=ConversationStatus.COMPLETED,
            language=Language.ENGLISH,
            started_at=now,
            ended_at=now,
        )
        conv2 = Conversation(
            customer_id=c2.id,
            retell_call_id="demo_call_002",
            status=ConversationStatus.COMPLETED,
            language=Language.HINDI,
            started_at=now,
            ended_at=now,
        )
        conv3 = Conversation(
            customer_id=c3.id,
            retell_call_id="demo_call_003",
            status=ConversationStatus.COMPLETED,
            language=Language.ENGLISH,
            started_at=now,
            ended_at=now,
        )
        db.add_all([conv1, conv2, conv3])
        db.flush()

        db.add_all(
            [
                EligibilityApplication(
                    conversation_id=conv1.id,
                    property_type=PropertyType.RESIDENTIAL,
                    ownership_status=Ownership.SOLE,
                    original_documents_available=True,
                    requested_loan_amount=Decimal(5000000),
                    occupation=Occupation.SALARIED,
                    income_mode=IncomeMode.BANK,
                    estimated_market_value=Decimal(12000000),
                    requested_tenure_years=10,
                    eligibility_status=EligibilityStatus.QUALIFIED,
                    decision_at=now,
                ),
                EligibilityApplication(
                    conversation_id=conv2.id,
                    property_type=PropertyType.AGRICULTURAL,
                    ownership_status=Ownership.SOLE,
                    eligibility_status=EligibilityStatus.DISQUALIFIED,
                    disqualification_reason="Agricultural property is not eligible for Loan Against Property.",
                    decision_at=now,
                ),
                EligibilityApplication(
                    conversation_id=conv3.id,
                    property_type=PropertyType.COMMERCIAL,
                    ownership_status=Ownership.JOINT,
                    eligibility_status=EligibilityStatus.LOAN_TRANSFER,
                    decision_at=now,
                ),
            ]
        )

        db.add_all(
            [
                CallRecord(
                    conversation_id=conv1.id,
                    retell_call_id="demo_call_001",
                    call_status=CallStatus.COMPLETED,
                    call_duration=142,
                    transcript="[DEMO] Agent: Good afternoon... Customer: Yes, residential flat...",
                    call_summary="[DEMO] Qualified for ₹50L LAP.",
                ),
                CallRecord(
                    conversation_id=conv2.id,
                    retell_call_id="demo_call_002",
                    call_status=CallStatus.COMPLETED,
                    call_duration=68,
                    transcript="[DEMO] Agent: Namaste... Customer: Kheti ki zameen hai...",
                    call_summary="[DEMO] Disqualified: agricultural property.",
                ),
                CallRecord(
                    conversation_id=conv3.id,
                    retell_call_id="demo_call_003",
                    call_status=CallStatus.COMPLETED,
                    call_duration=85,
                    transcript="[DEMO] Agent: Hello... Customer: Existing loan transfer...",
                    call_summary="[DEMO] Routed to loan transfer specialist.",
                ),
            ]
        )

        db.add_all(
            [
                CallbackRequest(
                    customer_id=c1.id,
                    conversation_id=conv1.id,
                    callback_type="SENIOR_LOAN_EXPERT",
                    status=CallbackStatus.PENDING,
                    notes="[DEMO] Qualified LAP lead.",
                ),
                CallbackRequest(
                    customer_id=c3.id,
                    conversation_id=conv3.id,
                    callback_type="LOAN_TRANSFER_SPECIALIST",
                    status=CallbackStatus.PENDING,
                    notes="[DEMO] Existing LAP balance transfer.",
                ),
            ]
        )

        db.add(
            AuditEvent(
                conversation_id=conv1.id,
                event_type="DECISION_MADE",
                actor="demo_seed",
                details={"eligibility_status": "QUALIFIED"},
            )
        )
        db.commit()
        print("Synthetic demo data seeded successfully.")


if __name__ == "__main__":
    seed_demo_data()
