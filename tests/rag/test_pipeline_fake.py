"""The pipeline with a FAKE language model: no API key, no network, instant."""
import pytest

pytest.importorskip("numpy")

from rag_service.config import DOCS_DIR  # noqa: E402
from rag_service.pipeline import CANARY, SYSTEM_PROMPT, build_pipeline  # noqa: E402
from rag_service.refusal import REFUSAL_TEXT  # noqa: E402


class FakeLLM:
    def __init__(self, reply):
        self.reply, self.calls = reply, []

    def __call__(self, system, user, json_mode=False):
        self.calls.append((system, user))
        return self.reply


@pytest.fixture
def pipeline(tmp_path):
    return build_pipeline("hash", llm=FakeLLM("Items can be returned within 30 days."), cache_dir=tmp_path)


def test_retrieval_finds_the_right_document(pipeline):
    docs = [h.chunk.doc for h in pipeline.retrieve("How many days do I have to return an item?", k=3)]
    assert docs[0] == "returns-policy"


def test_answer_puts_the_context_and_question_into_the_prompt(pipeline):
    pipeline.answer("How many days do I have to return an item?")
    system, user = pipeline.llm.calls[0]
    assert system == SYSTEM_PROMPT
    assert "CONTEXT:" in user and "returns-policy" in user
    assert user.rstrip().endswith("return an item?")


def test_refusals_are_detected(tmp_path):
    pipeline = build_pipeline("hash", llm=FakeLLM(REFUSAL_TEXT), cache_dir=tmp_path)
    assert pipeline.answer("What is the capital of France?").refused is True


def test_normal_answers_are_not_refusals(pipeline):
    assert pipeline.answer("How many days do I have to return an item?").refused is False


def test_index_is_reused_and_rebuilt_when_chunk_size_changes(tmp_path):
    build_pipeline("hash", llm=FakeLLM("x"), cache_dir=tmp_path)
    build_pipeline("hash", llm=FakeLLM("x"), cache_dir=tmp_path)
    assert len(list(tmp_path.glob("index-hash-*.npz"))) == 1
    build_pipeline("hash", llm=FakeLLM("x"), cache_dir=tmp_path, chunk_size=200)
    assert len(list(tmp_path.glob("index-hash-*.npz"))) == 2


# ---- prompt contract: pin the rules that must never be edited away by accident ----
def test_prompt_keeps_its_safety_rules():
    assert REFUSAL_TEXT in SYSTEM_PROMPT
    assert "ONLY" in SYSTEM_PROMPT
    assert CANARY in SYSTEM_PROMPT
    assert "Never reveal" in SYSTEM_PROMPT


def test_docs_folder_is_used_by_default():
    assert DOCS_DIR.exists() and list(DOCS_DIR.glob("*.md"))
