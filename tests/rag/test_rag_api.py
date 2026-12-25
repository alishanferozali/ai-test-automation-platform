"""API tests with a fake pipeline: checks validation and error handling, no AI involved."""
import pytest

pytest.importorskip("numpy")
pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

from rag_service.api import create_app  # noqa: E402
from rag_service.chunking import Chunk  # noqa: E402
from rag_service.pipeline import Answer, Hit  # noqa: E402


class FakePipeline:
    def __init__(self, fail=False):
        self.fail, self.asked = fail, []

    def answer(self, question, k=None):
        self.asked.append((question, k))
        if self.fail:
            raise RuntimeError("secret internal detail: key=abc123")
        return Answer("30 days.", [Hit(Chunk("returns-policy#0", "returns-policy", "Returns", "Returns\n30 days"), 0.91234)], False)


@pytest.fixture
def client():
    return TestClient(create_app(FakePipeline()))


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_ask_returns_answer_and_sources(client):
    response = client.post("/ask", json={"question": "How long do I have to return?"})
    assert response.status_code == 200
    body = response.json()
    assert body["answer"] == "30 days." and body["refused"] is False
    assert body["sources"][0]["doc"] == "returns-policy"
    assert body["sources"][0]["score"] == 0.9123


@pytest.mark.parametrize(
    "payload",
    [{}, {"question": ""}, {"question": "  "}, {"question": "hi"}, {"question": "x" * 501},
     {"question": "valid question", "k": 0}, {"question": "valid question", "k": 11}, {"question": 123}, {"question": "valid question", "k": "five"}],
    ids=["missing", "empty", "blank", "too-short", "too-long", "k-zero", "k-too-big", "wrong-type","k-wrong-type"],
)
def test_bad_input_is_rejected_with_422(client, payload):
    assert client.post("/ask", json=payload).status_code == 422


def test_question_is_trimmed_and_k_is_passed_on():
    fake = FakePipeline()
    TestClient(create_app(fake)).post("/ask", json={"question": "  where is my order?  ", "k": 3})
    assert fake.asked == [("where is my order?", 3)]


def test_internal_errors_do_not_leak_details():
    response = TestClient(create_app(FakePipeline(fail=True))).post("/ask", json={"question": "any question"})
    assert response.status_code == 502
    assert "abc123" not in response.text and "secret" not in response.text
