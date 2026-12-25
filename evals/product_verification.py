"""Product verification: do a seller's listing and a catalog entry describe the SAME product?

Method
 1. Embed both texts and compute cosine similarity.
 2. Pick two thresholds on the DEV pairs: above `high` = match, below `low` = no match.
 3. Only the borderline band in between is sent to the LLM (cheaper than asking about every pair).
 4. Report precision, recall and a confusion matrix on the TEST pairs, which were never used
    to pick the thresholds (otherwise the score would be too optimistic).

  python -m evals.product_verification --embedder hash --no-llm     # offline smoke test
  python -m evals.product_verification                              # Gemini embeddings + LLM
"""
import argparse
import json
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from evals.judge import parse_judge_json  # noqa: F401,E402  (kept for symmetry with judge tests)

HERE = Path(__file__).resolve().parent

PAIR_SYSTEM = """You compare a seller's product listing with a catalog entry.
They are the SAME product only if brand, model line, size or capacity, color, quantity and variant all agree.
Ignore marketing words, word order and punctuation.
Reply with JSON only: {"same": true or false, "reason": "<one short sentence>"}"""


def cosine(a, b) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / norm if norm else 0.0


def choose_thresholds(dev_scored: list, margin: float = 0.02):
    """From dev pairs [(score, is_match)] pick (low, high).

    high: just above the highest score of any NON-match  -> no false positives on dev
    low:  just below the lowest score of any MATCH        -> no false negatives on dev
    The margin widens the borderline band, because the dev sample is small.
    """
    match_scores = [s for s, m in dev_scored if m]
    other_scores = [s for s, m in dev_scored if not m]
    high, low = max(other_scores), min(match_scores)
    if low >= high:                      # the two groups do not overlap: one cut is enough
        middle = (low + high) / 2
        low = high = middle
    return low - margin, high + margin


def decide(score: float, low: float, high: float) -> str:
    if score >= high:
        return "match"
    if score < low:
        return "no_match"
    return "borderline"


def parse_same(text: str):
    cleaned = (text or "").replace("```json", "").replace("```", "")
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start < 0 or end < start:
        return None
    try:
        value = json.loads(cleaned[start:end + 1]).get("same")
    except (ValueError, AttributeError):
        return None
    return value if isinstance(value, bool) else None


def confusion(predictions: list) -> dict:
    """predictions: [(predicted_match, actual_match)]"""
    counts = {"tp": 0, "fp": 0, "fn": 0, "tn": 0}
    for predicted, actual in predictions:
        key = ("t" if predicted == actual else "f") + ("p" if predicted else "n")
        counts[key] += 1
    return counts


def precision_recall_f1(counts: dict):
    tp, fp, fn = counts["tp"], counts["fp"], counts["fn"]
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return precision, recall, f1


def llm_says_same(llm, listing: str, catalog: str):
    reply = llm(PAIR_SYSTEM, f"LISTING: {listing}\nCATALOG: {catalog}", True)
    return parse_same(reply)


def report(title: str, counts: dict, extra: str = "") -> None:
    p, r, f = precision_recall_f1(counts)
    print(f"\n{title}\n  precision {p:.2f}   recall {r:.2f}   F1 {f:.2f}{extra}")
    print("                 predicted match | predicted no match")
    print(f"  actual match   {counts['tp']:>14} | {counts['fn']:>17}")
    print(f"  actual no      {counts['fp']:>14} | {counts['tn']:>17}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--embedder", default="gemini", choices=["gemini", "hash"])
    parser.add_argument("--no-llm", action="store_true", help="resolve borderline pairs with the midpoint instead")
    parser.add_argument("--margin", type=float, default=0.02)
    parser.add_argument("--sleep", type=float, default=4.0)
    args = parser.parse_args()

    from rag_service.embeddings import get_embedder

    pairs = json.loads((HERE / "product_pairs.json").read_text())
    embedder = get_embedder(args.embedder)
    vectors = embedder.embed_similarity([p["listing"] for p in pairs] + [p["catalog"] for p in pairs])
    n = len(pairs)
    for i, pair in enumerate(pairs):
        pair["score"] = cosine(vectors[i], vectors[n + i])

    dev = [(p["score"], p["match"]) for p in pairs if p["split"] == "dev"]
    test = [p for p in pairs if p["split"] == "test"]
    low, high = choose_thresholds(dev, args.margin)
    middle = (low + high) / 2
    print(f"Thresholds chosen on dev pairs: low = {low:.3f}, high = {high:.3f}")
    print("Dev similarity ranges: matches "
          f"{min(s for s, m in dev if m):.3f} to {max(s for s, m in dev if m):.3f}, non-matches "
          f"{min(s for s, m in dev if not m):.3f} to {max(s for s, m in dev if not m):.3f}")

    baseline = [(p["score"] >= middle, p["match"]) for p in test]
    report("TEST: single threshold, no LLM", confusion(baseline))

    llm = None
    if not args.no_llm:
        from rag_service.llm import gemini_llm
        llm = gemini_llm
    final, borderline, unsure = [], 0, 0
    for p in test:
        verdict = decide(p["score"], low, high)
        if verdict == "borderline":
            borderline += 1
            answer = None
            if llm:
                answer = llm_says_same(llm, p["listing"], p["catalog"])
                time.sleep(args.sleep)
            if answer is None:
                unsure += 1
                answer = p["score"] >= middle
            final.append((answer, p["match"]))
        else:
            final.append((verdict == "match", p["match"]))
    mode = "two thresholds + LLM for borderline" if llm else "two thresholds, borderline decided by midpoint"
    # report(f"TEST: {mode}", confusion(final), f"   (borderline pairs: {borderline} of {len(test)}{f", unclear LLM replies: {unsure}" if llm else ""})")
    note = f", unclear LLM replies: {unsure}" if llm else ""
    report(f"TEST: {mode}", confusion(final), f"   (borderline pairs: {borderline} of {len(test)}{note})")

if __name__ == "__main__":
    main()
