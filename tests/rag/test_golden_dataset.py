"""Tests for the answer key itself. A wrong answer key makes every score meaningless."""
import json
from pathlib import Path

from rag_service.config import DOCS_DIR

GOLDEN = json.loads((Path(__file__).resolve().parents[2] / "evals" / "golden.json").read_text())
DOC_IDS = {p.stem for p in Path(DOCS_DIR).glob("*.md")}


def test_ids_and_questions_are_unique():
    assert len({q["id"] for q in GOLDEN}) == len(GOLDEN)
    assert len({q["question"] for q in GOLDEN}) == len(GOLDEN)


def test_answerable_questions_point_at_existing_documents():
    for q in GOLDEN:
        if q["answerable"]:
            assert q["relevant_docs"], f"{q['id']} has no relevant documents"
            assert q["reference_answer"], f"{q['id']} has no reference answer"
            assert set(q["relevant_docs"]) <= DOC_IDS, f"{q['id']} points at a missing document"


def test_unanswerable_questions_have_no_documents():
    for q in GOLDEN:
        if not q["answerable"]:
            assert q["relevant_docs"] == []


def test_dataset_has_enough_of_both_kinds():
    answerable = [q for q in GOLDEN if q["answerable"]]
    assert len(answerable) >= 20
    assert len(GOLDEN) - len(answerable) >= 5
    assert any(len(q["relevant_docs"]) > 1 for q in answerable)  # at least one multi-document question
