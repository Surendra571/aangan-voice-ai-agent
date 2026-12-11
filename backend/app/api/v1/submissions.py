"""Protected assignment submission, recording export, and manifest endpoints."""

import hmac
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy import select

from app.api.deps import DbSessionDep, RetellClientDep, SettingsDep
from app.models.submission_export import SubmissionExport
from app.schemas.common import ApiResponse
from app.submissions.exporter import SubmissionExporter
from app.submissions.scenarios import list_scenarios


def require_admin_key(
    settings: SettingsDep,
    x_admin_key: Annotated[str | None, Header()] = None,
) -> None:
    """Protect submission endpoints with X-Admin-Key authorization."""
    if not settings.admin_api_key or not x_admin_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Admin authorization required for submission endpoints.",
        )
    if not hmac.compare_digest(settings.admin_api_key, x_admin_key):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid admin authorization key.",
        )


router = APIRouter(
    prefix="/submissions",
    tags=["submissions"],
    dependencies=[Depends(require_admin_key)],
)


@router.post(
    "/export/{call_id}",
    response_model=ApiResponse[dict[str, Any]],
    summary="Export recording and transcript for a Retell call",
)
def export_submission_call(
    call_id: str,
    db: DbSessionDep,
    settings: SettingsDep,
    retell_client: RetellClientDep,
    scenario_id: Annotated[str | None, Query()] = None,
) -> ApiResponse[dict[str, Any]]:
    """Download, validate, and export call recording (MP3) and transcript (TXT)."""
    exporter = SubmissionExporter(db, settings, retell_client=retell_client)
    row = exporter.export_call(call_id, scenario_id_override=scenario_id)
    return ApiResponse(
        data={
            "retell_call_id": row.retell_call_id,
            "scenario_id": row.scenario_id,
            "expected_outcome": row.expected_outcome,
            "actual_outcome": row.actual_outcome,
            "recording_export_status": row.recording_export_status,
            "transcript_export_status": row.transcript_export_status,
            "recording_filename": row.recording_filename,
            "transcript_filename": row.transcript_filename,
            "attempt_count": row.attempt_count,
            "last_error": row.last_error,
        }
    )


@router.get(
    "/status",
    response_model=ApiResponse[dict[str, Any]],
    summary="Get overall submission export status",
)
def get_submission_status(
    db: DbSessionDep,
    settings: SettingsDep,
) -> ApiResponse[dict[str, Any]]:
    """Return summary counts and missing deliverables for the submission."""
    exporter = SubmissionExporter(db, settings)
    manifest = exporter.build_manifest()
    completed_recordings = sum(
        1
        for s in manifest["scenarios"]
        if s["recording_export_status"] == "COMPLETED"
    )
    completed_transcripts = sum(
        1
        for s in manifest["scenarios"]
        if s["transcript_export_status"] == "COMPLETED"
    )
    return ApiResponse(
        data={
            "total_scenarios": len(manifest["scenarios"]),
            "completed_recordings": completed_recordings,
            "completed_transcripts": completed_transcripts,
            "prompt_export_status": manifest["prompt_export_status"],
            "missing_deliverables": manifest["missing_deliverables"],
        }
    )


@router.get(
    "/scenarios",
    response_model=ApiResponse[list[dict[str, Any]]],
    summary="List all eight required test scenarios",
)
def get_submission_scenarios() -> ApiResponse[list[dict[str, Any]]]:
    """Return the canonical eight-scenario registry."""
    return ApiResponse(
        data=[
            {
                "scenario_id": s.scenario_id,
                "expected_outcome": s.expected_outcome,
                "reason": s.reason,
                "default_language": s.default_language,
                "primary_recording_filename": s.primary_recording_filename,
                "primary_transcript_filename": s.primary_transcript_filename,
            }
            for s in list_scenarios()
        ]
    )


@router.get(
    "/manifest",
    response_model=ApiResponse[dict[str, Any]],
    summary="Get the submission manifest",
)
def get_submission_manifest(
    db: DbSessionDep,
    settings: SettingsDep,
) -> ApiResponse[dict[str, Any]]:
    """Build and return the current submission_manifest.json structure."""
    exporter = SubmissionExporter(db, settings)
    return ApiResponse(data=exporter.build_manifest())


@router.post(
    "/export-prompt",
    response_model=ApiResponse[dict[str, Any]],
    summary="Export the final Retell system prompt to 03_Prompts",
)
def export_submission_prompt(
    db: DbSessionDep,
    settings: SettingsDep,
    retell_client: RetellClientDep,
) -> ApiResponse[dict[str, Any]]:
    """Export the active system prompt with version, timestamp, agent ID, and SHA-256 hash."""
    exporter = SubmissionExporter(db, settings, retell_client=retell_client)
    result = exporter.export_prompt()
    return ApiResponse(data=result)


@router.get(
    "/download-status",
    response_model=ApiResponse[list[dict[str, Any]]],
    summary="Get per-call recording download and retry status",
)
def get_download_status(
    db: DbSessionDep,
) -> ApiResponse[list[dict[str, Any]]]:
    """Return per-call recording and transcript export tracking records."""
    rows = list(
        db.scalars(
            select(SubmissionExport).order_by(SubmissionExport.updated_at.desc())
        )
    )
    return ApiResponse(
        data=[
            {
                "retell_call_id": r.retell_call_id,
                "scenario_id": r.scenario_id,
                "recording_export_status": r.recording_export_status,
                "transcript_export_status": r.transcript_export_status,
                "recording_filename": r.recording_filename,
                "recording_size_bytes": r.recording_size_bytes,
                "attempt_count": r.attempt_count,
                "last_error": r.last_error,
                "exported_at": r.exported_at.isoformat() if r.exported_at else None,
            }
            for r in rows
        ]
    )
