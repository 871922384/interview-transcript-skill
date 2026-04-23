from __future__ import annotations

import json

from interview_transcript.schema import TranscriptDocument


def format_timestamp(ms: int) -> str:
    total_seconds = ms // 1000
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    seconds = total_seconds % 60
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def render_json(doc: TranscriptDocument) -> str:
    return json.dumps(doc.to_dict(), ensure_ascii=False, indent=2)


def render_markdown(doc: TranscriptDocument, generated_at: str) -> str:
    lines = [
        "# Transcript",
        "",
        f"Source: {doc.source_file}",
        f"Engine: {doc.engine}",
        f"Language: {doc.language}",
        f"Diarization: {'A/B' if doc.diarization_mode == 'ab' else doc.diarization_mode}",
        f"Generated At: {generated_at}",
        "",
    ]

    if doc.warnings:
        lines.extend(["## Warnings", ""])
        lines.extend([f"- {warning}" for warning in doc.warnings])
        lines.append("")

    lines.extend(["## Transcript", ""])

    for segment in doc.segments:
        lines.append(f"[{format_timestamp(segment.start_ms)}] {segment.speaker}:")
        lines.append(segment.text)
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"
