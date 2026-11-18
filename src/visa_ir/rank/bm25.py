"""Okapi BM25 over our inverted index, following the course formulation:

    f(q,d) = sum_{w in q∩d} c(w,q) * (k1+1) c(w,d) / (c(w,d) + k1 (1 - b + b |d|/avdl)) * log((N+1)/df(w))

Scoring is term-at-a-time with score accumulators; query terms are processed rarest-first
(lowest df), which is where most of the score mass comes from.
"""
import heapq
import math
from collections import Counter

from visa_ir.index.inverted import InvertedIndex
from visa_ir.text import tokenize


class BM25:
    name = "bm25"

    def __init__(self, index: InvertedIndex, k1: float = 1.2, b: float = 0.75,
                 tokenizer=tokenize):
        self.index, self.k1, self.b, self.tokenizer = index, k1, b, tokenizer
        self._avgdl = index.avgdl
        self._pid_idx = {pid: i for i, pid in enumerate(index.pids)}

    def idf(self, tid: int) -> float:
        return math.log((self.index.N + 1) / self.index.df[tid])

    def _query_terms(self, query: str) -> list[tuple[int, int]]:
        counts = Counter(self.tokenizer(query))
        terms = [(self.index.vocab[t], c) for t, c in counts.items() if t in self.index.vocab]
        return sorted(terms, key=lambda tc: self.index.df[tc[0]])

    def _accumulate(self, query: str, restrict: set[int] | None = None) -> dict[int, float]:
        acc: dict[int, float] = {}
        k1, b, avgdl, dl = self.k1, self.b, self._avgdl, self.index.doc_len
        for tid, qtf in self._query_terms(query):
            idf = self.idf(tid)
            for doc, tf in self.index.postings[tid]:
                if restrict is not None and doc not in restrict:
                    continue
                norm = k1 * (1 - b + b * dl[doc] / avgdl)
                acc[doc] = acc.get(doc, 0.0) + qtf * (k1 + 1) * tf / (tf + norm) * idf
        return acc

    def search(self, query: str, k: int = 10) -> list[tuple[str, float]]:
        acc = self._accumulate(query)
        top = heapq.nlargest(k, acc.items(), key=lambda x: (x[1], -x[0]))
        return [(self.index.pids[d], s) for d, s in top]

    def score(self, query: str, pids: list[str]) -> dict[str, float]:
        idxs = {self._pid_idx[p] for p in pids if p in self._pid_idx}
        acc = self._accumulate(query, restrict=idxs)
        return {p: acc.get(self._pid_idx[p], 0.0) for p in pids if p in self._pid_idx}


def load(k1: float = 1.2, b: float = 0.75) -> BM25:
    return BM25(InvertedIndex.load(), k1=k1, b=b)
