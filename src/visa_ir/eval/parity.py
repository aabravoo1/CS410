"""Sanity check: our BM25 vs Pyserini/Lucene BM25 with the same k1, b and the same terms.

Scores differ by design (Lucene's IDF is log(1 + (N - df + 0.5)/(df + 0.5)); ours is the course's
log((N+1)/df)), so we compare rankings: mean top-10 overlap and mean top-1 agreement.

python -m visa_ir.eval.parity [--n 20]
"""
import argparse
import csv

from visa_ir.config import EVAL_DIR
from visa_ir.index.lucene import LUCENE_DIR
from visa_ir.rank.bm25 import load
from visa_ir.text import normalize


def parity(queries: list[str], k1: float = 1.2, b: float = 0.75, k: int = 10) -> dict:
    from pyserini.search.lucene import LuceneSearcher
    ours = load(k1=k1, b=b)
    lucene = LuceneSearcher(str(LUCENE_DIR))
    lucene.set_bm25(k1, b)
    overlaps, top1 = [], []
    for q in queries:
        a = [p for p, _ in ours.search(q, k)]
        l = [h.docid for h in lucene.search(normalize(q), k)]
        overlaps.append(len(set(a) & set(l)) / k)
        top1.append(float(bool(a) and bool(l) and a[0] == l[0]))
    return {"n": len(queries), "overlap@10": sum(overlaps) / len(overlaps),
            "top1_agreement": sum(top1) / len(top1), "min_overlap": min(overlaps)}


def eval_queries(n: int) -> list[str]:
    with open(EVAL_DIR / "queries.tsv") as f:
        return [r["query"] for r in csv.DictReader(f, delimiter="\t")][:n]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=60)
    print(parity(eval_queries(ap.parse_args().n)))
