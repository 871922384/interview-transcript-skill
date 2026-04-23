from __future__ import annotations

import json
from pathlib import Path
import subprocess
import tempfile

from interview_transcript.schema import Segment, TranscriptDocument


class WhisperCppBackend:
    def __init__(
        self,
        model_path: str,
        whisper_cli: str = "whisper-cli",
        ffmpeg: str = "ffmpeg",
    ) -> None:
        self.model_path = model_path
        self.whisper_cli = whisper_cli
        self.ffmpeg = ffmpeg

    def transcribe(self, source: Path) -> TranscriptDocument:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            wav_path = temp_path / f"{source.stem}.wav"
            output_stem = temp_path / source.stem

            subprocess.run(
                [
                    self.ffmpeg,
                    "-y",
                    "-i",
                    str(source),
                    "-ar",
                    "16000",
                    "-ac",
                    "1",
                    str(wav_path),
                ],
                check=True,
                capture_output=True,
                text=True,
            )

            subprocess.run(
                [
                    self.whisper_cli,
                    "-m",
                    self.model_path,
                    "-f",
                    str(wav_path),
                    "-l",
                    "zh",
                    "-ojf",
                    "-of",
                    str(output_stem),
                ],
                check=True,
                capture_output=True,
                text=True,
            )

            payload = json.loads(
                output_stem.with_suffix(".json").read_text(encoding="utf-8")
            )
            segments: list[Segment] = []
            current_speaker = "Speaker A"

            for item in payload.get("transcription", []):
                offsets = item["offsets"]
                text = str(item["text"]).strip()
                segments.append(
                    Segment(
                        speaker=current_speaker,
                        start_ms=int(offsets["from"]),
                        end_ms=int(offsets["to"]),
                        text=text,
                    )
                )
                if item.get("speaker_turn_next"):
                    current_speaker = (
                        "Speaker B" if current_speaker == "Speaker A" else "Speaker A"
                    )

            warnings = []
            speakers = {segment.speaker for segment in segments}
            if len(speakers) < 2:
                warnings.append("ambiguous_diarization")

            return TranscriptDocument(
                source_file=str(source),
                language="zh",
                engine="whisper.cpp",
                diarization_mode="ab",
                warnings=warnings,
                segments=segments,
            )
