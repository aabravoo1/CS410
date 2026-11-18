import math

import pytest

from visa_ir.index.inverted import InvertedIndex
from visa_ir.rank.bm25 import BM25

DOCS = [("d1", "opt opt work"), ("d2", "cpt work"), ("d3", "opt travel visa stamp")]


@pytest.fixture
def index():
    return InvertedIndex.build(DOCS, tokenizer=str.split)


def test_index_statistics(index):
    assert index.N == 3
    assert index.doc_len == [3, 2, 4]
    assert index.avgdl == pytest.approx(3.0)
    opt = index.vocab["opt"]
    assert index.df[opt] == 2
    assert index.postings[opt] == [(0, 2), (2, 1)]      # sorted by doc, with tf
    assert index.df[index.vocab["cpt"]] == 1


def test_bm25_matches_hand_computation(index):
    k1, b = 1.2, 0.75
    bm = BM25(index, k1=k1, b=b, tokenizer=str.split)
    idf_opt, idf_work = math.log(4 / 2), math.log(4 / 2)

    def term(tf, dl):
        return (k1 + 1) * tf / (tf + k1 * (1 - b + b * dl / 3.0))

    expected_d1 = term(2, 3) * idf_opt + term(1, 3) * idf_work
    expected_d3 = term(1, 4) * idf_opt
    expected_d2 = term(1, 2) * idf_work
    scores = dict(bm.search("opt work", k=10))
    assert scores["d1"] == pytest.approx(expected_d1)
    assert scores["d2"] == pytest.approx(expected_d2)
    assert scores["d3"] == pytest.approx(expected_d3)
    assert bm.search("opt work", k=1)[0][0] == "d1"


def test_bm25_query_term_frequency_and_score_subset(index):
    bm = BM25(index, tokenizer=str.split)
    once = dict(bm.search("visa", 10))["d3"]
    twice = dict(bm.search("visa visa", 10))["d3"]
    assert twice == pytest.approx(2 * once)                 # c(w,q) multiplies the term weight
    sub = bm.score("opt work", ["d2", "d3"])
    full = dict(bm.search("opt work", 10))
    assert sub == pytest.approx({"d2": full["d2"], "d3": full["d3"]})


def test_k1_zero_is_binary_tf(index):
    bm = BM25(index, k1=0.0, b=0.75, tokenizer=str.split)
    # with k1 = 0 the TF component is 1 for any tf > 0
    assert dict(bm.search("opt", 10))["d1"] == pytest.approx(math.log(4 / 2))


def test_unknown_terms_return_nothing(index):
    assert BM25(index, tokenizer=str.split).search("zzz", 10) == []
