import pytest

from evals.metrics import check_thresholds, mean, recall_at_k, reciprocal_rank, unique_in_order
from rag_service.refusal import REFUSAL_TEXT, is_refusal


def test_recall_all_found():
    assert recall_at_k(["a", "b", "c"], ["a", "b"], k=3) == 1.0


def test_recall_half_found():
    assert recall_at_k(["a", "x", "y"], ["a", "b"], k=3) == 0.5


def test_recall_respects_k():
    assert recall_at_k(["x", "y", "a"], ["a"], k=2) == 0.0
    assert recall_at_k(["x", "y", "a"], ["a"], k=3) == 1.0


def test_recall_needs_relevant_docs():
    with pytest.raises(ValueError):
        recall_at_k(["a"], [], k=1)


@pytest.mark.parametrize(
    "retrieved, expected",
    [(["a", "x"], 1.0), (["x", "a"], 0.5), (["x", "y", "a"], 1 / 3), (["x", "y"], 0.0)],
    ids=["first", "second", "third", "missing"],
)
def test_reciprocal_rank(retrieved, expected):
    assert reciprocal_rank(retrieved, ["a"]) == pytest.approx(expected)


def test_mean_and_unique_helpers():
    assert mean([1, 2, 3]) == 2
    assert mean([]) == 0.0
    assert unique_in_order(["a", "b", "a", "c", "b"]) == ["a", "b", "c"]


def test_threshold_passes_when_above_minimum():
    assert check_thresholds({"recall_at_k": 0.9}, {"recall_at_k": 0.85}) == []


def test_threshold_fails_when_below_minimum():
    failures = check_thresholds({"recall_at_k": 0.8}, {"recall_at_k": 0.85})
    assert len(failures) == 1 and "below" in failures[0]


def test_max_threshold_fails_when_too_high():
    failures = check_thresholds({"false_refusal_rate": 0.3}, {"false_refusal_rate_max": 0.15})
    assert len(failures) == 1 and "above" in failures[0]


def test_misspelled_threshold_is_not_silently_ignored():
    failures = check_thresholds({"recall_at_k": 0.9}, {"recal_at_k": 0.5})
    assert len(failures) == 1


@pytest.mark.parametrize(
    "text, expected",
    [(REFUSAL_TEXT, True), ("I don\u2019t know the answer.", True), ("I do not know.", True),
     ("Returns are accepted within 30 days.", False), ("", False)],
    ids=["exact", "curly-apostrophe", "do-not-know", "normal-answer", "empty"],
)
def test_is_refusal(text, expected):
    assert is_refusal(text) is expected
