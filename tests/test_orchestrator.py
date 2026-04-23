from pathlib import Path

from interview_transcript.orchestrator import OrchestratorOptions, run_orchestrator
from interview_transcript.schema import Segment, TranscriptDocument


class StaticBackend:
    def __init__(self, document: TranscriptDocument) -> None:
        self.document = document

    def transcribe(self, source: Path) -> TranscriptDocument:
        return self.document


def test_orchestrator_falls_back_when_local_is_ambiguous(tmp_path: Path) -> None:
    source = tmp_path / "sample.m4a"
    source.write_text("x", encoding="utf-8")

    local = TranscriptDocument(
        source_file=str(source),
        language="zh",
        engine="whisper.cpp",
        diarization_mode="ab",
        warnings=["ambiguous_diarization"],
        segments=[Segment(speaker="Speaker A", start_ms=0, end_ms=1000, text="你好")],
    )
    remote = TranscriptDocument(
        source_file=str(source),
        language="zh",
        engine="remote-command",
        diarization_mode="ab",
        warnings=[],
        segments=[
            Segment(speaker="Speaker A", start_ms=0, end_ms=1000, text="你好"),
            Segment(speaker="Speaker B", start_ms=1000, end_ms=2000, text="你好"),
        ],
    )

    results = run_orchestrator(
        options=OrchestratorOptions(
            input_path=source,
            prefer_remote=False,
            local_only=False,
            require_ab=True,
        ),
        local_backend=StaticBackend(local),
        remote_backend=StaticBackend(remote),
        generated_at="2026-04-23 11:20",
    )

    assert results[0].document.engine == "remote-command"
    assert results[0].markdown_path.exists()
    assert "Speaker B" in results[0].markdown_path.read_text(encoding="utf-8")


def test_orchestrator_stops_without_remote_when_local_only(tmp_path: Path) -> None:
    source = tmp_path / "sample.m4a"
    source.write_text("x", encoding="utf-8")

    local = TranscriptDocument(
        source_file=str(source),
        language="zh",
        engine="whisper.cpp",
        diarization_mode="ab",
        warnings=["ambiguous_diarization"],
        segments=[Segment(speaker="Speaker A", start_ms=0, end_ms=1000, text="你好")],
    )

    results = run_orchestrator(
        options=OrchestratorOptions(
            input_path=source,
            prefer_remote=False,
            local_only=True,
            require_ab=True,
        ),
        local_backend=StaticBackend(local),
        remote_backend=None,
        generated_at="2026-04-23 11:20",
    )

    assert results[0].document.engine == "whisper.cpp"
    assert "ambiguous_diarization" in results[0].document.warnings
