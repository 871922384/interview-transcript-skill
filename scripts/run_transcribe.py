from __future__ import annotations

import argparse
import os
from pathlib import Path

from interview_transcript.backends.remote_command import RemoteCommandBackend
from interview_transcript.backends.whispercpp import WhisperCppBackend
from interview_transcript.orchestrator import OrchestratorOptions, run_orchestrator


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--prefer-remote", action="store_true")
    parser.add_argument("--local-only", action="store_true")
    parser.add_argument("--no-ab", action="store_true")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    local_backend = WhisperCppBackend(model_path=args.model)

    remote_command = os.environ.get("INTERVIEW_TRANSCRIPT_REMOTE_CMD")
    remote_backend = (
        RemoteCommandBackend(command=remote_command.split())
        if remote_command
        else None
    )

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
