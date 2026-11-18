from datetime import date

import pytest

from visa_ir.rank.authority import Authority
from visa_ir.rank.hybrid import HybridRanker, minmax


def test_minmax_constant_scores():
    assert minmax({"a": 3.0, "b": 3.0}) == {"a": 0.0, "b": 0.0}
    assert minmax({"a": 1.0, "b": 3.0}) == {"a": 0.0, "b": 1.0}


CFG = {"regulation": 1.0, "federal": 0.9, "university": 0.7, "community_accepted": 0.3,
       "community_other": 0.15, "community_score_bonus": 0.1, "stale_years": 3,
       "stale_penalty": 0.1}


def test_authority_prior():
    auth = Authority(CFG, today=date(2026, 11, 17))
    assert auth({"tier": "regulation"}) == 1.0
    assert auth({"tier": "community", "se_accepted": True, "se_score": 50}) == pytest.approx(0.4)
    assert auth({"tier": "community", "se_accepted": False, "se_score": 0}) == pytest.approx(0.15)
    assert auth({"tier": "university", "last_updated": "2019-01-01"}) == pytest.approx(0.6)


class _Fake:
    def __init__(self, scores):
        self.scores = scores

    def search(self, q, k):
        return sorted(self.scores.items(), key=lambda x: -x[1])[:k]

    def score(self, q, pids):
        return {p: self.scores.get(p, 0.0) for p in pids}


def test_hybrid_authority_breaks_relevance_ties():
    passages = {"forum": {"tier": "community"}, "uscis": {"tier": "federal"}}
    bm25 = _Fake({"forum": 2.0, "uscis": 1.0})
    dense = _Fake({"forum": 0.5, "uscis": 0.9})
    auth = Authority(CFG, today=date(2026, 11, 17))
    no_auth = HybridRanker(bm25, dense, passages, lam=0.5, gamma=0.0, authority=auth)
    with_auth = HybridRanker(bm25, dense, passages, lam=0.5, gamma=0.3, authority=auth)
    assert no_auth.name == "hybrid_noauth" and with_auth.name == "hybrid_auth"
    # without authority the two are tied at 0.5 and tie-break goes to the higher authority
    assert [p for p, _ in no_auth.search("q", 2)] == ["uscis", "forum"]
    top = with_auth.explain("q", 2)[0]
    assert top["pid"] == "uscis" and top["final"] == pytest.approx(0.7 * 0.5 + 0.3 * 0.9)
