from __future__ import annotations

import argparse
from datetime import datetime
import os
from pathlib import Path

from interview_transcript.archive import build_archive_dir
from interview_transcript.backends.whispercpp import WhisperCppBackend
from interview_transcript.orchestrator import OrchestratorOptions, run_orchestrator
from interview_transcript.runtime import build_remote_backend_from_env


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--output-dir")
    parser.add_argument("--title")
    parser.add_argument("--remote-file-url")
    parser.add_argument("--prefer-remote", action="store_true")
    parser.add_argument("--local-only", action="store_true")
    parser.add_argument("--no-ab", action="store_true")
    parser.add_argument("--plain-output", action="store_true")
    return parser


def default_archive_root(environ: dict[str, str]) -> Path:
    configured = environ.get("INTERVIEW_TRANSCRIPT_OUTPUT_DIR")
    if configured:
        return Path(configured).expanduser()
    return Path(environ.get("HOME", "~")).expanduser() / "访谈素材"


def should_prefer_remote(
    *,
    explicit_prefer_remote: bool,
    local_only: bool,
    remote_backend,
) -> bool:
    return explicit_prefer_remote or (remote_backend is not None and not local_only)


def infer_title(input_path: Path, explicit_title: str | None) -> str:
    if explicit_title:
        return explicit_title
    if input_path.is_dir():
        return input_path.name
    return input_path.stem


def main() -> int:
    args = build_parser().parse_args()
    local_backend = WhisperCppBackend(model_path=args.model)
    environ = dict(os.environ)
    if args.remote_file_url:
        environ["INTERVIEW_TRANSCRIPT_REMOTE_FILE_URL"] = args.remote_file_url
    remote_backend = build_remote_backend_from_env(environ)
    input_path = Path(args.input)
    generated_at = environ.get("INTERVIEW_TRANSCRIPT_GENERATED_AT") or datetime.now().strftime(
        "%Y-%m-%d %H:%M"
    )
    title = infer_title(input_path, args.title)

    if args.output_dir:
        output_dir = Path(args.output_dir).expanduser()
    elif args.plain_output:
        output_dir = None
    else:
        output_dir = build_archive_dir(
            default_archive_root(environ),
            title=title,
            generated_at=generated_at,
        )

    run_orchestrator(
        options=OrchestratorOptions(
            input_path=input_path,
            prefer_remote=should_prefer_remote(
                explicit_prefer_remote=args.prefer_remote,
                local_only=args.local_only,
                remote_backend=remote_backend,
            ),
            local_only=args.local_only,
            require_ab=not args.no_ab,
            output_dir=output_dir,
            archive_title=title,
            archive_mode=not args.plain_output,
        ),
        local_backend=local_backend,
        remote_backend=remote_backend,
        generated_at=generated_at,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
