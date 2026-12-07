"""Paired significance tests between systems on per-query metrics.

Two-sided Wilcoxon signed-rank test and an exact sign test (ties dropped).
python -m visa_ir.eval.significance --split test      (reads eval/results/per_query_<split>.csv)
"""
import argparse
import csv
from pathlib import Path

from scipy import stats

from visa_ir.config import EVAL_DIR
from visa_ir.eval.tables import show, write_table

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


def report(rows: list[dict], threshold: str = "strict") -> list[dict]:
    """Paired tests from per-query rows (columns: threshold, system, qid, metrics), one row per
    pair and metric. 'wins' counts queries where the first system is better."""
    by = {}
    for r in rows:
        if r["threshold"] == threshold:
            by.setdefault(r["system"], {})[r["qid"]] = r
    out = []
    for a, b in PAIRS:
        if a not in by or b not in by:
            continue
        qids = sorted(set(by[a]) & set(by[b]))
        for m in METRICS:
            t = paired_tests([float(by[a][q][m]) for q in qids], [float(by[b][q][m]) for q in qids])
            out.append({"threshold": threshold, "pair": f"{a} vs {b}", "metric": m, "n": t["n"],
                        "mean_diff": f"{t['mean_diff']:+.3f}", "wins": t["wins"], "losses": t["losses"],
                        "ties": t["ties"], "wilcoxon_p": f"{t['p_wilcoxon']:.3f}", "sign_p": f"{t['p_sign']:.3f}"})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="test")
    ap.add_argument("--results-dir", default=str(EVAL_DIR / "results"))
    args = ap.parse_args()
    d = Path(args.results_dir)
    rows = load_per_query(d / f"per_query_{args.split}.csv")
    table = [r for t in ("strict", "lenient") for r in report(rows, t)]
    write_table(d / f"significance_{args.split}.csv", table)
    print(show(table))


if __name__ == "__main__":
    main()
