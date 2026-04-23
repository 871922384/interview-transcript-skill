from interview_transcript.backends.tencent_asr import (
    TencentAsrBackend,
    TencentAsrSettings,
    load_tencent_secret_from_csv,
    normalize_tencent_asr_result,
)


def test_load_tencent_secret_from_csv(tmp_path) -> None:
    csv_path = tmp_path / "keys.csv"
    csv_path.write_text("\ufeffSecretId,SecretKey\nsid-123,skey-456\n", encoding="utf-8")

    secret = load_tencent_secret_from_csv(csv_path)

    assert secret.secret_id == "sid-123"
    assert secret.secret_key == "skey-456"


def test_normalize_tencent_asr_result_maps_speakers() -> None:
    payload = {
        "TaskId": 1001,
        "Status": 2,
        "StatusStr": "success",
        "ResultDetail": [
            {
                "FinalSentence": "你好，今天开始访谈。",
                "StartMs": 20,
                "EndMs": 2380,
                "SpeakerId": 0,
            },
            {
                "FinalSentence": "好的，我先说一下背景。",
                "StartMs": 2400,
                "EndMs": 5200,
                "SpeakerId": 1,
            },
        ],
    }

    document = normalize_tencent_asr_result(
        payload,
        source_file="/tmp/interview.m4a",
        engine="tencent-asr",
    )

    assert document.engine == "tencent-asr"
    assert [segment.speaker for segment in document.segments] == ["Speaker A", "Speaker B"]
    assert document.segments[0].text == "你好，今天开始访谈。"
    assert document.segments[1].start_ms == 2400


def test_normalize_tencent_asr_result_accepts_sdk_objects() -> None:
    class SentenceDetail:
        FinalSentence = "你好，今天开始访谈。"
        StartMs = 20
        EndMs = 2380
        SpeakerId = 0

    payload = {
        "TaskId": 1001,
        "Status": 2,
        "StatusStr": "success",
        "ResultDetail": [SentenceDetail()],
    }

    document = normalize_tencent_asr_result(
        payload,
        source_file="/tmp/interview.m4a",
        engine="tencent-asr",
    )

    assert document.segments[0].text == "你好，今天开始访谈。"
    assert document.segments[0].start_ms == 20
    assert document.segments[0].speaker == "Speaker A"


def test_tencent_asr_backend_submits_url_task_and_polls() -> None:
    class FakeCreateResponseData:
        TaskId = 123456

    class FakeCreateResponse:
        Data = FakeCreateResponseData()

    class FakeDescribeResponse:
        def __init__(self, status: int, status_str: str, result_detail):
            self.Data = type(
                "TaskStatus",
                (),
                {
                    "TaskId": 123456,
                    "Status": status,
                    "StatusStr": status_str,
                    "ErrorMsg": "",
                    "ResultDetail": result_detail,
                },
            )()

    class FakeClient:
        def __init__(self) -> None:
            self.create_request = None
            self.describe_calls = 0

        def CreateRecTask(self, request):
            self.create_request = request
            return FakeCreateResponse()

        def DescribeTaskStatus(self, request):
            self.describe_calls += 1
            if self.describe_calls == 1:
                return FakeDescribeResponse(1, "doing", [])
            return FakeDescribeResponse(
                2,
                "success",
                [
                    {
                        "FinalSentence": "你好",
                        "StartMs": 0,
                        "EndMs": 500,
                        "SpeakerId": 0,
                    },
                    {
                        "FinalSentence": "您好",
                        "StartMs": 600,
                        "EndMs": 1200,
                        "SpeakerId": 1,
                    },
                ],
            )

    fake_client = FakeClient()

    backend = TencentAsrBackend(
        settings=TencentAsrSettings(
            secret_id="sid-123",
            secret_key="skey-456",
            file_url="https://files.example.com/interview.m4a",
            engine_model_type="16k_zh",
            speaker_diarization=True,
            speaker_number=2,
            poll_interval_seconds=0,
            poll_timeout_seconds=30,
        ),
        client_factory=lambda settings: fake_client,
        sleep=lambda _seconds: None,
    )

    document = backend.transcribe("/tmp/interview.m4a")

    assert fake_client.create_request is not None
    assert fake_client.create_request.Url == "https://files.example.com/interview.m4a"
    assert fake_client.create_request.SourceType == 0
    assert fake_client.create_request.ResTextFormat == 2
    assert fake_client.create_request.SpeakerDiarization == 1
    assert fake_client.create_request.SpeakerNumber == 2
    serialized = fake_client.create_request.to_json_string()
    assert "WordInfo" not in serialized
    assert "OrdInfo" not in serialized
    assert fake_client.describe_calls == 2
    assert [segment.speaker for segment in document.segments] == ["Speaker A", "Speaker B"]
