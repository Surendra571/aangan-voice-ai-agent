# Aangan Voice AI — Testing & QA Report

## 1. Automated Backend Test Suite
- **Command:** `cd backend && python -m pytest -q`
- **Result:** **86 passed**, 0 failed (2 Alembic configuration deprecation warnings).
- **Coverage Scope:**
  - Deterministic eligibility rules (`Residential`, `Commercial`, `Industrial`, `Agricultural`, `Sole`/`Joint`, original documents, ₹75L cap + acceptance/decline, `Salaried`/`Self-employed`, `Bank`/`Cash`, market value without threshold, 3–15 yr tenure boundaries).
  - Conversation state manager (multi-answer utterances, out-of-order answers, answer corrections, unclear vs. confirmed distinction, interruption recovery, handoff gate blocking premature qualification).
  - Decision priority (loan transfer & EMI reduction detection at any turn, immediate disqualification).
  - Retell AI integration (mocked Retell API, 8 custom functions, `X-Retell-Signature` verification, duplicate/out-of-order/malformed webhooks, idempotency).
  - Submission exporter (MP3 validation, transcript formatting, Hindi preservation, versioned filenames, manifest updates).
  - FastAPI REST API & SQLAlchemy/Alembic persistence.

## 2. Frontend Build Verification
- **Command:** `cd frontend && npm run build` (`tsc -b && vite build`)
- **Result:** **Passed** (`✓ 2004 modules transformed`, zero TypeScript errors).

## 3. Docker Compose Validation
- **Command:** `docker compose config -q`
- **Result:** **Passed** (exit code `0`).

## 4. Recorded Test Call Evaluation (14 Recordings)
Thirteen recordings from Google Drive (`Aangan-Capital-LAP-Test-Calls`) plus one uploaded `Unclear_Speech` recording were converted to validated `.mp3` files (`Aangan_Capital_LAP_Submission/01_Call_Recordings/`) and transcribed verbatim (`02_Transcripts/`):

| Scenario | Actual Result | Key Observation |
| :--- | :--- | :--- |
| `Agricultural_Property` | `DISQUALIFIED` | Immediately disqualified on agricultural land. |
| `Missing_Documents` | `DISQUALIFIED` | Customer corrected commercial → residential; disqualified on missing docs. |
| `Existing_Loan_Transfer` | `LOAN_TRANSFER` | Immediately routed to loan transfer specialist. |
| `Loan_Amount_90L` | `DISQUALIFIED` | Explained ₹75L cap; customer declined ₹75L and insisted on ₹90L. |
| `Cash_Income` | `DISQUALIFIED` | Clarified fresh loan; disqualified immediately on cash income. |
| `Unclear_Speech` | `QUALIFIED` | Clarified muffled loan/property speech, ₹1.5 Cr value, and 8–10 → 9 yr tenure. |
| `Successful_Eligibility` (+ `v2`) | `QUALIFIED` | Collected all 7 questions; clarified "four crore or one crore?". |
| `Hindi_Test` | `QUALIFIED` | Full Hindi conversation and Hindi handoff. |
| `Hindi_Test_v2` | `QUALIFIED` | Hindi conversation, but closing switched to English (fixed in prompt v1.1.0). |
| `Hindi_Test_v3` | `DISQUALIFIED` (Bug) | Customer said "मेरे बैंक अकाउंट में आती है", yet agent falsely disqualified (clarification guardrails added in prompt v1.1.0). |
| `Wrong_Person_Verification` | `WRONG_CUSTOMER` | Ended politely without disclosing loan offer. |
| `Busy_Customer_Callback` | `CALLBACK_REQUESTED` | Captured 5:00 PM callback and ended politely. |
| `Out_Of_Order_Responses` | `QUALIFIED` | 6 fields in one utterance; agent asked only market value and tenure. |
