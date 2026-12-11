"""Conversation and eligibility API endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, status
from sqlalchemy import func, select

from app.api.deps import ConversationServiceDep, DbSessionDep
from app.core.enums import ConversationStatus
from app.models.conversation import Conversation
from app.schemas.common import ApiResponse, PaginatedMeta, PaginatedResponse
from app.schemas.conversation import ConversationCreate, ConversationResponse
from app.schemas.eligibility import EligibilityApplicationResponse

router = APIRouter(prefix="/conversations", tags=["conversations"])


@router.get(
    "",
    response_model=PaginatedResponse[ConversationResponse],
    summary="List conversations",
)
def list_conversations(
    db: DbSessionDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    status_filter: Annotated[ConversationStatus | None, Query(alias="status")] = None,
    customer_id: Annotated[UUID | None, Query()] = None,
) -> PaginatedResponse[ConversationResponse]:
    """Return paginated conversations with optional status and customer filters."""
    stmt = select(Conversation)
    count_stmt = select(func.count()).select_from(Conversation)

    if status_filter is not None:
        stmt = stmt.where(Conversation.status == status_filter)
        count_stmt = count_stmt.where(Conversation.status == status_filter)

    if customer_id is not None:
        stmt = stmt.where(Conversation.customer_id == customer_id)
        count_stmt = count_stmt.where(Conversation.customer_id == customer_id)

    total = db.scalar(count_stmt) or 0
    items = list(
        db.scalars(
            stmt.order_by(Conversation.created_at.desc()).limit(limit).offset(offset)
        )
    )
    return PaginatedResponse(
        data=[ConversationResponse.model_validate(item) for item in items],
        meta=PaginatedMeta(total=total, limit=limit, offset=offset),
    )


@router.post(
    "",
    response_model=ApiResponse[ConversationResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Create a conversation",
)
def create_conversation(
    payload: ConversationCreate,
    service: ConversationServiceDep,
) -> ApiResponse[ConversationResponse]:
    """Start a qualification conversation session for an existing customer."""
    conversation = service.create_conversation(payload)
    return ApiResponse(
        data=ConversationResponse.model_validate(conversation),
        message="Conversation created successfully.",
    )


@router.get(
    "/{conversation_id}",
    response_model=ApiResponse[ConversationResponse],
    summary="Get conversation by ID",
)
def get_conversation(
    conversation_id: UUID,
    service: ConversationServiceDep,
) -> ApiResponse[ConversationResponse]:
    """Retrieve a conversation session by UUID."""
    conversation = service.get_conversation(conversation_id)
    return ApiResponse(data=ConversationResponse.model_validate(conversation))


@router.get(
    "/{conversation_id}/eligibility",
    response_model=ApiResponse[EligibilityApplicationResponse],
    summary="Get eligibility application for a conversation",
)
def get_conversation_eligibility(
    conversation_id: UUID,
    service: ConversationServiceDep,
) -> ApiResponse[EligibilityApplicationResponse]:
    """Retrieve the eligibility application associated with a conversation."""
    eligibility = service.get_eligibility_for_conversation(conversation_id)
    return ApiResponse(data=EligibilityApplicationResponse.model_validate(eligibility))
