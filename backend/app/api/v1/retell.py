"""Retell AI custom function and agent configuration endpoints."""

from typing import Annotated, Any

from fastapi import APIRouter, Body, Query
from pydantic import BaseModel, Field

from app.api.deps import DbSessionDep, RetellClientDep, SettingsDep
from app.conversation.field_extractor import FieldExtractor
from app.core.enums import Language
from app.integrations.retell.agent_config import build_agent_config
from app.integrations.retell.function_handlers import RetellFunctionHandler
from app.integrations.retell.schemas import RetellCustomFunctionRequest
from app.schemas.common import ApiResponse

router = APIRouter(prefix="/retell", tags=["retell"])


class TestAgentUtteranceRequest(BaseModel):
    """Dry-run simulation payload for testing utterance extraction without placing a call."""

    utterance: str = Field(min_length=1, max_length=1000)
    current_question: str | None = None


@router.get(
    "/status",
    response_model=ApiResponse[dict[str, Any]],
    summary="Check non-secret Retell AI integration status",
)
def get_retell_status(
    settings: SettingsDep,
    retell_client: RetellClientDep,
) -> ApiResponse[dict[str, Any]]:
    """Return non-sensitive Retell configuration and retention settings."""
    st = retell_client.config_status()
    return ApiResponse(
        data={
            "configured": st.configured,
            "agent_id_set": st.agent_id_set,
            "from_number_set": st.from_number_set,
            "agent_name": settings.retell_agent_name,
            "agent_gender": settings.retell_agent_gender,
            "voice_id_en": settings.retell_voice_id_en,
            "voice_id_hi": settings.retell_voice_id_hi,
            "data_retention_days": settings.data_retention_days,
        }
    )


@router.post(
    "/test-agent",
    response_model=ApiResponse[dict[str, Any]],
    summary="Dry-run test of field extraction on a sample customer utterance",
)
def test_agent_utterance(
    payload: TestAgentUtteranceRequest,
) -> ApiResponse[dict[str, Any]]:
    """Simulate deterministic field extraction without initiating a real Retell call."""
    extractor = FieldExtractor()
    result = extractor.extract(
        payload.utterance,
        current_question=payload.current_question,
    )
    return ApiResponse(
        data={
            "extracted_fields": {
                k: {"value": str(v.value), "confidence": v.confidence.value}
                for k, v in result.fields.items()
            },
            "loan_transfer_detected": result.loan_transfer_detected,
            "busy_detected": result.busy_detected,
            "yes_no_answer": result.yes_no_answer,
            "is_uncertain_utterance": result.is_uncertain_utterance,
        }
    )


@router.get(
    "/agent-config",
    response_model=ApiResponse[dict[str, Any]],
    summary="Retrieve Retell AI agent configuration",
)
def get_retell_agent_config(
    settings: SettingsDep,
    language: Annotated[Language, Query()] = Language.ENGLISH,
    include_prompt: Annotated[bool, Query()] = True,
) -> ApiResponse[dict[str, Any]]:
    """Return non-secret Retell agent configuration, voice selection, and tool definitions."""
    config = build_agent_config(
        settings,
        language=language,
        include_prompt=include_prompt,
    )
    return ApiResponse(data=config)


@router.post(
    "/functions/{function_name}",
    response_model=ApiResponse[dict[str, Any]],
    summary="Execute a Retell custom function",
)
def execute_retell_function(
    function_name: str,
    db: DbSessionDep,
    payload: Annotated[dict[str, Any], Body(...)],
) -> ApiResponse[dict[str, Any]]:
    """Dispatch a Retell custom function call (supports Retell {args} envelope or direct args)."""
    args = payload.get("args") if isinstance(payload.get("args"), dict) else payload
    if "name" in payload and "args" in payload:
        parsed = RetellCustomFunctionRequest.model_validate(payload)
        args = parsed.args

    handler = RetellFunctionHandler(db)
    result = handler.dispatch(function_name, args)
    return ApiResponse(data=result)
