from __future__ import annotations

import json
from pathlib import Path
import subprocess

from interview_transcript.schema import TranscriptDocument


class RemoteCommandBackend:
    def __init__(self, command: list[str]) -> None:
        if not command:
            raise ValueError("Remote command backend requires a command")
        self.command = command

    def transcribe(self, source: Path) -> TranscriptDocument:
        result = subprocess.run(
            [*self.command, str(source)],
            check=True,
            capture_output=True,
            text=True,
        )
        payload = json.loads(result.stdout)
        return TranscriptDocument.from_dict(payload)
