from __future__ import annotations

import argparse
import os
from pathlib import Path

from interview_transcript.backends.whispercpp import WhisperCppBackend
from interview_transcript.orchestrator import OrchestratorOptions, run_orchestrator
from interview_transcript.runtime import build_remote_backend_from_env


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--remote-file-url")
    parser.add_argument("--prefer-remote", action="store_true")
    parser.add_argument("--local-only", action="store_true")
    parser.add_argument("--no-ab", action="store_true")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    local_backend = WhisperCppBackend(model_path=args.model)
    environ = dict(os.environ)
    if args.remote_file_url:
        environ["INTERVIEW_TRANSCRIPT_REMOTE_FILE_URL"] = args.remote_file_url
    remote_backend = build_remote_backend_from_env(environ)

    run_orchestrator(
        options=OrchestratorOptions(
            input_path=Path(args.input),
            prefer_remote=args.prefer_remote,
            local_only=args.local_only,
            require_ab=not args.no_ab,
        ),
        local_backend=local_backend,
        remote_backend=remote_backend,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
