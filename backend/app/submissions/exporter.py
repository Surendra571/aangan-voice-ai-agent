"""Automated submission exporter, manifest generator, and prompt exporter."""

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import (
    ConfigurationError,
    ExternalIntegrationError,
    ResourceNotFoundError,
)
from app.core.logging import get_logger
from app.integrations.retell.agent_config import load_system_prompt
from app.integrations.retell.client import RetellClient
from app.models.call_record import CallRecord
from app.models.callback_request import CallbackRequest
from app.models.conversation import Conversation
from app.models.submission_export import SubmissionExport
from app.submissions.audio import (
    atomic_write_bytes,
    atomic_write_text,
    convert_to_mp3_ffmpeg,
    detect_audio_format,
    resolve_versioned_path,
    validate_mp3_bytes,
)
from app.submissions.scenarios import get_scenario, list_scenarios
from app.submissions.transcript_formatter import format_transcript_document

logger = get_logger(__name__)


class SubmissionExporter:
    """Exports call recordings, formatted transcripts, system prompt, and manifest."""

    def __init__(
        self,
        db: Session,
        settings: Settings,
        *,
        retell_client: RetellClient | None = None,
    ) -> None:
        self._db = db
        self._settings = settings
        self._retell = retell_client or RetellClient(settings)
        self._base_dir = Path(settings.submission_output_dir)
        self._recordings_dir = self._base_dir / "01_Call_Recordings"
        self._transcripts_dir = self._base_dir / "02_Transcripts"
        self._prompts_dir = self._base_dir / "03_Prompts"
        self._manifest_path = self._base_dir / "submission_manifest.json"

    def ensure_directories(self) -> None:
        """Create the exact submission directory hierarchy."""
        self._recordings_dir.mkdir(parents=True, exist_ok=True)
        self._transcripts_dir.mkdir(parents=True, exist_ok=True)
        self._prompts_dir.mkdir(parents=True, exist_ok=True)

    def export_call(
        self,
        retell_call_id: str,
        *,
        scenario_id_override: str | None = None,
    ) -> SubmissionExport:
        """Retrieve call recording/transcript, validate, save atomically, and update manifest."""
        self.ensure_directories()

        conversation = self._db.scalar(
            select(Conversation).where(Conversation.retell_call_id == retell_call_id)
        )
        if conversation is None:
            raise ResourceNotFoundError(
                f"No conversation found for retell_call_id={retell_call_id}."
            )

        meta = dict(conversation.state_metadata or {})
        scenario_id = scenario_id_override or meta.get("scenario_id")
        if not scenario_id or not isinstance(scenario_id, str):
            raise ResourceNotFoundError(
                f"No test scenario_id associated with call {retell_call_id}."
            )
        scenario = get_scenario(scenario_id)

        export_row = self._db.scalar(
            select(SubmissionExport).where(
                SubmissionExport.retell_call_id == retell_call_id
            )
        )
        if export_row is None:
            export_row = SubmissionExport(
                conversation_id=conversation.id,
                retell_call_id=retell_call_id,
                scenario_id=scenario.scenario_id,
                expected_outcome=scenario.expected_outcome,
            )
            self._db.add(export_row)
            self._db.flush()

        # Protect already-completed recordings/transcripts from accidental overwrite
        if (
            export_row.recording_export_status == "COMPLETED"
            and export_row.transcript_export_status == "COMPLETED"
            and export_row.recording_filename
            and (self._recordings_dir / export_row.recording_filename).exists()
            and export_row.transcript_filename
            and (self._transcripts_dir / export_row.transcript_filename).exists()
        ):
            return export_row

        call_record = self._db.scalar(
            select(CallRecord).where(CallRecord.retell_call_id == retell_call_id)
        )
        if call_record is None:
            call_record = CallRecord(
                conversation_id=conversation.id,
                retell_call_id=retell_call_id,
            )
            self._db.add(call_record)
            self._db.flush()

        export_row.call_record_id = call_record.id
        export_row.attempt_count += 1

        # Fetch missing recording_url or transcript from Retell API if configured
        if (not call_record.recording_url or not call_record.transcript) and (
            self._retell.config_status().configured
        ):
            try:
                remote = self._retell.get_call(retell_call_id)
                if remote.get("recording_url") and not call_record.recording_url:
                    call_record.recording_url = remote["recording_url"]
                if remote.get("transcript") and not call_record.transcript:
                    call_record.transcript = remote["transcript"]
            except (ConfigurationError, ExternalIntegrationError) as exc:
                export_row.last_error = str(exc)
                logger.warning(
                    "submission.retell_get_call_failed",
                    retell_call_id=retell_call_id,
                    error=str(exc),
                )

        eligibility = conversation.eligibility_application
        callbacks = list(
            self._db.scalars(
                select(CallbackRequest).where(
                    CallbackRequest.conversation_id == conversation.id
                )
            )
        )

        actual_outcome = self._derive_actual_outcome(conversation, eligibility)
        export_row.actual_outcome = actual_outcome
        export_row.call_language = conversation.language.value
        export_row.call_completion_status = conversation.status.value

        # 1. Recording download & MP3 validation
        if not call_record.recording_url:
            export_row.recording_export_status = "PENDING"
            if not export_row.last_error:
                export_row.last_error = "Recording URL not yet available from Retell."
        else:
            self._export_recording(export_row, scenario.scenario_id, call_record.recording_url)

        # 2. Transcript formatting & atomic export (preserving original language)
        has_transcript = bool(call_record.transcript and call_record.transcript.strip())
        export_status_label = (
            "COMPLETED"
            if has_transcript and export_row.recording_export_status == "COMPLETED"
            else "PARTIAL"
        )
        formatted_txt = format_transcript_document(
            scenario=scenario,
            retell_call_id=retell_call_id,
            call_date=conversation.started_at or call_record.created_at,
            language_code=conversation.language.value,
            actual_outcome=actual_outcome,
            export_status=export_status_label,
            call_record=call_record,
            conversation=conversation,
            eligibility=eligibility,
            callbacks=callbacks,
        )
        if export_row.transcript_filename and (
            self._transcripts_dir / export_row.transcript_filename
        ).exists():
            txt_path = self._transcripts_dir / export_row.transcript_filename
        else:
            txt_path = resolve_versioned_path(
                self._transcripts_dir, scenario.scenario_id, ".txt"
            )
        atomic_write_text(txt_path, formatted_txt)
        export_row.transcript_filename = txt_path.name
        export_row.transcript_export_status = (
            "COMPLETED" if has_transcript else "UNAVAILABLE"
        )
        export_row.exported_at = datetime.now(UTC)

        self._db.commit()
        self._db.refresh(export_row)
        self.write_manifest()
        return export_row

    def _export_recording(
        self,
        export_row: SubmissionExport,
        scenario_id: str,
        recording_url: str,
    ) -> None:
        try:
            raw_bytes, content_type = self._retell.download_recording(recording_url)
            fmt = detect_audio_format(recording_url, content_type, raw_bytes)

            if fmt == "mp3":
                if not validate_mp3_bytes(raw_bytes):
                    raise ExternalIntegrationError(
                        "Downloaded MP3 failed header validation."
                    )
                mp3_bytes = raw_bytes
            elif fmt in {"wav", "ogg"}:
                with TemporaryDirectory() as tmp_dir:
                    in_path = Path(tmp_dir) / f"input.{fmt}"
                    out_path = Path(tmp_dir) / "output.mp3"
                    in_path.write_bytes(raw_bytes)
                    convert_to_mp3_ffmpeg(in_path, out_path)
                    mp3_bytes = out_path.read_bytes()
                    if not validate_mp3_bytes(mp3_bytes):
                        raise ExternalIntegrationError(
                            "Converted MP3 failed header validation."
                        )
            else:
                raise ExternalIntegrationError(
                    f"Unsupported or invalid audio format: {fmt}"
                )

            target_path = resolve_versioned_path(
                self._recordings_dir, scenario_id, ".mp3"
            )
            atomic_write_bytes(target_path, mp3_bytes)
            if not target_path.exists() or target_path.stat().st_size == 0:
                raise ExternalIntegrationError("Exported MP3 verification failed.")

            export_row.recording_filename = target_path.name
            export_row.recording_format = "mp3"
            export_row.recording_size_bytes = len(mp3_bytes)
            export_row.recording_export_status = "COMPLETED"
            export_row.last_error = None
        except ExternalIntegrationError as exc:
            export_row.recording_export_status = "FAILED"
            export_row.last_error = str(exc)
            logger.error(
                "submission.recording_export_failed",
                retell_call_id=export_row.retell_call_id,
                error=str(exc),
            )

    def export_prompt(self) -> dict[str, Any]:
        """Export the active final system prompt to 03_Prompts/Aangan_LAP_System_Prompt.md."""
        self.ensure_directories()
        prompt_source = "local_file"
        prompt_body = load_system_prompt()

        if self._retell.config_status().configured and self._settings.retell_agent_id:
            try:
                agent_data = self._retell.get_agent(self._settings.retell_agent_id)
                remote_prompt = agent_data.get("general_prompt") or agent_data.get(
                    "system_prompt"
                )
                if isinstance(remote_prompt, str) and remote_prompt.strip():
                    prompt_body = remote_prompt
                    prompt_source = "retell_agent_api"
            except (ConfigurationError, ExternalIntegrationError):
                pass

        if not prompt_body.strip():
            raise ResourceNotFoundError("System prompt content is unavailable.")

        prompt_hash = hashlib.sha256(prompt_body.encode("utf-8")).hexdigest()
        exported_at = datetime.now(UTC).isoformat()

        header = (
            "<!--\n"
            f"Prompt Version: {self._settings.prompt_version}\n"
            f"Export Timestamp: {exported_at}\n"
            f"Retell Agent ID: {self._settings.retell_agent_id or 'not_configured'}\n"
            f"Prompt Source: {prompt_source}\n"
            f"Prompt SHA-256: {prompt_hash}\n"
            "-->\n\n"
        )
        target = self._prompts_dir / "Aangan_LAP_System_Prompt.md"
        atomic_write_text(target, header + prompt_body)

        manifest = self.write_manifest(
            prompt_export_status="COMPLETED",
            prompt_hash=prompt_hash,
            last_export_timestamp=exported_at,
        )
        return {
            "prompt_file": str(target),
            "prompt_version": self._settings.prompt_version,
            "prompt_hash": prompt_hash,
            "prompt_source": prompt_source,
            "exported_at": exported_at,
            "manifest_path": str(self._manifest_path),
            "missing_deliverables": manifest["missing_deliverables"],
        }

    def build_manifest(
        self,
        *,
        prompt_export_status: str | None = None,
        prompt_hash: str | None = None,
        last_export_timestamp: str | None = None,
    ) -> dict[str, Any]:
        """Build the submission manifest tracking all 8 scenarios and prompt export."""
        existing_manifest: dict[str, Any] = {}
        if self._manifest_path.exists():
            try:
                existing_manifest = json.loads(
                    self._manifest_path.read_text(encoding="utf-8")
                )
            except (OSError, ValueError):
                existing_manifest = {}

        exports = list(
            self._db.scalars(
                select(SubmissionExport).order_by(SubmissionExport.created_at.desc())
            )
        )
        latest_by_scenario: dict[str, SubmissionExport] = {}
        for row in exports:
            if row.scenario_id not in latest_by_scenario:
                latest_by_scenario[row.scenario_id] = row

        scenario_entries: list[dict[str, Any]] = []
        missing_deliverables: list[str] = []

        for sc in list_scenarios():
            row = latest_by_scenario.get(sc.scenario_id)
            if row is None:
                scenario_entries.append(
                    {
                        "scenario_id": sc.scenario_id,
                        "expected_outcome": sc.expected_outcome,
                        "actual_outcome": None,
                        "retell_call_id": None,
                        "recording_filename": sc.primary_recording_filename,
                        "transcript_filename": sc.primary_transcript_filename,
                        "call_language": sc.default_language,
                        "call_completion_status": "NOT_RUN",
                        "recording_export_status": "PENDING",
                        "transcript_export_status": "PENDING",
                        "test_notes": sc.reason,
                    }
                )
                missing_deliverables.append(f"01_Call_Recordings/{sc.primary_recording_filename}")
                missing_deliverables.append(f"02_Transcripts/{sc.primary_transcript_filename}")
            else:
                rec_name = row.recording_filename or sc.primary_recording_filename
                txt_name = row.transcript_filename or sc.primary_transcript_filename
                scenario_entries.append(
                    {
                        "scenario_id": sc.scenario_id,
                        "expected_outcome": sc.expected_outcome,
                        "actual_outcome": row.actual_outcome,
                        "retell_call_id": row.retell_call_id,
                        "recording_filename": rec_name,
                        "transcript_filename": txt_name,
                        "call_language": row.call_language,
                        "call_completion_status": row.call_completion_status,
                        "recording_export_status": row.recording_export_status,
                        "transcript_export_status": row.transcript_export_status,
                        "test_notes": row.last_error or sc.reason,
                    }
                )
                if row.recording_export_status != "COMPLETED":
                    missing_deliverables.append(f"01_Call_Recordings/{rec_name}")
                if row.transcript_export_status != "COMPLETED":
                    missing_deliverables.append(f"02_Transcripts/{txt_name}")

        prompt_file = self._prompts_dir / "Aangan_LAP_System_Prompt.md"
        resolved_prompt_status = prompt_export_status or (
            "COMPLETED"
            if prompt_file.exists()
            else existing_manifest.get("prompt_export_status", "PENDING")
        )
        if resolved_prompt_status != "COMPLETED":
            missing_deliverables.append("03_Prompts/Aangan_LAP_System_Prompt.md")

        return {
            "submission_name": "Aangan_Capital_LAP_Submission",
            "prompt_export_status": resolved_prompt_status,
            "prompt_hash": prompt_hash or existing_manifest.get("prompt_hash"),
            "last_export_timestamp": last_export_timestamp
            or datetime.now(UTC).isoformat(),
            "missing_deliverables": missing_deliverables,
            "scenarios": scenario_entries,
        }

    def write_manifest(
        self,
        *,
        prompt_export_status: str | None = None,
        prompt_hash: str | None = None,
        last_export_timestamp: str | None = None,
    ) -> dict[str, Any]:
        """Persist submission_manifest.json atomically."""
        self.ensure_directories()
        manifest = self.build_manifest(
            prompt_export_status=prompt_export_status,
            prompt_hash=prompt_hash,
            last_export_timestamp=last_export_timestamp,
        )
        atomic_write_text(self._manifest_path, json.dumps(manifest, indent=2))
        return manifest

    @staticmethod
    def _derive_actual_outcome(conversation: Conversation, eligibility: Any) -> str:
        if eligibility is None:
            return conversation.status.value
        meta = dict(conversation.state_metadata or {})
        if meta.get("awaiting_loan_cap_confirmation"):
            return "QUALIFICATION_LIMIT_OFFER"
        return eligibility.eligibility_status.value
