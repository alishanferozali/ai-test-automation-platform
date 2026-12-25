import pytest

from evals.judge import judge_answer, parse_judge_json


def test_plain_json():
    result = parse_judge_json('{"faithfulness": 5, "relevance": 4, "reason": "ok"}')
    assert result == {"faithfulness": 5, "relevance": 4, "reason": "ok"}


def test_json_inside_code_fence_and_extra_text():
    text = 'Here you go:\n```json\n{"faithfulness": 3, "relevance": 5, "reason": "partly"}\n```'
    assert parse_judge_json(text)["faithfulness"] == 3


def test_scores_are_clamped_to_1_to_5():
    result = parse_judge_json('{"faithfulness": 9, "relevance": 0}')
    assert result["faithfulness"] == 5 and result["relevance"] == 1


def test_float_scores_are_rounded():
    assert parse_judge_json('{"faithfulness": 4.4, "relevance": 3.6}')["relevance"] == 4


@pytest.mark.parametrize("bad", ["", "no json here", "{broken", '{"faithfulness": 5}', '{"faithfulness": "high", "relevance": 2}'],
                         ids=["empty", "prose", "broken", "missing-key", "not-a-number"])
def test_unreadable_replies_return_none(bad):
    assert parse_judge_json(bad) is None


def test_judge_answer_uses_the_llm_in_json_mode():
    calls = []

    def fake_llm(system, user, json_mode=False):
        calls.append((system, user, json_mode))
        return '{"faithfulness": 5, "relevance": 5, "reason": "good"}'

    verdict = judge_answer(fake_llm, "Q?", "some context", "an answer")
    assert verdict["faithfulness"] == 5
    assert calls[0][2] is True
    assert "some context" in calls[0][1] and "an answer" in calls[0][1]
