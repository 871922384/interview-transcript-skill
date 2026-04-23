from __future__ import annotations

from dataclasses import dataclass, field
import shutil


@dataclass
class DependencyStatus:
    whisper_cli: str | None
    ffmpeg: str | None
    missing: list[str] = field(default_factory=list)


def probe_dependencies() -> DependencyStatus:
    whisper_cli = shutil.which("whisper-cli")
    ffmpeg = shutil.which("ffmpeg")
    missing = []

    if whisper_cli is None:
        missing.append("whisper-cli")
    if ffmpeg is None:
        missing.append("ffmpeg")

    return DependencyStatus(
        whisper_cli=whisper_cli,
        ffmpeg=ffmpeg,
        missing=missing,
    )
