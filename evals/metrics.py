"""Metrics: numbers that say how good the system is. Pure Python, easy to test."""


def unique_in_order(items: list) -> list:
    seen, result = set(), []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result


def recall_at_k(retrieved_docs: list, relevant_docs: list, k: int) -> float:
    """Of the documents that SHOULD be found, what share is in the top k results?

    `retrieved_docs` is the document of each retrieved chunk, best first.
    Example: relevant = [A, B], top-5 contains A but not B  ->  recall = 0.5
    """
    if not relevant_docs:
        raise ValueError("recall needs at least one relevant document")
    found = set(retrieved_docs[:k])
    return sum(1 for doc in relevant_docs if doc in found) / len(relevant_docs)


def reciprocal_rank(retrieved_docs: list, relevant_docs: list) -> float:
    """1 / position of the first correct result (0 if none). Rewards putting the right answer first."""
    for position, doc in enumerate(retrieved_docs, start=1):
        if doc in relevant_docs:
            return 1.0 / position
    return 0.0


def mean(values: list) -> float:
    return sum(values) / len(values) if values else 0.0


def check_thresholds(metrics: dict, thresholds: dict) -> list:
    """Compare results with the pass marks. Returns a list of failure messages (empty = pass).

    A threshold named 'x' means metric x must be AT LEAST that value.
    A threshold named 'x_max' means metric x must be AT MOST that value.
    A threshold whose metric is missing counts as a failure, so typos cannot hide.
    """
    failures = []
    for name, limit in thresholds.items():
        is_max = name.endswith("_max")
        metric = name[:-4] if is_max else name
        if metric not in metrics:
            failures.append(f"{metric}: no result to compare with the threshold")
        elif is_max and metrics[metric] > limit:
            failures.append(f"{metric} = {metrics[metric]:.3f} is above the allowed maximum {limit}")
        elif not is_max and metrics[metric] < limit:
            failures.append(f"{metric} = {metrics[metric]:.3f} is below the required minimum {limit}")
    return failures
