"""Paired significance tests between systems on per-query metrics.

Two-sided Wilcoxon signed-rank test and an exact sign test (ties dropped).
python -m visa_ir.eval.significance --split test      (reads eval/results/per_query_<split>.csv)
"""
import argparse
import csv
from pathlib import Path

from scipy import stats

from visa_ir.config import EVAL_DIR

PAIRS = [("hybrid_auth", "bm25"), ("hybrid_auth", "dense"),
         ("hybrid_auth", "hybrid_noauth"), ("dense", "bm25")]
METRICS = ("RR@5", "P@5")


def paired_tests(a: list[float], b: list[float]) -> dict:
    diffs = [x - y for x, y in zip(a, b)]
    nonzero = [d for d in diffs if d != 0]
    wins, losses = sum(d > 0 for d in diffs), sum(d < 0 for d in diffs)
    p_wilcoxon = stats.wilcoxon(nonzero).pvalue if nonzero else 1.0
    p_sign = stats.binomtest(wins, wins + losses, 0.5).pvalue if nonzero else 1.0
    return {"n": len(diffs), "mean_diff": sum(diffs) / len(diffs) if diffs else 0.0,
            "wins": wins, "losses": losses, "ties": len(diffs) - len(nonzero),
            "p_wilcoxon": float(p_wilcoxon), "p_sign": float(p_sign)}


def load_per_query(path) -> list[dict]:
    with open(path) as f:
        return list(csv.DictReader(f))


def report(rows: list[dict], threshold: str = "strict") -> str:
    """Markdown table of paired tests from per-query rows (columns: threshold, system, qid, metrics)."""
    by = {}
    for r in rows:
        if r["threshold"] == threshold:
            by.setdefault(r["system"], {})[r["qid"]] = r
    lines = [f"Paired tests, {threshold} relevance. 'wins' = queries where the first system is better.",
             "", "| Pair | Metric | n | Mean diff | Wins/Losses/Ties | Wilcoxon p | Sign p |",
             "|---|---|---|---|---|---|---|"]
    for a, b in PAIRS:
        if a not in by or b not in by:
            continue
        qids = sorted(set(by[a]) & set(by[b]))
        for m in METRICS:
            t = paired_tests([float(by[a][q][m]) for q in qids], [float(by[b][q][m]) for q in qids])
            lines.append(f"| {a} vs {b} | {m} | {t['n']} | {t['mean_diff']:+.3f} | "
                         f"{t['wins']}/{t['losses']}/{t['ties']} | {t['p_wilcoxon']:.3f} | {t['p_sign']:.3f} |")
    lines += ["", "With a small query set these tests have limited power; treat p-values as indicative."]
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="test")
    ap.add_argument("--results-dir", default=str(EVAL_DIR / "results"))
    args = ap.parse_args()
    d = Path(args.results_dir)
    rows = load_per_query(d / f"per_query_{args.split}.csv")
    text = "\n".join(f"## {t.capitalize()}\n\n{report(rows, t)}" for t in ("strict", "lenient"))
    (d / f"significance_{args.split}.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
