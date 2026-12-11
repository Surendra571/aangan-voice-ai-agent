"""Eligibility applications listing and detail endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query
from sqlalchemy import func, select

from app.api.deps import DbSessionDep
from app.core.enums import EligibilityStatus
from app.core.exceptions import ResourceNotFoundError
from app.models.eligibility import EligibilityApplication
from app.schemas.common import ApiResponse, PaginatedMeta, PaginatedResponse
from app.schemas.eligibility import EligibilityApplicationResponse

router = APIRouter(prefix="/eligibility", tags=["eligibility"])


@router.get(
    "",
    response_model=PaginatedResponse[EligibilityApplicationResponse],
    summary="List eligibility applications",
)
def list_eligibility_applications(
    db: DbSessionDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    eligibility_status: Annotated[EligibilityStatus | None, Query()] = None,
) -> PaginatedResponse[EligibilityApplicationResponse]:
    """Return paginated eligibility applications with optional status filter."""
    stmt = select(EligibilityApplication)
    count_stmt = select(func.count()).select_from(EligibilityApplication)

    if eligibility_status is not None:
        stmt = stmt.where(
            EligibilityApplication.eligibility_status == eligibility_status
        )
        count_stmt = count_stmt.where(
            EligibilityApplication.eligibility_status == eligibility_status
        )

    total = db.scalar(count_stmt) or 0
    items = list(
        db.scalars(
            stmt.order_by(EligibilityApplication.updated_at.desc())
            .limit(limit)
            .offset(offset)
        )
    )
    return PaginatedResponse(
        data=[EligibilityApplicationResponse.model_validate(item) for item in items],
        meta=PaginatedMeta(total=total, limit=limit, offset=offset),
    )


@router.get(
    "/{application_id}",
    response_model=ApiResponse[EligibilityApplicationResponse],
    summary="Get eligibility application by ID",
)
def get_eligibility_application(
    application_id: UUID,
    db: DbSessionDep,
) -> ApiResponse[EligibilityApplicationResponse]:
    """Retrieve a single eligibility application by UUID."""
    app_row = db.get(EligibilityApplication, application_id)
    if app_row is None:
        raise ResourceNotFoundError(f"Eligibility application {application_id} not found.")
    return ApiResponse(data=EligibilityApplicationResponse.model_validate(app_row))
