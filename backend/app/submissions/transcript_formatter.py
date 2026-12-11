"""Formatter for submission TXT transcripts preserving original conversation language."""

from datetime import datetime
from decimal import Decimal

from app.models.call_record import CallRecord
from app.models.callback_request import CallbackRequest
from app.models.conversation import Conversation
from app.models.eligibility import EligibilityApplication
from app.submissions.scenarios import TestScenario


def _fmt_amount(val: Decimal | None) -> str:
    if val is None:
        return "Not Provided"
    return f"₹{val:,.0f}"


def _fmt_docs(val: bool | None) -> str:
    if val is None:
        return "Not Provided"
    return "Available" if val else "Unavailable"


def _fmt_language(lang_code: str) -> str:
    return "Hindi" if lang_code.lower() == "hi" else "English"


def format_transcript_document(
    *,
    scenario: TestScenario,
    retell_call_id: str,
    call_date: datetime | None,
    language_code: str,
    actual_outcome: str,
    export_status: str,
    call_record: CallRecord | None,
    conversation: Conversation,
    eligibility: EligibilityApplication | None,
    callbacks: list[CallbackRequest],
    observations: list[str] | None = None,
) -> str:
    """Build the standardized TXT submission transcript without fabricating dialogue."""
    date_str = (
        call_date.strftime("%Y-%m-%d %H:%M:%S UTC")
        if call_date is not None
        else "Unavailable"
    )
    raw_transcript = (
        call_record.transcript.strip()
        if call_record is not None and call_record.transcript
        else ""
    )
    transcript_block = (
        raw_transcript
        if raw_transcript
        else "Transcript data unavailable."
    )

    prop_type = eligibility.property_type.value if eligibility else "UNKNOWN"
    ownership = eligibility.ownership_status.value if eligibility else "UNKNOWN"
    docs = _fmt_docs(eligibility.original_documents_available if eligibility else None)
    loan_amt = _fmt_amount(eligibility.requested_loan_amount if eligibility else None)
    occupation = eligibility.occupation.value if eligibility else "UNKNOWN"
    income_mode = eligibility.income_mode.value if eligibility else "UNKNOWN"
    market_val = _fmt_amount(eligibility.estimated_market_value if eligibility else None)
    tenure = (
        f"{eligibility.requested_tenure_years} years"
        if eligibility and eligibility.requested_tenure_years is not None
        else "Not Provided"
    )
    final_decision = (
        eligibility.eligibility_status.value
        if eligibility
        else conversation.status.value
    )
    disq_reason = (
        eligibility.disqualification_reason
        if eligibility and eligibility.disqualification_reason
        else "None"
    )

    loan_transfer_ref = (
        "Yes"
        if any(cb.callback_type == "LOAN_TRANSFER_SPECIALIST" for cb in callbacks)
        else "No"
    )
    cb_status = (
        ", ".join(f"{cb.callback_type}:{cb.status.value}" for cb in callbacks)
        if callbacks
        else "None"
    )

    obs_lines = observations or [
        "- Did the agent follow the correct conversation flow? [Pending manual review]",
        "- Were answers remembered when provided out of order? [Pending manual review]",
        "- Were confirmed questions repeated? [Pending manual review]",
        f"- Was the eligibility decision correct? Expected={scenario.expected_outcome}, Actual={actual_outcome}",
        "- Did the agent sound natural? [Pending manual review]",
        "- Were any transcription problems observed? [Pending manual review]",
    ]

    sections = [
        "AANGAN CAPITAL — LAP QUALIFICATION",
        f"Scenario: {scenario.scenario_id}",
        f"Call ID: {retell_call_id}",
        f"Date: {date_str}",
        f"Language: {_fmt_language(language_code)}",
        f"Actual Outcome: {actual_outcome}",
        f"Expected Outcome: {scenario.expected_outcome}",
        f"Export Status: {export_status}",
        "",
        "--------------------------------------------------",
        "",
        "CONVERSATION TRANSCRIPT",
        "",
        transcript_block,
        "",
        "--------------------------------------------------",
        "",
        "FINAL ELIGIBILITY SUMMARY",
        "",
        f"Property Type: {prop_type}",
        f"Ownership: {ownership}",
        f"Original Documents: {docs}",
        f"Requested Loan Amount: {loan_amt}",
        f"Occupation: {occupation}",
        f"Income Mode: {income_mode}",
        f"Estimated Market Value: {market_val}",
        f"Requested Tenure: {tenure}",
        "",
        f"Final Decision: {final_decision}",
        f"Disqualification Reason: {disq_reason}",
        f"Loan Transfer Referral: {loan_transfer_ref}",
        f"Callback Status: {cb_status}",
        "",
        "--------------------------------------------------",
        "",
        "TEST OBSERVATIONS",
        "",
        *obs_lines,
        "",
    ]
    return "\n".join(sections)
