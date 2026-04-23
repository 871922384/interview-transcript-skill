from __future__ import annotations

from pathlib import Path
from typing import Protocol

from interview_transcript.schema import TranscriptDocument


class TranscriptBackend(Protocol):
    def transcribe(self, source: Path) -> TranscriptDocument:
        ...
