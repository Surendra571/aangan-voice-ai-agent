# Aangan Voice AI — System Architecture

## 1. Architectural Pattern
Aangan Voice AI is built as a **modular monolith** with strict separation between:
1. **Voice & Telephony Layer (Retell AI):** Handles PSTN/SIP calling, STT, TTS, and conversational turn-taking via Retell's native prompt-based agent.
2. **Deterministic Domain & API Layer (FastAPI + Python 3.12):** Owns customer verification, conversation state persistence, multi-answer field extraction, deterministic LAP eligibility rules, loan-transfer priority routing, callback scheduling, idempotent webhook processing, and submission export.
3. **Persistence Layer (PostgreSQL 16 + SQLAlchemy 2 + Alembic):** Stores customers, conversations, eligibility applications, call records, callback requests, webhook deduplication records, and audit events.
4. **Operations Dashboard (React + TypeScript + Vite + Tailwind):** Provides operators with KPIs, outbound calling (`OutboundCallModal`), live call monitoring, transcript/recording review, lead queues, and Retell agent configuration.

## 2. High-Level Diagram

```mermaid
flowchart LR
    UI["React Operations Dashboard<br/>(frontend/)"] -->|REST API| API["FastAPI Backend<br/>(backend/app/)"]
    API -->|SQLAlchemy 2| DB[("PostgreSQL 16")]
    API -->|POST /v2/create-phone-call| RET["Retell AI Platform"]
    RET <-->|Audio Stream| PHONE["Customer Phone"]
    RET -->|8 Custom Functions| API
    RET -->|Signed Webhooks| API
    API -->|Deterministic Evaluation| CORE["Eligibility Engine &<br/>ConversationStateManager"]
```

## 3. Backend Module Responsibilities (`backend/app/`)
- `core/`: Settings (`config.py`), domain enums (`enums.py`), E.164 phone normalization & masking (`security.py`), structured logging (`logging.py`), exceptions (`exceptions.py`).
- `eligibility/`: Deterministic `eligibility_engine.py` evaluating all 8 stored fields (7 conversational questions) and enforcing the ₹75L cap, 3–15 year tenure, and immediate disqualification rules.
- `conversation/`: `conversation_state.py` (tracks confirmed/unclear/missing fields, out-of-order answers, corrections, interruption recovery) and `field_extractor.py` (English/Hindi/Hinglish multi-answer extraction).
- `agents/`: `decision_service.py` enforcing decision priority: Loan Transfer → Immediate Disqualification → Missing Info → Eligibility Evaluation → Handoff Gate.
- `integrations/retell/`: `client.py`, `agent_config.py`, `function_handlers.py`, `webhook_handler.py`, `schemas.py`.
- `submissions/`: `scenarios.py`, `audio.py` (MP3 validation & atomic writes), `exporter.py` (manifest, transcript, and prompt export).
- `api/v1/`: REST endpoints for health, customers, conversations, calls, callbacks, analytics, Retell functions/webhooks, and submissions.
