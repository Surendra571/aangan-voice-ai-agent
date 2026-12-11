# Aangan Voice AI — Loan Against Property (LAP) Qualification Platform

## 1. Project Overview
**Aangan Voice AI** is a production-oriented, modular voice AI qualification platform built for **Aangan Capital**. It automates outbound customer qualification calls for Loan Against Property (LAP) offers up to **₹75 lakh** in **English and Hindi**, enforces deterministic underwriting rules outside the LLM, integrates with **Retell AI** for telephony and speech, and provides an enterprise operations dashboard for live monitoring, call transcripts, callback scheduling, and analytics.

---

## 2. Business Problem
Tele-qualification teams handling Loan Against Property inquiries face high manual call volume, inconsistent eligibility screening, missed out-of-order customer details, and manual CRM data entry. Relying purely on an LLM prompt for financial eligibility decisions introduces hallucination risk, premature lead qualification, and compliance gaps.

---

## 3. Proposed Solution
Aangan Voice AI separates **conversational voice delivery** (Retell AI + curated system prompt) from **deterministic eligibility & state management** (FastAPI + PostgreSQL):
- **Retell AI** handles telephony, speech-to-text (STT), text-to-speech (TTS), and natural English/Hindi conversation.
- **FastAPI Backend** owns customer verification, conversation state persistence, multi-answer extraction, deterministic eligibility evaluation, loan-transfer detection, callback scheduling, idempotent webhook processing, and submission export.
- **React + TypeScript Dashboard** provides operations teams with KPIs, outbound calling, live session monitoring, call recordings/transcripts, and lead management.

---

## 4. Main Features
- **Bilingual Voice Agent (English & Hindi):** Natural conversational telecaller persona with strict gender agreement and code-switching support.
- **Voice Agent Outbound Calling:** Trigger outbound Retell AI calls directly from the Dashboard Overview, Call Management, or Customer pages.
- **Deterministic 7-Question (8-Field) Eligibility Engine:** Evaluates property type, ownership, original documents, loan amount, occupation, income mode, estimated market value, and tenure.
- **Out-of-Order & Multi-Answer Memory:** Extracts multiple fields from a single utterance, supports answer corrections, and never repeats confirmed questions.
- **Priority Loan-Transfer Detection:** Detects existing property loans or EMI-reduction requests at any turn and routes to a loan-transfer specialist.
- **Busy Customer Callback Handling:** Captures preferred callback time and persists a `CallbackRequest`.
- **Idempotent Retell Webhooks & Audit Trail:** Signature-verified (`X-Retell-Signature`), duplicate-safe event ingestion (`WebhookEvent`) and decision audit logging (`AuditEvent`).
- **Submission Export Pipeline:** Automated MP3 conversion/validation, formatted TXT transcript export, prompt export, and manifest tracking.

---

## 5. Technology Stack
| Layer | Technologies |
| :--- | :--- |
| **Backend** | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, Structlog |
| **Database** | PostgreSQL 16 (psycopg3) |
| **Voice AI** | Retell AI (native prompt agent, custom functions, signed webhooks) |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS, Recharts, Lucide Icons |
| **Testing** | Pytest, SQLite/PostgreSQL test fixtures, mocked Retell APIs |
| **Infrastructure** | Docker, Docker Compose, Nginx |

---

## 6. System Architecture

```mermaid
flowchart LR
    OP["Operations Dashboard<br/>(React + TypeScript + Vite)"] -->|REST API| API["FastAPI Backend<br/>(backend/app)"]
    API -->|SQLAlchemy 2 + Alembic| DB[("PostgreSQL 16")]
    API -->|Outbound Call API| RETELL["Retell AI Platform<br/>(Telephony + STT + TTS + LLM)"]
    RETELL <-->|Voice Call| CUST["Customer Phone"]
    RETELL -->|Custom Functions| API
    RETELL -->|Signed Webhooks| API
    API -->|Deterministic Rules| ENG["Eligibility Engine &<br/>State Manager"]
```

---

## 7. Repository Structure

```text
aangan-voice-ai-agent/
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI entrypoint & middleware
│   │   ├── core/                   # Config, enums, security, logging, exceptions
│   │   ├── api/v1/                 # REST, Retell function, webhook & submission routes
│   │   ├── agents/                 # Agent decision service
│   │   ├── conversation/           # Conversation state manager & field extractor
│   │   ├── eligibility/            # Deterministic LAP eligibility engine
│   │   ├── customers/              # Customer service
│   │   ├── calls/                  # Call record & media access service
│   │   ├── integrations/retell/    # Retell client, agent config, tools, webhooks
│   │   ├── submissions/            # Scenario registry, audio validation & exporter
│   │   ├── database/               # SQLAlchemy session & base
│   │   ├── models/                 # ORM models
│   │   ├── schemas/                # Pydantic schemas
│   │   └── services/               # Analytics & callback services
│   ├── alembic/                    # Database migrations
│   ├── alembic.ini
│   ├── scripts/                    # Dev seed script (synthetic data only)
│   ├── tests/                      # Automated pytest suite
│   ├── pyproject.toml
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── api/                    # Typed REST API client
│   │   ├── components/             # Layout, UI primitives, OutboundCallModal
│   │   ├── pages/                  # Dashboard, Calls, Customers, Eligibility, Ops
│   │   └── types/                  # TypeScript API interfaces
│   ├── nginx.conf
│   └── Dockerfile
├── prompts/
│   └── system_prompt.md            # Production Retell AI system prompt
├── docs/
│   └── DEPLOYMENT.md               # Deployment & Retell setup guide
├── Aangan_Capital_LAP_Submission/  # Submission manifest, prompt export & deliverables
├── docker-compose.yml
├── .env.example
├── .gitignore
└── README.md
```

---

## 8. Database Design

Core entities in `backend/app/models/`:
- **`Customer`**: `id`, `customer_name`, `phone_number`, `preferred_language`, `identity_verification_status`, timestamps.
- **`Conversation`**: `id`, `customer_id`, `retell_call_id`, `status`, `current_question`, `language`, `state_metadata`, `started_at`, `ended_at`.
- **`EligibilityApplication`**: `id`, `conversation_id`, `property_type`, `ownership_status`, `original_documents_available`, `requested_loan_amount`, `occupation`, `income_mode`, `estimated_market_value`, `requested_tenure_years`, `eligibility_status`, `disqualification_reason`, `decision_at`.
- **`CallRecord`**: `id`, `conversation_id`, `retell_call_id`, `call_status`, `call_duration`, `transcript`, `recording_url`, `call_summary`.
- **`CallbackRequest`**: `id`, `customer_id`, `conversation_id`, `callback_type`, `preferred_callback_time`, `status`, `notes`.
- **`WebhookEvent` & `AuditEvent`**: Idempotent webhook deduplication and immutable decision/answer audit logs.

---

## 9. Eligibility Business Rules

| Criterion | Eligible | Disqualified / Special Handling |
| :--- | :--- | :--- |
| **Property Type** | Residential, Commercial, Industrial | Agricultural → Immediate `DISQUALIFIED` |
| **Ownership** | Sole, Joint | Neither sole nor joint → `DISQUALIFIED` |
| **Original Documents** | Available | Unavailable → `DISQUALIFIED` |
| **Loan Amount** | Up to ₹75,00,000 | > ₹75L: offer ₹75L cap; if declined → `DISQUALIFIED` |
| **Occupation** | Salaried, Self-employed | — |
| **Income Mode** | Bank account | Cash → `DISQUALIFIED` |
| **Market Value** | Captured (required field) | No invented minimum threshold |
| **Tenure** | 3–15 years | Outside 3–15 years → `DISQUALIFIED` |
| **Existing Loan / EMI** | — | Any mention → Immediate `LOAN_TRANSFER` referral |

---

## 10. Conversation Flow

```mermaid
flowchart TD
    A["1. Greeting & Identity Verification"] -->|"Wrong person"| Z1["End Call Politely"]
    A -->|"Verified"| B["2. Availability Check"]
    B -->|"Busy"| Z2["Capture Time -> CallbackRequest -> End"]
    B -->|"Available"| C["3. LAP Offer (Up to ₹75L)"]
    C --> D["4. Fresh Loan vs Existing Loan"]
    D -->|"Existing Loan / EMI Reduction"| Z3["LOAN_TRANSFER Specialist Referral"]
    D -->|"Fresh Loan"| E["5. 7-Question Eligibility Checklist<br/>(Out-of-order & multi-answer aware)"]
    E -->|"Agricultural / No Docs / Cash / Bad Tenure"| Z4["Immediate DISQUALIFIED"]
    E -->|"All 7 Questions Valid"| F["6. Handoff Gate"]
    F --> Z5["QUALIFIED -> Senior Loan Expert"]
```

---

## 11. Retell AI Integration
- **Native Prompt Agent:** Configured via `prompts/system_prompt.md` and `backend/app/integrations/retell/agent_config.py`.
- **Custom Functions (`/api/v1/retell/functions/*`):** `verify_customer`, `get_conversation_state`, `update_eligibility_answer`, `get_next_question`, `evaluate_eligibility`, `create_callback_request`, `create_loan_transfer_referral`, `complete_qualification`.
- **Outbound Calls:** `POST /api/v1/calls/outbound` validates customer, E.164 phone number, authorization, and Retell configuration before calling Retell's `/v2/create-phone-call`.
- **Webhooks:** `POST /api/v1/webhooks/retell` verifies `X-Retell-Signature` and processes `call_started`, `call_ended`, `call_analyzed`, and `transcript_updated` idempotently.

---

## 12. API Documentation
Interactive Swagger/OpenAPI docs are available at `http://localhost:8000/docs` when the backend is running. Key endpoints:
- `GET /api/v1/health` — Service & database health
- `GET/POST /api/v1/customers` — Customer management (masked phone numbers in responses)
- `GET/POST /api/v1/conversations` & `GET /api/v1/conversations/{id}/eligibility`
- `GET /api/v1/calls`, `GET /api/v1/calls/{id}`, `POST /api/v1/calls/outbound`
- `GET/PATCH /api/v1/callbacks`
- `GET /api/v1/analytics/overview`
- `GET /api/v1/retell/config`, `GET /api/v1/retell/status`, `POST /api/v1/retell/test-agent`
- `POST /api/v1/webhooks/retell`
- `GET/POST /api/v1/submissions/*` — Submission manifest, scenarios, and export endpoints

---

## 13. Local Installation

### Backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate | Linux/macOS: source .venv/bin/activate
pip install -e ".[dev]"
python -m alembic upgrade head
uvicorn app.main:app --reload
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

---

## 14. Environment Configuration
Copy `.env.example` to `.env` and populate your local/production values. Never commit `.env`.
Required keys include `DATABASE_URL`, `RETELL_API_KEY`, `RETELL_AGENT_ID`, `RETELL_FROM_NUMBER`, `RETELL_WEBHOOK_SECRET`, `APP_ENV`, `APP_BASE_URL`, `FRONTEND_URL`, and `VITE_API_BASE_URL`.

---

## 15. Docker Setup
Run PostgreSQL, FastAPI backend (with automatic Alembic migrations), and React frontend (Nginx) together:
```bash
docker compose up -d --build
```
- Frontend: `http://localhost:5173`
- Backend API & Docs: `http://localhost:8000/docs`

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for production deployment and HTTPS Retell webhook setup.

---

## 16. Running Tests
```bash
cd backend
python -m pytest -v
```
All Retell API calls are mocked in automated tests; real outbound phone calls are never initiated during testing.

---

## 17. Demo Instructions
1. Start PostgreSQL and run migrations (`cd backend && python -m alembic upgrade head`).
2. Optionally seed synthetic demo data (strictly fake `[DEMO]` records):
   ```bash
   cd backend
   python -m scripts.seed_dev_data
   ```
3. Start the backend (`uvicorn app.main:app --reload`) and frontend (`cd frontend && npm run dev`).
4. Open `http://localhost:5173` and use **Call Customer (Voice Agent)** or **Voice Agent Config -> Test Agent** to test qualification flows.

---

## 18. Security & Privacy Considerations
- `RETELL_API_KEY`, `RETELL_WEBHOOK_SECRET`, and `ADMIN_API_KEY` remain strictly server-side.
- Customer phone numbers are masked in API list/detail responses (`phone_number_masked`).
- Private call recordings and transcripts (`Aangan_Capital_LAP_Submission/01_Call_Recordings/*.mp3` and `02_Transcripts/*.txt`) are excluded in `.gitignore`.
- Recording media access requires `X-Admin-Key`.

---

## 19. Known Limitations
- Retell outbound calling requires a live Retell account, verified E.164 `RETELL_FROM_NUMBER`, and a public HTTPS webhook URL.
- Live audio playback in the dashboard requires Retell to finish post-call recording generation and webhook delivery.

---

## 20. Future Improvements
- Role-based authentication (JWT/SSO) for operations staff instead of single admin key.
- Automated scheduled retention cleanup job based on `DATA_RETENTION_DAYS`.
- CRM webhook push notifications for qualified leads and loan-transfer referrals.
