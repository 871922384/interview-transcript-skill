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


def test_orchestrator_writes_to_explicit_output_dir(tmp_path: Path) -> None:
    source = tmp_path / "sample.m4a"
    source.write_text("x", encoding="utf-8")
    output_dir = tmp_path / "访谈素材"

    local = TranscriptDocument(
        source_file=str(source),
        language="zh",
        engine="whisper.cpp",
        diarization_mode="ab",
        warnings=[],
        segments=[Segment(speaker="Speaker A", start_ms=0, end_ms=1000, text="你好")],
    )

    results = run_orchestrator(
        options=OrchestratorOptions(
            input_path=source,
            prefer_remote=False,
            local_only=True,
            require_ab=True,
            output_dir=output_dir,
        ),
        local_backend=StaticBackend(local),
        remote_backend=None,
        generated_at="2026-04-23 11:20",
    )

    assert results[0].json_path == output_dir / "sample.transcript.json"
    assert results[0].markdown_path == output_dir / "sample.transcript.md"
    assert results[0].json_path.exists()


def test_orchestrator_writes_standard_archive_outputs(tmp_path: Path) -> None:
    source = tmp_path / "sample.m4a"
    source.write_text("x", encoding="utf-8")
    output_dir = tmp_path / "口腔软件产品调研-2026-05-19"

    remote = TranscriptDocument(
        source_file=str(source),
        language="zh",
        engine="tencent-asr",
        diarization_mode="ab",
        warnings=[],
        segments=[
            Segment(speaker="Speaker A", start_ms=0, end_ms=1000, text="复诊预约很麻烦"),
            Segment(speaker="Speaker B", start_ms=1000, end_ms=2000, text="可以做回访提醒"),
        ],
    )

    results = run_orchestrator(
        options=OrchestratorOptions(
            input_path=source,
            prefer_remote=True,
            local_only=False,
            require_ab=True,
            output_dir=output_dir,
            archive_title="口腔软件产品调研",
            archive_mode=True,
        ),
        local_backend=StaticBackend(remote),
        remote_backend=StaticBackend(remote),
        generated_at="2026-05-19 14:40",
    )

    assert results[0].json_path == output_dir / "transcript.json"
    assert results[0].markdown_path == output_dir / "transcript.md"
    assert (output_dir / "README.md").exists()
    assert (output_dir / "summary.md").exists()
    assert (output_dir / "insights.json").exists()
    assert (output_dir / "archive.index.json").exists()


def test_archive_mode_combines_directory_sources_into_standard_transcript(tmp_path: Path) -> None:
    source_dir = tmp_path / "inputs"
    source_dir.mkdir()
    first = source_dir / "a.m4a"
    second = source_dir / "b.m4a"
    first.write_text("a", encoding="utf-8")
    second.write_text("b", encoding="utf-8")
    output_dir = tmp_path / "产品访谈-2026-05-19"

    class EchoBackend:
        def transcribe(self, source: Path) -> TranscriptDocument:
            return TranscriptDocument(
                source_file=str(source),
                language="zh",
                engine="tencent-asr",
                diarization_mode="ab",
                warnings=[],
                segments=[
                    Segment(
                        speaker="Speaker A",
                        start_ms=0,
                        end_ms=1000,
                        text=f"{source.stem} 内容",
                    )
                ],
            )

    run_orchestrator(
        options=OrchestratorOptions(
            input_path=source_dir,
            prefer_remote=True,
            local_only=False,
            require_ab=True,
            output_dir=output_dir,
            archive_title="产品访谈",
            archive_mode=True,
        ),
        local_backend=EchoBackend(),
        remote_backend=EchoBackend(),
        generated_at="2026-05-19 14:40",
    )

    combined_markdown = (output_dir / "transcript.md").read_text(encoding="utf-8")
    combined_json = (output_dir / "transcript.json").read_text(encoding="utf-8")

    assert "# Transcript" in combined_markdown
    assert "a 内容" in combined_markdown
    assert "b 内容" in combined_markdown
    assert '"documents"' in combined_json
