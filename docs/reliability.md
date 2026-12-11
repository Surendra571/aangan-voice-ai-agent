# Reliability, Consistency & Privacy Architecture

## 1. Database-Enforced Idempotency
- **Webhooks (`webhook_events`):** Every incoming Retell webhook is recorded in `webhook_events` with a unique constraint on `(provider, provider_event_id)` (using `x-retell-event-id` when provided, or a deterministic event key). Concurrent or duplicate deliveries hit `IntegrityError` inside a savepoint and return `duplicate_ignored` without mutating state.
- **Custom Functions:** `create_callback_request`, `create_loan_transfer_referral`, and `complete_qualification` check for existing `CallbackRequest` records before inserting, making repeated function calls idempotent.

## 2. Terminal State Consistency
- Terminal eligibility states (`QUALIFIED`, `DISQUALIFIED`, `LOAN_TRANSFER`) are **immutable** once reached:
  - `LOAN_TRANSFER` cannot be overwritten by ordinary qualification or disqualification.
  - `DISQUALIFIED` remains final for that offer.
  - `COMPLETED` conversations with missing/unclear answers or unverified identity can never transition to `QUALIFIED`.
  - Conflicting terminal transitions return `409 Conflict`.

## 3. Auditability & Recovery
- **`audit_events`:** Tracks `ANSWER_UPDATED`, `ANSWER_CORRECTED` (with `old_value` / `new_value`), `DECISION_MADE` (with `decision_at` and `disqualification_reason`), `CONVERSATION_INTERRUPTED`, `CONVERSATION_RECOVERED`, and `WEBHOOK_PROCESSED`, tagged with `correlation_id`.
- **Resumption:** Interrupted calls (`ConversationStatus.INTERRUPTED`) preserve `state_metadata` and `EligibilityApplication` fields in PostgreSQL and resume from the next unanswered question.

## 4. Failure Handling & Correlation IDs
- **Correlation IDs:** Middleware attaches `X-Correlation-ID` to every request/response and binds it to `structlog` contextvars.
- **Database Timeouts / Outages:** `OperationalError` and `TimeoutError` return `503 Service Unavailable` (`DATABASE_UNAVAILABLE`) with the correlation ID.
- **Retell API Timeouts / 5xx:** `RetellClient` enforces `RETELL_REQUEST_TIMEOUT_SECONDS`, retries once on transient errors/5xx, and surfaces `502 Bad Gateway` (`EXTERNAL_INTEGRATION_ERROR`).
- **Malformed Webhooks:** Invalid JSON or schema mismatches return `400 Bad Request` after signature verification.

## 5. Privacy & Retention
- **PII Masking:** Phone numbers are masked in API responses (`phone_number_masked`) and logs.
- **Transcript & Recording Restriction:** Public `GET /api/v1/calls` and `GET /api/v1/calls/{id}` return `has_transcript` and `has_recording` booleans only. Raw transcripts and recording URLs require `GET /api/v1/calls/{id}/media-access` with a valid `X-Admin-Key`.
- **Configurable Retention:** `DATA_RETENTION_DAYS` (default `90`) governs `purge_expired_call_media()`, which redacts expired `transcript` and `recording_url` values while preserving aggregate call metrics.
