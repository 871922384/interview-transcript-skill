from __future__ import annotations

from collections.abc import Mapping

from interview_transcript.backends.aliyun_tingwu import (
    AliyunTingwuBackend,
    AliyunTingwuSettings,
)
from interview_transcript.backends.remote_command import RemoteCommandBackend


def _get_int(environ: Mapping[str, str], key: str, default: int) -> int:
    value = environ.get(key)
    if value is None or value == "":
        return default
    return int(value)


def build_remote_backend_from_env(environ: Mapping[str, str]):
    remote_command = environ.get("INTERVIEW_TRANSCRIPT_REMOTE_CMD")
    if remote_command:
        return RemoteCommandBackend(command=remote_command.split())

    app_key = environ.get("ALIYUN_TINGWU_APP_KEY")
    bucket_name = environ.get("ALIYUN_OSS_BUCKET")
    endpoint = environ.get("ALIYUN_OSS_ENDPOINT")
    if not (app_key and bucket_name and endpoint):
        return None

    settings = AliyunTingwuSettings(
        app_key=app_key,
        oss_bucket_name=bucket_name,
        oss_endpoint=endpoint,
        access_key_id=environ.get("ALIBABA_CLOUD_ACCESS_KEY_ID"),
        access_key_secret=environ.get("ALIBABA_CLOUD_ACCESS_KEY_SECRET"),
        access_key_csv_path=environ.get("ALIYUN_ACCESS_KEY_CSV"),
        upload_prefix=environ.get("ALIYUN_TINGWU_UPLOAD_PREFIX", "tingwu-inputs"),
        source_language=environ.get("ALIYUN_TINGWU_SOURCE_LANGUAGE", "cn"),
        poll_interval_seconds=_get_int(
            environ,
            "ALIYUN_TINGWU_POLL_INTERVAL_SECONDS",
            10,
        ),
        poll_timeout_seconds=_get_int(
            environ,
            "ALIYUN_TINGWU_POLL_TIMEOUT_SECONDS",
            1800,
        ),
        signed_url_ttl_seconds=_get_int(
            environ,
            "ALIYUN_TINGWU_SIGNED_URL_TTL_SECONDS",
            3600,
        ),
        tingwu_endpoint=environ.get(
            "ALIYUN_TINGWU_ENDPOINT",
            "tingwu.cn-beijing.aliyuncs.com",
        ),
    )
    return AliyunTingwuBackend.from_settings(settings)
