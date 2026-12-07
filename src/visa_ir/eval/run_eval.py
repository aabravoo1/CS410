"""Evaluate the four systems on a split with the judged queries in qrels.tsv.

Uses the tuned parameters in eval/tuned.json if present (otherwise defaults). Writes, per split:
TREC run files, per-query metrics, a summary table (strict and lenient relevance), per-category
MRR, paired significance tests, and the 10 queries where BM25 and dense disagree most.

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
from visa_ir.eval.pool import DEPTH, load_queries, write_trec
from visa_ir.rank.systems import RUN_NAMES, build_systems, tuned_params

THRESHOLDS = {"strict": 2, "lenient": 1}
COLUMNS = ["P@1", "P@3", "P@5", f"RR@{DEPTH}", f"AP@{DEPTH}", f"nDCG@{DEPTH}", "Auth@5"]


def summary_table(per_system: dict[str, dict[str, dict]]) -> str:
    head = ["System", *[("MRR@5" if c.startswith("RR") else c) for c in COLUMNS]]
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for name in RUN_NAMES:
        m = mean_metrics(per_system[name])
        lines.append(f"| {name} | " + " | ".join(f"{m[c]:.3f}" for c in COLUMNS) + " |")
    return "\n".join(lines)


def category_table(per_system: dict[str, dict[str, dict]], cats: dict[str, str]) -> str:
    names = sorted(set(cats[q] for q in per_system[RUN_NAMES[0]]))
    lines = ["| Category | n | " + " | ".join(RUN_NAMES) + " |", "|" + "---|" * (2 + len(RUN_NAMES))]
    for c in names:
        qs = [q for q in per_system[RUN_NAMES[0]] if cats[q] == c]
        vals = [sum(per_system[s][q][f"RR@{DEPTH}"] for q in qs) / len(qs) for s in RUN_NAMES]
        lines.append(f"| {c} | {len(qs)} | " + " | ".join(f"{v:.3f}" for v in vals) + " |")
    return "\n".join(lines)


def load_causes(path: Path = EVAL_DIR / "causes.tsv") -> dict[str, str]:
    """Hand-written error-analysis notes (qid TAB cause), so reruns keep the 'Cause' column."""
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as f:
        return {r["qid"]: r["cause"] for r in csv.DictReader(f, delimiter="\t")}


def disagreements(strict: dict, run: dict, queries: dict, passages: dict, n: int = 10) -> str:
    """Queries with the largest |RR(bm25) - RR(dense)|, for the error analysis ('Cause' comes
    from eval/causes.tsv)."""
    causes = load_causes()
    key = f"RR@{DEPTH}"
    ranked = sorted(strict["bm25"], key=lambda q: -abs(strict["bm25"][q][key] - strict["dense"][q][key]))
    lines = ["| qid | query | RR bm25 | RR dense | bm25 top-1 | dense top-1 | Cause |", "|---|---|---|---|---|---|---|"]
    for q in ranked[:n]:
        def top(name):
            p = passages[run[name][q][0]] if run[name].get(q) else None
            return f"{p['tier']}: {p['title'][:40]}" if p else "-"
        lines.append(f"| {q} | {queries[q]['query'][:60]} | {strict['bm25'][q][key]:.2f} | "
                     f"{strict['dense'][q][key]:.2f} | {top('bm25')} | {top('dense')} | {causes.get(q, '')} |")
    return "\n".join(lines)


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

    md = [f"# Results: {args.split} split ({len(queries)} judged queries)",
          f"\nParameters: {params or 'defaults (untuned)'}. Cutoff {DEPTH} (the judging pool depth); "
          "unjudged passages count as not relevant.\n"]
    for t in THRESHOLDS:
        md += [f"## {t.capitalize()} relevance (grade >= {THRESHOLDS[t]})\n", summary_table(per[t]), ""]
    md += ["## MRR@5 by category (strict)\n", category_table(per["strict"], cats), "",
           "## Largest BM25 vs dense disagreements (strict RR)\n",
           disagreements(per["strict"], ids, queries, passages), ""]
    (out / f"summary_{args.split}.md").write_text("\n".join(md))

    sig_rows = significance.load_per_query(out / f"per_query_{args.split}.csv")
    sig = "\n".join(f"## {t.capitalize()}\n\n{significance.report(sig_rows, t)}" for t in THRESHOLDS)
    (out / f"significance_{args.split}.md").write_text(sig)
    print("\n".join(md))
    print(sig)
    print(f"wrote results to {out}")


if __name__ == "__main__":
    main()
