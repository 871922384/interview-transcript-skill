from __future__ import annotations

from pathlib import Path

SUPPORTED_AUDIO_EXTENSIONS = {".m4a", ".mp3", ".wav", ".aac", ".mp4"}


def resolve_audio_inputs(path: Path) -> list[Path]:
    if not path.exists():
        raise FileNotFoundError(f"Input path does not exist: {path}")

    if path.is_file():
        if path.suffix.lower() not in SUPPORTED_AUDIO_EXTENSIONS:
            raise ValueError(f"Unsupported audio file: {path}")
        return [path]

    resolved = sorted(
        item
        for item in path.iterdir()
        if item.is_file() and item.suffix.lower() in SUPPORTED_AUDIO_EXTENSIONS
    )

    if not resolved:
        raise ValueError(f"No supported audio files found in: {path}")

    return resolved


def resolve_output_paths(
    source: Path,
    batch_mode: bool,
    output_dir: Path | None = None,
) -> tuple[Path, Path]:
    if output_dir is not None:
        output_dir.mkdir(parents=True, exist_ok=True)
        stem = output_dir / source.stem
    elif batch_mode:
        output_dir = source.parent / "transcripts"
        output_dir.mkdir(exist_ok=True)
        stem = output_dir / source.stem
    else:
        stem = source.with_suffix("")

    return stem.with_name(f"{stem.name}.transcript.json"), stem.with_name(
        f"{stem.name}.transcript.md"
    )
