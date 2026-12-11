# Architecture & Folder Responsibilities

## Architectural Style: Modular Monolith

Aangan Voice AI is structured as a **modular monolith** in Python/FastAPI backed by PostgreSQL, paired with a React/TypeScript/Vite frontend.

### Why a Modular Monolith?
- **Clear domain boundaries** without premature distributed-systems overhead (network hops, eventual consistency, multi-repo deployments).
- **Deterministic core:** All business rules—especially the 7-field LAP eligibility engine, identity verification, and loan transfer detection—live in pure Python domain modules independent of Retell AI.
- **Adapter isolation:** Retell AI webhooks and custom function schemas are confined to `app/integrations/retell/` and translated into internal Pydantic schemas before reaching domain services.

## Folder Responsibilities

### Backend (`app/`)
- `app/main.py` — FastAPI application factory, lifespan hooks, middleware (CORS), exception handlers, and root/v1 router registration.
- `app/core/` — Cross-cutting configuration (`config.py`), `structlog` setup (`logging.py`), domain-wide explicit enums (`enums.py`), and typed application exceptions (`exceptions.py`).
- `app/database/` — SQLAlchemy 2 declarative `Base`, engine factory, and FastAPI session dependency injection (`session.py`).
- `app/models/` — SQLAlchemy 2 ORM models (customers, calls, transcripts, eligibility assessments, callback referrals).
- `app/schemas/` — Pydantic v2 request/response DTOs and validation contracts.
- `app/api/` — HTTP transport layer (`deps.py` for DI, `v1/` versioned endpoints for health, customers, calls, Retell webhooks, analytics).
- `app/agents/` — High-level voice agent orchestration coordinating conversation state, customer verification, and eligibility evaluation.
- `app/conversation/` — Bilingual (English/Hindi) conversation state machine and slot-filling tracking for the 7 eligibility fields.
- `app/eligibility/` — Deterministic LAP eligibility engine. Evaluates exact criteria in Python code; collects property market value without inventing an unrequested threshold.
- `app/customers/` — Customer repository and identity verification logic.
- `app/calls/` — Call session lifecycle, recording metadata, transcript persistence, outcome classification, and senior loan expert callback referral records.
- `app/integrations/retell/` — Retell AI REST client, webhook signature verification, and custom-function payload adapters (isolated from business rules).
- `app/services/` — Application-layer use cases that coordinate multiple domain modules within a database transaction.

### Supporting Directories
- `alembic/` — Schema migrations managed via Alembic and SQLAlchemy metadata.
- `frontend/` — React + TypeScript + Vite + Tailwind CSS + Recharts + Lucide icons dashboard for operations, call monitoring, transcripts, and analytics.
- `tests/` — Pytest unit, integration, and API tests.
- `docs/` — Architecture, implementation plan, and operational documentation.
- `prompts/` — Versioned voice agent prompts (English & Hindi). Prompts guide conversational tone and slot collection only—never sole enforcement of eligibility rules.
- `scripts/` — Utility scripts for setup verification, seeding local dev data, or smoke checks.

## Documentation

See also:
- [Reliability, Consistency & Privacy Architecture](reliability.md)
- [Retell AI Setup Guide](retell-setup.md)
- [REST API Reference](api.md)

## Risks & Dependencies

| Risk / Dependency | Impact | Mitigation |
|---|---|---|
| **Retell AI API & Webhook Reliability** | Duplicate or out-of-order webhook events could corrupt call state. | Enforce webhook signature verification, idempotent event handling keyed by Retell `call_id`, and safe HTTP retries with timeouts. |
| **LLM Prompt Drift vs. Business Rules** | Relying on prompts for eligibility leads to hallucinations or policy violations. | Keep eligibility evaluation 100% deterministic in `app/eligibility/`; expose it to Retell via custom function calls. |
| **Unverified Business Assumptions** | Inventing market-value thresholds, interest rates, or approval guarantees violates compliance. | Collect property market value as a required field without thresholding; restrict agent copy to approved facts (up to ₹75 lakh LAP offer). |
| **Bilingual ASR/TTS Accuracy (EN/HI)** | Code-switching or numeric capture errors (e.g., lakhs/crores). | Normalize numeric/currency utterances in `conversation/` and confirm captured values explicitly before evaluation. |
| **Database Schema Evolution** | Unmanaged schema changes break environments. | Use Alembic migrations from day one; verify models against `Base.metadata`. |
| **External Secrets Exposure** | Leaking Retell API keys or DB credentials. | Load all secrets via `pydantic-settings` from environment variables; commit `.env.example` only. |
