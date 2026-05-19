from pathlib import Path
import json

from interview_transcript.archive import (
    ArchiveOptions,
    build_archive_dir,
    render_archive_index,
    render_insights_json,
    render_readme,
    render_summary_markdown,
    safe_chinese_slug,
)
from interview_transcript.schema import Segment, TranscriptDocument


def _doc() -> TranscriptDocument:
    return TranscriptDocument(
        source_file="/tmp/2026年05月19日 10点56分.m4a",
        language="zh",
        engine="tencent-asr",
        diarization_mode="ab",
        warnings=[],
        segments=[
            Segment(
                speaker="Speaker A",
                start_ms=0,
                end_ms=2000,
                text="我真的不知道这个病人该什么时候预约。",
            ),
            Segment(
                speaker="Speaker B",
                start_ms=2000,
                end_ms=5000,
                text="可以做复诊提醒和回访任务列表。",
            ),
        ],
    )


def test_safe_chinese_slug_keeps_readable_title() -> None:
    assert safe_chinese_slug("口腔软件 产品调研 / 复诊预约?") == "口腔软件-产品调研-复诊预约"


def test_build_archive_dir_uses_interview_root_title_and_date(tmp_path: Path) -> None:
    archive_dir = build_archive_dir(
        root=tmp_path,
        title="口腔软件产品调研",
        generated_at="2026-05-19 14:40",
    )

    assert archive_dir == tmp_path / "口腔软件产品调研-2026-05-19"


def test_archive_renderers_are_agent_friendly_json_and_markdown(tmp_path: Path) -> None:
    doc = _doc()
    options = ArchiveOptions(
        title="口腔软件产品调研",
        archive_dir=tmp_path / "口腔软件产品调研-2026-05-19",
        generated_at="2026-05-19 14:40",
        source_files=[Path(doc.source_file)],
        quality="B",
    )

    index = json.loads(render_archive_index(options, [doc]))
    insights = json.loads(render_insights_json(options, [doc]))
    readme = render_readme(options, [doc])
    summary = render_summary_markdown(options, [doc])

    assert index["title"] == "口腔软件产品调研"
    assert index["recommended_files"]["transcript_json"].endswith("transcript.json")
    assert insights["source_type"] == "interview_audio"
    assert insights["topics"][0]["evidence"][0]["timestamp"] == "00:00:00"
    assert "复诊提醒" in insights["topics"][0]["feature_ideas"]
    assert "# 口腔软件产品调研" in readme
    assert "质量等级：B" in readme
    assert "## 主题要点" in summary
