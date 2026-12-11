# Aangan Voice AI — QA & Reliability Audit Report

**Audit Date:** 2026-12-11  
**Test Command:** `python -m pytest --cov=app --cov-report=term-missing -v`  
**Lint Command:** `python -m ruff check app tests alembic scripts`

---

## 1. Executive Test Summary

| Metric | Result |
|---|---|
| **Total Tests** | **81** |
| **Passed Tests** | **81** |
| **Failed Tests** | **0** |
| **Execution Time** | 10.69s |
| **Overall Code Coverage** | **95%** (2,019 statements, 109 missed) |
| **Ruff Static Analysis** | **All checks passed** (0 errors) |

---

## 2. Test Suite Breakdown

| File | Scope Covered |
|---|---|
| `tests/test_eligibility.py` | Category A: Property types, ownership, documents, ₹75L cap, salaried/self-employed, bank/cash, tenure 3–15 boundaries, missing market value |
| `tests/test_eligibility_engine.py` | Boundary & priority matrix for `EligibilityEngine` (100% coverage) |
| `tests/test_conversation_state.py` | Category B: Multi-answer, out-of-order, no duplicate questions, corrections, ambiguous never confirmed, interruption & recovery |
| `tests/test_field_extraction.py` | Category B & D: `50L`/`1.2Cr`/spelled-out numbers, Indian comma formatting, ASR property misrecognitions, noisy/partial transcripts |
| `tests/test_hindi.py` | Category B & D: Devanagari Hindi, Hinglish code-switching, transliteration, end-to-end Hindi qualification |
| `tests/test_edge_cases.py` | Category B & C: Wrong customer, repeat requests, unrelated questions, refusals, EMI reduction / loan transfer |
| `tests/test_decision_service.py` | Category C: Full qualification + identity handoff gate, ₹75L cap accept/decline, loan transfer at any point, busy callback flow |
| `tests/test_webhooks.py` & `tests/test_retell_integration.py` | Category E: Invalid signatures, duplicate/delayed webhooks, missing transcripts, unexpected call end, outbound calls, 8 custom functions |
| `tests/test_reliability.py` | DB-level webhook idempotency, repeated functions, conflicting terminal decisions, Retell timeout & DB `OperationalError`, media access control, retention |
| `tests/test_api.py`, `tests/test_dashboard_api.py`, `tests/test_health.py`, `tests/test_models_and_migrations.py` | REST endpoints, ORM cascades, and Alembic `upgrade head` / `downgrade base` |

---

## 3. Code Coverage Highlights

- `app/eligibility/eligibility_engine.py`: **100%**
- `app/services/analytics.py`: **100%**
- `app/main.py`: **100%**
- `app/api/v1/webhooks.py`: **100%**
- `app/models/*` (all 7 ORM models): **100%**
- `app/services/decision_service.py`: **98%**
- `app/conversation/field_extractor.py`: **96%**
- `app/conversation/conversation_state.py`: **95%**
- `app/integrations/retell/client.py`: **94%**
- `app/integrations/retell/webhook_handler.py`: **88%**
- `app/integrations/retell/function_handlers.py`: **85%**

---

## 4. Critical Bugs Found & Resolved During Audit

1. **Clause Bleeding Across Conjunctions (`field_extractor.py`):**
   - *Bug:* Utterances like `"I need a 50L loan and market value is 1.2Cr"` placed both amounts in the same clause, causing both `is_loan` and `is_market` to match and dropping both fields.
   - *Fix:* Updated `_extract_amounts` to split clauses on conjunctions (`and`, `aur`, `और`) as well as punctuation.
2. **Devanagari Currency Boundary Matching (`field_extractor.py`):**
   - *Bug:* `\b` after Devanagari `करोड़` / `लाख` failed to match due to combining nukta/matra characters, dropping Hindi market values.
   - *Fix:* Replaced `\b` with `(?=\s|[,.;!?]|$)` for currency units.
3. **Structlog `event` Keyword Collision (`webhook_handler.py`):**
   - *Bug:* Passing `event=event.event` to `logger.info(...)` raised `TypeError: BoundLogger.info() got multiple values for argument 'event'`.
   - *Fix:* Renamed keyword argument to `webhook_event=event.event`.
4. **Retention Cutoff Session Sync on SQLite (`retention.py`):**
   - *Bug:* Bulk `UPDATE` with `synchronize_session="evaluate"` compared offset-aware `cutoff` against naive SQLite timestamps.
   - *Fix:* Set `execution_options(synchronize_session=False)` followed by `db.expire_all()`.

---

## 5. Remaining Risks

1. **Live Retell Telephony & ASR Latency:** All integration tests used mocked `httpx.MockTransport` and signed test payloads; live Retell account credentials, SIP trunking, and real-world Indian accent ASR must be tested in staging before production launch.
2. **PostgreSQL vs. SQLite Differences:** Automated tests ran on SQLite (`:memory:` and `tmp_path`); run `alembic upgrade head` and smoke tests against a live PostgreSQL 16 instance in CI/staging.
3. **Frontend Browser E2E:** Frontend TypeScript (`tsc -b`) and Vite production bundling (`vite build`) passed, but interactive Playwright/Cypress browser E2E tests across all 16 routes are recommended before production release.

---

## 6. Sample Verified Conversations

### Sample English Conversation (Qualified after ₹75L Cap Agreement)
- **Agent:** Good afternoon, Rohan. I am Ananya, an AI calling assistant from Aangan Capital. Am I speaking with Rohan?
- **Customer:** Yes, speaking. It's a residential flat in my sole name, original documents available.
- **Agent:** Got it. How much loan amount are you looking for?
- **Customer:** 95 lakh.
- **Agent:** Our current Loan Against Property offer is available up to ₹75 lakh. Would you like to proceed with ₹75 lakh?
- **Customer:** Yes, I agree to proceed. I am salaried with bank salary, market value is 2 crore, tenure 10 years.
- **Agent:** Thank you, Rohan. You are eligible for our Loan Against Property offer. A senior loan expert will contact you shortly.

### Sample Hindi Conversation (Qualified)
- **Agent:** नमस्ते प्रिया जी। मैं अनन्या बोल रही हूँ, आंगन कैपिटल की AI कॉलिंग असिस्टेंट। क्या मेरी बात प्रिया जी से हो रही है?
- **Customer:** हाँ, कमर्शियल दुकान है, जॉइंट ओनरशिप, ओरिजिनल कागज़ हैं, 60 लाख लोन चाहिए, व्यापार है, बैंक खाते में इनकम है, मार्केट वैल्यू 2 करोड़, 12 साल।
- **Agent:** धन्यवाद प्रिया जी। आपकी सभी जानकारी पूरी हो गई है और आप इस ऑफर के लिए पात्र हैं। हमारे सीनियर लोन एक्सपर्ट जल्द ही आपसे संपर्क करेंगे।
