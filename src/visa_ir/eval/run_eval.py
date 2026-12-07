"""Evaluate the four systems on a split with the judged queries in qrels.tsv.

Uses the tuned parameters in eval/tuned.json if present (otherwise defaults). Writes, per split:
TREC run files, per-query metrics, and CSV tables: a summary (strict and lenient relevance),
per-category MRR, paired significance tests, and the 10 queries where BM25 and dense disagree most.

python -m visa_ir.eval.run_eval --split test
"""
import argparse
import csv
from collections import defaultdict
from pathlib import Path

from visa_ir.config import EVAL_DIR
from visa_ir.corpus import passage_map
from visa_ir.eval import significance
from visa_ir.eval.metrics import evaluate, load_qrels, mean_metrics
from visa_ir.eval.tables import show, write_table
from visa_ir.eval.pool import DEPTH, load_queries, write_trec
from visa_ir.rank.systems import RUN_NAMES, build_systems, tuned_params

THRESHOLDS = {"strict": 2, "lenient": 1}
COLUMNS = ["P@1", "P@3", "P@5", f"RR@{DEPTH}", f"AP@{DEPTH}", f"nDCG@{DEPTH}", "Auth@5"]


def summary_rows(per_system: dict[str, dict[str, dict]], threshold: str) -> list[dict]:
    rows = []
    for name in RUN_NAMES:
        m = mean_metrics(per_system[name])
        rows.append({"threshold": threshold, "system": name,
                     **{("MRR@5" if c.startswith("RR") else c): f"{m[c]:.3f}" for c in COLUMNS}})
    return rows


def category_rows(per_system: dict[str, dict[str, dict]], cats: dict[str, str]) -> list[dict]:
    rows = []
    for c in sorted(set(cats[q] for q in per_system[RUN_NAMES[0]])):
        qs = [q for q in per_system[RUN_NAMES[0]] if cats[q] == c]
        rows.append({"category": c, "n": len(qs),
                     **{s: f"{sum(per_system[s][q][f'RR@{DEPTH}'] for q in qs) / len(qs):.3f}" for s in RUN_NAMES}})
    return rows


def load_causes(path: Path = EVAL_DIR / "causes.tsv") -> dict[str, str]:
    """Hand-written error-analysis notes (qid TAB cause), so reruns keep the 'Cause' column."""
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as f:
        return {r["qid"]: r["cause"] for r in csv.DictReader(f, delimiter="\t")}


def disagreement_rows(strict: dict, run: dict, queries: dict, passages: dict, n: int = 10) -> list[dict]:
    """Queries with the largest |RR(bm25) - RR(dense)|, for the error analysis ('cause' comes
    from eval/causes.tsv)."""
    causes = load_causes()
    key = f"RR@{DEPTH}"
    ranked = sorted(strict["bm25"], key=lambda q: -abs(strict["bm25"][q][key] - strict["dense"][q][key]))
    rows = []
    for q in ranked[:n]:
        def top(name):
            p = passages[run[name][q][0]] if run[name].get(q) else None
            return f"{p['tier']}: {p['title'][:40]}" if p else "-"
        rows.append({"qid": q, "query": queries[q]["query"], "rr_bm25": f"{strict['bm25'][q][key]:.2f}",
                     "rr_dense": f"{strict['dense'][q][key]:.2f}", "bm25_top1": top("bm25"),
                     "dense_top1": top("dense"), "cause": causes.get(q, "")})
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["dev", "test", "all"], default="test")
    ap.add_argument("--qrels", default=str(EVAL_DIR / "qrels.tsv"))
    ap.add_argument("--out-dir", default=str(EVAL_DIR / "results"))
    ap.add_argument("--runs-dir", default=str(EVAL_DIR / "runs"))
    args = ap.parse_args()

    queries = {q["qid"]: q for q in load_queries() if args.split in ("all", q["split"])}
    qrels = {qid: g for qid, g in load_qrels(args.qrels).items() if qid in queries}
    if not qrels:
        raise SystemExit(f"No judged {args.split} queries in {args.qrels}.")
    queries = {qid: queries[qid] for qid in qrels}
    params = tuned_params()
    print(f"{len(queries)} judged {args.split} queries; parameters: {params or 'defaults (untuned)'}")

    passages = passage_map()
    tiers = {pid: p["tier"] for pid, p in passages.items()}
    systems = build_systems(**params)
    run = {name: {qid: s.search(q["query"], DEPTH) for qid, q in queries.items()}
           for name, s in systems.items()}
    out, runs_dir = Path(args.out_dir), Path(args.runs_dir)
    out.mkdir(parents=True, exist_ok=True)
    runs_dir.mkdir(parents=True, exist_ok=True)
    for name in RUN_NAMES:
        write_trec(runs_dir / f"{name}.{args.split}.trec", run[name], name)
    ids = {name: {qid: [p for p, _ in res] for qid, res in run[name].items()} for name in RUN_NAMES}

    per = {t: {name: evaluate(ids[name], qrels, tiers, threshold=th, depth=DEPTH)
               for name in RUN_NAMES} for t, th in THRESHOLDS.items()}
    cats = {qid: q["category"] for qid, q in queries.items()}

    with open(out / f"per_query_{args.split}.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["threshold", "system", "qid", "category", *COLUMNS])
        for t in THRESHOLDS:
            for name in RUN_NAMES:
                for qid, m in per[t][name].items():
                    w.writerow([t, name, qid, cats[qid], *[f"{m[c]:.4f}" for c in COLUMNS]])

    summary = [r for t in THRESHOLDS for r in summary_rows(per[t], t)]
    by_cat = category_rows(per["strict"], cats)
    disagree = disagreement_rows(per["strict"], ids, queries, passages)
    write_table(out / f"summary_{args.split}.csv", summary)
    write_table(out / f"category_mrr_{args.split}.csv", by_cat)
    write_table(out / f"disagreements_{args.split}.csv", disagree)

    sig_rows = significance.load_per_query(out / f"per_query_{args.split}.csv")
    sig = [r for t in THRESHOLDS for r in significance.report(sig_rows, t)]
    write_table(out / f"significance_{args.split}.csv", sig)
    print(f"{len(queries)} judged queries, cutoff {DEPTH}; unjudged passages count as not relevant.")
    for title, rows in (("Summary", summary), ("MRR@5 by category (strict)", by_cat),
                        ("Largest BM25 vs dense disagreements (strict RR)", disagree), ("Significance", sig)):
        print(f"\n{title}\n{show(rows)}")
    print(f"wrote results to {out}")


if __name__ == "__main__":
    main()
