from interview_transcript.backends.aliyun_tingwu import AliyunTingwuBackend
from interview_transcript.backends.remote_command import RemoteCommandBackend
from interview_transcript.backends.tencent_asr import TencentAsrBackend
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


def test_build_remote_backend_from_env_prefers_tencent_asr() -> None:
    backend = build_remote_backend_from_env(
        {
            "TENCENTCLOUD_SECRET_ID": "sid-123",
            "TENCENTCLOUD_SECRET_KEY": "skey-456",
            "INTERVIEW_TRANSCRIPT_REMOTE_FILE_URL": "https://files.example.com/interview.m4a",
            "TENCENT_ASR_REGION": "ap-beijing",
            "TENCENT_ASR_ENGINE_MODEL_TYPE": "16k_zh",
            "TENCENT_ASR_POLL_INTERVAL_SECONDS": "2",
            "TENCENT_ASR_POLL_TIMEOUT_SECONDS": "500",
        }
    )

    assert isinstance(backend, TencentAsrBackend)
    assert backend.settings.secret_id == "sid-123"
    assert backend.settings.secret_key == "skey-456"
    assert backend.settings.file_url == "https://files.example.com/interview.m4a"
    assert backend.settings.region == "ap-beijing"
    assert backend.settings.engine_model_type == "16k_zh"
    assert backend.settings.poll_interval_seconds == 2
    assert backend.settings.poll_timeout_seconds == 500


def test_build_remote_backend_from_env_supports_tencent_csv() -> None:
    backend = build_remote_backend_from_env(
        {
            "TENCENTCLOUD_SECRET_CSV": "/tmp/tencent.csv",
            "INTERVIEW_TRANSCRIPT_REMOTE_FILE_URL": "https://files.example.com/interview.m4a",
        }
    )

    assert isinstance(backend, TencentAsrBackend)
    assert backend.settings.secret_csv_path == "/tmp/tencent.csv"


def test_build_remote_backend_from_env_supports_tencent_csv_without_url() -> None:
    backend = build_remote_backend_from_env(
        {
            "TENCENTCLOUD_SECRET_CSV": "/tmp/tencent.csv",
        }
    )

    assert isinstance(backend, TencentAsrBackend)
    assert backend.settings.secret_csv_path == "/tmp/tencent.csv"
    assert backend.settings.file_url == ""
