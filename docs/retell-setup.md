# Retell AI Setup & Integration Guide

> **Note:** Real Retell calls must not be initiated automatically during local development. Configure credentials in `.env` (never commit `.env`) and test against a verified Retell account.

## 1. Create a Retell Account
1. Sign up at [Retell AI](https://www.retellai.com/) and open the **API Keys** section in the dashboard.
2. Generate a server-side API key and set `RETELL_API_KEY` in your `.env`.
3. Obtain your webhook signing secret (or use your Retell API key if configured as the webhook secret) and set `RETELL_WEBHOOK_SECRET` in `.env`.

## 2. Configure a Voice Agent
1. In the Retell dashboard, create a new **Single-Prompt / Multi-Prompt Native Agent** (do not use a Custom LLM WebSocket URL).
2. Configure:
   - **Agent Name & Gender:** Match `RETELL_AGENT_NAME` and `RETELL_AGENT_GENDER` in `.env`.
   - **Voice:** Select a professional English voice (`RETELL_VOICE_ID_EN`) and Hindi-capable voice (`RETELL_VOICE_ID_HI`).
   - **Language:** Enable English (`en-IN` / `en-US`) and Hindi (`hi-IN`).
3. Copy the created Agent ID into `RETELL_AGENT_ID` in `.env`.
4. You can inspect the backend's expected configuration anytime via:
   ```http
   GET /api/v1/retell/agent-config?language=hi
   ```

## 3. Add the System Prompt
1. Copy the system prompt from [prompts/system_prompt.md](../prompts/system_prompt.md) into the Retell Agent's **System Prompt** field.
2. Ensure all 11 dynamic variables are enabled in Retell:
   - `company_name`, `customer_name`, `agent_name`, `agent_gender`
   - `current_date`, `current_day`, `current_time`
   - `additional_context_from_rag`, `language_to_speak`
   - `conversation_history`, `customer_utterance`

## 4. Configure Custom Functions
Register all 8 custom functions in Retell pointing to your public HTTPS backend URL (`RETELL_CUSTOM_FUNCTION_BASE_URL`), or use the tool schemas returned by `GET /api/v1/retell/agent-config`:
1. `POST /api/v1/retell/functions/verify_customer`
2. `POST /api/v1/retell/functions/get_conversation_state`
3. `POST /api/v1/retell/functions/update_eligibility_answer`
4. `POST /api/v1/retell/functions/get_next_question`
5. `POST /api/v1/retell/functions/evaluate_eligibility`
6. `POST /api/v1/retell/functions/create_callback_request`
7. `POST /api/v1/retell/functions/create_loan_transfer_referral`
8. `POST /api/v1/retell/functions/complete_qualification`

## 5. Configure the Webhook
1. Expose your FastAPI backend over HTTPS (e.g., via reverse proxy or tunnel during staging).
2. In Retell Agent settings, set the **Webhook URL** to:
   ```text
   https://<your-domain>/api/v1/webhooks/retell
   ```
3. Enable `call_started`, `call_ended`, `call_analyzed`, and (optionally) `transcript_updated`.
4. The backend verifies `x-retell-signature` on every request and ignores duplicate or out-of-order events.

## 6. Connect the Phone Number
1. Purchase or import a telephony number in Retell (e.g., Twilio SIP / Retell Telephony).
2. Bind the number to your configured Retell Agent.
3. Set `RETELL_FROM_NUMBER` in `.env` in E.164 format (e.g. `+9198XXXXXXXX`).

## 7. Test Calls
1. Create a test customer via `POST /api/v1/customers`.
2. Initiate an outbound call via `POST /api/v1/calls/outbound` with `{"customer_id": "<uuid>", "authorized": true}`.
3. Verify call status, transcript, and eligibility outcome via:
   - `GET /api/v1/calls/{call_id}`
   - `GET /api/v1/conversations/{conversation_id}/eligibility`
   - `GET /api/v1/analytics/overview`
