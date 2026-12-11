"""Call records service layer."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.enums import CallStatus
from app.core.exceptions import ResourceNotFoundError
from app.models.call_record import CallRecord


class CallService:
    """Handles querying call records with pagination and filtering."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_call(self, call_id: UUID) -> CallRecord:
        """Fetch a single call record by ID or raise ResourceNotFoundError."""
        call_record = self._db.get(CallRecord, call_id)
        if call_record is None:
            raise ResourceNotFoundError(f"Call record {call_id} not found.")
        return call_record

    def list_calls(
        self,
        *,
        limit: int = 20,
        offset: int = 0,
        call_status: CallStatus | None = None,
        conversation_id: UUID | None = None,
    ) -> tuple[list[CallRecord], int]:
        """Return paginated call records and total matching count."""
        stmt = select(CallRecord)
        count_stmt = select(func.count()).select_from(CallRecord)

        if call_status is not None:
            stmt = stmt.where(CallRecord.call_status == call_status)
            count_stmt = count_stmt.where(CallRecord.call_status == call_status)

        if conversation_id is not None:
            stmt = stmt.where(CallRecord.conversation_id == conversation_id)
            count_stmt = count_stmt.where(
                CallRecord.conversation_id == conversation_id
            )

        total = self._db.scalar(count_stmt) or 0
        items = list(
            self._db.scalars(
                stmt.order_by(CallRecord.created_at.desc()).limit(limit).offset(offset)
            )
        )
        return items, total
