from pathlib import Path

import scripts.run_transcribe as run_transcribe
from interview_transcript.schema import TranscriptDocument


def test_default_output_dir_is_interview_folder(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("INTERVIEW_TRANSCRIPT_GENERATED_AT", "2026-05-19 14:40")
    monkeypatch.delenv("INTERVIEW_TRANSCRIPT_OUTPUT_DIR", raising=False)

    output_dir = run_transcribe.default_archive_root({"HOME": str(tmp_path)})

    assert output_dir == tmp_path / "访谈素材"


def test_remote_backend_makes_prefer_remote_default() -> None:
    assert run_transcribe.should_prefer_remote(
        explicit_prefer_remote=False,
        local_only=False,
        remote_backend=object(),
    )
    assert not run_transcribe.should_prefer_remote(
        explicit_prefer_remote=False,
        local_only=True,
        remote_backend=object(),
    )


def test_main_defaults_to_archive_mode_and_remote_first(monkeypatch, tmp_path: Path) -> None:
    source = tmp_path / "访谈录音.m4a"
    source.write_text("x", encoding="utf-8")
    captured = {}

    class FakeLocalBackend:
        def __init__(self, model_path: str) -> None:
            self.model_path = model_path

    remote_backend = object()

    def fake_run_orchestrator(*, options, local_backend, remote_backend, generated_at):
        captured["options"] = options
        captured["generated_at"] = generated_at
        return [
            TranscriptDocument(
                source_file=str(source),
                language="zh",
                engine="tencent-asr",
                diarization_mode="ab",
                warnings=[],
                segments=[],
            )
        ]

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(run_transcribe, "WhisperCppBackend", FakeLocalBackend)
    monkeypatch.setattr(run_transcribe, "build_remote_backend_from_env", lambda environ: remote_backend)
    monkeypatch.setattr(run_transcribe, "run_orchestrator", fake_run_orchestrator)
    monkeypatch.setattr(
        "sys.argv",
        [
            "run_transcribe.py",
            "--input",
            str(source),
            "--model",
            "/tmp/ggml-base.bin",
            "--title",
            "口腔软件产品调研",
        ],
    )

    assert run_transcribe.main() == 0

    options = captured["options"]
    assert options.prefer_remote is True
    assert options.archive_mode is True
    assert options.archive_title == "口腔软件产品调研"
    assert options.output_dir == tmp_path / "访谈素材" / "口腔软件产品调研-2026-05-19"
