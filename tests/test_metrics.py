import math

import pytest

from visa_ir.eval import metrics as M

RANKED = ["a", "b", "c", "d", "e"]


def test_precision_divides_by_k():
    assert M.precision_at_k(RANKED, {"c"}, 5) == pytest.approx(0.2)
    assert M.precision_at_k(["c"], {"c"}, 5) == pytest.approx(0.2)
    assert M.precision_at_k(RANKED, {"a", "b"}, 1) == 1.0


def test_reciprocal_rank():
    assert M.reciprocal_rank(RANKED, {"c"}) == pytest.approx(1 / 3)
    assert M.reciprocal_rank(RANKED, {"c", "a"}) == 1.0
    assert M.reciprocal_rank(RANKED, {"z"}) == 0.0
    assert M.reciprocal_rank(RANKED, {"e"}, cutoff=3) == 0.0


def test_average_precision_counts_unretrieved_relevant():
    # relevant at ranks 1 and 3, plus one never retrieved: (1/1 + 2/3) / 3
    assert M.average_precision(RANKED, {"a", "c", "z"}) == pytest.approx((1 + 2 / 3) / 3)


def test_ndcg():
    grades = {"a": 0, "b": 2, "c": 1}
    actual = 2 / math.log2(3) + 1 / math.log2(4)
    ideal = 2 / math.log2(2) + 1 / math.log2(3)
    assert M.ndcg_at_k(RANKED, grades, 10) == pytest.approx(actual / ideal)
    assert M.ndcg_at_k(["b", "c"], grades, 10) == pytest.approx(1.0)
    assert M.ndcg_at_k(RANKED, {"a": 0}, 10) == 0.0


def test_thresholds_and_evaluate():
    qrels = {"q1": {"a": 1, "c": 2}, "q2": {"x": 2}}
    run = {"q1": RANKED}
    strict = M.evaluate(run, qrels, threshold=2)
    lenient = M.evaluate(run, qrels, threshold=1)
    assert strict["q1"]["RR@5"] == pytest.approx(1 / 3)
    assert lenient["q1"]["RR@5"] == 1.0
    assert strict["q2"]["RR@5"] == 0.0                      # query missing from run scores 0
    assert M.mean_metrics(strict)["RR@5"] == pytest.approx(1 / 6)
    assert set(strict["q1"]) == {"P@1", "P@3", "P@5", "RR@5", "AP@5", "nDCG@5"}


def test_evaluate_cuts_off_at_pool_depth():
    run = {"q": ["a", "b", "c", "d", "e", "f"]}
    qrels = {"q": {"f": 2}}                                  # relevant only below depth 5
    assert M.evaluate(run, qrels, depth=5)["q"]["RR@5"] == 0.0
    assert M.evaluate(run, qrels, depth=6)["q"]["RR@6"] == pytest.approx(1 / 6)


def test_authority_at_k():
    tiers = {"a": "community", "b": "federal", "c": "regulation", "d": "university", "e": "community"}
    assert M.authority_at_k(RANKED, tiers, 5) == pytest.approx(3 / 5)
