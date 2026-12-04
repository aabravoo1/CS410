"""TREC-style judgment pooling.

For each query, the top-`depth` passages of every system are unioned, de-duplicated, and shuffled
(fixed seed) so judges cannot tell which system retrieved what. Passages already present in
eval/qrels.tsv are skipped, so later rounds only contain new, unjudged passages.
Depth 5 keeps the judging load manageable (~600 passages for 60 queries); metrics are therefore
reported at cutoff 5 (P@1/3/5, MRR@5, nDCG@5). Judges grade copies of the pool made by
`visa_ir.eval.judging split`, not the pool file itself.

python -m visa_ir.eval.pool --round 1 [--depth 5]
"""
import argparse
import csv
import random

from visa_ir.config import EVAL_DIR
from visa_ir.corpus import passage_map
from visa_ir.eval.metrics import load_qrels
from visa_ir.rank.systems import build_systems, tuned_params

DEPTH = 5
COLUMNS = ["qid", "query", "pid", "source_tier", "publisher", "title", "heading_path", "text", "url"]


def load_queries(path=EVAL_DIR / "queries.tsv") -> list[dict]:
    with open(path) as f:
        return list(csv.DictReader(f, delimiter="\t"))


def write_trec(path, run: dict[str, list[tuple[str, float]]], name: str) -> None:
    with open(path, "w") as f:
        for qid, results in run.items():
            for rank, (pid, score) in enumerate(results, 1):
                f.write(f"{qid} Q0 {pid} {rank} {score:.6f} {name}\n")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", type=int, default=1)
    ap.add_argument("--depth", type=int, default=DEPTH)
    args = ap.parse_args()

    queries = load_queries()
    passages = passage_map()
    systems = build_systems(**(tuned_params() if args.round > 1 else {}))   # round 1 = untuned
    qrels_path = EVAL_DIR / "qrels.tsv"
    judged = load_qrels(qrels_path) if qrels_path.exists() else {}

    runs = {name: {q["qid"]: sys.search(q["query"], args.depth) for q in queries}
            for name, sys in systems.items()}
    (EVAL_DIR / "runs").mkdir(parents=True, exist_ok=True)
    for name, run in runs.items():
        write_trec(EVAL_DIR / "runs" / f"{name}.round{args.round}.trec", run, name)

    rng = random.Random(410 + args.round)
    rows, overlap = [], []
    for q in queries:
        pool = []
        for name in systems:
            pool.extend(pid for pid, _ in runs[name][q["qid"]])
        unique = [p for p in dict.fromkeys(pool) if p not in judged.get(q["qid"], {})]
        overlap.append(len(unique))
        rng.shuffle(unique)
        for pid in unique:
            p = passages[pid]
            rows.append({"qid": q["qid"], "query": q["query"], "pid": pid,
                         "source_tier": p["tier"], "publisher": p["publisher"], "title": p["title"],
                         "heading_path": p.get("heading_path") or "", "text": p["text"],
                         "url": p["url"] + (p.get("anchor") or "")})

    out = EVAL_DIR / "pools" / f"pool_round{args.round}.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    print(f"pool round {args.round}: {len(queries)} queries, {len(rows)} passages to judge "
          f"(per query min={min(overlap)} mean={sum(overlap) / len(overlap):.1f} "
          f"max={max(overlap)}) -> {out}")


if __name__ == "__main__":
    main()
