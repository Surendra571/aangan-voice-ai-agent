"""Callback management API endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query
from sqlalchemy import func, select

from app.api.deps import DbSessionDep
from app.core.enums import CallbackStatus
from app.core.exceptions import ResourceNotFoundError
from app.models.callback_request import CallbackRequest
from app.schemas.callback import CallbackRequestResponse, CallbackStatusUpdate
from app.schemas.common import ApiResponse, PaginatedMeta, PaginatedResponse

router = APIRouter(prefix="/callbacks", tags=["callbacks"])


@router.get(
    "",
    response_model=PaginatedResponse[CallbackRequestResponse],
    summary="List callback requests",
)
def list_callbacks(
    db: DbSessionDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    status_filter: Annotated[CallbackStatus | None, Query(alias="status")] = None,
    callback_type: Annotated[str | None, Query()] = None,
) -> PaginatedResponse[CallbackRequestResponse]:
    """Return paginated callback requests with optional status and type filters."""
    stmt = select(CallbackRequest)
    count_stmt = select(func.count()).select_from(CallbackRequest)

    if status_filter is not None:
        stmt = stmt.where(CallbackRequest.status == status_filter)
        count_stmt = count_stmt.where(CallbackRequest.status == status_filter)

    if callback_type:
        stmt = stmt.where(CallbackRequest.callback_type == callback_type)
        count_stmt = count_stmt.where(CallbackRequest.callback_type == callback_type)

    total = db.scalar(count_stmt) or 0
    items = list(
        db.scalars(
            stmt.order_by(CallbackRequest.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
    )
    return PaginatedResponse(
        data=[CallbackRequestResponse.model_validate(item) for item in items],
        meta=PaginatedMeta(total=total, limit=limit, offset=offset),
    )


@router.patch(
    "/{callback_id}",
    response_model=ApiResponse[CallbackRequestResponse],
    summary="Update callback request status",
)
def update_callback_status(
    callback_id: UUID,
    payload: CallbackStatusUpdate,
    db: DbSessionDep,
) -> ApiResponse[CallbackRequestResponse]:
    """Update status or notes on a callback request."""
    callback = db.get(CallbackRequest, callback_id)
    if callback is None:
        raise ResourceNotFoundError(f"Callback request {callback_id} not found.")

    callback.status = payload.status
    if payload.notes is not None:
        callback.notes = payload.notes
    db.commit()
    db.refresh(callback)
    return ApiResponse(data=CallbackRequestResponse.model_validate(callback))
