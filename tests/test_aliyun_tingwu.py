from pathlib import Path

from interview_transcript.backends.aliyun_tingwu import (
    AliyunTingwuBackend,
    AliyunTingwuSettings,
    load_access_key_from_csv,
    normalize_tingwu_transcription,
)


def test_load_access_key_from_csv(tmp_path: Path) -> None:
    csv_path = tmp_path / "keys.csv"
    csv_path.write_text(
        "AccessKey ID,AccessKey Secret\nakid-123,aksecret-456\n",
        encoding="utf-8",
    )

    creds = load_access_key_from_csv(csv_path)

    assert creds.access_key_id == "akid-123"
    assert creds.access_key_secret == "aksecret-456"


def test_normalize_tingwu_transcription_maps_speakers() -> None:
    payload = {
        "TaskId": "task-1",
        "Transcription": {
            "Paragraphs": [
                {
                    "ParagraphId": "p1",
                    "SpeakerId": "1",
                    "Words": [
                        {
                            "Id": 10,
                            "SentenceId": 1,
                            "Start": 4970,
                            "End": 5560,
                            "Text": "您好，",
                        },
                        {
                            "Id": 20,
                            "SentenceId": 1,
                            "Start": 5730,
                            "End": 6176,
                            "Text": "我是访谈者。",
                        },
                    ],
                },
                {
                    "ParagraphId": "p2",
                    "SpeakerId": "2",
                    "Words": [
                        {
                            "Id": 30,
                            "SentenceId": 2,
                            "Start": 7000,
                            "End": 7600,
                            "Text": "您好，",
                        },
                        {
                            "Id": 40,
                            "SentenceId": 2,
                            "Start": 7600,
                            "End": 8600,
                            "Text": "我是受访者。",
                        },
                    ],
                },
            ]
        },
    }

    document = normalize_tingwu_transcription(
        payload,
        source_file="/tmp/interview.m4a",
        engine="aliyun-tingwu",
    )

    assert document.engine == "aliyun-tingwu"
    assert [segment.speaker for segment in document.segments] == ["Speaker A", "Speaker B"]
    assert document.segments[0].start_ms == 4970
    assert document.segments[0].end_ms == 6176
    assert document.segments[1].text == "您好，我是受访者。"


def test_aliyun_tingwu_backend_uploads_submits_polls_and_fetches(tmp_path: Path) -> None:
    audio = tmp_path / "sample.m4a"
    audio.write_text("x", encoding="utf-8")

    uploaded: list[tuple[str, str]] = []

    class FakeBucket:
        def put_object_from_file(self, key: str, filename: str) -> None:
            uploaded.append((key, filename))

        def sign_url(self, method: str, key: str, expires: int) -> str:
            assert method == "GET"
            assert expires == 3600
            return f"https://oss.example.com/{key}?signature=test"

    class FakeCreateBodyData:
        task_id = "task-123"

    class FakeCreateBody:
        data = FakeCreateBodyData()

    class FakeCreateResponse:
        body = FakeCreateBody()

    class FakeResult:
        transcription = "https://result.example.com/transcription.json"

    class FakeGetBodyData:
        task_status = "COMPLETED"
        error_message = None
        result = FakeResult()

    class FakeGetBody:
        data = FakeGetBodyData()

    class FakeGetResponse:
        body = FakeGetBody()

    class FakeClient:
        def __init__(self) -> None:
            self.created_request = None
            self.requested_task_ids: list[str] = []

        def create_task(self, request) -> FakeCreateResponse:
            self.created_request = request
            return FakeCreateResponse()

        def get_task_info(self, task_id: str) -> FakeGetResponse:
            self.requested_task_ids.append(task_id)
            return FakeGetResponse()

    class FakeHttpResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, object]:
            return {
                "TaskId": "task-123",
                "Transcription": {
                    "Paragraphs": [
                        {
                            "ParagraphId": "p1",
                            "SpeakerId": "1",
                            "Words": [
                                {
                                    "Id": 1,
                                    "SentenceId": 1,
                                    "Start": 0,
                                    "End": 500,
                                    "Text": "你好",
                                }
                            ],
                        },
                        {
                            "ParagraphId": "p2",
                            "SpeakerId": "2",
                            "Words": [
                                {
                                    "Id": 2,
                                    "SentenceId": 2,
                                    "Start": 600,
                                    "End": 1200,
                                    "Text": "您好",
                                }
                            ],
                        },
                    ]
                },
            }

    class FakeSession:
        def __init__(self) -> None:
            self.requested_urls: list[str] = []

        def get(self, url: str, timeout: int) -> FakeHttpResponse:
            self.requested_urls.append(url)
            assert timeout == 60
            return FakeHttpResponse()

    fake_client = FakeClient()
    fake_session = FakeSession()

    backend = AliyunTingwuBackend(
        settings=AliyunTingwuSettings(
            app_key="app-key-123",
            oss_bucket_name="bucket-name",
            oss_endpoint="https://oss-cn-beijing.aliyuncs.com",
            access_key_id="akid-123",
            access_key_secret="aksecret-456",
            upload_prefix="tingwu-inputs",
            poll_interval_seconds=0,
            poll_timeout_seconds=30,
            signed_url_ttl_seconds=3600,
        ),
        bucket_factory=lambda settings, creds: FakeBucket(),
        client_factory=lambda settings, creds: fake_client,
        http_session=fake_session,
        sleep=lambda _seconds: None,
    )

    document = backend.transcribe(audio)

    assert uploaded
    assert uploaded[0][1] == str(audio)
    assert fake_client.created_request is not None
    assert fake_client.created_request.input.file_url.startswith("https://oss.example.com/")
    assert fake_client.created_request.parameters.transcription.diarization_enabled is True
    assert fake_client.created_request.parameters.transcription.diarization.speaker_count == 2
    assert fake_client.requested_task_ids == ["task-123"]
    assert fake_session.requested_urls == ["https://result.example.com/transcription.json"]
    assert [segment.speaker for segment in document.segments] == ["Speaker A", "Speaker B"]
