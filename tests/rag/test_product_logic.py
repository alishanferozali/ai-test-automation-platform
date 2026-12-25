import json
from pathlib import Path

import pytest

from evals.product_verification import (choose_thresholds, confusion, cosine, decide, llm_says_same,
                                        parse_same, precision_recall_f1)

PAIRS = json.loads((Path(__file__).resolve().parents[2] / "evals" / "product_pairs.json").read_text())


def test_cosine_basics():
    assert cosine([1, 0], [1, 0]) == pytest.approx(1.0)
    assert cosine([1, 0], [0, 1]) == pytest.approx(0.0)
    assert cosine([0, 0], [1, 1]) == 0.0


def test_thresholds_leave_a_borderline_band_when_groups_overlap():
    dev = [(0.9, True), (0.6, True), (0.7, False), (0.3, False)]
    low, high = choose_thresholds(dev, margin=0.0)
    assert low == pytest.approx(0.6) and high == pytest.approx(0.7)


def test_thresholds_collapse_to_one_cut_when_groups_are_separate():
    dev = [(0.9, True), (0.8, True), (0.4, False), (0.2, False)]
    low, high = choose_thresholds(dev, margin=0.0)
    assert low == high == pytest.approx(0.6)


@pytest.mark.parametrize("score, expected", [(0.9, "match"), (0.5, "borderline"), (0.1, "no_match"), (0.7, "match")],
                         ids=["high", "middle", "low", "at-high-edge"])
def test_decide(score, expected):
    assert decide(score, low=0.3, high=0.7) == expected


def test_confusion_matrix_and_metrics():
    counts = confusion([(True, True), (True, False), (False, True), (False, False), (True, True)])
    assert counts == {"tp": 2, "fp": 1, "fn": 1, "tn": 1}
    precision, recall, f1 = precision_recall_f1(counts)
    assert precision == pytest.approx(2 / 3) and recall == pytest.approx(2 / 3) and f1 == pytest.approx(2 / 3)


def test_metrics_handle_zero_division():
    assert precision_recall_f1({"tp": 0, "fp": 0, "fn": 0, "tn": 5}) == (0.0, 0.0, 0.0)


@pytest.mark.parametrize("text, expected", [('{"same": true, "reason": "x"}', True), ('```json\n{"same": false}\n```', False),
                                            ("maybe", None), ('{"same": "yes"}', None)],
                         ids=["true", "fenced-false", "prose", "wrong-type"])
def test_parse_same(text, expected):
    assert parse_same(text) is expected


def test_llm_says_same_passes_json_mode():
    seen = []

    def fake(system, user, json_mode=False):
        seen.append(json_mode)
        return '{"same": true}'

    assert llm_says_same(fake, "listing text", "catalog text") is True and seen == [True]


def test_pair_dataset_is_balanced_and_split():
    assert len(PAIRS) == 40 and len({p["id"] for p in PAIRS}) == 40
    for split in ("dev", "test"):
        part = [p for p in PAIRS if p["split"] == split]
        assert len(part) == 20
        assert sum(p["match"] for p in part) == 10
    assert all(p["listing"] and p["catalog"] for p in PAIRS)
