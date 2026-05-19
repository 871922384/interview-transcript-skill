---
name: interview-transcript
description: Use when the user wants interview, product research, user research, or customer-call audio files transcribed, archived, summarized, or prepared for agent consumption.
---

# Interview Transcript

## When To Use

- The user wants an audio interview or product research recording transcribed into Markdown/JSON.
- The user wants recordings archived as interview material for future agent/CI consumption.
- The user prefers natural-language requests rather than directly running a CLI.
- The user wants `Speaker A` / `Speaker B` separation, not semantic role naming.

## Default Behavior

1. Resolve whether the request targets a single file or a directory.
2. Prefer a single file when the user names one explicitly.
3. Prefer API/remote ASR when configured; use local `whisper.cpp` only when remote is unavailable or the user requests local-only.
4. Archive by default under `~/访谈素材/<中文标题>-YYYY-MM-DD/`.
5. Use a Chinese, content-related title from `--title` or the user's wording; otherwise fall back to the audio filename.
6. Write stable agent-friendly outputs: `README.md`, `transcript.md`, `transcript.json`, `summary.md`, `insights.json`, and `archive.index.json`.
7. Preserve original source paths in metadata. Put temporary/transcoded artifacts under the archive rather than mixing them with final files.
8. For large Tencent inline uploads, split audio without re-encoding before considering compression. Do not reduce audio quality unless there is no viable API upload path.
9. Keep outputs lightweight: do not generate long PRDs unless the user asks.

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

Or:

- `TENCENTCLOUD_SECRET_CSV`

Optional for URL-based Tencent tasks:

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
  --model "/absolute/path/to/ggml-model.bin" \
  --title "口腔软件产品调研"
```

Default output root is `~/访谈素材`. To override the archive root or exact output folder, add:

```bash
  --output-dir "/absolute/path/to/访谈素材/中文主题-YYYY-MM-DD"
```

Or set:

```bash
INTERVIEW_TRANSCRIPT_OUTPUT_DIR="/absolute/path/to/transcripts-or-interviews-dir"
```

Remote ASR is preferred automatically when configured. If the user explicitly prioritizes quality, still add `--prefer-remote` for clarity.

If the user explicitly refuses any remote fallback, add `--local-only`.

If the user wants legacy transcript-only filenames beside the audio, add `--plain-output`.

If the user already has a public audio URL for the remote backend, add:

```bash
  --remote-file-url "https://files.example.com/interview.m4a"
```

For long recordings, prefer URL-based ASR or no-reencode segmentation. Compression is a last resort because it can hurt professional-term recognition.

## Verification

Before claiming success, run:

```bash
PYTHONPATH=src python3 -m pytest -q
```

Report missing local binaries such as `whisper-cli` or `ffmpeg` explicitly instead of assuming they exist.
