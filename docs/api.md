# Aangan Voice AI — REST API Reference

Base URL (local): `http://localhost:8000`

All single-resource responses use the envelope:
```json
{
  "success": true,
  "data": { ... },
  "message": null
}
```

All paginated list responses use:
```json
{
  "success": true,
  "data": [ ... ],
  "meta": {
    "total": 0,
    "limit": 20,
    "offset": 0
  }
}
```

> **PII Protection:** Customer phone numbers are normalized on input and masked (`phone_number_masked`) in API responses and structured logs.

---

## Health

### `GET /health`
**Response (`200 OK`)**
```json
{
  "status": "ok",
  "service": "Aangan Voice AI",
  "environment": "development",
  "database": "not_checked"
}
```

---

## Customers

### `POST /api/v1/customers`
**Request**
```json
{
  "customer_name": "Sample Applicant",
  "phone_number": "+919000000001",
  "preferred_language": "hi"
}
```

**Response (`201 Created`)**
```json
{
  "success": true,
  "data": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "customer_name": "Sample Applicant",
    "phone_number_masked": "+********0001",
    "preferred_language": "hi",
    "identity_verification_status": "PENDING",
    "created_at": "2026-12-11T15:00:00Z",
    "updated_at": "2026-12-11T15:00:00Z"
  },
  "message": "Customer created successfully."
}
```

**Error Responses**
- `409 Conflict` if `phone_number` already exists.
- `422 Unprocessable Entity` if validation fails.

### `GET /api/v1/customers`
Query parameters: `limit` (1–100, default 20), `offset` (>= 0), `preferred_language` (`en` | `hi`), `identity_verification_status` (`PENDING` | `VERIFIED` | `FAILED`), `search`.

### `GET /api/v1/customers/{id}`
Returns `200 OK` with `CustomerResponse` or `404 Not Found`.

---

## Conversations & Eligibility

### `POST /api/v1/conversations`
Creates a conversation session and initializes an `EligibilityApplication` in `IN_PROGRESS` state.

**Request**
```json
{
  "customer_id": "550e8400-e29b-41d4-a716-446655440000",
  "retell_call_id": "retell_call_example_001",
  "language": "hi",
  "current_question": "identity_verification"
}
```

**Response (`201 Created`)**
```json
{
  "success": true,
  "data": {
    "id": "660e8400-e29b-41d4-a716-446655440001",
    "customer_id": "550e8400-e29b-41d4-a716-446655440000",
    "retell_call_id": "retell_call_example_001",
    "status": "CREATED",
    "current_question": "identity_verification",
    "language": "hi",
    "started_at": "2026-12-11T15:05:00Z",
    "ended_at": null,
    "created_at": "2026-12-11T15:05:00Z",
    "updated_at": "2026-12-11T15:05:00Z"
  },
  "message": "Conversation created successfully."
}
```

### `GET /api/v1/conversations/{id}`
Returns `200 OK` with `ConversationResponse` or `404 Not Found`.

### `GET /api/v1/conversations/{id}/eligibility`
**Response (`200 OK`)**
```json
{
  "success": true,
  "data": {
    "id": "770e8400-e29b-41d4-a716-446655440002",
    "conversation_id": "660e8400-e29b-41d4-a716-446655440001",
    "property_type": "UNKNOWN",
    "ownership_status": "UNKNOWN",
    "original_documents_available": null,
    "requested_loan_amount": null,
    "occupation": "UNKNOWN",
    "income_mode": "UNKNOWN",
    "estimated_market_value": null,
    "requested_tenure_years": null,
    "eligibility_status": "IN_PROGRESS",
    "disqualification_reason": null,
    "created_at": "2026-12-11T15:05:00Z",
    "updated_at": "2026-12-11T15:05:00Z"
  },
  "message": null
}
```

---

## Calls

### `GET /api/v1/calls`
Query parameters: `limit`, `offset`, `call_status` (`INITIATED` | `IN_PROGRESS` | `COMPLETED` | `FAILED` | `NO_ANSWER`), `conversation_id`.

### `GET /api/v1/calls/{id}`
Returns `200 OK` with `CallRecordResponse` or `404 Not Found`.

---

## Analytics

### `GET /api/v1/analytics/overview`
**Response (`200 OK`)**
```json
{
  "success": true,
  "data": {
    "total_customers": 1,
    "total_conversations": 1,
    "total_calls": 2,
    "total_callback_requests": 1,
    "average_call_duration_seconds": 120.0,
    "conversations_by_status": {
      "CREATED": 0,
      "ACTIVE": 0,
      "COMPLETED": 1,
      "INTERRUPTED": 0,
      "FAILED": 0
    },
    "eligibility_by_status": {
      "IN_PROGRESS": 0,
      "QUALIFIED": 1,
      "DISQUALIFIED": 0,
      "LOAN_TRANSFER": 0,
      "PENDING_INFORMATION": 0
    },
    "calls_by_status": {
      "INITIATED": 0,
      "IN_PROGRESS": 0,
      "COMPLETED": 1,
      "FAILED": 0,
      "NO_ANSWER": 1
    }
  },
  "message": null
}
```
