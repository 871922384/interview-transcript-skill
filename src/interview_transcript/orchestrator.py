from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from interview_transcript.inputs import resolve_audio_inputs, resolve_output_paths
from interview_transcript.renderer import render_json, render_markdown
from interview_transcript.schema import TranscriptDocument


@dataclass
class OrchestratorOptions:
    input_path: Path
    prefer_remote: bool
    local_only: bool
    require_ab: bool


@dataclass
class OrchestratorResult:
    document: TranscriptDocument
    json_path: Path
    markdown_path: Path


def _needs_fallback(document: TranscriptDocument, require_ab: bool) -> bool:
    if not require_ab:
        return False
    if "ambiguous_diarization" in document.warnings:
        return True
    speakers = {segment.speaker for segment in document.segments}
    return len(speakers) < 2


def _write_outputs(
    document: TranscriptDocument,
    source: Path,
    batch_mode: bool,
    generated_at: str,
) -> OrchestratorResult:
    json_path, markdown_path = resolve_output_paths(source, batch_mode=batch_mode)
    json_path.write_text(render_json(document), encoding="utf-8")
    markdown_path.write_text(
        render_markdown(document, generated_at=generated_at),
        encoding="utf-8",
    )
    return OrchestratorResult(
        document=document,
        json_path=json_path,
        markdown_path=markdown_path,
    )


def run_orchestrator(
    options: OrchestratorOptions,
    local_backend: Any,
    remote_backend: Any,
    generated_at: str | None = None,
) -> list[OrchestratorResult]:
    generated_at = generated_at or datetime.now().strftime("%Y-%m-%d %H:%M")
    sources = resolve_audio_inputs(options.input_path)
    batch_mode = options.input_path.is_dir()
    results: list[OrchestratorResult] = []

    for source in sources:
        if options.prefer_remote and remote_backend is not None:
            document = remote_backend.transcribe(source)
        else:
            document = local_backend.transcribe(source)
            if (
                not options.local_only
                and remote_backend is not None
                and _needs_fallback(document, require_ab=options.require_ab)
            ):
                document = remote_backend.transcribe(source)

        results.append(
            _write_outputs(
                document=document,
                source=source,
                batch_mode=batch_mode,
                generated_at=generated_at,
            )
        )

    return results
