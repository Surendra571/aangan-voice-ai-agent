"""Customer management API endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, status

from app.api.deps import CustomerServiceDep
from app.core.enums import IdentityVerificationStatus, Language
from app.schemas.common import ApiResponse, PaginatedMeta, PaginatedResponse
from app.schemas.customer import CustomerCreate, CustomerResponse

router = APIRouter(prefix="/customers", tags=["customers"])


@router.post(
    "",
    response_model=ApiResponse[CustomerResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Create a customer",
)
def create_customer(
    payload: CustomerCreate,
    service: CustomerServiceDep,
) -> ApiResponse[CustomerResponse]:
    """Register a customer for LAP qualification outreach."""
    customer = service.create_customer(payload)
    return ApiResponse(
        data=CustomerResponse.model_validate(customer),
        message="Customer created successfully.",
    )


@router.get(
    "",
    response_model=PaginatedResponse[CustomerResponse],
    summary="List customers",
)
def list_customers(
    service: CustomerServiceDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    preferred_language: Annotated[Language | None, Query()] = None,
    identity_verification_status: Annotated[
        IdentityVerificationStatus | None, Query()
    ] = None,
    search: Annotated[str | None, Query(min_length=1, max_length=100)] = None,
) -> PaginatedResponse[CustomerResponse]:
    """Return paginated customers with optional language, verification, and name filters."""
    items, total = service.list_customers(
        limit=limit,
        offset=offset,
        preferred_language=preferred_language,
        identity_verification_status=identity_verification_status,
        search=search,
    )
    return PaginatedResponse(
        data=[CustomerResponse.model_validate(item) for item in items],
        meta=PaginatedMeta(total=total, limit=limit, offset=offset),
    )


@router.get(
    "/{customer_id}",
    response_model=ApiResponse[CustomerResponse],
    summary="Get customer by ID",
)
def get_customer(
    customer_id: UUID,
    service: CustomerServiceDep,
) -> ApiResponse[CustomerResponse]:
    """Retrieve a single customer by UUID."""
    customer = service.get_customer(customer_id)
    return ApiResponse(data=CustomerResponse.model_validate(customer))
