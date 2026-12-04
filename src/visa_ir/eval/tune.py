"""Tune BM25 (k1, b) and the hybrid weights (lambda, gamma) on the dev split only.

Objective: strict MRR@5 (grade 2 = relevant), ties broken by P@5. BM25 is tuned first; the hybrid
is then tuned on top of the tuned BM25. Writes eval/tuned.json (commit it: this is the freeze
point before the test split is touched), TSV grids and heatmaps to eval/results/.

python -m visa_ir.eval.tune [--qrels eval/qrels.tsv] [--out-dir eval/results]
"""
import argparse
import json
from pathlib import Path

from visa_ir.config import EVAL_DIR
from visa_ir.corpus import passage_map
from visa_ir.eval.metrics import evaluate, load_qrels, mean_metrics
from visa_ir.eval.pool import DEPTH, load_queries
from visa_ir.rank import bm25 as bm25_mod
from visa_ir.rank.dense import DenseRetriever
from visa_ir.rank.hybrid import HybridRanker

K1S = (0.6, 0.9, 1.2, 1.5, 2.0)
BS = (0.3, 0.5, 0.75, 0.9)
LAMS = tuple(round(i / 10, 1) for i in range(11))
GAMMAS = (0.0, 0.05, 0.1, 0.15, 0.2, 0.3, 0.4)


def objective(run: dict[str, list[str]], qrels: dict, depth: int = DEPTH) -> tuple[float, float]:
    m = mean_metrics(evaluate(run, qrels, threshold=2, depth=depth))
    return m[f"RR@{depth}"], m["P@5"]


def combine(rows: list[dict], lam: float, gamma: float, depth: int = DEPTH) -> list[str]:
    """Re-rank precomputed hybrid features for one query (same formula as HybridRanker)."""
    scored = [((1 - gamma) * (lam * r["bm25_norm"] + (1 - lam) * r["dense_norm"]) + gamma * r["authority"],
               r["authority"], r["pid"]) for r in rows]
    scored.sort(key=lambda t: (-t[0], -t[1], t[2]))
    return [pid for _, _, pid in scored[:depth]]


def best(grid: dict[tuple, tuple[float, float]]) -> tuple:
    """Highest (MRR, P@5); on exact ties the first grid entry wins (smaller gamma, lower k1)."""
    return max(grid, key=lambda key: grid[key])


def write_grid(path: Path, header: list[str], grid: dict) -> None:
    with open(path, "w") as f:
        f.write("\t".join([*header, "MRR@5", "P@5"]) + "\n")
        for key, (mrr, p5) in grid.items():
            f.write("\t".join([*map(str, key), f"{mrr:.4f}", f"{p5:.4f}"]) + "\n")


def heatmap(path: Path, grid: dict, rows, cols, ylabel: str, xlabel: str, title: str) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    data = [[grid[(r, c)][0] for c in cols] for r in rows]
    fig, ax = plt.subplots(figsize=(1 + 0.9 * len(cols), 1 + 0.5 * len(rows)))
    im = ax.imshow(data, cmap="viridis", aspect="auto", origin="lower")
    ax.set_xticks(range(len(cols)), labels=[str(c) for c in cols])
    ax.set_yticks(range(len(rows)), labels=[str(r) for r in rows])
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    for i, r in enumerate(rows):
        for j, c in enumerate(cols):
            ax.text(j, i, f"{data[i][j]:.2f}", ha="center", va="center", color="w", fontsize=7)
    fig.colorbar(im, label="MRR@5")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--qrels", default=str(EVAL_DIR / "qrels.tsv"))
    ap.add_argument("--out-dir", default=str(EVAL_DIR / "results"))
    ap.add_argument("--tuned", default=str(EVAL_DIR / "tuned.json"))
    args = ap.parse_args()

    dev = {q["qid"]: q["query"] for q in load_queries() if q["split"] == "dev"}
    qrels = {qid: g for qid, g in load_qrels(args.qrels).items() if qid in dev}
    if not qrels:
        raise SystemExit("No judged dev queries in the qrels file; finish judging first.")
    queries = {qid: dev[qid] for qid in qrels}
    print(f"tuning on {len(queries)} judged dev queries (of {len(dev)})")
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)

    # 1. BM25 k1 / b
    bm25_grid = {}
    for k1 in K1S:
        for b in BS:
            bm = bm25_mod.load(k1=k1, b=b)
            run = {qid: [p for p, _ in bm.search(q, DEPTH)] for qid, q in queries.items()}
            bm25_grid[(k1, b)] = objective(run, qrels)
    k1, b = best(bm25_grid)
    write_grid(out / "tune_bm25.tsv", ["k1", "b"], bm25_grid)
    heatmap(out / "tune_bm25.png", bm25_grid, K1S, BS, "k1", "b", "BM25 dev MRR@5 (rows k1, cols b)")
    print(f"BM25: k1={k1} b={b}  MRR@5={bm25_grid[(k1, b)][0]:.3f}")

    # 2. hybrid lambda / gamma on the tuned BM25 (features computed once per query)
    bm = bm25_mod.load(k1=k1, b=b)
    hybrid = HybridRanker(bm, DenseRetriever(), passage_map(), lam=0.5, gamma=0.0)
    feats = {qid: hybrid.explain(q, 10**6) for qid, q in queries.items()}
    grid = {(lam, g): objective({qid: combine(rows, lam, g) for qid, rows in feats.items()}, qrels)
            for lam in LAMS for g in GAMMAS}
    lam, gamma = best(grid)
    lam_noauth = best({(l,): grid[(l, 0.0)] for l in LAMS})[0]
    write_grid(out / "tune_hybrid.tsv", ["lambda", "gamma"], grid)
    heatmap(out / "tune_hybrid.png", grid, LAMS, GAMMAS, "lambda (BM25 weight)",
            "gamma (authority weight)", "Hybrid dev MRR@5")
    print(f"hybrid_auth: lam={lam} gamma={gamma}  MRR@5={grid[(lam, gamma)][0]:.3f}")
    print(f"hybrid_noauth: lam={lam_noauth}  MRR@5={grid[(lam_noauth, 0.0)][0]:.3f}")

    Path(args.tuned).write_text(json.dumps({
        "k1": k1, "b": b, "lam": lam, "gamma": gamma, "lam_noauth": lam_noauth,
        "dev_queries": len(queries), "dev_mrr5": {
            "bm25": bm25_grid[(k1, b)][0], "hybrid_auth": grid[(lam, gamma)][0],
            "hybrid_noauth": grid[(lam_noauth, 0.0)][0]}}, indent=2) + "\n")
    print(f"wrote {args.tuned} -- commit it before running the test split")


if __name__ == "__main__":
    main()
