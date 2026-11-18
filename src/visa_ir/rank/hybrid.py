"""Hybrid authority-aware ranker: a linear combination of features (as in learning to rank).

    s(d) = (1 - gamma) * [lam * mm(bm25(d)) + (1 - lam) * mm(dense(d))] + gamma * A(d)

Candidates are the union of the BM25 and dense top-n; both scores are computed for every
candidate, then min-max normalized per query (mm) so they are on a comparable scale.
gamma = 0 gives plain lexical+dense fusion (the no-authority ablation).
"""
from visa_ir.rank.authority import Authority


def minmax(scores: dict[str, float]) -> dict[str, float]:
    if not scores:
        return {}
    lo, hi = min(scores.values()), max(scores.values())
    if hi - lo < 1e-12:
        return {p: 0.0 for p in scores}
    return {p: (s - lo) / (hi - lo) for p, s in scores.items()}


class HybridRanker:
    def __init__(self, bm25, dense, passages: dict[str, dict], lam: float = 0.5,
                 gamma: float = 0.2, n_candidates: int = 100, authority: Authority | None = None):
        self.bm25, self.dense, self.passages = bm25, dense, passages
        self.lam, self.gamma, self.n = lam, gamma, n_candidates
        self.authority = authority or Authority()
        self._prior = {pid: self.authority(p) for pid, p in passages.items()}
        self.name = "hybrid_auth" if gamma > 0 else "hybrid_noauth"

    def explain(self, query: str, k: int = 10) -> list[dict]:
        cands = list(dict.fromkeys(
            [p for p, _ in self.bm25.search(query, self.n)] +
            [p for p, _ in self.dense.search(query, self.n)]))
        raw_bm25 = self.bm25.score(query, cands)
        raw_dense = self.dense.score(query, cands)
        nb, nd = minmax(raw_bm25), minmax(raw_dense)
        rows = []
        for p in cands:
            rel = self.lam * nb.get(p, 0.0) + (1 - self.lam) * nd.get(p, 0.0)
            a = self._prior[p]
            rows.append({"pid": p, "final": (1 - self.gamma) * rel + self.gamma * a,
                         "bm25": raw_bm25.get(p, 0.0), "dense": raw_dense.get(p, 0.0),
                         "bm25_norm": nb.get(p, 0.0), "dense_norm": nd.get(p, 0.0),
                         "authority": a})
        rows.sort(key=lambda r: (-r["final"], -r["authority"], r["pid"]))
        return rows[:k]

    def search(self, query: str, k: int = 10) -> list[tuple[str, float]]:
        return [(r["pid"], r["final"]) for r in self.explain(query, k)]
