"""Integration tests for Retell AI outbound calls, webhooks, agent config, and custom functions."""

import hashlib
import hmac
import json
from uuid import uuid4

import httpx
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.deps import get_retell_client, get_settings
from app.core.config import Settings
from app.core.enums import CallStatus, ConversationStatus, EligibilityStatus, Language
from app.integrations.retell.client import RetellClient
from app.models import CallRecord, Conversation, Customer, EligibilityApplication


def _sign_payload(raw_body: bytes, secret: str, timestamp: str = "1700000000") -> str:
    digest = hmac.new(
        secret.encode("utf-8"),
        raw_body + timestamp.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return f"t={timestamp},v1={digest}"


def _retell_settings() -> Settings:
    return Settings(
        app_env="test",
        debug=True,
        log_level="WARNING",
        database_url="sqlite+pysqlite:///:memory:",
        retell_api_key="test_retell_api_key",
        retell_webhook_secret="test_webhook_secret",
        retell_agent_id="agent_test_123",
        retell_from_number="+919000099999",
        retell_agent_name="Ananya",
        retell_agent_gender="female",
    )


def test_agent_config_retrieval_never_exposes_secrets(client: TestClient) -> None:
    resp = client.get("/api/v1/retell/agent-config?language=hi")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["language"] == "hi"
    assert data["agent_name"] == "Ananya"
    assert len(data["custom_functions"]) == 8
    assert "api_key" not in json.dumps(data).lower()


def test_outbound_call_success_and_validation(
    client: TestClient, db_session: Session
) -> None:
    customer = Customer(
        customer_name="Outbound Sample",
        phone_number="+919000000701",
        preferred_language=Language.ENGLISH,
    )
    db_session.add(customer)
    db_session.commit()
    db_session.refresh(customer)

    # Missing Retell config returns 503
    unconfigured_resp = client.post(
        "/api/v1/calls/outbound",
        json={"customer_id": str(customer.id), "authorized": True},
    )
    assert unconfigured_resp.status_code == 503

    # Unauthorized returns 403
    unauth_resp = client.post(
        "/api/v1/calls/outbound",
        json={"customer_id": str(customer.id), "authorized": False},
    )
    assert unauth_resp.status_code == 403

    # Mock Retell API transport
    def _mock_transport(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v2/create-phone-call"
        body = json.loads(request.content.decode("utf-8"))
        assert body["to_number"] == "+919000000701"
        return httpx.Response(
            201,
            json={
                "call_id": "retell_call_mock_001",
                "call_status": "registered",
                "agent_id": "agent_test_123",
            },
        )

    settings = _retell_settings()
    mock_client = RetellClient(settings, transport=httpx.MockTransport(_mock_transport))
    client.app.dependency_overrides[get_settings] = lambda: settings
    client.app.dependency_overrides[get_retell_client] = lambda: mock_client

    ok_resp = client.post(
        "/api/v1/calls/outbound",
        json={"customer_id": str(customer.id), "authorized": True},
    )
    assert ok_resp.status_code == 201
    out_data = ok_resp.json()["data"]
    assert out_data["retell_call_id"] == "retell_call_mock_001"
    assert out_data["call_status"] == "INITIATED"

    # Duplicate active call returns 409
    dup_resp = client.post(
        "/api/v1/calls/outbound",
        json={"customer_id": str(customer.id), "authorized": True},
    )
    assert dup_resp.status_code == 409

    # Non-existent customer returns 404
    missing_resp = client.post(
        "/api/v1/calls/outbound",
        json={"customer_id": str(uuid4()), "authorized": True},
    )
    assert missing_resp.status_code == 404


def test_webhook_signature_idempotency_and_lifecycle(
    client: TestClient, db_session: Session
) -> None:
    settings = _retell_settings()
    client.app.dependency_overrides[get_settings] = lambda: settings

    customer = Customer(
        customer_name="Webhook Sample",
        phone_number="+919000000702",
        preferred_language=Language.HINDI,
    )
    conv = Conversation(
        customer=customer,
        retell_call_id="retell_wh_001",
        status=ConversationStatus.CREATED,
        language=Language.HINDI,
    )
    call_rec = CallRecord(
        conversation=conv,
        retell_call_id="retell_wh_001",
        call_status=CallStatus.INITIATED,
    )
    db_session.add_all([customer, conv, call_rec])
    db_session.commit()

    started_body = json.dumps(
        {"event": "call_started", "call": {"call_id": "retell_wh_001"}}
    ).encode("utf-8")

    # Invalid signature -> 401
    bad_sig = client.post(
        "/api/v1/webhooks/retell",
        content=started_body,
        headers={"x-retell-signature": "t=1700000000,v1=invalid"},
    )
    assert bad_sig.status_code == 401

    # Valid call_started
    ok_start = client.post(
        "/api/v1/webhooks/retell",
        content=started_body,
        headers={
            "x-retell-signature": _sign_payload(
                started_body, settings.retell_webhook_secret
            )
        },
    )
    assert ok_start.status_code == 200
    assert ok_start.json()["data"]["status"] == "processed"

    # Duplicate call_started -> duplicate_ignored
    dup_start = client.post(
        "/api/v1/webhooks/retell",
        content=started_body,
        headers={
            "x-retell-signature": _sign_payload(
                started_body, settings.retell_webhook_secret
            )
        },
    )
    assert dup_start.status_code == 200
    assert dup_start.json()["data"]["status"] == "duplicate_ignored"

    # call_ended with private recording_url and transcript
    ended_body = json.dumps(
        {
            "event": "call_ended",
            "call": {
                "call_id": "retell_wh_001",
                "call_status": "ended",
                "duration_ms": 95000,
                "transcript": "Agent: Namaste... Customer: Haan...",
                "recording_url": "https://private.retell.invalid/secret-audio.wav",
            },
        }
    ).encode("utf-8")
    ok_end = client.post(
        "/api/v1/webhooks/retell",
        content=ended_body,
        headers={
            "x-retell-signature": _sign_payload(
                ended_body, settings.retell_webhook_secret
            )
        },
    )
    assert ok_end.status_code == 200

    # call_analyzed
    analyzed_body = json.dumps(
        {
            "event": "call_analyzed",
            "call": {
                "call_id": "retell_wh_001",
                "call_analysis": {"call_summary": "Qualified customer for ₹50L LAP."},
            },
        }
    ).encode("utf-8")
    ok_analyzed = client.post(
        "/api/v1/webhooks/retell",
        content=analyzed_body,
        headers={
            "x-retell-signature": _sign_payload(
                analyzed_body, settings.retell_webhook_secret
            )
        },
    )
    assert ok_analyzed.status_code == 200

    # Verify private recording_url is stored in DB but NOT exposed via public API
    db_session.refresh(call_rec)
    assert call_rec.recording_url == "https://private.retell.invalid/secret-audio.wav"
    assert call_rec.call_duration == 95
    assert call_rec.call_summary == "Qualified customer for ₹50L LAP."

    api_call = client.get(f"/api/v1/calls/{call_rec.id}").json()["data"]
    assert api_call["has_recording"] is True
    assert "recording_url" not in api_call


def test_webhook_failed_call_and_out_of_order(
    client: TestClient, db_session: Session
) -> None:
    settings = _retell_settings()
    client.app.dependency_overrides[get_settings] = lambda: settings

    customer = Customer(
        customer_name="Failed Call Sample",
        phone_number="+919000000703",
        preferred_language=Language.ENGLISH,
    )
    conv = Conversation(
        customer=customer,
        retell_call_id="retell_wh_fail_001",
        status=ConversationStatus.CREATED,
    )
    db_session.add_all([customer, conv])
    db_session.commit()

    # Out-of-order: call_ended arrives first with failed status
    ended_body = json.dumps(
        {
            "event": "call_ended",
            "call": {"call_id": "retell_wh_fail_001", "call_status": "failed"},
        }
    ).encode("utf-8")
    assert (
        client.post(
            "/api/v1/webhooks/retell",
            content=ended_body,
            headers={
                "x-retell-signature": _sign_payload(
                    ended_body, settings.retell_webhook_secret
                )
            },
        ).status_code
        == 200
    )

    # Delayed call_started must NOT regress FAILED back to ACTIVE/IN_PROGRESS
    started_body = json.dumps(
        {"event": "call_started", "call": {"call_id": "retell_wh_fail_001"}}
    ).encode("utf-8")
    assert (
        client.post(
            "/api/v1/webhooks/retell",
            content=started_body,
            headers={
                "x-retell-signature": _sign_payload(
                    started_body, settings.retell_webhook_secret
                )
            },
        ).status_code
        == 200
    )

    db_session.refresh(conv)
    assert conv.status == ConversationStatus.FAILED


def test_retell_custom_functions_end_to_end_and_errors(
    client: TestClient, db_session: Session
) -> None:
    customer = Customer(
        customer_name="Function Sample",
        phone_number="+919000000704",
        preferred_language=Language.ENGLISH,
    )
    conv = Conversation(customer=customer, language=Language.ENGLISH)
    elig = EligibilityApplication(conversation=conv)
    db_session.add_all([customer, conv, elig])
    db_session.commit()
    db_session.refresh(conv)

    # Unknown function -> 404
    assert (
        client.post(
            "/api/v1/retell/functions/nonexistent_fn",
            json={"conversation_id": str(conv.id)},
        ).status_code
        == 404
    )

    # Complete qualification before filling fields -> blocked (qualified=False)
    blocked = client.post(
        "/api/v1/retell/functions/complete_qualification",
        json={"args": {"conversation_id": str(conv.id)}},
    )
    assert blocked.status_code == 200
    assert blocked.json()["data"]["qualified"] is False

    # 1. verify_customer
    ver = client.post(
        "/api/v1/retell/functions/verify_customer",
        json={"args": {"conversation_id": str(conv.id), "verified": True}},
    )
    assert ver.status_code == 200
    assert ver.json()["data"]["identity_verification_status"] == "VERIFIED"

    # 2. update_eligibility_answer (structured fields)
    upd = client.post(
        "/api/v1/retell/functions/update_eligibility_answer",
        json={
            "args": {
                "conversation_id": str(conv.id),
                "property_type": "RESIDENTIAL",
                "ownership_status": "SOLE",
                "original_documents_available": True,
                "requested_loan_amount": 5000000,
                "occupation": "SALARIED",
                "income_mode": "BANK",
                "estimated_market_value": 12000000,
                "requested_tenure_years": 10,
            }
        },
    )
    assert upd.status_code == 200
    assert upd.json()["data"]["current_question"] is None

    # 3. get_next_question
    nxt = client.post(
        "/api/v1/retell/functions/get_next_question",
        json={"conversation_id": str(conv.id)},
    )
    assert nxt.status_code == 200
    assert nxt.json()["data"]["all_questions_answered"] is True

    # 4. get_conversation_state
    state = client.post(
        "/api/v1/retell/functions/get_conversation_state",
        json={"conversation_id": str(conv.id)},
    )
    assert state.status_code == 200
    assert state.json()["data"]["identity_verification_status"] == "VERIFIED"

    # 5. evaluate_eligibility
    ev = client.post(
        "/api/v1/retell/functions/evaluate_eligibility",
        json={"conversation_id": str(conv.id)},
    )
    assert ev.status_code == 200
    assert ev.json()["data"]["eligibility_status"] == EligibilityStatus.QUALIFIED.value

    # 6. complete_qualification
    done = client.post(
        "/api/v1/retell/functions/complete_qualification",
        json={"conversation_id": str(conv.id)},
    )
    assert done.status_code == 200
    assert done.json()["data"]["qualified"] is True
    assert done.json()["data"]["callback_type"] == "SENIOR_LOAN_EXPERT"
