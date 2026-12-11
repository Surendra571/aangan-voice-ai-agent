"""Audio validation, genuine FFmpeg conversion, and atomic file write utilities."""

import os
import shutil
import subprocess
from pathlib import Path
from uuid import uuid4

from app.core.exceptions import ExternalIntegrationError


def validate_mp3_bytes(data: bytes) -> bool:
    """Return True if bytes start with a genuine ID3 tag or MPEG audio frame sync."""
    if len(data) < 4:
        return False
    if data[:3] == b"ID3":
        return True
    # MPEG-1/2/2.5 Layer III frame sync: 11 set bits (0xFF followed by 0xE0 mask)
    return data[0] == 0xFF and (data[1] & 0xE0) == 0xE0


def detect_audio_format(
    url: str,
    content_type: str | None,
    data: bytes,
) -> str:
    """Detect audio container/codec from magic bytes, content-type, or URL."""
    if validate_mp3_bytes(data):
        return "mp3"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return "wav"
    if len(data) >= 4 and data[:4] == b"OggS":
        return "ogg"

    ct = (content_type or "").lower()
    if "mpeg" in ct or "mp3" in ct:
        return "mp3"
    if "wav" in ct:
        return "wav"

    lower_url = url.lower().split("?", 1)[0]
    if lower_url.endswith(".wav"):
        return "wav"
    if lower_url.endswith(".mp3"):
        return "mp3"
    return "unknown"


def convert_to_mp3_ffmpeg(input_path: Path, output_path: Path) -> None:
    """Convert non-MP3 audio to MP3 using FFmpeg (never renames formats)."""
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise ExternalIntegrationError(
            "FFmpeg is required to convert non-MP3 recording audio to MP3."
        )
    proc = subprocess.run(
        [
            ffmpeg_bin,
            "-y",
            "-i",
            str(input_path),
            "-vn",
            "-ar",
            "44100",
            "-ac",
            "1",
            "-b:a",
            "128k",
            str(output_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0 or not output_path.exists():
        raise ExternalIntegrationError(
            f"FFmpeg conversion failed with exit code {proc.returncode}."
        )


def resolve_versioned_path(directory: Path, stem: str, extension: str) -> Path:
    """Return primary filename if unused, or a versioned _vN filename to prevent overwrites."""
    ext = extension if extension.startswith(".") else f".{extension}"
    primary = directory / f"{stem}{ext}"
    if not primary.exists():
        return primary
    version = 2
    while True:
        candidate = directory / f"{stem}_v{version}{ext}"
        if not candidate.exists():
            return candidate
        version += 1


def atomic_write_bytes(target_path: Path, data: bytes) -> None:
    """Write bytes to a temporary file in the same directory and rename atomically."""
    target_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target_path.parent / f".tmp.{uuid4().hex}.{target_path.name}"
    try:
        with open(tmp_path, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, target_path)
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)


def atomic_write_text(target_path: Path, content: str) -> None:
    """Write UTF-8 text to a temporary file and rename atomically."""
    atomic_write_bytes(target_path, content.encode("utf-8"))
