"""Ranked-retrieval metrics (course definitions).

Graded relevance: 2 = answers the question, 1 = related, 0 = not relevant.
Binary metrics use a threshold: strict (grade >= 2, primary) or lenient (grade >= 1).
Unjudged passages count as non-relevant.
"""
import math
from collections import defaultdict
from pathlib import Path

OFFICIAL_TIERS = {"regulation", "federal", "university"}


def load_qrels(path: str | Path) -> dict[str, dict[str, int]]:
    """TREC qrels: 'qid 0 pid grade' per line -> {qid: {pid: grade}}."""
    qrels: dict[str, dict[str, int]] = defaultdict(dict)
    for line in Path(path).read_text().splitlines():
        if line.strip():
            qid, _, pid, grade = line.split()
            qrels[qid][pid] = int(grade)
    return dict(qrels)


def relevant(grades: dict[str, int], threshold: int = 2) -> set[str]:
    return {p for p, g in grades.items() if g >= threshold}


def precision_at_k(ranked: list[str], rel: set[str], k: int) -> float:
    """|top-k ∩ rel| / k (always divided by k, even if fewer than k results)."""
    return sum(1 for p in ranked[:k] if p in rel) / k


def recall_at_k(ranked: list[str], rel: set[str], k: int) -> float:
    return sum(1 for p in ranked[:k] if p in rel) / len(rel) if rel else 0.0


def reciprocal_rank(ranked: list[str], rel: set[str], cutoff: int = 10) -> float:
    """1/r of the first relevant result within the cutoff, else 0. MRR = mean over queries."""
    for i, p in enumerate(ranked[:cutoff], 1):
        if p in rel:
            return 1.0 / i
    return 0.0


def average_precision(ranked: list[str], rel: set[str]) -> float:
    """(1/|Rel|) * sum of P@k at each rank k holding a relevant doc; unretrieved relevant docs add 0."""
    if not rel:
        return 0.0
    hits, total = 0, 0.0
    for i, p in enumerate(ranked, 1):
        if p in rel:
            hits += 1
            total += hits / i
    return total / len(rel)


def dcg(gains: list[float]) -> float:
    return sum(g / math.log2(i + 2) for i, g in enumerate(gains))


def ndcg_at_k(ranked: list[str], grades: dict[str, int], k: int = 10) -> float:
    """Linear gain (grade), discount log2(rank+1); ideal DCG from all judged grades of the query."""
    ideal = dcg(sorted(grades.values(), reverse=True)[:k])
    if ideal == 0:
        return 0.0
    return dcg([grades.get(p, 0) for p in ranked[:k]]) / ideal


def authority_at_k(ranked: list[str], tiers: dict[str, str], k: int = 5) -> float:
    """Fraction of the top-k results from official tiers (regulation, federal, university)."""
    top = ranked[:k]
    return sum(1 for p in top if tiers.get(p) in OFFICIAL_TIERS) / k if top else 0.0


def evaluate(run: dict[str, list[str]], qrels: dict[str, dict[str, int]],
             tiers: dict[str, str] | None = None, threshold: int = 2,
             ks: tuple[int, ...] = (1, 3, 5), depth: int = 5) -> dict[str, dict[str, float]]:
    """Per-query metrics for every judged query in qrels (queries missing from the run score 0).

    `depth` should match the judging pool depth: below it, passages are unjudged, so metrics
    are cut off there (RR@depth, AP@depth, nDCG@depth)."""
    out = {}
    for qid, grades in qrels.items():
        ranked, rel = run.get(qid, [])[:depth], relevant(grades, threshold)
        m = {f"P@{k}": precision_at_k(ranked, rel, k) for k in ks}
        m[f"RR@{depth}"] = reciprocal_rank(ranked, rel, depth)
        m[f"AP@{depth}"] = average_precision(ranked, rel)
        m[f"nDCG@{depth}"] = ndcg_at_k(ranked, grades, depth)
        if tiers is not None:
            m["Auth@5"] = authority_at_k(ranked, tiers, 5)
        out[qid] = m
    return out


def mean_metrics(per_query: dict[str, dict[str, float]]) -> dict[str, float]:
    if not per_query:
        return {}
    keys = next(iter(per_query.values())).keys()
    return {k: sum(m[k] for m in per_query.values()) / len(per_query) for k in keys}
