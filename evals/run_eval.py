"""The evaluation harness: runs the golden questions through the RAG system, scores
the results, writes a report, and FAILS (exit code 1) if a score is below its pass mark.

Examples
  python -m evals.run_eval --embedder hash --retrieval-only     # offline, free, no key
  python -m evals.run_eval --retrieval-only                     # Gemini embeddings (cached)
  python -m evals.run_eval --repeats 3 --sleep 4                # full run with answers + judge
"""
import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from evals.judge import judge_answer  # noqa: E402
from evals.metrics import check_thresholds, mean, recall_at_k, reciprocal_rank  # noqa: E402
from rag_service.pipeline import build_pipeline, format_context  # noqa: E402

HERE = Path(__file__).resolve().parent


def evaluate_retrieval(pipeline, items: list, k: int):
    rows = []
    for item in items:
        if not item["answerable"]:
            continue
        docs = [h.chunk.doc for h in pipeline.retrieve(item["question"], k)]
        rows.append({
            "id": item["id"], "question": item["question"], "expected": item["relevant_docs"],
            "got": docs, "recall": recall_at_k(docs, item["relevant_docs"], k),
            "rr": reciprocal_rank(docs, item["relevant_docs"]),
        })
    summary = {"recall_at_k": mean([r["recall"] for r in rows]), "mrr": mean([r["rr"] for r in rows])}
    return summary, rows


def evaluate_generation(pipeline, items: list, k: int, sleep: float):
    """One full pass: answer every question, judge the answerable ones."""
    rows, faith, rel, judge_errors = [], [], [], 0
    refused_unanswerable = answered_unanswerable = false_refusals = answerable_count = 0
    for item in items:
        result = pipeline.answer(item["question"], k)
        time.sleep(sleep)
        row = {"id": item["id"], "question": item["question"], "answer": result.text, "refused": result.refused}
        if item["answerable"]:
            answerable_count += 1
            if result.refused:
                false_refusals += 1
            else:
                verdict = judge_answer(pipeline.llm, item["question"], format_context(result.hits), result.text)
                time.sleep(sleep)
                if verdict is None:
                    judge_errors += 1
                else:
                    faith.append(verdict["faithfulness"])
                    rel.append(verdict["relevance"])
                    row["judge"] = verdict
        else:
            if result.refused:
                refused_unanswerable += 1
            else:
                answered_unanswerable += 1
        rows.append(row)
    unanswerable_count = refused_unanswerable + answered_unanswerable
    metrics = {
        "faithfulness": mean(faith), "relevance": mean(rel),
        "refusal_rate": refused_unanswerable / unanswerable_count if unanswerable_count else 1.0,
        "false_refusal_rate": false_refusals / answerable_count if answerable_count else 0.0,
        "judge_errors": judge_errors,
    }
    return metrics, rows


def aggregate(runs: list) -> dict:
    result = {}
    for name in runs[0]:
        values = [run[name] for run in runs]
        result[name] = mean(values)
        result[f"{name}_min"] = min(values)
        result[f"{name}_max"] = max(values)
    return result


def write_reports(out_dir: Path, report: dict) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    json_path = out_dir / f"eval-{stamp}.json"
    json_path.write_text(json.dumps(report, indent=2))
    lines = [f"# Evaluation report {stamp}", "",
             f"Embedder: {report['embedder']}, k = {report['k']}, repeats = {report['repeats']}", "",
             "| Metric | Value |", "|---|---|"]
    lines += [f"| {name} | {value:.3f} |" for name, value in report["metrics"].items() if isinstance(value, float)]
    misses = [r for r in report["retrieval_rows"] if r["recall"] < 1.0]
    lines += ["", f"## Retrieval misses ({len(misses)})", ""]
    lines += [f"- {r['id']} {r['question']} expected {r['expected']}, got {r['got']}" for r in misses] or ["- none"]
    lines += ["", f"## Gate: {'PASS' if not report['failures'] else 'FAIL'}", ""]
    lines += [f"- {f}" for f in report["failures"]]
    (out_dir / "latest.md").write_text("\n".join(lines) + "\n")
    return json_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate the RAG service against the golden dataset.")
    parser.add_argument("--embedder", default="gemini", choices=["gemini", "hash"])
    parser.add_argument("--retrieval-only", action="store_true", help="skip answers and judging (cheap)")
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--repeats", type=int, default=1, help="repeat the answer pass (AI output varies)")
    parser.add_argument("--limit", type=int, help="only use the first N questions (quick tests)")
    parser.add_argument("--sleep", type=float, default=4.0, help="seconds between API calls (free-tier friendly)")
    parser.add_argument("--thresholds", default=str(HERE / "thresholds.json"))
    parser.add_argument("--no-gate", action="store_true", help="report only, never fail")
    parser.add_argument("--out-dir", default=str(HERE / "reports"))
    args = parser.parse_args()

    items = json.loads((HERE / "golden.json").read_text())[: args.limit]
    pass_marks = json.loads(Path(args.thresholds).read_text())[args.embedder]
    pipeline = build_pipeline(args.embedder, k=args.k)
    pipeline.prefetch_queries([i["question"] for i in items])

    metrics, retrieval_rows = evaluate_retrieval(pipeline, items, args.k)
    thresholds = dict(pass_marks["retrieval"])
    generation_rows = []
    if not args.retrieval_only:
        thresholds.update(pass_marks["generation"])
        runs = []
        for number in range(1, args.repeats + 1):
            print(f"Answer pass {number}/{args.repeats} ...")
            run_metrics, generation_rows = evaluate_generation(pipeline, items, args.k, args.sleep)
            runs.append(run_metrics)
        metrics.update(aggregate(runs))

    failures = check_thresholds(metrics, thresholds)
    report = {"embedder": args.embedder, "k": args.k, "repeats": args.repeats, "metrics": metrics,
              "thresholds": thresholds, "failures": failures, "retrieval_rows": retrieval_rows,
              "generation_rows": generation_rows}
    path = write_reports(Path(args.out_dir), report)

    print("\nResults")
    for name, value in metrics.items():
        print(f"  {name:<24} {value:.3f}")
    print(f"\nReport saved: {path}")
    if failures and not args.no_gate:
        print("\nGATE FAILED")
        for failure in failures:
            print("  -", failure)
        return 1
    print("\nGATE PASSED" if not failures else "\n(gate ignored: --no-gate)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
