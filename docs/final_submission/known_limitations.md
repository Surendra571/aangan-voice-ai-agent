# Aangan Voice AI — Known Limitations

1. **Live Retell Outbound Calls Require Account & Public HTTPS Setup:**
   - The backend `POST /api/v1/calls/outbound` endpoint and Retell client (`backend/app/integrations/retell/client.py`) are implemented and tested with mocked Retell responses, but initiating live PSTN calls from this workspace requires active Retell credentials (`RETELL_API_KEY`, `RETELL_AGENT_ID`, verified E.164 `RETELL_FROM_NUMBER`) and a publicly reachable HTTPS endpoint for Retell webhooks and custom functions.
2. **Recorded Test Calls vs. Prompt v1.1.0:**
   - The 14 recorded test calls in `Aangan_Capital_LAP_Submission/` were captured prior to the prompt v1.1.0 update (`d6dcacc1...`).
   - Two issues observed in those earlier Hindi recordings — switching to English at closing (`Hindi_Test_v2`) and false-negative disqualification on bank income (`Hindi_Test_v3`) — were addressed in `prompts/system_prompt.md` v1.1.0, but have not yet been re-recorded on a live Retell call after the prompt update.
3. **FFmpeg Audio Conversion:**
   - `ffmpeg` is not installed on the local Windows host; `soundfile` was used to encode `.wav` recordings into validated `.mp3` files (`validate_mp3_bytes`). In Linux Docker containers or production, installing `ffmpeg` is recommended if Retell delivers non-WAV/MP3 formats.
4. **Admin Authentication Scope:**
   - Recording media access and submission endpoints use an `X-Admin-Key` header rather than full multi-user RBAC/JWT login.
