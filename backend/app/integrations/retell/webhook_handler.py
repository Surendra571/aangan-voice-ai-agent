"""Retell AI webhook signature verification and database-idempotent event processing."""

import hashlib
import hmac
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.context import get_correlation_id
from app.core.enums import CallStatus, ConversationStatus
from app.core.exceptions import AanganError
from app.core.logging import get_logger
from app.integrations.retell.client import RetellClient
from app.integrations.retell.schemas import RetellWebhookEvent
from app.models.audit_event import AuditEvent
from app.models.call_record import CallRecord
from app.models.conversation import Conversation
from app.models.webhook_event import WebhookEvent

logger = get_logger(__name__)

_TERMINAL_CALL_STATUSES = {CallStatus.COMPLETED, CallStatus.FAILED, CallStatus.NO_ANSWER}
_TERMINAL_CONV_STATUSES = {ConversationStatus.COMPLETED, ConversationStatus.FAILED}


class RetellWebhookHandler:
    """Verifies Retell webhook signatures and processes call lifecycle events idempotently."""

    def __init__(
        self,
        db: Session,
        settings: Settings,
        *,
        retell_client: RetellClient | None = None,
    ) -> None:
        self._db = db
        self._settings = settings
        self._retell_client = retell_client
        self._secret = settings.retell_webhook_secret or settings.retell_api_key

    def verify_signature(self, raw_body: bytes, signature: str | None) -> bool:
        """Verify Retell x-retell-signature header using HMAC-SHA256."""
        if not self._secret or not signature:
            return False

        sig = signature.strip()
        secret_bytes = self._secret.encode("utf-8")

        if "v1=" in sig:
            parts: dict[str, str] = {}
            for segment in sig.split(","):
                if "=" in segment:
                    k, v = segment.split("=", 1)
                    parts[k.strip()] = v.strip()
            timestamp = parts.get("t", "")
            v1_digest = parts.get("v1", "")
            if not timestamp or not v1_digest:
                return False
            expected = hmac.new(
                secret_bytes,
                raw_body + timestamp.encode("utf-8"),
                hashlib.sha256,
            ).hexdigest()
            return hmac.compare_digest(expected, v1_digest)

        expected_plain = hmac.new(secret_bytes, raw_body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected_plain, sig)

    def handle_event(
        self,
        event: RetellWebhookEvent,
        *,
        raw_body: bytes | None = None,
        provider_event_id: str | None = None,
    ) -> dict[str, Any]:
        """Process a Retell webhook event with DB unique-constraint idempotency."""
        call_id = event.call.call_id
        payload_hash = hashlib.sha256(
            raw_body if raw_body is not None else event.model_dump_json().encode("utf-8")
        ).hexdigest()
        effective_event_id = provider_event_id or self._build_event_key(event)

        conversation = self._db.scalar(
            select(Conversation).where(Conversation.retell_call_id == call_id)
        )

        # Database-enforced deduplication via unique constraint (provider, provider_event_id)
        webhook_row = WebhookEvent(
            provider="retell",
            provider_event_id=effective_event_id,
            event_type=event.event,
            retell_call_id=call_id,
            conversation_id=conversation.id if conversation is not None else None,
            payload_hash=payload_hash,
            status="processed" if conversation is not None else "ignored_unknown_call",
        )
        try:
            with self._db.begin_nested():
                self._db.add(webhook_row)
                self._db.flush()
        except IntegrityError:
            logger.info(
                "retell.webhook_duplicate_ignored",
                webhook_event=event.event,
                provider_event_id=effective_event_id,
                retell_call_id=call_id,
                correlation_id=get_correlation_id(),
            )
            return {
                "status": "duplicate_ignored",
                "event": event.event,
                "call_id": call_id,
            }

        if conversation is None:
            self._db.commit()
            logger.warning(
                "retell.webhook_unknown_call",
                webhook_event=event.event,
                retell_call_id=call_id,
                correlation_id=get_correlation_id(),
            )
            return {"status": "ignored_unknown_call", "call_id": call_id}

        call_record = self._db.scalar(
            select(CallRecord).where(CallRecord.retell_call_id == call_id)
        )
        if call_record is None:
            call_record = CallRecord(
                conversation_id=conversation.id,
                retell_call_id=call_id,
                call_status=CallStatus.INITIATED,
            )
            self._db.add(call_record)
            self._db.flush()

        if event.event == "call_started":
            self._apply_call_started(conversation, call_record)
        elif event.event == "transcript_updated":
            if event.call.transcript:
                call_record.transcript = event.call.transcript
        elif event.event == "call_ended":
            self._apply_call_ended(conversation, call_record, event)
        elif event.event == "call_analyzed":
            self._apply_call_analyzed(call_record, event)

        # Persist scenario_id from webhook metadata if provided
        scenario_from_meta = event.call.metadata.get("scenario_id")
        if isinstance(scenario_from_meta, str) and scenario_from_meta.strip():
            meta = dict(conversation.state_metadata or {})
            meta["scenario_id"] = scenario_from_meta.strip()
            conversation.state_metadata = meta

        self._db.add(
            AuditEvent(
                conversation_id=conversation.id,
                event_type="WEBHOOK_PROCESSED",
                actor="retell_webhook",
                correlation_id=get_correlation_id(),
                details={
                    "webhook_event": event.event,
                    "provider_event_id": effective_event_id,
                    "call_status": call_record.call_status.value,
                },
            )
        )
        self._db.commit()

        # Automatically export recording & transcript when a scenario-tagged call ends
        if event.event in {"call_ended", "call_analyzed"}:
            conv_meta = dict(conversation.state_metadata or {})
            if conv_meta.get("scenario_id"):
                try:
                    from app.submissions.exporter import SubmissionExporter

                    SubmissionExporter(
                        self._db,
                        self._settings,
                        retell_client=self._retell_client,
                    ).export_call(call_id)
                except (AanganError, OSError) as exc:
                    logger.warning(
                        "retell.webhook_auto_export_deferred",
                        retell_call_id=call_id,
                        error=str(exc),
                    )

        logger.info(
            "retell.webhook_processed",
            webhook_event=event.event,
            provider_event_id=effective_event_id,
            retell_call_id=call_id,
            call_status=call_record.call_status.value,
        )
        return {"status": "processed", "event": event.event, "call_id": call_id}

    @staticmethod
    def _build_event_key(event: RetellWebhookEvent) -> str:
        if event.event == "transcript_updated":
            transcript_hash = hashlib.sha256(
                (event.call.transcript or "").encode("utf-8")
            ).hexdigest()[:12]
            return f"transcript_updated:{event.call.call_id}:{transcript_hash}"
        return f"{event.event}:{event.call.call_id}"

    @staticmethod
    def _apply_call_started(conversation: Conversation, call_record: CallRecord) -> None:
        if call_record.call_status not in _TERMINAL_CALL_STATUSES:
            call_record.call_status = CallStatus.IN_PROGRESS
        if conversation.status not in _TERMINAL_CONV_STATUSES:
            conversation.status = ConversationStatus.ACTIVE
            if conversation.started_at is None:
                conversation.started_at = datetime.now(UTC)

    @staticmethod
    def _apply_call_ended(
        conversation: Conversation,
        call_record: CallRecord,
        event: RetellWebhookEvent,
    ) -> None:
        raw_status = (event.call.call_status or "").lower()
        if raw_status in {"error", "failed"}:
            call_record.call_status = CallStatus.FAILED
            if conversation.status not in _TERMINAL_CONV_STATUSES:
                conversation.status = ConversationStatus.FAILED
        elif raw_status in {"no_answer", "not_connected"}:
            call_record.call_status = CallStatus.NO_ANSWER
            if conversation.status not in _TERMINAL_CONV_STATUSES:
                conversation.status = ConversationStatus.INTERRUPTED
        else:
            call_record.call_status = CallStatus.COMPLETED
            if conversation.status not in _TERMINAL_CONV_STATUSES:
                conversation.status = ConversationStatus.COMPLETED

        if event.call.duration_ms is not None:
            call_record.call_duration = max(0, event.call.duration_ms // 1000)
        elif (
            event.call.start_timestamp is not None
            and event.call.end_timestamp is not None
        ):
            call_record.call_duration = max(
                0, (event.call.end_timestamp - event.call.start_timestamp) // 1000
            )

        if event.call.transcript:
            call_record.transcript = event.call.transcript
        if event.call.recording_url:
            call_record.recording_url = event.call.recording_url
        if conversation.ended_at is None:
            conversation.ended_at = datetime.now(UTC)

    @staticmethod
    def _apply_call_analyzed(
        call_record: CallRecord, event: RetellWebhookEvent
    ) -> None:
        if event.call.transcript and not call_record.transcript:
            call_record.transcript = event.call.transcript
        if event.call.recording_url and not call_record.recording_url:
            call_record.recording_url = event.call.recording_url
        if event.call.call_analysis:
            summary = event.call.call_analysis.get("call_summary")
            if isinstance(summary, str) and summary.strip():
                call_record.call_summary = summary.strip()
