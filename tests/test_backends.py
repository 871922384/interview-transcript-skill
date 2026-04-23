import json
from pathlib import Path
import subprocess

from interview_transcript.backends.remote_command import RemoteCommandBackend
from interview_transcript.backends.whispercpp import WhisperCppBackend


def test_whisper_backend_normalizes_segments_from_json(
    monkeypatch, tmp_path: Path
) -> None:
    audio = tmp_path / "sample.m4a"
    audio.write_text("x", encoding="utf-8")
    fixture = Path(__file__).parent / "fixtures" / "whisper_output.json"
    calls: list[list[str]] = []

    def fake_run(*args, **kwargs):
        command = args[0]
        calls.append(command)
        if "-of" in command:
            output_stem = Path(command[command.index("-of") + 1])
            output_stem.with_suffix(".json").write_text(
                fixture.read_text(encoding="utf-8"),
                encoding="utf-8",
            )
        return None

    monkeypatch.setattr(
        "interview_transcript.backends.whispercpp.subprocess.run",
        fake_run,
    )

    backend = WhisperCppBackend(model_path="/tmp/ggml-base.bin")
    document = backend.transcribe(audio)

    assert document.engine == "whisper.cpp"
    assert [segment.speaker for segment in document.segments] == ["Speaker A", "Speaker B"]
    whisper_commands = [command for command in calls if command[0] == "whisper-cli"]
    assert whisper_commands
    assert "-oj" in whisper_commands[0]
    assert "-ojf" not in whisper_commands[0]


def test_remote_backend_reads_normalized_json_from_stdout(
    monkeypatch, tmp_path: Path
) -> None:
    audio = tmp_path / "sample.m4a"
    audio.write_text("x", encoding="utf-8")
    payload = {
        "source_file": str(audio),
        "language": "zh",
        "engine": "remote-command",
        "diarization_mode": "ab",
        "warnings": [],
        "segments": [
            {
                "speaker": "Speaker A",
                "start_ms": 0,
                "end_ms": 1000,
                "text": "你好",
                "confidence": None,
            }
        ],
    }

    class Result:
        stdout = json.dumps(payload, ensure_ascii=False)

    monkeypatch.setattr(
        "interview_transcript.backends.remote_command.subprocess.run",
        lambda *args, **kwargs: Result(),
    )

    backend = RemoteCommandBackend(command=["/tmp/fallback-transcriber"])
    document = backend.transcribe(audio)

    assert document.engine == "remote-command"
    assert document.segments[0].speaker == "Speaker A"


def test_whisper_backend_retries_without_gpu_on_metal_failure(
    monkeypatch, tmp_path: Path
) -> None:
    audio = tmp_path / "sample.m4a"
    audio.write_text("x", encoding="utf-8")
    fixture = Path(__file__).parent / "fixtures" / "whisper_output.json"
    calls: list[list[str]] = []

    def fake_run(command, **kwargs):
        calls.append(command)
        if command[0] == "ffmpeg":
            return None
        if "-ng" not in command:
            raise subprocess.CalledProcessError(
                returncode=-11,
                cmd=command,
                stderr="ggml_backend_metal_buffer_type_alloc_buffer: error: failed to allocate buffer",
            )

        output_stem = Path(command[command.index("-of") + 1])
        output_stem.with_suffix(".json").write_text(
            fixture.read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        return None

    monkeypatch.setattr(
        "interview_transcript.backends.whispercpp.subprocess.run",
        fake_run,
    )

    backend = WhisperCppBackend(model_path="/tmp/ggml-base.bin")
    document = backend.transcribe(audio)

    assert document.engine == "whisper.cpp"
    assert any("-ng" in command for command in calls)
