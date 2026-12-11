# Aangan Voice AI — 2-Minute Demonstration Script

### 0:00 – 0:20 | The Problem & Solution
"Loan Against Property tele-qualification teams spend hours on repetitive screening calls, and pure LLM voice bots risk hallucinating eligibility rules or qualifying incomplete leads. **Aangan Voice AI** solves this by separating natural English and Hindi voice conversation on **Retell AI** from a deterministic **FastAPI + PostgreSQL** underwriting engine."

### 0:20 – 0:40 | Architecture
"Retell AI manages telephony, speech-to-text, and text-to-speech using our bilingual system prompt in `prompts/system_prompt.md`. On every turn, Retell calls our FastAPI custom functions to extract answers, persist state, and evaluate eligibility deterministically—never letting the LLM invent interest rates, thresholds, or approvals."

### 0:40 – 1:10 | Voice Agent Conversation & Eligibility Decision
"During a call, the agent verifies the customer, checks availability—booking a callback if they are busy—and explains the LAP offer up to ₹75 lakh. If the customer mentions an existing property loan or wants lower EMIs, the agent immediately triggers a **Loan Transfer** referral. Otherwise, it tracks all 7 checklist questions—even when answered out of order or in a single sentence—and enforces immediate disqualification for agricultural land, missing original documents, cash income, or tenure outside 3–15 years."

### 1:10 – 1:40 | Backend & Operations Dashboard
"On the React and TypeScript dashboard, operators can view real-time KPIs, launch outbound voice agent calls via **Call Customer (Voice Agent)**, monitor active calls, inspect full transcripts and eligibility checklists, and manage callbacks and loan-transfer referrals."

### 1:40 – 2:00 | Testing & Improvements
"All 86 automated backend tests pass, the frontend builds cleanly, and Docker Compose is ready for deployment. Reviewing 14 recorded test calls surfaced two Hindi edge cases—closing language drift and STT misinterpretation—which we fixed in prompt v1.1.0 with strict Hindi closing and clarification guardrails."
