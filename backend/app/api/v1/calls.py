"""Call record and outbound calling API endpoints."""

import hmac
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, HTTPException, Query, status
from sqlalchemy import select

from app.api.deps import CallServiceDep, DbSessionDep, RetellClientDep, SettingsDep
from app.core.enums import CallStatus, ConversationStatus, EligibilityStatus
from app.core.exceptions import ConflictError, ResourceNotFoundError
from app.core.security import normalize_phone_number
from app.integrations.retell.schemas import OutboundCallRequest, OutboundCallResponse
from app.models.call_record import CallRecord
from app.models.conversation import Conversation
from app.models.customer import Customer
from app.models.eligibility import EligibilityApplication
from app.schemas.call_record import CallMediaAccessResponse, CallRecordResponse
from app.schemas.common import ApiResponse, PaginatedMeta, PaginatedResponse

router = APIRouter(prefix="/calls", tags=["calls"])


@router.post(
    "/outbound",
    response_model=ApiResponse[OutboundCallResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Initiate an outbound Retell AI qualification call",
)
def initiate_outbound_call(
    payload: OutboundCallRequest,
    db: DbSessionDep,
    settings: SettingsDep,
    retell_client: RetellClientDep,
) -> ApiResponse[OutboundCallResponse]:
    """Validate customer, authorization, and Retell config, then trigger an outbound call."""
    if not payload.authorized:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Outbound call is not authorized.",
        )

    customer = db.get(Customer, payload.customer_id)
    if customer is None:
        raise ResourceNotFoundError(f"Customer {payload.customer_id} not found.")

    try:
        e164_phone = normalize_phone_number(customer.phone_number)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    active_conv = db.scalar(
        select(Conversation).where(
            Conversation.customer_id == customer.id,
            Conversation.status == ConversationStatus.ACTIVE,
        )
    )
    if active_conv is not None:
        raise ConflictError("Customer already has an active qualification call.")

    retell_client.require_configured()

    language = payload.language or customer.preferred_language
    now = datetime.now(UTC)
    dynamic_variables = {
        "company_name": "Aangan Capital",
        "customer_name": customer.customer_name,
        "agent_name": settings.retell_agent_name,
        "agent_gender": settings.retell_agent_gender,
        "current_date": now.strftime("%Y-%m-%d"),
        "current_day": now.strftime("%A"),
        "current_time": now.strftime("%H:%M UTC"),
        "additional_context_from_rag": "",
        "language_to_speak": "Hindi" if language.value == "hi" else "English",
        "conversation_history": "",
        "customer_utterance": "",
    }

    retell_result = retell_client.create_phone_call(
        to_number=e164_phone,
        dynamic_variables=dynamic_variables,
        metadata={
            "customer_id": str(customer.id),
            **({"scenario_id": payload.scenario_id} if payload.scenario_id else {}),
        },
    )

    conversation = Conversation(
        customer_id=customer.id,
        retell_call_id=retell_result.call_id,
        status=ConversationStatus.ACTIVE,
        language=language,
        started_at=now,
        state_metadata={"scenario_id": payload.scenario_id} if payload.scenario_id else {},
    )
    eligibility = EligibilityApplication(
        conversation=conversation,
        eligibility_status=EligibilityStatus.IN_PROGRESS,
    )
    call_record = CallRecord(
        conversation=conversation,
        retell_call_id=retell_result.call_id,
        call_status=CallStatus.INITIATED,
    )
    db.add_all([conversation, eligibility, call_record])
    db.commit()
    db.refresh(conversation)
    db.refresh(call_record)

    return ApiResponse(
        data=OutboundCallResponse(
            conversation_id=conversation.id,
            call_record_id=call_record.id,
            customer_id=customer.id,
            retell_call_id=retell_result.call_id,
            call_status=call_record.call_status.value,
            language=language,
        ),
        message="Outbound call initiated.",
    )


@router.get(
    "",
    response_model=PaginatedResponse[CallRecordResponse],
    summary="List call records",
)
def list_calls(
    service: CallServiceDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    call_status: Annotated[CallStatus | None, Query()] = None,
    conversation_id: Annotated[UUID | None, Query()] = None,
) -> PaginatedResponse[CallRecordResponse]:
    """Return paginated call records with optional status and conversation filters."""
    items, total = service.list_calls(
        limit=limit,
        offset=offset,
        call_status=call_status,
        conversation_id=conversation_id,
    )
    return PaginatedResponse(
        data=[CallRecordResponse.model_validate(item) for item in items],
        meta=PaginatedMeta(total=total, limit=limit, offset=offset),
    )


@router.get(
    "/{call_id}",
    response_model=ApiResponse[CallRecordResponse],
    summary="Get call record by ID",
)
def get_call(
    call_id: UUID,
    service: CallServiceDep,
) -> ApiResponse[CallRecordResponse]:
    """Retrieve a single call record by UUID."""
    call_record = service.get_call(call_id)
    return ApiResponse(data=CallRecordResponse.model_validate(call_record))


@router.get(
    "/{call_id}/media-access",
    response_model=ApiResponse[CallMediaAccessResponse],
    summary="Authorized access to call transcript and recording URL",
)
def get_call_media_access(
    call_id: UUID,
    service: CallServiceDep,
    settings: SettingsDep,
    x_admin_key: Annotated[str | None, Header()] = None,
) -> ApiResponse[CallMediaAccessResponse]:
    """Return transcript and recording URL only to callers with a valid admin key."""
    if not settings.admin_api_key or not x_admin_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Admin authorization required for transcript and recording access.",
        )
    if not hmac.compare_digest(settings.admin_api_key, x_admin_key):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid admin authorization key.",
        )

    call_record = service.get_call(call_id)
    return ApiResponse(data=CallMediaAccessResponse.model_validate(call_record))
