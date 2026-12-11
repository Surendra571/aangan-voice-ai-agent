"""Analytics overview response schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class DailyCallMetric(BaseModel):
    """Daily call volume and average duration."""

    date: str
    total_calls: int
    completed_calls: int
    avg_duration_seconds: float | None


class AuditActivityItem(BaseModel):
    """Recent agent/system audit activity item."""

    id: UUID
    conversation_id: UUID
    event_type: str
    actor: str
    details: dict
    created_at: datetime


class AnalyticsOverviewResponse(BaseModel):
    """Aggregated qualification funnel and call metrics."""

    total_customers: int
    total_conversations: int
    total_calls: int
    total_callback_requests: int
    pending_callbacks: int
    qualification_conversion_rate: float
    average_call_duration_seconds: float | None
    conversations_by_status: dict[str, int]
    eligibility_by_status: dict[str, int]
    calls_by_status: dict[str, int]
    daily_calling_activity: list[DailyCallMetric]
    recent_activity: list[AuditActivityItem]
