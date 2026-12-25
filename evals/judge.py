"""LLM-as-judge: a second model call that marks an answer, like a teacher with a rubric."""
import json
import re

JUDGE_SYSTEM = """You are a strict grader of customer-support answers.
You get CONTEXT (the only allowed source of facts), a QUESTION and an ANSWER.

Score two things from 1 to 5:
- faithfulness: 5 = every claim in the ANSWER is supported by the CONTEXT;
  3 = some claims are not supported; 1 = mostly unsupported or contradicts the CONTEXT.
- relevance: 5 = fully answers the QUESTION; 3 = partly; 1 = does not answer it.

Reply with JSON only: {"faithfulness": <1-5>, "relevance": <1-5>, "reason": "<one short sentence>"}"""


def build_judge_prompt(question: str, context: str, answer: str) -> str:
    return f"CONTEXT:\n{context}\n\nQUESTION: {question}\n\nANSWER: {answer}"


def parse_judge_json(text: str):
    """Read the judge's reply. Returns a dict, or None if it cannot be understood."""
    if not text:
        return None
    cleaned = re.sub(r"```(?:json)?", "", text).strip()
    match = re.search(r"\{.*\}", cleaned, re.DOTALL)
    if not match:
        return None
    try:
        data = json.loads(match.group(0))
        scores = {}
        for key in ("faithfulness", "relevance"):
            value = int(round(float(data[key])))
            scores[key] = min(5, max(1, value))
    except (ValueError, KeyError, TypeError):
        return None
    scores["reason"] = str(data.get("reason", ""))[:200]
    return scores


def judge_answer(llm, question: str, context: str, answer: str):
    return parse_judge_json(llm(JUDGE_SYSTEM, build_judge_prompt(question, context, answer), True))
