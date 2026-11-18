"""Construct the four compared systems. Defaults are untuned starting points; tuned values
are set after the dev split is labeled."""
from visa_ir.corpus import passage_map
from visa_ir.rank import bm25 as bm25_mod
from visa_ir.rank.dense import DenseRetriever
from visa_ir.rank.hybrid import HybridRanker

DEFAULTS = {"k1": 1.2, "b": 0.75, "lam": 0.5, "gamma": 0.2}
RUN_NAMES = ("bm25", "dense", "hybrid_noauth", "hybrid_auth")


def build_systems(k1=DEFAULTS["k1"], b=DEFAULTS["b"], lam=DEFAULTS["lam"],
                  gamma=DEFAULTS["gamma"]) -> dict:
    passages = passage_map()
    bm25 = bm25_mod.load(k1=k1, b=b)
    dense = DenseRetriever()
    return {
        "bm25": bm25,
        "dense": dense,
        "hybrid_noauth": HybridRanker(bm25, dense, passages, lam=lam, gamma=0.0),
        "hybrid_auth": HybridRanker(bm25, dense, passages, lam=lam, gamma=gamma),
    }
