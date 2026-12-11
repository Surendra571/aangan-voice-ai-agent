"""Reliability, idempotency, state consistency, failure handling, and privacy tests."""

import hashlib
import hmac
import json
from datetime import UTC, datetime, timedelta

import httpx
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.api.deps import get_retell_client, get_settings
from app.calls.retention import purge_expired_call_media
from app.conversation.conversation_state import ConversationStateManager
from app.conversation.field_extractor import FieldExtractor
from app.core.config import Settings
from app.core.enums import (
    CallStatus,
    ConversationStatus,
    EligibilityStatus,
    IdentityVerificationStatus,
    Language,
)
from app.integrations.retell.client import RetellClient
from app.models import (
    AuditEvent,
    CallbackRequest,
    CallRecord,
    Conversation,
    Customer,
    EligibilityApplication,
    WebhookEvent,
)
from app.services.decision_service import DecisionService


def _sign(raw_body: bytes, secret: str, ts: str = "1700000000") -> str:
    digest = hmac.new(
        secret.encode("utf-8"),
        raw_body + ts.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return f"t={ts},v1={digest}"


def _reliability_settings() -> Settings:
    return Settings(
        app_env="test",
        debug=True,
        log_level="WARNING",
        database_url="sqlite+pysqlite:///:memory:",
        retell_api_key="test_key",
        retell_webhook_secret="test_wh_secret",
        retell_agent_id="agent_rel_1",
        retell_from_number="+919000099999",
        admin_api_key="super_secret_admin_key",
        data_retention_days=30,
    )


def test_webhook_db_idempotency_and_malformed_payload(
    client: TestClient, db_session: Session
) -> None:
    settings = _reliability_settings()
    client.app.dependency_overrides[get_settings] = lambda: settings

    customer = Customer(
        customer_name="Reliability Customer",
        phone_number="+919000000801",
        preferred_language=Language.ENGLISH,
    )
    conv = Conversation(
        customer=customer,
        retell_call_id="retell_rel_001",
        status=ConversationStatus.CREATED,
    )
    db_session.add_all([customer, conv])
    db_session.commit()

    body = json.dumps(
        {"event": "call_started", "call": {"call_id": "retell_rel_001"}}
    ).encode("utf-8")
    headers = {
        "x-retell-signature": _sign(body, settings.retell_webhook_secret),
        "x-retell-event-id": "evt_provider_123",
        "X-Correlation-ID": "corr-test-001",
    }

    r1 = client.post("/api/v1/webhooks/retell", content=body, headers=headers)
    assert r1.status_code == 200
    assert r1.headers["X-Correlation-ID"] == "corr-test-001"
    assert r1.json()["data"]["status"] == "processed"

    r2 = client.post("/api/v1/webhooks/retell", content=body, headers=headers)
    assert r2.status_code == 200
    assert r2.json()["data"]["status"] == "duplicate_ignored"

    assert db_session.query(WebhookEvent).filter_by(retell_call_id="retell_rel_001").count() == 1
    assert (
        db_session.query(AuditEvent)
        .filter_by(conversation_id=conv.id, event_type="WEBHOOK_PROCESSED")
        .count()
        == 1
    )

    # Malformed webhook payload -> 400 Bad Request
    bad_body = b'{"event": "unknown_event", "call": {}}'
    bad_headers = {"x-retell-signature": _sign(bad_body, settings.retell_webhook_secret)}
    r_bad = client.post("/api/v1/webhooks/retell", content=bad_body, headers=bad_headers)
    assert r_bad.status_code == 400


def test_repeated_functions_and_conflicting_terminal_decisions(
    client: TestClient, db_session: Session
) -> None:
    customer = Customer(
        customer_name="Conflict Customer",
        phone_number="+919000000802",
        preferred_language=Language.ENGLISH,
        identity_verification_status=IdentityVerificationStatus.VERIFIED,
    )
    conv = Conversation(customer=customer, language=Language.ENGLISH)
    elig = EligibilityApplication(conversation=conv)
    db_session.add_all([customer, conv, elig])
    db_session.commit()
    db_session.refresh(conv)

    # Mark LOAN_TRANSFER via function
    lt1 = client.post(
        "/api/v1/retell/functions/create_loan_transfer_referral",
        json={"conversation_id": str(conv.id), "notes": "Existing LAP"},
    )
    assert lt1.status_code == 200
    assert lt1.json()["data"]["eligibility_status"] == "LOAN_TRANSFER"

    # Repeated call is idempotent (no duplicate CallbackRequest)
    lt2 = client.post(
        "/api/v1/retell/functions/create_loan_transfer_referral",
        json={"conversation_id": str(conv.id)},
    )
    assert lt2.status_code == 200
    assert lt2.json()["data"]["idempotent_replay"] is True
    assert (
        db_session.query(CallbackRequest)
        .filter_by(conversation_id=conv.id, callback_type="LOAN_TRANSFER_SPECIALIST")
        .count()
        == 1
    )

    # Attempting ordinary qualification after LOAN_TRANSFER -> 409 Conflict
    conflict_qual = client.post(
        "/api/v1/retell/functions/complete_qualification",
        json={"conversation_id": str(conv.id)},
    )
    assert conflict_qual.status_code == 409

    # Attempting to modify answers after terminal decision -> 409 Conflict
    conflict_upd = client.post(
        "/api/v1/retell/functions/update_eligibility_answer",
        json={"conversation_id": str(conv.id), "property_type": "RESIDENTIAL"},
    )
    assert conflict_upd.status_code == 409


def test_disqualification_is_final_and_incomplete_completed_cannot_qualify(
    client: TestClient, db_session: Session
) -> None:
    customer = Customer(
        customer_name="Disq Customer",
        phone_number="+919000000803",
        preferred_language=Language.ENGLISH,
        identity_verification_status=IdentityVerificationStatus.VERIFIED,
    )
    conv = Conversation(customer=customer, language=Language.ENGLISH)
    elig = EligibilityApplication(conversation=conv)
    db_session.add_all([customer, conv, elig])
    db_session.commit()
    db_session.refresh(conv)

    service = DecisionService(db_session)
    disq = service.process_utterance(conv.id, "Agricultural farmland")
    assert disq.eligibility_status == EligibilityStatus.DISQUALIFIED

    db_session.refresh(elig)
    assert elig.decision_at is not None
    assert "Agricultural" in (elig.disqualification_reason or "")

    # Cannot overwrite DISQUALIFIED with LOAN_TRANSFER or QUALIFIED
    assert (
        client.post(
            "/api/v1/retell/functions/create_loan_transfer_referral",
            json={"conversation_id": str(conv.id)},
        ).status_code
        == 409
    )
    assert (
        client.post(
            "/api/v1/retell/functions/complete_qualification",
            json={"conversation_id": str(conv.id)},
        ).status_code
        == 409
    )

    # Completed conversation with missing answers cannot qualify
    conv2 = Conversation(
        customer=customer,
        status=ConversationStatus.COMPLETED,
        language=Language.ENGLISH,
    )
    elig2 = EligibilityApplication(conversation=conv2)
    db_session.add_all([conv2, elig2])
    db_session.commit()

    blocked = client.post(
        "/api/v1/retell/functions/complete_qualification",
        json={"conversation_id": str(conv2.id)},
    )
    assert blocked.status_code == 200
    assert blocked.json()["data"]["qualified"] is False


def test_interruption_recovery_and_answer_audit_trail(db_session: Session) -> None:
    customer = Customer(
        customer_name="Audit Customer",
        phone_number="+919000000804",
        preferred_language=Language.ENGLISH,
    )
    conv = Conversation(customer=customer, language=Language.ENGLISH)
    elig = EligibilityApplication(conversation=conv)
    db_session.add_all([customer, conv, elig])
    db_session.commit()

    extractor = FieldExtractor()
    manager = ConversationStateManager(db_session)

    manager.apply_extraction(conv.id, extractor.extract("Residential house"))
    manager.apply_extraction(
        conv.id, extractor.extract("Actually commercial shop, not residential")
    )
    manager.mark_interrupted(conv.id)
    manager.resume(conv.id)

    events = [
        e.event_type
        for e in db_session.query(AuditEvent)
        .filter_by(conversation_id=conv.id)
        .order_by(AuditEvent.created_at.asc())
        .all()
    ]
    assert "ANSWER_UPDATED" in events
    assert "ANSWER_CORRECTED" in events
    assert "CONVERSATION_INTERRUPTED" in events
    assert "CONVERSATION_RECOVERED" in events


def test_provider_timeout_and_database_unavailable_handling(
    client: TestClient, db_session: Session
) -> None:
    settings = _reliability_settings()
    customer = Customer(
        customer_name="Timeout Customer",
        phone_number="+919000000805",
        preferred_language=Language.ENGLISH,
    )
    db_session.add(customer)
    db_session.commit()

    attempts = {"count": 0}

    def _timeout_transport(request: httpx.Request) -> httpx.Response:
        attempts["count"] += 1
        raise httpx.ReadTimeout("Retell timed out", request=request)

    mock_client = RetellClient(
        settings, transport=httpx.MockTransport(_timeout_transport)
    )
    client.app.dependency_overrides[get_settings] = lambda: settings
    client.app.dependency_overrides[get_retell_client] = lambda: mock_client

    resp = client.post(
        "/api/v1/calls/outbound",
        json={"customer_id": str(customer.id), "authorized": True},
    )
    assert resp.status_code == 502
    assert resp.json()["error"]["code"] == "EXTERNAL_INTEGRATION_ERROR"
    assert attempts["count"] == 2  # initial attempt + 1 retry

    # Simulate database OperationalError -> 503 Service Unavailable
    from app.api.deps import get_customer_service

    class _FailingCustomerService:
        def list_customers(self, **_kwargs):
            raise OperationalError("SELECT 1", {}, Exception("db timeout"))

    client.app.dependency_overrides[get_customer_service] = lambda: _FailingCustomerService()
    db_err_resp = client.get("/api/v1/customers")
    assert db_err_resp.status_code == 503
    assert db_err_resp.json()["error"]["code"] == "DATABASE_UNAVAILABLE"


def test_transcript_privacy_media_access_and_retention(
    client: TestClient, db_session: Session
) -> None:
    settings = _reliability_settings()
    client.app.dependency_overrides[get_settings] = lambda: settings

    customer = Customer(
        customer_name="Privacy Customer",
        phone_number="+919000000806",
        preferred_language=Language.ENGLISH,
    )
    conv = Conversation(customer=customer, language=Language.ENGLISH)
    old_call = CallRecord(
        conversation=conv,
        retell_call_id="retell_old_001",
        call_status=CallStatus.COMPLETED,
        call_duration=60,
        transcript="Sensitive old transcript",
        recording_url="https://private.retell.invalid/old.wav",
        created_at=datetime.now(UTC) - timedelta(days=45),
    )
    recent_call = CallRecord(
        conversation=conv,
        retell_call_id="retell_new_001",
        call_status=CallStatus.COMPLETED,
        call_duration=90,
        transcript="Sensitive recent transcript",
        recording_url="https://private.retell.invalid/new.wav",
    )
    db_session.add_all([customer, conv, old_call, recent_call])
    db_session.commit()

    # Public endpoint withholds transcript and recording_url
    pub = client.get(f"/api/v1/calls/{recent_call.id}")
    assert pub.status_code == 200
    pub_data = pub.json()["data"]
    assert pub_data["has_transcript"] is True
    assert pub_data["has_recording"] is True
    assert "transcript" not in pub_data
    assert "recording_url" not in pub_data

    # Media access requires valid X-Admin-Key
    assert client.get(f"/api/v1/calls/{recent_call.id}/media-access").status_code == 401
    assert (
        client.get(
            f"/api/v1/calls/{recent_call.id}/media-access",
            headers={"X-Admin-Key": "wrong_key"},
        ).status_code
        == 403
    )

    auth_resp = client.get(
        f"/api/v1/calls/{recent_call.id}/media-access",
        headers={"X-Admin-Key": settings.admin_api_key},
    )
    assert auth_resp.status_code == 200
    assert auth_resp.json()["data"]["transcript"] == "Sensitive recent transcript"
    assert (
        auth_resp.json()["data"]["recording_url"]
        == "https://private.retell.invalid/new.wav"
    )

    # Retention policy purges old_call (>30 days) while preserving recent_call & metadata
    purged = purge_expired_call_media(
        db_session, retention_days=settings.data_retention_days
    )
    assert purged == 1
    db_session.refresh(old_call)
    db_session.refresh(recent_call)
    assert old_call.transcript is None
    assert old_call.recording_url is None
    assert old_call.call_duration == 60
    assert recent_call.transcript == "Sensitive recent transcript"
