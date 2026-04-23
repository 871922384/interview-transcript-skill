from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
import time
from typing import Any, Callable
import uuid

from alibabacloud_tea_openapi.models import Config
from alibabacloud_tingwu20230930.client import Client
from alibabacloud_tingwu20230930 import models
import oss2
import requests

from interview_transcript.schema import Segment, TranscriptDocument


@dataclass
class AliyunAccessKey:
    access_key_id: str
    access_key_secret: str


@dataclass
class AliyunTingwuSettings:
    app_key: str
    oss_bucket_name: str
    oss_endpoint: str
    access_key_id: str | None = None
    access_key_secret: str | None = None
    access_key_csv_path: str | None = None
    upload_prefix: str = "tingwu-inputs"
    source_language: str = "cn"
    diarization_speaker_count: int = 2
    poll_interval_seconds: int = 10
    poll_timeout_seconds: int = 1800
    signed_url_ttl_seconds: int = 3600
    result_request_timeout_seconds: int = 60
    tingwu_endpoint: str = "tingwu.cn-beijing.aliyuncs.com"


def load_access_key_from_csv(path: Path) -> AliyunAccessKey:
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        row = next(reader, None)

    if row is None:
        raise ValueError(f"Aliyun access key CSV is empty: {path}")

    access_key_id = (row.get("AccessKey ID") or "").strip()
    access_key_secret = (row.get("AccessKey Secret") or "").strip()
    if not access_key_id or not access_key_secret:
        raise ValueError(f"Aliyun access key CSV is missing required columns: {path}")

    return AliyunAccessKey(
        access_key_id=access_key_id,
        access_key_secret=access_key_secret,
    )


def normalize_tingwu_transcription(
    payload: dict[str, Any],
    *,
    source_file: str,
    engine: str,
) -> TranscriptDocument:
    transcription = payload.get("Transcription", {})
    paragraphs = transcription.get("Paragraphs", [])
    speaker_map: dict[str, str] = {}
    next_speaker = 0
    speaker_names = ["Speaker A", "Speaker B"]
    segments: list[Segment] = []

    for paragraph in paragraphs:
        words = paragraph.get("Words", [])
        if not words:
            continue

        speaker_id = str(paragraph.get("SpeakerId", "")).strip() or "0"
        if speaker_id not in speaker_map:
            if next_speaker < len(speaker_names):
                speaker_map[speaker_id] = speaker_names[next_speaker]
            else:
                speaker_map[speaker_id] = f"Speaker {speaker_id}"
            next_speaker += 1

        text = "".join(str(word.get("Text", "")) for word in words).strip()
        if not text:
            continue

        start_ms = int(words[0].get("Start", 0))
        end_ms = int(words[-1].get("End", start_ms))
        segments.append(
            Segment(
                speaker=speaker_map[speaker_id],
                start_ms=start_ms,
                end_ms=end_ms,
                text=text,
            )
        )

    warnings = []
    if len({segment.speaker for segment in segments}) < 2:
        warnings.append("ambiguous_diarization")

    return TranscriptDocument(
        source_file=source_file,
        language="zh",
        engine=engine,
        diarization_mode="ab",
        warnings=warnings,
        segments=segments,
    )


class AliyunTingwuBackend:
    def __init__(
        self,
        settings: AliyunTingwuSettings,
        *,
        bucket_factory: Callable[[AliyunTingwuSettings, AliyunAccessKey], Any] | None = None,
        client_factory: Callable[[AliyunTingwuSettings, AliyunAccessKey], Any] | None = None,
        http_session: Any | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.settings = settings
        self.bucket_factory = bucket_factory or self._default_bucket_factory
        self.client_factory = client_factory or self._default_client_factory
        self.http_session = http_session or requests.Session()
        self.sleep = sleep

    @classmethod
    def from_settings(cls, settings: AliyunTingwuSettings) -> "AliyunTingwuBackend":
        return cls(settings=settings)

    def _load_access_key(self) -> AliyunAccessKey:
        if self.settings.access_key_id and self.settings.access_key_secret:
            return AliyunAccessKey(
                access_key_id=self.settings.access_key_id,
                access_key_secret=self.settings.access_key_secret,
            )

        if self.settings.access_key_csv_path:
            return load_access_key_from_csv(Path(self.settings.access_key_csv_path))

        raise ValueError("Aliyun Tingwu backend requires access keys or a CSV path")

    def _default_bucket_factory(
        self,
        settings: AliyunTingwuSettings,
        creds: AliyunAccessKey,
    ) -> oss2.Bucket:
        auth = oss2.Auth(creds.access_key_id, creds.access_key_secret)
        return oss2.Bucket(auth, settings.oss_endpoint, settings.oss_bucket_name)

    def _default_client_factory(
        self,
        settings: AliyunTingwuSettings,
        creds: AliyunAccessKey,
    ) -> Client:
        config = Config(
            access_key_id=creds.access_key_id,
            access_key_secret=creds.access_key_secret,
            endpoint=settings.tingwu_endpoint,
        )
        return Client(config)

    def _build_upload_key(self, source: Path) -> str:
        suffix = source.suffix.lower() or ".bin"
        return f"{self.settings.upload_prefix.rstrip('/')}/{uuid.uuid4().hex}{suffix}"

    def _create_task_request(self, file_url: str) -> models.CreateTaskRequest:
        return models.CreateTaskRequest(
            type="offline",
            app_key=self.settings.app_key,
            input=models.CreateTaskRequestInput(
                file_url=file_url,
                source_language=self.settings.source_language,
            ),
            parameters=models.CreateTaskRequestParameters(
                transcription=models.CreateTaskRequestParametersTranscription(
                    diarization_enabled=True,
                    diarization=models.CreateTaskRequestParametersTranscriptionDiarization(
                        speaker_count=self.settings.diarization_speaker_count
                    ),
                )
            ),
        )

    def _wait_for_completion(self, client: Any, task_id: str) -> Any:
        deadline = time.monotonic() + self.settings.poll_timeout_seconds
        while True:
            response = client.get_task_info(task_id)
            data = response.body.data
            task_status = str(data.task_status or "")
            if task_status == "COMPLETED":
                return data
            if task_status in {"FAILED", "INVALID"}:
                raise RuntimeError(
                    f"Tingwu task {task_id} failed with status {task_status}: "
                    f"{data.error_message or 'unknown error'}"
                )
            if time.monotonic() >= deadline:
                raise TimeoutError(
                    f"Tingwu task {task_id} did not complete within "
                    f"{self.settings.poll_timeout_seconds} seconds"
                )
            self.sleep(self.settings.poll_interval_seconds)

    def transcribe(self, source: Path) -> TranscriptDocument:
        creds = self._load_access_key()
        bucket = self.bucket_factory(self.settings, creds)
        client = self.client_factory(self.settings, creds)

        object_key = self._build_upload_key(source)
        bucket.put_object_from_file(object_key, str(source))
        file_url = bucket.sign_url("GET", object_key, self.settings.signed_url_ttl_seconds)

        create_response = client.create_task(self._create_task_request(file_url))
        task_id = create_response.body.data.task_id
        task_data = self._wait_for_completion(client, task_id)
        result_url = task_data.result.transcription
        if not result_url:
            raise RuntimeError(f"Tingwu task {task_id} completed without a transcription URL")

        response = self.http_session.get(
            result_url,
            timeout=self.settings.result_request_timeout_seconds,
        )
        response.raise_for_status()
        payload = response.json()
        return normalize_tingwu_transcription(
            payload,
            source_file=str(source),
            engine="aliyun-tingwu",
        )
