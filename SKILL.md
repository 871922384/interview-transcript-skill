---
name: interview-transcript
description: Use when the user wants a single interview audio file, or a directory of interview audio files, turned into Markdown transcripts with best-effort `Speaker A` / `Speaker B` labels.
---

# Interview Transcript

## When To Use

- The user wants an audio interview transcribed into Markdown.
- The user prefers natural-language requests rather than directly running a CLI.
- The user wants `Speaker A` / `Speaker B` separation, not semantic role naming.

## Default Behavior

1. Resolve whether the request targets a single file or a directory.
2. Prefer a single file when the user names one explicitly.
3. Default to local `whisper.cpp`.
4. If the transcript is ambiguous and `INTERVIEW_TRANSCRIPT_REMOTE_CMD` is configured, retry through the remote command backend.
5. Write `.transcript.json` and `.transcript.md` outputs.

The skill can also use Aliyun Tingwu as the remote backend when these environment variables are present:

- `ALIYUN_TINGWU_APP_KEY`
- `ALIYUN_OSS_BUCKET`
- `ALIYUN_OSS_ENDPOINT`
- either `ALIBABA_CLOUD_ACCESS_KEY_ID` + `ALIBABA_CLOUD_ACCESS_KEY_SECRET`, or `ALIYUN_ACCESS_KEY_CSV`

Optional Aliyun environment variables:

- `ALIYUN_TINGWU_ENDPOINT`
- `ALIYUN_TINGWU_SOURCE_LANGUAGE`
- `ALIYUN_TINGWU_UPLOAD_PREFIX`
- `ALIYUN_TINGWU_SIGNED_URL_TTL_SECONDS`
- `ALIYUN_TINGWU_POLL_INTERVAL_SECONDS`
- `ALIYUN_TINGWU_POLL_TIMEOUT_SECONDS`

The skill prefers Tencent Cloud ASR over Aliyun Tingwu when these environment variables are present:

- `TENCENTCLOUD_SECRET_ID`
- `TENCENTCLOUD_SECRET_KEY`
- `INTERVIEW_TRANSCRIPT_REMOTE_FILE_URL`

Optional Tencent environment variables:

- `TENCENT_ASR_REGION`
- `TENCENT_ASR_ENGINE_MODEL_TYPE`
- `TENCENT_ASR_POLL_INTERVAL_SECONDS`
- `TENCENT_ASR_POLL_TIMEOUT_SECONDS`

## Invocation Contract

Translate the natural-language request into one script call:

```bash
PYTHONPATH=src python3 scripts/run_transcribe.py \
  --input "/absolute/path/to/audio-or-directory" \
  --model "/absolute/path/to/ggml-model.bin"
```

If the user explicitly prioritizes quality over local execution, add `--prefer-remote`.

If the user explicitly refuses any remote fallback, add `--local-only`.

If the user already has a public audio URL for the remote backend, add:

```bash
  --remote-file-url "https://files.example.com/interview.m4a"
```

## Verification

Before claiming success, run:

```bash
PYTHONPATH=src python3 -m pytest -q
```

Report missing local binaries such as `whisper-cli` or `ffmpeg` explicitly instead of assuming they exist.
