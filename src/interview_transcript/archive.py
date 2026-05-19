from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import json
import re

from interview_transcript.renderer import format_timestamp
from interview_transcript.schema import TranscriptDocument


@dataclass
class ArchiveOptions:
    title: str
    archive_dir: Path
    generated_at: str
    source_files: list[Path]
    quality: str = "B"


def safe_chinese_slug(value: str) -> str:
    slug = re.sub(r"[^\w\u4e00-\u9fff]+", "-", value, flags=re.UNICODE)
    slug = re.sub(r"-+", "-", slug).strip("-_")
    return slug or "访谈资料"


def date_from_generated_at(generated_at: str) -> str:
    return generated_at.split(" ", 1)[0]


def build_archive_dir(root: Path, title: str, generated_at: str) -> Path:
    return root / f"{safe_chinese_slug(title)}-{date_from_generated_at(generated_at)}"


def infer_quality(documents: list[TranscriptDocument]) -> str:
    if any(document.engine == "whisper.cpp" for document in documents):
        return "C"
    if any(document.warnings for document in documents):
        return "B"
    return "B"


def first_evidence(document: TranscriptDocument) -> dict[str, object] | None:
    for segment in document.segments:
        text = segment.text.strip()
        if text:
            return {
                "timestamp": format_timestamp(segment.start_ms),
                "speaker": segment.speaker,
                "quote": text,
            }
    return None


def _topic_from_documents(documents: list[TranscriptDocument]) -> dict[str, object]:
    evidence = []
    for document in documents:
        item = first_evidence(document)
        if item is not None:
            evidence.append(item)

    joined = "\n".join(
        segment.text
        for document in documents
        for segment in document.segments
        if segment.text.strip()
    )
    feature_ideas = []
    for keyword in ["复诊提醒", "回访任务列表", "预约管理", "影像资料管理", "一键生成PPT", "耗材管理"]:
        if keyword[:2] in joined or keyword in joined:
            feature_ideas.append(keyword)
    if not feature_ideas:
        feature_ideas = ["待人工提炼"]

    return {
        "name": "访谈主题",
        "summary": "根据逐字稿提取的轻量主题摘要，需结合 transcript 人工复核。",
        "evidence": evidence[:3],
        "problems": ["待基于逐字稿确认"],
        "feature_ideas": feature_ideas,
        "follow_up_questions": ["哪些内容应进入下一轮产品需求验证？"],
    }


def render_insights_json(options: ArchiveOptions, documents: list[TranscriptDocument]) -> str:
    payload = {
        "title": options.title,
        "date": date_from_generated_at(options.generated_at),
        "domain": options.title,
        "source_type": "interview_audio",
        "quality": options.quality,
        "topics": [_topic_from_documents(documents)],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def render_archive_index(options: ArchiveOptions, documents: list[TranscriptDocument]) -> str:
    payload = {
        "title": options.title,
        "archived_at": options.generated_at,
        "archive_dir": str(options.archive_dir),
        "recommended_files": {
            "readme": str(options.archive_dir / "README.md"),
            "transcript_markdown": str(options.archive_dir / "transcript.md"),
            "transcript_json": str(options.archive_dir / "transcript.json"),
            "summary": str(options.archive_dir / "summary.md"),
            "insights": str(options.archive_dir / "insights.json"),
        },
        "sources": [str(path) for path in options.source_files],
        "engines": sorted({document.engine for document in documents}),
        "quality": options.quality,
        "documents": [
            {
                "source_file": document.source_file,
                "engine": document.engine,
                "language": document.language,
                "warnings": list(document.warnings),
                "segments": len(document.segments),
            }
            for document in documents
        ],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def render_combined_transcript_json(documents: list[TranscriptDocument]) -> str:
    payload = {
        "documents": [document.to_dict() for document in documents],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def render_combined_transcript_markdown(
    options: ArchiveOptions,
    documents: list[TranscriptDocument],
) -> str:
    lines = [
        "# Transcript",
        "",
        f"Title: {options.title}",
        f"Generated At: {options.generated_at}",
        "",
    ]
    for index, document in enumerate(documents, start=1):
        lines.extend(
            [
                f"## Source {index}",
                "",
                f"Source: {document.source_file}",
                f"Engine: {document.engine}",
                f"Language: {document.language}",
                f"Diarization: {'A/B' if document.diarization_mode == 'ab' else document.diarization_mode}",
                "",
            ]
        )
        if document.warnings:
            lines.extend(["### Warnings", ""])
            lines.extend([f"- {warning}" for warning in document.warnings])
            lines.append("")
        lines.extend(["### Transcript", ""])
        for segment in document.segments:
            lines.append(f"[{format_timestamp(segment.start_ms)}] {segment.speaker}:")
            lines.append(segment.text)
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def render_readme(options: ArchiveOptions, documents: list[TranscriptDocument]) -> str:
    engines = "、".join(sorted({document.engine for document in documents}))
    sources = "\n".join(f"- `{path}`" for path in options.source_files)
    return (
        f"# {options.title}\n\n"
        f"归档时间：{options.generated_at}\n\n"
        "## 文件\n\n"
        "- `transcript.md`：逐字稿，给人阅读。\n"
        "- `transcript.json`：结构化逐字稿，给 Agent 消费。\n"
        "- `summary.md`：轻量主题整理。\n"
        "- `insights.json`：产品洞察候选，给 Agent 消费。\n"
        "- `archive.index.json`：归档索引。\n\n"
        "## 来源\n\n"
        f"{sources}\n\n"
        "## 处理说明\n\n"
        f"- 转写引擎：{engines}\n"
        f"- 质量等级：{options.quality}\n"
        "- 洞察文件为自动初筛结果，产品决策前需回看逐字稿和时间戳证据。\n"
    )


def render_summary_markdown(options: ArchiveOptions, documents: list[TranscriptDocument]) -> str:
    topic = _topic_from_documents(documents)
    evidence_lines = [
        f"- [{item['timestamp']}] {item['speaker']}：{item['quote']}"
        for item in topic["evidence"]
    ]
    feature_lines = [f"- {item}" for item in topic["feature_ideas"]]
    return (
        f"# {options.title}访谈整理\n\n"
        "## 主题要点\n\n"
        f"{topic['summary']}\n\n"
        "## 可能的产品机会\n\n"
        f"{chr(10).join(feature_lines)}\n\n"
        "## 原话证据\n\n"
        f"{chr(10).join(evidence_lines) if evidence_lines else '- 暂无'}\n"
    )
