"""Category E: Webhook security, idempotency, delayed, and missing transcript tests."""

import hashlib
import hmac
import json

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.deps import get_settings
from app.core.config import Settings
from app.core.enums import CallStatus, ConversationStatus, Language
from app.models import CallRecord, Conversation, Customer


def _wh_settings() -> Settings:
    return Settings(
        app_env="test",
        debug=True,
        log_level="WARNING",
        database_url="sqlite+pysqlite:///:memory:",
        retell_api_key="wh_test_key",
        retell_webhook_secret="wh_test_secret",
    )


def _sig(body: bytes, secret: str) -> str:
    ts = "1700000000"
    digest = hmac.new(
        secret.encode("utf-8"), body + ts.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return f"t={ts},v1={digest}"


def test_webhook_invalid_duplicate_delayed_and_missing_transcript(
    client: TestClient, db_session: Session
) -> None:
    settings = _wh_settings()
    client.app.dependency_overrides[get_settings] = lambda: settings

    cust = Customer(
        customer_name="Webhook QA",
        phone_number="+919000001002",
        preferred_language=Language.ENGLISH,
    )
    conv = Conversation(
        customer=cust,
        retell_call_id="retell_qa_wh_1",
        status=ConversationStatus.CREATED,
    )
    db_session.add_all([cust, conv])
    db_session.commit()

    # Invalid signature -> 401
    bad = b'{"event":"call_started","call":{"call_id":"retell_qa_wh_1"}}'
    assert (
        client.post(
            "/api/v1/webhooks/retell",
            content=bad,
            headers={"x-retell-signature": "invalid"},
        ).status_code
        == 401
    )

    # Call ended unexpectedly without transcript
    ended = json.dumps(
        {
            "event": "call_ended",
            "call": {"call_id": "retell_qa_wh_1", "call_status": "ended", "duration_ms": 12000},
        }
    ).encode("utf-8")
    r_end = client.post(
        "/api/v1/webhooks/retell",
        content=ended,
        headers={"x-retell-signature": _sig(ended, settings.retell_webhook_secret)},
    )
    assert r_end.status_code == 200

    # Duplicate call_ended -> duplicate_ignored
    r_dup = client.post(
        "/api/v1/webhooks/retell",
        content=ended,
        headers={"x-retell-signature": _sig(ended, settings.retell_webhook_secret)},
    )
    assert r_dup.json()["data"]["status"] == "duplicate_ignored"

    # Delayed call_started after call_ended must NOT regress COMPLETED back to IN_PROGRESS
    delayed_start = json.dumps(
        {"event": "call_started", "call": {"call_id": "retell_qa_wh_1"}}
    ).encode("utf-8")
    assert (
        client.post(
            "/api/v1/webhooks/retell",
            content=delayed_start,
            headers={
                "x-retell-signature": _sig(delayed_start, settings.retell_webhook_secret)
            },
        ).status_code
        == 200
    )

    rec = db_session.query(CallRecord).filter_by(retell_call_id="retell_qa_wh_1").one()
    assert rec.call_status == CallStatus.COMPLETED
    assert rec.transcript is None
