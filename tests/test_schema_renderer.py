from interview_transcript.renderer import render_markdown
from interview_transcript.schema import Segment, TranscriptDocument


def test_transcript_round_trip_dict() -> None:
    doc = TranscriptDocument(
        source_file="/tmp/interview.m4a",
        language="zh",
        engine="whisper.cpp",
        diarization_mode="ab",
        warnings=["heavy overlap detected"],
        segments=[
            Segment(
                speaker="Speaker A",
                start_ms=2000,
                end_ms=8000,
                text="你好，今天主要想聊一下你最近使用这个产品的体验。",
            )
        ],
    )

    rebuilt = TranscriptDocument.from_dict(doc.to_dict())

    assert rebuilt == doc


def test_render_markdown_layout() -> None:
    doc = TranscriptDocument(
        source_file="/tmp/interview.m4a",
        language="zh",
        engine="whisper.cpp",
        diarization_mode="ab",
        warnings=["heavy overlap detected"],
        segments=[
            Segment(
                speaker="Speaker A",
                start_ms=2000,
                end_ms=8000,
                text="你好，今天主要想聊一下你最近使用这个产品的体验。",
            ),
            Segment(
                speaker="Speaker B",
                start_ms=8000,
                end_ms=12000,
                text="我觉得最麻烦的是第一次上手的时候不知道入口在哪。",
            ),
        ],
    )

    rendered = render_markdown(doc, generated_at="2026-04-23 11:20")

    assert "# Transcript" in rendered
    assert "Source: /tmp/interview.m4a" in rendered
    assert "Diarization: A/B" in rendered
    assert "[00:00:02] Speaker A:" in rendered
    assert "[00:00:08] Speaker B:" in rendered
    assert "## Warnings" in rendered
