import pytest
from fastapi.testclient import TestClient

from visa_ir.app import main as app_main
from visa_ir.eval import significance, tune

ROWS = [{"pid": "a", "bm25_norm": 1.0, "dense_norm": 0.0, "authority": 0.3},
        {"pid": "b", "bm25_norm": 0.0, "dense_norm": 1.0, "authority": 0.9}]


def test_combine_matches_hybrid_formula():
    assert tune.combine(ROWS, lam=1.0, gamma=0.0) == ["a", "b"]
    assert tune.combine(ROWS, lam=0.0, gamma=0.0) == ["b", "a"]
    assert tune.combine(ROWS, lam=1.0, gamma=0.5) == ["a", "b"]    # 0.65 vs 0.45
    assert tune.combine(ROWS, lam=1.0, gamma=0.9) == ["b", "a"]    # authority dominates


def test_objective_and_best_prefers_first_on_ties():
    qrels = {"q": {"a": 2, "b": 0}}
    assert tune.objective({"q": ["b", "a"]}, qrels) == (0.5, 0.2)
    assert tune.best({(1,): (0.5, 0.2), (2,): (0.5, 0.2), (3,): (0.4, 0.9)}) == (1,)


def test_paired_tests():
    t = significance.paired_tests([1, 1, 1, 1, 1, 1], [0, 0, 0, 0, 0, 0])
    assert (t["wins"], t["losses"], t["ties"]) == (6, 0, 0)
    assert t["p_sign"] == pytest.approx(2 * 0.5 ** 6) and t["p_wilcoxon"] < 0.05
    same = significance.paired_tests([1, 0], [1, 0])
    assert same["p_wilcoxon"] == 1.0 and same["p_sign"] == 1.0


def test_report_lists_pairs():
    rows = [{"threshold": "strict", "system": s, "qid": f"Q{i}", "RR@5": str(v), "P@5": str(v)}
            for s, v in [("hybrid_auth", 1), ("bm25", 0)] for i in range(6)]
    out = significance.report(rows)
    assert [r["pair"] for r in out] == ["hybrid_auth vs bm25"] * 2
    assert (out[0]["wins"], out[0]["losses"], out[0]["ties"]) == (6, 0, 0)


class StubSystem:
    def __init__(self, pids):
        self.pids = pids

    def search(self, q, k):
        return [(p, 1.0 / (i + 1)) for i, p in enumerate(self.pids[:k])]


def test_app_shows_four_rankers_side_by_side(monkeypatch):
    p0, p1 = list(app_main.passage_map())[:2]
    systems = {"bm25": StubSystem([p0, p1]), "dense": StubSystem([p1, p0]),
               "hybrid_noauth": StubSystem([p0]), "hybrid_auth": StubSystem([p1])}
    monkeypatch.setattr(app_main, "get_systems", lambda: systems)
    client = TestClient(app_main.app)

    data = client.get("/api/search", params={"q": "opt <b>", "k": 2}).json()
    assert "not legal advice" in data["disclaimer"]
    assert set(data["results"]) == set(systems)
    first = data["results"]["bm25"][0]
    assert first["pid"] == p0 and first["also"]["dense"] == 2 and first["also"]["hybrid_noauth"] == 1

    page = client.get("/", params={"q": "opt <b>"}).text
    assert "not legal advice" in page and "&lt;b&gt;" in page and "<b>" not in page.split("<form>")[1]
    assert client.get("/").status_code == 200
