"""Retell AI agent configuration, voice selection, and custom function definitions."""

from pathlib import Path
from typing import Any

from app.core.config import Settings
from app.core.enums import Language

REQUIRED_DYNAMIC_VARIABLES: tuple[str, ...] = (
    "company_name",
    "customer_name",
    "agent_name",
    "agent_gender",
    "current_date",
    "current_day",
    "current_time",
    "additional_context_from_rag",
    "language_to_speak",
    "conversation_history",
    "customer_utterance",
)

PROMPT_FILE_PATH = Path(__file__).resolve().parents[4] / "prompts" / "system_prompt.md"


def load_system_prompt() -> str:
    """Load the production system prompt from prompts/system_prompt.md if present."""
    if PROMPT_FILE_PATH.exists():
        return PROMPT_FILE_PATH.read_text(encoding="utf-8")
    return ""


def get_voice_id_for_language(settings: Settings, language: Language) -> str:
    """Select the configured professional Retell voice ID for English or Hindi."""
    if language == Language.HINDI:
        return settings.retell_voice_id_hi
    return settings.retell_voice_id_en


def build_retell_tool_definitions(function_base_url: str) -> list[dict[str, Any]]:
    """Build Retell native custom function tool definitions for all 8 backend functions."""
    base = function_base_url.rstrip("/")
    return [
        {
            "type": "custom",
            "name": "verify_customer",
            "description": "Verify or mark failed customer identity verification.",
            "url": f"{base}/verify_customer",
            "speak_during_execution": False,
            "speak_after_execution": True,
            "parameters": {
                "type": "object",
                "properties": {
                    "conversation_id": {"type": "string"},
                    "customer_id": {"type": "string"},
                    "verified": {"type": "boolean"},
                },
                "required": ["verified"],
            },
        },
        {
            "type": "custom",
            "name": "get_conversation_state",
            "description": "Fetch current conversation progress and confirmed/missing fields.",
            "url": f"{base}/get_conversation_state",
            "speak_during_execution": False,
            "speak_after_execution": False,
            "parameters": {
                "type": "object",
                "properties": {"conversation_id": {"type": "string"}},
                "required": ["conversation_id"],
            },
        },
        {
            "type": "custom",
            "name": "update_eligibility_answer",
            "description": "Record or correct one or more LAP eligibility answers.",
            "url": f"{base}/update_eligibility_answer",
            "speak_during_execution": False,
            "speak_after_execution": True,
            "parameters": {
                "type": "object",
                "properties": {
                    "conversation_id": {"type": "string"},
                    "utterance": {"type": "string"},
                    "property_type": {
                        "type": "string",
                        "enum": ["RESIDENTIAL", "COMMERCIAL", "INDUSTRIAL", "AGRICULTURAL"],
                    },
                    "ownership_status": {"type": "string", "enum": ["SOLE", "JOINT"]},
                    "original_documents_available": {"type": "boolean"},
                    "requested_loan_amount": {"type": "number"},
                    "occupation": {"type": "string", "enum": ["SALARIED", "SELF_EMPLOYED"]},
                    "income_mode": {"type": "string", "enum": ["BANK", "CASH"]},
                    "estimated_market_value": {"type": "number"},
                    "requested_tenure_years": {"type": "integer"},
                    "loan_cap_accepted": {"type": "boolean"},
                },
                "required": ["conversation_id"],
            },
        },
        {
            "type": "custom",
            "name": "get_next_question",
            "description": "Identify the next unanswered or unclear eligibility question.",
            "url": f"{base}/get_next_question",
            "speak_during_execution": False,
            "speak_after_execution": False,
            "parameters": {
                "type": "object",
                "properties": {"conversation_id": {"type": "string"}},
                "required": ["conversation_id"],
            },
        },
        {
            "type": "custom",
            "name": "evaluate_eligibility",
            "description": "Run the deterministic backend LAP eligibility engine.",
            "url": f"{base}/evaluate_eligibility",
            "speak_during_execution": False,
            "speak_after_execution": True,
            "parameters": {
                "type": "object",
                "properties": {"conversation_id": {"type": "string"}},
                "required": ["conversation_id"],
            },
        },
        {
            "type": "custom",
            "name": "create_callback_request",
            "description": "Save a callback request for a busy customer.",
            "url": f"{base}/create_callback_request",
            "speak_during_execution": False,
            "speak_after_execution": True,
            "parameters": {
                "type": "object",
                "properties": {
                    "conversation_id": {"type": "string"},
                    "preferred_callback_time": {"type": "string"},
                    "notes": {"type": "string"},
                },
                "required": ["conversation_id"],
            },
        },
        {
            "type": "custom",
            "name": "create_loan_transfer_referral",
            "description": "Mark LOAN_TRANSFER and create a loan transfer specialist referral.",
            "url": f"{base}/create_loan_transfer_referral",
            "speak_during_execution": False,
            "speak_after_execution": True,
            "parameters": {
                "type": "object",
                "properties": {
                    "conversation_id": {"type": "string"},
                    "notes": {"type": "string"},
                },
                "required": ["conversation_id"],
            },
        },
        {
            "type": "custom",
            "name": "complete_qualification",
            "description": "Finalize qualified handoff to a senior loan expert if all rules and identity verification pass.",
            "url": f"{base}/complete_qualification",
            "speak_during_execution": False,
            "speak_after_execution": True,
            "parameters": {
                "type": "object",
                "properties": {"conversation_id": {"type": "string"}},
                "required": ["conversation_id"],
            },
        },
    ]


def build_agent_config(
    settings: Settings,
    *,
    language: Language = Language.ENGLISH,
    include_prompt: bool = True,
) -> dict[str, Any]:
    """Build complete non-secret Retell agent configuration for retrieval or setup."""
    function_base = (
        settings.retell_custom_function_base_url
        or f"http://localhost:8000{settings.api_v1_prefix}/retell/functions"
    )
    config: dict[str, Any] = {
        "agent_id": settings.retell_agent_id or None,
        "agent_name": settings.retell_agent_name,
        "agent_gender": settings.retell_agent_gender,
        "language": language.value,
        "voice_id": get_voice_id_for_language(settings, language),
        "supported_languages": [Language.ENGLISH.value, Language.HINDI.value],
        "webhook_url": settings.retell_webhook_url or None,
        "dynamic_variables": list(REQUIRED_DYNAMIC_VARIABLES),
        "custom_functions": build_retell_tool_definitions(function_base),
    }
    if include_prompt:
        config["system_prompt"] = load_system_prompt()
    return config
