"""Configurable data retention enforcement for call transcripts and recordings."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.models.call_record import CallRecord

logger = get_logger(__name__)


def purge_expired_call_media(db: Session, *, retention_days: int) -> int:
    """Redact transcripts and recording URLs older than retention_days.

    Preserves aggregate call metadata (call_status, call_duration, created_at)
    for analytics while removing sensitive media past the retention window.
    """
    if retention_days < 1:
        raise ValueError("retention_days must be at least 1.")

    cutoff = datetime.now(UTC) - timedelta(days=retention_days)
    stmt = (
        update(CallRecord)
        .where(
            CallRecord.created_at < cutoff,
            (CallRecord.transcript.is_not(None))
            | (CallRecord.recording_url.is_not(None)),
        )
        .values(transcript=None, recording_url=None)
        .execution_options(synchronize_session=False)
    )
    result = db.execute(stmt)
    db.commit()
    db.expire_all()
    redacted_count = int(result.rowcount or 0)
    logger.info(
        "retention.call_media_purged",
        retention_days=retention_days,
        redacted_count=redacted_count,
    )
    return redacted_count
