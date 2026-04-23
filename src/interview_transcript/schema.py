from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(eq=True)
class Segment:
    speaker: str
    start_ms: int
    end_ms: int
    text: str
    confidence: float | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "speaker": self.speaker,
            "start_ms": self.start_ms,
            "end_ms": self.end_ms,
            "text": self.text,
            "confidence": self.confidence,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, object]) -> "Segment":
        return cls(
            speaker=str(payload["speaker"]),
            start_ms=int(payload["start_ms"]),
            end_ms=int(payload["end_ms"]),
            text=str(payload["text"]),
            confidence=(
                float(payload["confidence"])
                if payload.get("confidence") is not None
                else None
            ),
        )


@dataclass(eq=True)
class TranscriptDocument:
    source_file: str
    language: str
    engine: str
    diarization_mode: str
    warnings: list[str] = field(default_factory=list)
    segments: list[Segment] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return {
            "source_file": self.source_file,
            "language": self.language,
            "engine": self.engine,
            "diarization_mode": self.diarization_mode,
            "warnings": list(self.warnings),
            "segments": [segment.to_dict() for segment in self.segments],
        }

    @classmethod
    def from_dict(cls, payload: dict[str, object]) -> "TranscriptDocument":
        return cls(
            source_file=str(payload["source_file"]),
            language=str(payload["language"]),
            engine=str(payload["engine"]),
            diarization_mode=str(payload["diarization_mode"]),
            warnings=[str(item) for item in payload.get("warnings", [])],
            segments=[
                Segment.from_dict(item)
                for item in payload.get("segments", [])
            ],
        )
