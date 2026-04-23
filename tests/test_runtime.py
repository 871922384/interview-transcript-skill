from interview_transcript.backends.aliyun_tingwu import AliyunTingwuBackend
from interview_transcript.backends.remote_command import RemoteCommandBackend
from interview_transcript.runtime import build_remote_backend_from_env


def test_build_remote_backend_from_env_prefers_remote_command() -> None:
    backend = build_remote_backend_from_env(
        {
            "INTERVIEW_TRANSCRIPT_REMOTE_CMD": "/tmp/fallback-transcriber --json",
            "ALIYUN_TINGWU_APP_KEY": "app-key-123",
            "ALIYUN_OSS_BUCKET": "bucket-name",
            "ALIYUN_OSS_ENDPOINT": "https://oss-cn-beijing.aliyuncs.com",
        }
    )

    assert isinstance(backend, RemoteCommandBackend)


def test_build_remote_backend_from_env_supports_aliyun_tingwu() -> None:
    backend = build_remote_backend_from_env(
        {
            "ALIYUN_TINGWU_APP_KEY": "app-key-123",
            "ALIYUN_OSS_BUCKET": "bucket-name",
            "ALIYUN_OSS_ENDPOINT": "https://oss-cn-beijing.aliyuncs.com",
            "ALIYUN_ACCESS_KEY_CSV": "/tmp/AccessKey.csv",
            "ALIYUN_TINGWU_ENDPOINT": "tingwu.cn-beijing.aliyuncs.com",
            "ALIYUN_TINGWU_SOURCE_LANGUAGE": "cn",
            "ALIYUN_TINGWU_UPLOAD_PREFIX": "interviews",
            "ALIYUN_TINGWU_SIGNED_URL_TTL_SECONDS": "7200",
            "ALIYUN_TINGWU_POLL_INTERVAL_SECONDS": "3",
            "ALIYUN_TINGWU_POLL_TIMEOUT_SECONDS": "600",
        }
    )

    assert isinstance(backend, AliyunTingwuBackend)
    assert backend.settings.app_key == "app-key-123"
    assert backend.settings.oss_bucket_name == "bucket-name"
    assert backend.settings.oss_endpoint == "https://oss-cn-beijing.aliyuncs.com"
    assert backend.settings.access_key_csv_path == "/tmp/AccessKey.csv"
    assert backend.settings.upload_prefix == "interviews"
    assert backend.settings.signed_url_ttl_seconds == 7200
    assert backend.settings.poll_interval_seconds == 3
    assert backend.settings.poll_timeout_seconds == 600
