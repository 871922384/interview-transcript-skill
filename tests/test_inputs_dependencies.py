from pathlib import Path

from interview_transcript.dependencies import probe_dependencies
from interview_transcript.inputs import resolve_audio_inputs, resolve_output_paths


def test_resolve_single_file(tmp_path: Path) -> None:
    source = tmp_path / "sample.m4a"
    source.write_text("x", encoding="utf-8")

    resolved = resolve_audio_inputs(source)

    assert resolved == [source]


def test_resolve_directory_filters_supported_audio(tmp_path: Path) -> None:
    (tmp_path / "a.m4a").write_text("x", encoding="utf-8")
    (tmp_path / "b.wav").write_text("x", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("x", encoding="utf-8")

    resolved = resolve_audio_inputs(tmp_path)

    assert [path.name for path in resolved] == ["a.m4a", "b.wav"]


def test_resolve_output_paths_for_single_file(tmp_path: Path) -> None:
    source = tmp_path / "sample.m4a"
    source.write_text("x", encoding="utf-8")

    json_path, md_path = resolve_output_paths(source, batch_mode=False)

    assert json_path.name == "sample.transcript.json"
    assert md_path.name == "sample.transcript.md"


def test_resolve_output_paths_with_explicit_output_dir(tmp_path: Path) -> None:
    source = tmp_path / "sample.m4a"
    source.write_text("x", encoding="utf-8")
    output_dir = tmp_path / "transcripts"

    json_path, md_path = resolve_output_paths(
        source,
        batch_mode=False,
        output_dir=output_dir,
    )

    assert json_path == output_dir / "sample.transcript.json"
    assert md_path == output_dir / "sample.transcript.md"
    assert output_dir.exists()


def test_probe_dependencies_reads_binary_presence(monkeypatch) -> None:
    monkeypatch.setattr(
        "interview_transcript.dependencies.shutil.which",
        lambda name: f"/usr/local/bin/{name}" if name in {"whisper-cli", "ffmpeg"} else None,
    )

    status = probe_dependencies()

    assert status.whisper_cli == "/usr/local/bin/whisper-cli"
    assert status.ffmpeg == "/usr/local/bin/ffmpeg"
    assert status.missing == []
