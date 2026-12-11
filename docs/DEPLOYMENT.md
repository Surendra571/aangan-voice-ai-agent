# Aangan Voice AI — Deployment Guide

This guide provides a platform-independent deployment process for the **Aangan Voice AI** Loan Against Property (LAP) qualification platform: PostgreSQL, FastAPI backend, React frontend, and Retell AI voice integration.

---

## 1. Prerequisites

- Docker & Docker Compose v2 (or Python 3.12+ and Node.js 20+ for bare-metal / PaaS deployments)
- Managed or self-hosted **PostgreSQL 16+** database
- **Retell AI** account with an API key, outbound phone number (E.164), and webhook secret
- Public **HTTPS** domain or reverse proxy (e.g., Nginx, Caddy, Cloudflare, AWS ALB, Railway, Render, Fly.io) for Retell AI webhooks and custom function callbacks

---

## 2. Environment Configuration

1. Copy `.env.example` to `.env` (or configure secrets in your hosting provider's secret manager):
   ```bash
   cp .env.example .env
   ```
2. Set production values (never commit `.env`):
   - `APP_ENV=production`
   - `APP_BASE_URL=https://api.your-domain.example.com`
   - `FRONTEND_URL=https://app.your-domain.example.com`
   - `CORS_ORIGINS=https://app.your-domain.example.com`
   - `DATABASE_URL=postgresql+psycopg://<user>:<password>@<host>:5432/<db>`
   - `RETELL_API_KEY=<server-side secret>`
   - `RETELL_AGENT_ID=<retell agent id>`
   - `RETELL_FROM_NUMBER=<E.164 outbound number>`
   - `RETELL_WEBHOOK_SECRET=<retell webhook signing secret>`
   - `RETELL_WEBHOOK_URL=https://api.your-domain.example.com/api/v1/webhooks/retell`
   - `RETELL_CUSTOM_FUNCTION_BASE_URL=https://api.your-domain.example.com/api/v1/retell/functions`
   - `ADMIN_API_KEY=<strong random secret for recording/submission access>`
   - `VITE_API_BASE_URL=https://api.your-domain.example.com/api/v1`

---

## 3. PostgreSQL Database & Migrations

1. Provision a PostgreSQL 16 database and ensure network connectivity from the backend service.
2. Run Alembic migrations before starting traffic:
   ```bash
   cd backend
   python -m alembic upgrade head
   ```
   > Note: `backend/Dockerfile` automatically runs `alembic upgrade head` on container startup before launching Uvicorn.

---

## 4. Deploying the FastAPI Backend

### Option A: Docker Container
```bash
docker build -t aangan-backend ./backend
docker run -d \
  --name aangan-backend \
  --env-file .env \
  -p 8000:8000 \
  aangan-backend
```

### Option B: Bare-Metal / PaaS
```bash
cd backend
pip install .
python -m alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2
```

Verify health:
```bash
curl -f https://api.your-domain.example.com/api/v1/health
```

---

## 5. Deploying the React Frontend

### Option A: Docker (Nginx)
```bash
docker build \
  --build-arg VITE_API_BASE_URL=https://api.your-domain.example.com/api/v1 \
  -t aangan-frontend ./frontend
docker run -d --name aangan-frontend -p 5173:80 aangan-frontend
```
`frontend/nginx.conf` includes SPA fallback (`try_files $uri $uri/ /index.html;`) and a `/healthz` endpoint.

### Option B: Static Hosting (Vercel / Netlify / S3+CloudFront)
```bash
cd frontend
npm ci
VITE_API_BASE_URL=https://api.your-domain.example.com/api/v1 npm run build
```
Deploy `frontend/dist/` and configure SPA rewrite rules to serve `index.html` for client-side routes.

---

## 6. Full-Stack Docker Compose (Single-Host)

```bash
docker compose up -d --build
```
Services started:
- `postgres` (`postgres:16-alpine`) with persistent `pgdata` volume and `pg_isready` health check
- `backend` (FastAPI + Alembic migrations) on port `8000`
- `frontend` (Nginx serving built React app) on port `5173`

---

## 7. Public HTTPS Endpoint & Retell AI Configuration

Retell AI requires a publicly reachable **HTTPS** endpoint for webhooks and custom function calls.

1. **TLS Termination:** Place Nginx, Caddy, or a cloud load balancer in front of port `8000` with a valid SSL certificate.
   - For local testing against Retell, use an HTTPS tunnel (`ngrok http 8000` or `cloudflared tunnel --url http://localhost:8000`) and set `RETELL_WEBHOOK_URL` and `RETELL_CUSTOM_FUNCTION_BASE_URL` to the tunnel URL.
2. **Retell Agent Setup:**
   - Create a native prompt-based voice agent in the Retell Dashboard.
   - Paste the system prompt from `prompts/system_prompt.md`.
   - Select professional English and Hindi voices matching `RETELL_AGENT_GENDER`.
   - Configure the 11 dynamic variables (`company_name`, `customer_name`, `agent_name`, `agent_gender`, `current_date`, `current_day`, `current_time`, `additional_context_from_rag`, `language_to_speak`, `conversation_history`, `customer_utterance`).
   - Register the 8 custom functions pointing to `https://<your-api-domain>/api/v1/retell/functions/<tool_name>` (or fetch the JSON definitions from `GET /api/v1/retell/config`).
   - Set the Retell webhook URL to `https://<your-api-domain>/api/v1/webhooks/retell` and copy the signing secret into `RETELL_WEBHOOK_SECRET`.
   - Attach your outbound E.164 phone number (`RETELL_FROM_NUMBER`).

---

## 8. Post-Deployment Verification Checklist

- [ ] `GET /api/v1/health` returns `{"status": "ok", "database": "connected"}`.
- [ ] Frontend loads without console or CORS errors.
- [ ] `GET /api/v1/retell/status` reports `configured: true`.
- [ ] Retell webhook endpoint rejects invalid `X-Retell-Signature` headers with HTTP `401`.
- [ ] `.env` and `Aangan_Capital_LAP_Submission/01_Call_Recordings/*.mp3` / `02_Transcripts/*.txt` remain untracked by Git.
