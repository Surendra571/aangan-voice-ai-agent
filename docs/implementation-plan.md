# Phased Implementation Plan

## Phase 1: Project Foundation (Current Phase)
- Repository hygiene (`.gitignore`, `.env.example`, `README.md`).
- Python 3.12 packaging (`pyproject.toml`), FastAPI skeleton (`app/`), structured logging (`structlog`), typed settings (`pydantic-settings`), and explicit domain enums.
- SQLAlchemy 2 database wiring and Alembic migration scaffolding.
- Retell AI integration boundary stub (`app/integrations/retell/`) without fake production calls.
- React + TypeScript + Vite + Tailwind CSS + Recharts + Lucide frontend skeleton (`frontend/`).
- Docker & Docker Compose setup for PostgreSQL and backend.
- Initial `pytest` health-check verification.

## Phase 2: Core Domain Models & Migrations
- Define SQLAlchemy 2 models and initial Alembic migration for:
  - `Customer`
  - `CallSession` & `CallTranscript`
  - `EligibilityAssessment` (7 fields + deterministic decision + loan transfer flag)
  - `CallbackReferral` (senior loan expert routing)
- Seed script in `scripts/` for local development customers.

## Phase 3: Deterministic Eligibility & Identity Verification
- Implement `app/customers/` identity verification service (OTP/DOB/last-4/registered-mobile verification per business rules).
- Implement `app/eligibility/` deterministic 7-field evaluation engine with comprehensive unit tests covering boundary conditions, loan transfer detection, and market-value collection (no invented threshold).

## Phase 4: Conversation State & Retell AI Integration
- Implement `app/conversation/` slot-tracking and bilingual (English/Hindi) state management.
- Implement `app/integrations/retell/` webhook signature verification, call-event handlers, and custom function endpoints (identity check, eligibility evaluation, callback referral).
- Versioned system/custom-function prompts in `prompts/`.

## Phase 5: Analytics & Frontend Dashboard
- Implement backend analytics aggregation endpoints (`app/api/v1/analytics.py`).
- Build frontend pages: Call Queue & Outcomes, Call Detail & Transcript Viewer, Eligibility Breakdown, and Recharts Analytics Dashboard.
- End-to-end integration tests and CI workflow.
