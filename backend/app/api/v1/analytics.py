"""Analytics API endpoints."""

from fastapi import APIRouter

from app.api.deps import AnalyticsServiceDep
from app.schemas.analytics import AnalyticsOverviewResponse
from app.schemas.common import ApiResponse

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get(
    "/overview",
    response_model=ApiResponse[AnalyticsOverviewResponse],
    summary="Get qualification and call analytics overview",
)
def get_analytics_overview(
    service: AnalyticsServiceDep,
) -> ApiResponse[AnalyticsOverviewResponse]:
    """Return aggregated counts and status breakdowns across customers, conversations, and calls."""
    overview = service.get_overview()
    return ApiResponse(data=overview)
