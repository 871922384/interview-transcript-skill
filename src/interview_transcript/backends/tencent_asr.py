from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
import time
from typing import Any, Callable

from tencentcloud.asr.v20190614 import asr_client, models
from tencentcloud.common import credential

from interview_transcript.schema import Segment, TranscriptDocument


@dataclass
class TencentSecret:
    secret_id: str
    secret_key: str


@dataclass
class TencentAsrSettings:
    file_url: str
    secret_id: str | None = None
    secret_key: str | None = None
    secret_csv_path: str | None = None
    region: str = "ap-beijing"
    engine_model_type: str = "16k_zh"
    speaker_diarization: bool = True
    speaker_number: int = 2
    filter_dirty: int = 0
    filter_modal: int = 0
    filter_punc: int = 0
    convert_num_mode: int = 1
    poll_interval_seconds: int = 10
    poll_timeout_seconds: int = 1800


def load_tencent_secret_from_csv(path: Path) -> TencentSecret:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        row = next(reader, None)

    if row is None:
        raise ValueError(f"Tencent secret CSV is empty: {path}")

    secret_id = (row.get("SecretId") or "").strip()
    secret_key = (row.get("SecretKey") or "").strip()
    if not secret_id or not secret_key:
        raise ValueError(f"Tencent secret CSV is missing required columns: {path}")

    return TencentSecret(secret_id=secret_id, secret_key=secret_key)


def normalize_tencent_asr_result(
    payload: dict[str, Any],
    *,
    source_file: str,
    engine: str,
) -> TranscriptDocument:
    details = payload.get("ResultDetail", [])
    speaker_map: dict[str, str] = {}
    next_speaker = 0
    segments: list[Segment] = []

    for item in details:
        text = str(_read_field(item, "FinalSentence", "")).strip()
        if not text:
            continue

        speaker_id = str(_read_field(item, "SpeakerId", "")).strip() or "0"
        if speaker_id not in speaker_map:
            speaker_map[speaker_id] = "Speaker A" if next_speaker == 0 else "Speaker B"
            next_speaker += 1

        segments.append(
            Segment(
                speaker=speaker_map[speaker_id],
                start_ms=int(_read_field(item, "StartMs", 0)),
                end_ms=int(_read_field(item, "EndMs", 0)),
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


def _read_field(item: Any, name: str, default: Any) -> Any:
    if isinstance(item, dict):
        return item.get(name, default)
    return getattr(item, name, default)


class TencentAsrBackend:
    def __init__(
        self,
        settings: TencentAsrSettings,
        *,
        client_factory: Callable[[TencentAsrSettings], Any] | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.settings = settings
        self.client_factory = client_factory or self._default_client_factory
        self.sleep = sleep

    @classmethod
    def from_settings(cls, settings: TencentAsrSettings) -> "TencentAsrBackend":
        return cls(settings=settings)

    def _load_secret(self) -> TencentSecret:
        if self.settings.secret_id and self.settings.secret_key:
            return TencentSecret(
                secret_id=self.settings.secret_id,
                secret_key=self.settings.secret_key,
            )
        if self.settings.secret_csv_path:
            return load_tencent_secret_from_csv(Path(self.settings.secret_csv_path))
        raise ValueError("Tencent ASR backend requires secret values or a CSV path")

    def _default_client_factory(self, settings: TencentAsrSettings) -> asr_client.AsrClient:
        secret = self._load_secret()
        creds = credential.Credential(secret.secret_id, secret.secret_key)
        return asr_client.AsrClient(creds, settings.region)

    def _create_request(self) -> models.CreateRecTaskRequest:
        request = models.CreateRecTaskRequest()
        request.EngineModelType = self.settings.engine_model_type
        request.ChannelNum = 1
        request.ResTextFormat = 2
        request.SourceType = 0
        request.Url = self.settings.file_url
        request.FilterDirty = self.settings.filter_dirty
        request.FilterModal = self.settings.filter_modal
        request.FilterPunc = self.settings.filter_punc
        request.ConvertNumMode = self.settings.convert_num_mode
        request.SpeakerDiarization = 1 if self.settings.speaker_diarization else 0
        request.SpeakerNumber = self.settings.speaker_number
        return request

    def _wait_for_result(self, client: Any, task_id: int) -> dict[str, Any]:
        deadline = time.monotonic() + self.settings.poll_timeout_seconds

        while True:
            request = models.DescribeTaskStatusRequest()
            request.TaskId = task_id
            response = client.DescribeTaskStatus(request)
            data = response.Data
            status = int(getattr(data, "Status", -1))

            if status == 2:
                return {
                    "TaskId": getattr(data, "TaskId", task_id),
                    "Status": status,
                    "StatusStr": getattr(data, "StatusStr", ""),
                    "ResultDetail": list(getattr(data, "ResultDetail", []) or []),
                }

            if status == 3:
                raise RuntimeError(
                    f"Tencent ASR task {task_id} failed: "
                    f"{getattr(data, 'ErrorMsg', 'unknown error')}"
                )

            if time.monotonic() >= deadline:
                raise TimeoutError(
                    f"Tencent ASR task {task_id} did not complete within "
                    f"{self.settings.poll_timeout_seconds} seconds"
                )

            self.sleep(self.settings.poll_interval_seconds)

    def transcribe(self, source: str | Path) -> TranscriptDocument:
        client = self.client_factory(self.settings)
        create_response = client.CreateRecTask(self._create_request())
        task_id = int(create_response.Data.TaskId)
        payload = self._wait_for_result(client, task_id)
        return normalize_tencent_asr_result(
            payload,
            source_file=str(source),
            engine="tencent-asr",
        )
