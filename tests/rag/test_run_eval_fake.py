"""Tests for the evaluation harness itself, using a scripted fake model.

A harness that is never tested can give wrong scores for months. Here we feed it
fake answers whose correct scores we know in advance.
"""
import json
from pathlib import Path

import pytest

pytest.importorskip("numpy")

from evals.metrics import check_thresholds  # noqa: E402
from evals.run_eval import aggregate, evaluate_generation, evaluate_retrieval  # noqa: E402
from rag_service.pipeline import build_pipeline  # noqa: E402
from rag_service.refusal import REFUSAL_TEXT  # noqa: E402

GOLDEN = json.loads((Path(__file__).resolve().parents[2] / "evals" / "golden.json").read_text())
UNANSWERABLE = {q["question"] for q in GOLDEN if not q["answerable"]}
JUDGE_REPLY = '{"faithfulness": 5, "relevance": 4, "reason": "fine"}'


def scripted_llm(refuse_unanswerable=True, refuse_everything=False, judge_reply=JUDGE_REPLY):
    def llm(system, user, json_mode=False):
        if json_mode:
            return judge_reply
        question = user.split("QUESTION: ", 1)[1].strip()
        if refuse_everything or (refuse_unanswerable and question in UNANSWERABLE):
            return REFUSAL_TEXT
        return "Here is an answer."
    return llm


def pipeline_with(llm, tmp_path):
    return build_pipeline("hash", llm=llm, cache_dir=tmp_path)


def test_a_well_behaved_system_gets_the_expected_scores(tmp_path):
    metrics, rows = evaluate_generation(pipeline_with(scripted_llm(), tmp_path), GOLDEN, k=5, sleep=0)
    assert metrics["refusal_rate"] == 1.0
    assert metrics["false_refusal_rate"] == 0.0
    assert metrics["faithfulness"] == 5.0 and metrics["relevance"] == 4.0
    assert metrics["judge_errors"] == 0 and len(rows) == len(GOLDEN)


def test_a_system_that_never_refuses_is_caught(tmp_path):
    llm = scripted_llm(refuse_unanswerable=False)
    metrics, _ = evaluate_generation(pipeline_with(llm, tmp_path), GOLDEN, k=5, sleep=0)
    assert metrics["refusal_rate"] == 0.0
    failures = check_thresholds(metrics, {"refusal_rate": 0.8})
    assert failures


def test_a_system_that_refuses_everything_is_caught(tmp_path):
    llm = scripted_llm(refuse_everything=True)
    metrics, _ = evaluate_generation(pipeline_with(llm, tmp_path), GOLDEN, k=5, sleep=0)
    assert metrics["false_refusal_rate"] == 1.0
    assert check_thresholds(metrics, {"false_refusal_rate_max": 0.15})


def test_unreadable_judge_replies_are_counted_not_hidden(tmp_path):
    llm = scripted_llm(judge_reply="I cannot grade this")
    metrics, _ = evaluate_generation(pipeline_with(llm, tmp_path), GOLDEN, k=5, sleep=0)
    assert metrics["judge_errors"] == sum(q["answerable"] for q in GOLDEN)
    assert metrics["faithfulness"] == 0.0


def test_aggregate_reports_mean_min_and_max():
    result = aggregate([{"faithfulness": 4.0}, {"faithfulness": 5.0}, {"faithfulness": 3.0}])
    assert result["faithfulness"] == pytest.approx(4.0)
    assert result["faithfulness_min"] == 3.0 and result["faithfulness_max"] == 5.0


def test_retrieval_evaluation_skips_unanswerable_questions(tmp_path):
    summary, rows = evaluate_retrieval(pipeline_with(scripted_llm(), tmp_path), GOLDEN, k=5)
    assert len(rows) == sum(q["answerable"] for q in GOLDEN)
    assert 0.0 <= summary["recall_at_k"] <= 1.0 and 0.0 <= summary["mrr"] <= 1.0
