"""Tests for SQLAlchemy ORM relationships and Alembic migrations."""

from decimal import Decimal
from pathlib import Path

from alembic.config import Config
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import Session

from alembic import command
from app.core.enums import (
    CallbackStatus,
    CallStatus,
    ConversationStatus,
    EligibilityStatus,
    IncomeMode,
    Language,
    Occupation,
    Ownership,
    PropertyType,
)
from app.models import (
    CallbackRequest,
    CallRecord,
    Conversation,
    Customer,
    EligibilityApplication,
)


def test_orm_relationships_and_cascade(db_session: Session) -> None:
    """Verify relationships across Customer, Conversation, Eligibility, CallRecord, CallbackRequest."""
    customer = Customer(
        customer_name="Sample Applicant",
        phone_number="+919000000001",
        preferred_language=Language.HINDI,
    )
    conversation = Conversation(
        customer=customer,
        retell_call_id="retell_test_001",
        status=ConversationStatus.ACTIVE,
        language=Language.HINDI,
        current_question="property_type",
    )
    eligibility = EligibilityApplication(
        conversation=conversation,
        property_type=PropertyType.RESIDENTIAL,
        ownership_status=Ownership.SOLE,
        original_documents_available=True,
        requested_loan_amount=Decimal("4500000.00"),
        occupation=Occupation.SALARIED,
        income_mode=IncomeMode.BANK,
        estimated_market_value=Decimal("9000000.00"),
        requested_tenure_years=15,
        eligibility_status=EligibilityStatus.QUALIFIED,
    )
    call_record = CallRecord(
        conversation=conversation,
        retell_call_id="retell_test_001",
        call_status=CallStatus.COMPLETED,
        call_duration=185,
        transcript="Agent: Namaste... Customer: Haan...",
        recording_url="https://example.invalid/recordings/001.wav",
        call_summary="Customer verified and qualified.",
    )
    callback = CallbackRequest(
        customer=customer,
        conversation=conversation,
        callback_type="SENIOR_LOAN_EXPERT",
        status=CallbackStatus.PENDING,
        notes="Qualified for LAP referral.",
    )

    db_session.add(customer)
    db_session.commit()
    db_session.refresh(customer)

    assert len(customer.conversations) == 1
    assert len(customer.callback_requests) == 1
    assert conversation.eligibility_application is eligibility
    assert conversation.call_records == [call_record]
    assert conversation.callback_requests == [callback]

    db_session.delete(customer)
    db_session.commit()

    assert db_session.query(Conversation).count() == 0
    assert db_session.query(EligibilityApplication).count() == 0
    assert db_session.query(CallRecord).count() == 0
    assert db_session.query(CallbackRequest).count() == 0


def test_alembic_upgrade_and_downgrade(tmp_path: Path, monkeypatch) -> None:
    """Verify initial Alembic migration upgrades and downgrades cleanly."""
    db_file = tmp_path / "alembic_test.db"
    db_url = f"sqlite+pysqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    from app.core.config import get_settings

    get_settings.cache_clear()
    try:
        alembic_cfg = Config("alembic.ini")
        command.upgrade(alembic_cfg, "head")

        engine = create_engine(db_url)
        tables = set(inspect(engine).get_table_names())
        assert {
            "customers",
            "conversations",
            "eligibility_applications",
            "call_records",
            "callback_requests",
            "alembic_version",
        }.issubset(tables)
        engine.dispose()

        command.downgrade(alembic_cfg, "base")
        engine = create_engine(db_url)
        tables_after_downgrade = set(inspect(engine).get_table_names())
        assert "customers" not in tables_after_downgrade
        assert "conversations" not in tables_after_downgrade
        engine.dispose()
    finally:
        get_settings.cache_clear()
