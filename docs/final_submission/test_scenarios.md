# Aangan Voice AI — Live Demonstration Test Scenarios

All test scenarios below use **synthetic customer data** (`[DEMO]` records) and consenting test callers.

| # | Scenario | Synthetic Input / Utterance | Expected Deterministic Outcome |
| :- | :--- | :--- | :--- |
| 1 | **Fully qualified English customer** | Residential flat, sole owner, original docs available, ₹70L, salaried, bank income, ₹1 Cr value, 9 yrs | `QUALIFIED` + Senior loan expert handoff |
| 2 | **Fully qualified Hindi customer** | "मेरे पास रेजिडेंशियल फ्लैट है, मेरे नाम पर है, ओरिजिनल डॉक्यूमेंट्स हैं, 70 लाख, सैलरीड, बैंक अकाउंट, 1 करोड़, 7 साल" | `QUALIFIED` (Hindi closing & handoff) |
| 3 | **Agricultural property disqualification** | "It is agricultural land." | Immediate `DISQUALIFIED` (Agricultural property not eligible) |
| 4 | **Cash income disqualification** | Residential flat, joint, docs available, ₹75L, salaried, "received in cash" | Immediate `DISQUALIFIED` (Bank account income required) |
| 5 | **Original documents unavailable** | Residential flat, joint, "Right now I don't have any original documents" | Immediate `DISQUALIFIED` (Original documents required) |
| 6 | **Loan amount exceeds ₹75 lakh** | Requests ₹90L → Agent offers ₹75L cap → Test A: agrees; Test B: declines | Test A: continues with ₹75L; Test B: `DISQUALIFIED` / polite close |
| 7 | **Existing property loan** | "I have an existing loan in my property." | Immediate `LOAN_TRANSFER` specialist referral |
| 8 | **EMI reduction request** | "I want to reduce my current EMI." | Immediate `LOAN_TRANSFER` specialist referral |
| 9 | **Busy customer and callback** | "I am right now in a meeting. Call me at 5 p.m." | `CallbackRequest` saved (`5:00 PM`), call ended politely |
| 10 | **Out-of-order answers** | Provides tenure ("8 years") or market value before property type | Saved to state; never re-asked later |
| 11 | **Multiple answers in one sentence** | "Residential flat jointly with wife, original docs, need 50L, self-employed, bank account" | All 6 fields extracted; agent asks only market value & tenure |
| 12 | **Customer changes an answer** | "I have commercial... sorry, residential flat" (or changes tenure 10 -> 5 yrs) | Updated in state; evaluated against latest confirmed value |
| 13 | **Incorrect transcription / unclear speech** | Garbled/muffled audio ("one and a half crore" / "8 to 10 years") | Agent asks clarification once; never guesses or auto-disqualifies |
| 14 | **Incomplete conversation** | Call drops mid-way after 3 questions | State persisted (`INTERRUPTED`/`ACTIVE`); Handoff Gate blocks `QUALIFIED` |
| 15 | **Customer declines to proceed** | "Not interested" or refuses to share required details | Polite closing; never marked `QUALIFIED` |
