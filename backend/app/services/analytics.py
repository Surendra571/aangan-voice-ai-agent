"""Analytics aggregation service."""

from collections import defaultdict

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.enums import (
    CallbackStatus,
    CallStatus,
    ConversationStatus,
    EligibilityStatus,
)
from app.models.audit_event import AuditEvent
from app.models.call_record import CallRecord
from app.models.callback_request import CallbackRequest
from app.models.conversation import Conversation
from app.models.customer import Customer
from app.models.eligibility import EligibilityApplication
from app.schemas.analytics import (
    AnalyticsOverviewResponse,
    AuditActivityItem,
    DailyCallMetric,
)


class AnalyticsService:
    """Computes real-time qualification and call funnel metrics from PostgreSQL."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_overview(self) -> AnalyticsOverviewResponse:
        """Aggregate totals, conversion rate, daily trends, and recent activity."""
        total_customers = self._db.scalar(select(func.count()).select_from(Customer)) or 0
        total_conversations = (
            self._db.scalar(select(func.count()).select_from(Conversation)) or 0
        )
        total_calls = self._db.scalar(select(func.count()).select_from(CallRecord)) or 0
        total_callbacks = (
            self._db.scalar(select(func.count()).select_from(CallbackRequest)) or 0
        )
        pending_callbacks = (
            self._db.scalar(
                select(func.count())
                .select_from(CallbackRequest)
                .where(CallbackRequest.status == CallbackStatus.PENDING)
            )
            or 0
        )
        avg_duration_raw = self._db.scalar(
            select(func.avg(CallRecord.call_duration)).where(
                CallRecord.call_duration.is_not(None)
            )
        )
        avg_duration = (
            round(float(avg_duration_raw), 2) if avg_duration_raw is not None else None
        )

        conversations_by_status = {status.value: 0 for status in ConversationStatus}
        for status, count in self._db.execute(
            select(Conversation.status, func.count()).group_by(Conversation.status)
        ):
            conversations_by_status[status.value] = count

        eligibility_by_status = {status.value: 0 for status in EligibilityStatus}
        for status, count in self._db.execute(
            select(EligibilityApplication.eligibility_status, func.count()).group_by(
                EligibilityApplication.eligibility_status
            )
        ):
            eligibility_by_status[status.value] = count

        calls_by_status = {status.value: 0 for status in CallStatus}
        for status, count in self._db.execute(
            select(CallRecord.call_status, func.count()).group_by(CallRecord.call_status)
        ):
            calls_by_status[status.value] = count

        qualified_count = eligibility_by_status[EligibilityStatus.QUALIFIED.value]
        total_evaluated = sum(eligibility_by_status.values())
        conversion_rate = (
            round((qualified_count / total_evaluated) * 100, 1)
            if total_evaluated > 0
            else 0.0
        )

        # Daily calling activity grouped in Python for cross-DB compatibility (PostgreSQL + SQLite)
        daily_buckets: dict[str, dict[str, object]] = defaultdict(
            lambda: {"total": 0, "completed": 0, "durations": []}
        )
        for call_rec in self._db.scalars(
            select(CallRecord).order_by(CallRecord.created_at.asc())
        ):
            day_key = call_rec.created_at.strftime("%Y-%m-%d")
            bucket = daily_buckets[day_key]
            bucket["total"] = int(bucket["total"]) + 1
            if call_rec.call_status == CallStatus.COMPLETED:
                bucket["completed"] = int(bucket["completed"]) + 1
            if call_rec.call_duration is not None:
                durations = bucket["durations"]
                if isinstance(durations, list):
                    durations.append(call_rec.call_duration)

        daily_activity: list[DailyCallMetric] = []
        for day_key in sorted(daily_buckets.keys())[-14:]:
            bucket = daily_buckets[day_key]
            durations = bucket["durations"]
            avg_day_dur = (
                round(sum(durations) / len(durations), 1)
                if isinstance(durations, list) and durations
                else None
            )
            daily_activity.append(
                DailyCallMetric(
                    date=day_key,
                    total_calls=int(bucket["total"]),
                    completed_calls=int(bucket["completed"]),
                    avg_duration_seconds=avg_day_dur,
                )
            )

        recent_audit_rows = list(
            self._db.scalars(
                select(AuditEvent).order_by(AuditEvent.created_at.desc()).limit(10)
            )
        )
        recent_activity = [
            AuditActivityItem(
                id=row.id,
                conversation_id=row.conversation_id,
                event_type=row.event_type,
                actor=row.actor,
                details=row.details or {},
                created_at=row.created_at,
            )
            for row in recent_audit_rows
        ]

        return AnalyticsOverviewResponse(
            total_customers=total_customers,
            total_conversations=total_conversations,
            total_calls=total_calls,
            total_callback_requests=total_callbacks,
            pending_callbacks=pending_callbacks,
            qualification_conversion_rate=conversion_rate,
            average_call_duration_seconds=avg_duration,
            conversations_by_status=conversations_by_status,
            eligibility_by_status=eligibility_by_status,
            calls_by_status=calls_by_status,
            daily_calling_activity=daily_activity,
            recent_activity=recent_activity,
        )
