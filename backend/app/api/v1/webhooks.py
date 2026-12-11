"""Retell AI webhook endpoints."""

from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Request, status
from pydantic import ValidationError

from app.api.deps import DbSessionDep, RetellClientDep, SettingsDep
from app.core.context import get_correlation_id
from app.core.logging import get_logger
from app.integrations.retell.schemas import RetellWebhookEvent
from app.integrations.retell.webhook_handler import RetellWebhookHandler
from app.schemas.common import ApiResponse

router = APIRouter(prefix="/webhooks", tags=["webhooks"])
logger = get_logger(__name__)


@router.post(
    "/retell",
    response_model=ApiResponse[dict[str, str]],
    summary="Receive Retell AI call lifecycle webhooks",
)
async def receive_retell_webhook(
    request: Request,
    db: DbSessionDep,
    settings: SettingsDep,
    retell_client: RetellClientDep,
    x_retell_signature: Annotated[str | None, Header()] = None,
    x_retell_event_id: Annotated[str | None, Header()] = None,
) -> ApiResponse[dict[str, str]]:
    """Verify Retell webhook signature and process events idempotently."""
    raw_body = await request.body()
    handler = RetellWebhookHandler(db, settings, retell_client=retell_client)

    if not handler.verify_signature(raw_body, x_retell_signature):
        logger.warning(
            "retell.webhook_invalid_signature",
            correlation_id=get_correlation_id(),
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing Retell webhook signature.",
        )

    try:
        event = RetellWebhookEvent.model_validate_json(raw_body)
    except (ValidationError, ValueError) as exc:
        logger.warning(
            "retell.webhook_malformed_payload",
            error=type(exc).__name__,
            correlation_id=get_correlation_id(),
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Malformed Retell webhook payload.",
        ) from exc

    result = handler.handle_event(
        event,
        raw_body=raw_body,
        provider_event_id=x_retell_event_id,
    )
    return ApiResponse(data=result)
