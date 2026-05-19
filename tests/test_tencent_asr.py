from interview_transcript.backends.tencent_asr import (
    TencentAsrBackend,
    TencentAsrSettings,
    load_tencent_secret_from_csv,
    normalize_tencent_asr_result,
)
import base64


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


def test_tencent_asr_backend_submits_inline_audio_when_url_missing(tmp_path) -> None:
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

        def CreateRecTask(self, request):
            self.create_request = request
            return FakeCreateResponse()

        def DescribeTaskStatus(self, request):
            return FakeDescribeResponse(
                2,
                "success",
                [
                    {
                        "FinalSentence": "你好",
                        "StartMs": 0,
                        "EndMs": 500,
                        "SpeakerId": 0,
                    }
                ],
            )

    audio_path = tmp_path / "interview.mp3"
    audio_bytes = b"fake-mp3-bytes"
    audio_path.write_bytes(audio_bytes)
    fake_client = FakeClient()

    backend = TencentAsrBackend(
        settings=TencentAsrSettings(
            secret_id="sid-123",
            secret_key="skey-456",
            file_url="",
            poll_interval_seconds=0,
            poll_timeout_seconds=30,
        ),
        client_factory=lambda settings: fake_client,
        sleep=lambda _seconds: None,
    )

    backend.transcribe(audio_path)

    assert fake_client.create_request is not None
    assert fake_client.create_request.SourceType == 1
    assert fake_client.create_request.Data == base64.b64encode(audio_bytes).decode("ascii")
    assert fake_client.create_request.DataLen == len(audio_bytes)
    assert fake_client.create_request.Url == ""


def test_tencent_asr_backend_splits_large_inline_audio_and_merges_offsets(tmp_path) -> None:
    class FakeCreateResponseData:
        def __init__(self, task_id: int) -> None:
            self.TaskId = task_id

    class FakeCreateResponse:
        def __init__(self, task_id: int) -> None:
            self.Data = FakeCreateResponseData(task_id)

    class FakeDescribeResponse:
        def __init__(self, task_id: int, text: str) -> None:
            self.Data = type(
                "TaskStatus",
                (),
                {
                    "TaskId": task_id,
                    "Status": 2,
                    "StatusStr": "success",
                    "ErrorMsg": "",
                    "ResultDetail": [
                        {
                            "FinalSentence": text,
                            "StartMs": 0,
                            "EndMs": 500,
                            "SpeakerId": 0,
                        }
                    ],
                },
            )()

    class FakeClient:
        def __init__(self) -> None:
            self.create_requests = []
            self.next_task_id = 100

        def CreateRecTask(self, request):
            self.create_requests.append(request)
            self.next_task_id += 1
            return FakeCreateResponse(self.next_task_id)

        def DescribeTaskStatus(self, request):
            index = request.TaskId - 101
            return FakeDescribeResponse(request.TaskId, f"第{index + 1}段")

    source = tmp_path / "large.m4a"
    source.write_bytes(b"x" * (5 * 1024 * 1024 + 1))
    part_a = tmp_path / "part-a.m4a"
    part_b = tmp_path / "part-b.m4a"
    part_a.write_bytes(b"a")
    part_b.write_bytes(b"b")
    fake_client = FakeClient()

    def fake_segmenter(path, max_bytes):
        assert path == source
        assert max_bytes == 5 * 1024 * 1024
        return [(part_a, 0), (part_b, 1000)]

    backend = TencentAsrBackend(
        settings=TencentAsrSettings(
            secret_id="sid-123",
            secret_key="skey-456",
            file_url="",
            poll_interval_seconds=0,
            poll_timeout_seconds=30,
        ),
        client_factory=lambda settings: fake_client,
        sleep=lambda _seconds: None,
        segmenter=fake_segmenter,
    )

    document = backend.transcribe(source)

    assert len(fake_client.create_requests) == 2
    assert [segment.text for segment in document.segments] == ["第1段", "第2段"]
    assert [segment.start_ms for segment in document.segments] == [0, 1000]
    assert document.source_file == str(source)
