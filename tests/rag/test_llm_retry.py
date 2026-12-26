"""A dropped network connection must be retried, but real mistakes must not."""
import httpx
import pytest

# Skip (instead of crashing) where the AI libraries are not installed, e.g. the Week 1 browser-test workflow.
httpx = pytest.importorskip("httpx")
pytest.importorskip("google.genai")

from rag_service.llm import retry_transient  # noqa: E402


def test_retries_a_dropped_connection_then_succeeds():
    calls = {"n": 0}
    waits = []

    def flaky():
        calls["n"] += 1
        if calls["n"] < 3:
            raise httpx.RemoteProtocolError("Server disconnected without sending a response.")
        return "ok"

    assert retry_transient(flaky, sleep=waits.append) == "ok"
    assert calls["n"] == 3
    assert waits == [10, 20]  # waits a bit longer each time


def test_gives_up_after_the_last_attempt():
    def always_down():
        raise httpx.RemoteProtocolError("down")

    with pytest.raises(httpx.RemoteProtocolError):
        retry_transient(always_down, attempts=3, sleep=lambda _: None)


def test_real_mistakes_are_not_retried():
    calls = {"n": 0}

    def bad():
        calls["n"] += 1
        raise ValueError("a real bug")

    with pytest.raises(ValueError):
        retry_transient(bad, sleep=lambda _: None)
    assert calls["n"] == 1
