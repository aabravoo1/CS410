"""Construct the four compared systems. Defaults are untuned starting points; tuned values
(eval/tuned.json, written by `visa_ir.eval.tune`) are applied with `build_systems(**tuned_params())`."""
import json

from visa_ir.config import EVAL_DIR
from visa_ir.corpus import passage_map
from visa_ir.rank import bm25 as bm25_mod
from visa_ir.rank.dense import DenseRetriever
from visa_ir.rank.hybrid import HybridRanker

DEFAULTS = {"k1": 1.2, "b": 0.75, "lam": 0.5, "gamma": 0.2}
RUN_NAMES = ("bm25", "dense", "hybrid_noauth", "hybrid_auth")
TUNED_PATH = EVAL_DIR / "tuned.json"
PARAM_KEYS = ("k1", "b", "lam", "gamma", "lam_noauth")


def tuned_params(path=TUNED_PATH) -> dict:
    """Frozen tuned parameters, or {} if tuning has not been run (defaults then apply)."""
    if not path.exists():
        return {}
    data = json.loads(path.read_text())
    return {k: data[k] for k in PARAM_KEYS if k in data}


def build_systems(k1=DEFAULTS["k1"], b=DEFAULTS["b"], lam=DEFAULTS["lam"],
                  gamma=DEFAULTS["gamma"], lam_noauth=None) -> dict:
    passages = passage_map()
    bm25 = bm25_mod.load(k1=k1, b=b)
    dense = DenseRetriever()
    return {
        "bm25": bm25,
        "dense": dense,
        "hybrid_noauth": HybridRanker(bm25, dense, passages,
                                      lam=lam if lam_noauth is None else lam_noauth, gamma=0.0),
        "hybrid_auth": HybridRanker(bm25, dense, passages, lam=lam, gamma=gamma),
    }
