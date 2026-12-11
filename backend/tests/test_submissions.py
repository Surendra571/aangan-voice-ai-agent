"""Automated tests for call recording export, transcript formatting, manifest, and prompt export."""

import hashlib
import hmac
import json
from pathlib import Path

import httpx
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.deps import get_retell_client, get_settings
from app.core.config import Settings
from app.core.enums import (
    CallStatus,
    ConversationStatus,
    EligibilityStatus,
    Language,
    PropertyType,
)
from app.integrations.retell.client import RetellClient
from app.models import CallRecord, Conversation, Customer, EligibilityApplication, SubmissionExport
from app.submissions.audio import resolve_versioned_path, validate_mp3_bytes
from app.submissions.exporter import SubmissionExporter

FAKE_MP3_BYTES = b"ID3\x03\x00\x00\x00\x00\x00\x00" + b"\xff\xfb\x90\x00" * 16


def _sub_settings(tmp_path: Path) -> Settings:
    return Settings(
        app_env="test",
        debug=True,
        log_level="WARNING",
        database_url="sqlite+pysqlite:///:memory:",
        retell_api_key="sub_test_key",
        retell_webhook_secret="sub_wh_secret",
        retell_agent_id="agent_sub_001",
        retell_from_number="+919000099999",
        admin_api_key="sub_admin_key",
        submission_output_dir=str(tmp_path / "Aangan_Capital_LAP_Submission"),
    )


def _seed_call(
    db_session: Session,
    *,
    call_id: str,
    scenario_id: str,
    phone: str,
    language: Language = Language.ENGLISH,
    transcript: str | None = "Agent: Hello.\n\nCustomer: Residential property.",
    recording_url: str | None = "https://mock.retell.invalid/audio.mp3",
    eligibility_status: EligibilityStatus = EligibilityStatus.DISQUALIFIED,
    disq_reason: str | None = "Agricultural property is not eligible.",
) -> Conversation:
    cust = Customer(
        customer_name="Submission QA",
        phone_number=phone,
        preferred_language=language,
    )
    conv = Conversation(
        customer=cust,
        retell_call_id=call_id,
        status=ConversationStatus.COMPLETED,
        language=language,
        state_metadata={"scenario_id": scenario_id},
    )
    elig = EligibilityApplication(
        conversation=conv,
        property_type=PropertyType.AGRICULTURAL,
        eligibility_status=eligibility_status,
        disqualification_reason=disq_reason,
    )
    rec = CallRecord(
        conversation=conv,
        retell_call_id=call_id,
        call_status=CallStatus.COMPLETED,
        call_duration=45,
        transcript=transcript,
        recording_url=recording_url,
    )
    db_session.add_all([cust, conv, elig, rec])
    db_session.commit()
    db_session.refresh(conv)
    return conv


def test_1_2_14_successful_recording_transcript_and_manifest(
    client: TestClient, db_session: Session, tmp_path: Path
) -> None:
    settings = _sub_settings(tmp_path)

    def _transport(request: httpx.Request) -> httpx.Response:
        if "audio.mp3" in str(request.url):
            return httpx.Response(
                200, content=FAKE_MP3_BYTES, headers={"content-type": "audio/mpeg"}
            )
        return httpx.Response(404)

    mock_client = RetellClient(settings, transport=httpx.MockTransport(_transport))
    client.app.dependency_overrides[get_settings] = lambda: settings
    client.app.dependency_overrides[get_retell_client] = lambda: mock_client

    _seed_call(
        db_session,
        call_id="call_agri_001",
        scenario_id="Agricultural_Property",
        phone="+919000002001",
    )

    # Unauthorized blocked (401 / 403)
    assert client.post("/api/v1/submissions/export/call_agri_001").status_code == 401
    assert (
        client.post(
            "/api/v1/submissions/export/call_agri_001",
            headers={"X-Admin-Key": "wrong"},
        ).status_code
        == 403
    )

    resp = client.post(
        "/api/v1/submissions/export/call_agri_001",
        headers={"X-Admin-Key": settings.admin_api_key},
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["recording_export_status"] == "COMPLETED"
    assert data["transcript_export_status"] == "COMPLETED"
    assert data["recording_filename"] == "Agricultural_Property.mp3"
    assert data["transcript_filename"] == "Agricultural_Property.txt"

    base = Path(settings.submission_output_dir)
    mp3_file = base / "01_Call_Recordings" / "Agricultural_Property.mp3"
    txt_file = base / "02_Transcripts" / "Agricultural_Property.txt"
    manifest_file = base / "submission_manifest.json"

    assert mp3_file.exists() and validate_mp3_bytes(mp3_file.read_bytes())
    txt_content = txt_file.read_text(encoding="utf-8")
    assert "AANGAN CAPITAL — LAP QUALIFICATION" in txt_content
    assert "Scenario: Agricultural_Property" in txt_content
    assert "https://mock.retell.invalid" not in txt_content  # never expose private URL

    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    assert len(manifest["scenarios"]) == 8
    agri_entry = next(
        s for s in manifest["scenarios"] if s["scenario_id"] == "Agricultural_Property"
    )
    assert agri_entry["recording_export_status"] == "COMPLETED"
    assert agri_entry["actual_outcome"] == "DISQUALIFIED"


def test_3_4_10_missing_recording_missing_transcript_and_retry_success(
    db_session: Session, tmp_path: Path
) -> None:
    settings = _sub_settings(tmp_path)

    calls_made = {"get_call": 0}

    def _transport_missing(request: httpx.Request) -> httpx.Response:
        calls_made["get_call"] += 1
        return httpx.Response(200, json={"call_id": "call_miss_001"})

    mock_missing = RetellClient(
        settings, transport=httpx.MockTransport(_transport_missing)
    )
    _seed_call(
        db_session,
        call_id="call_miss_001",
        scenario_id="Missing_Documents",
        phone="+919000002002",
        transcript=None,
        recording_url=None,
    )

    exporter = SubmissionExporter(db_session, settings, retell_client=mock_missing)
    row = exporter.export_call("call_miss_001")
    assert row.recording_export_status == "PENDING"
    assert row.transcript_export_status == "UNAVAILABLE"
    assert not (
        Path(settings.submission_output_dir)
        / "01_Call_Recordings"
        / "Missing_Documents.mp3"
    ).exists()
    txt = (
        Path(settings.submission_output_dir) / "02_Transcripts" / "Missing_Documents.txt"
    ).read_text(encoding="utf-8")
    assert "Transcript data unavailable." in txt

    # Retry succeeds once Retell returns recording_url and transcript
    def _transport_ready(request: httpx.Request) -> httpx.Response:
        if "/v2/get-call/" in str(request.url):
            return httpx.Response(
                200,
                json={
                    "call_id": "call_miss_001",
                    "recording_url": "https://mock.retell.invalid/ready.mp3",
                    "transcript": "Agent: Do you have original papers?\nCustomer: No.",
                },
            )
        return httpx.Response(
            200, content=FAKE_MP3_BYTES, headers={"content-type": "audio/mpeg"}
        )

    exporter_ready = SubmissionExporter(
        db_session,
        settings,
        retell_client=RetellClient(
            settings, transport=httpx.MockTransport(_transport_ready)
        ),
    )
    row2 = exporter_ready.export_call("call_miss_001")
    assert row2.recording_export_status == "COMPLETED"
    assert row2.transcript_export_status == "COMPLETED"
    assert row2.attempt_count == 2


def test_5_duplicate_webhook_and_6_13_versioned_filenames(
    client: TestClient, db_session: Session, tmp_path: Path
) -> None:
    settings = _sub_settings(tmp_path)

    def _transport(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, content=FAKE_MP3_BYTES, headers={"content-type": "audio/mpeg"}
        )

    mock_client = RetellClient(settings, transport=httpx.MockTransport(_transport))
    client.app.dependency_overrides[get_settings] = lambda: settings
    client.app.dependency_overrides[get_retell_client] = lambda: mock_client

    _seed_call(
        db_session,
        call_id="call_dup_001",
        scenario_id="Cash_Income",
        phone="+919000002003",
        recording_url="https://mock.retell.invalid/cash1.mp3",
    )

    body = json.dumps(
        {
            "event": "call_ended",
            "call": {
                "call_id": "call_dup_001",
                "call_status": "ended",
                "metadata": {"scenario_id": "Cash_Income"},
            },
        }
    ).encode("utf-8")
    ts = "1700000000"
    sig = f"t={ts},v1=" + hmac.new(
        settings.retell_webhook_secret.encode("utf-8"),
        body + ts.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    r1 = client.post(
        "/api/v1/webhooks/retell", content=body, headers={"x-retell-signature": sig}
    )
    assert r1.status_code == 200
    assert r1.json()["data"]["status"] == "processed"

    r2 = client.post(
        "/api/v1/webhooks/retell", content=body, headers={"x-retell-signature": sig}
    )
    assert r2.status_code == 200
    assert r2.json()["data"]["status"] == "duplicate_ignored"
    assert db_session.query(SubmissionExport).filter_by(retell_call_id="call_dup_001").count() == 1

    # Second call for same scenario creates versioned _v2.mp3 without overwriting primary
    _seed_call(
        db_session,
        call_id="call_dup_002",
        scenario_id="Cash_Income",
        phone="+919000002004",
        recording_url="https://mock.retell.invalid/cash2.mp3",
    )
    exporter = SubmissionExporter(db_session, settings, retell_client=mock_client)
    second_row = exporter.export_call("call_dup_002")
    assert second_row.recording_filename == "Cash_Income_v2.mp3"
    assert second_row.transcript_filename == "Cash_Income_v2.txt"

    # Unit check on resolve_versioned_path
    rec_dir = Path(settings.submission_output_dir) / "01_Call_Recordings"
    assert resolve_versioned_path(rec_dir, "Cash_Income", ".mp3").name == "Cash_Income_v3.mp3"


def test_7_8_9_12_invalid_scenario_failed_download_timeout_and_mp3_validation(
    client: TestClient, db_session: Session, tmp_path: Path
) -> None:
    settings = _sub_settings(tmp_path)
    client.app.dependency_overrides[get_settings] = lambda: settings

    _seed_call(
        db_session,
        call_id="call_err_001",
        scenario_id="Successful_Eligibility",
        phone="+919000002005",
        recording_url="https://mock.retell.invalid/bad.mp3",
    )

    # 7. Incorrect scenario identifier -> 404
    bad_sc = client.post(
        "/api/v1/submissions/export/call_err_001?scenario_id=Invalid_Scenario",
        headers={"X-Admin-Key": settings.admin_api_key},
    )
    assert bad_sc.status_code == 404

    # 12. MP3 validation rejects non-MP3 bytes (e.g. plain text / empty)
    assert validate_mp3_bytes(b"") is False
    assert validate_mp3_bytes(b"NOT_AN_MP3") is False
    assert validate_mp3_bytes(FAKE_MP3_BYTES) is True

    # 8. Failed recording download (invalid bytes / HTTP 404) -> FAILED, no empty MP3
    def _bad_download(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404)

    exporter_fail = SubmissionExporter(
        db_session,
        settings,
        retell_client=RetellClient(settings, transport=httpx.MockTransport(_bad_download)),
    )
    fail_row = exporter_fail.export_call("call_err_001")
    assert fail_row.recording_export_status == "FAILED"
    assert fail_row.last_error is not None
    assert not (
        Path(settings.submission_output_dir)
        / "01_Call_Recordings"
        / "Successful_Eligibility.mp3"
    ).exists()

    # 9. Retell API timeout on get_call handled gracefully
    _seed_call(
        db_session,
        call_id="call_timeout_001",
        scenario_id="Unclear_Speech",
        phone="+919000002006",
        recording_url=None,
    )

    def _timeout_transport(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timeout", request=request)

    exporter_to = SubmissionExporter(
        db_session,
        settings,
        retell_client=RetellClient(
            settings, transport=httpx.MockTransport(_timeout_transport)
        ),
    )
    to_row = exporter_to.export_call("call_timeout_001")
    assert to_row.recording_export_status == "PENDING"
    assert "ReadTimeout" in (to_row.last_error or "")


def test_11_15_hindi_preservation_prompt_export_and_status_endpoints(
    client: TestClient, db_session: Session, tmp_path: Path
) -> None:
    settings = _sub_settings(tmp_path)

    def _transport(request: httpx.Request) -> httpx.Response:
        if "/get-agent/" in str(request.url):
            return httpx.Response(
                200,
                json={"agent_id": "agent_sub_001", "general_prompt": "LIVE RETELL PROMPT"},
            )
        return httpx.Response(
            200, content=FAKE_MP3_BYTES, headers={"content-type": "audio/mpeg"}
        )

    mock_client = RetellClient(settings, transport=httpx.MockTransport(_transport))
    client.app.dependency_overrides[get_settings] = lambda: settings
    client.app.dependency_overrides[get_retell_client] = lambda: mock_client

    hindi_dialogue = "Agent: नमस्ते जी।\n\nCustomer: मेरा घर रेजिडेंशियल है, 50 लाख लोन चाहिए।"
    _seed_call(
        db_session,
        call_id="call_hi_001",
        scenario_id="Hindi_Test",
        phone="+919000002007",
        language=Language.HINDI,
        transcript=hindi_dialogue,
        eligibility_status=EligibilityStatus.QUALIFIED,
        disq_reason=None,
    )

    # Export Hindi call
    exp_resp = client.post(
        "/api/v1/submissions/export/call_hi_001",
        headers={"X-Admin-Key": settings.admin_api_key},
    )
    assert exp_resp.status_code == 200
    hi_txt = (
        Path(settings.submission_output_dir) / "02_Transcripts" / "Hindi_Test.txt"
    ).read_text(encoding="utf-8")
    assert "Language: Hindi" in hi_txt
    assert "मेरा घर रेजिडेंशियल है" in hi_txt

    # 15. Export prompt matches live Retell agent prompt and includes metadata
    prompt_resp = client.post(
        "/api/v1/submissions/export-prompt",
        headers={"X-Admin-Key": settings.admin_api_key},
    )
    assert prompt_resp.status_code == 200
    p_data = prompt_resp.json()["data"]
    assert p_data["prompt_source"] == "retell_agent_api"
    exported_prompt = (
        Path(settings.submission_output_dir)
        / "03_Prompts"
        / "Aangan_LAP_System_Prompt.md"
    ).read_text(encoding="utf-8")
    assert "LIVE RETELL PROMPT" in exported_prompt
    assert "Retell Agent ID: agent_sub_001" in exported_prompt
    assert f"Prompt SHA-256: {p_data['prompt_hash']}" in exported_prompt

    # Status, scenarios, manifest, download-status endpoints
    assert (
        client.get(
            "/api/v1/submissions/scenarios",
            headers={"X-Admin-Key": settings.admin_api_key},
        ).status_code
        == 200
    )
    st = client.get(
        "/api/v1/submissions/status",
        headers={"X-Admin-Key": settings.admin_api_key},
    )
    assert st.status_code == 200
    assert st.json()["data"]["total_scenarios"] == 8
    assert st.json()["data"]["completed_recordings"] == 1
    assert st.json()["data"]["prompt_export_status"] == "COMPLETED"

    dl = client.get(
        "/api/v1/submissions/download-status",
        headers={"X-Admin-Key": settings.admin_api_key},
    )
    assert dl.status_code == 200
    assert len(dl.json()["data"]) == 1

    mf = client.get(
        "/api/v1/submissions/manifest",
        headers={"X-Admin-Key": settings.admin_api_key},
    )
    assert mf.status_code == 200
    assert len(mf.json()["data"]["scenarios"]) == 8
