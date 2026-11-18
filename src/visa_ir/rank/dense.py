"""Dense retrieval with a bi-encoder (BAAI/bge-small-en-v1.5).

Passages and queries are embedded into the same 384-d space and L2-normalized, so the dot product
is cosine similarity: the vector space model with learned instead of term-count dimensions.

python -m visa_ir.rank.dense --build    embeds all passages -> indexes/dense_bge_small.npy
"""
import argparse
import json
import time

import numpy as np

from visa_ir.config import INDEX_DIR
from visa_ir.corpus import index_text, load_passages

MODEL_NAME = "BAAI/bge-small-en-v1.5"
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
EMB_PATH = INDEX_DIR / "dense_bge_small.npy"
PIDS_PATH = INDEX_DIR / "dense_bge_small.pids.json"


def _device() -> str:
    import torch
    if torch.backends.mps.is_available():
        return "mps"
    return "cuda" if torch.cuda.is_available() else "cpu"


def load_model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(MODEL_NAME, device=_device())


def build() -> None:
    t0 = time.time()
    passages = load_passages()
    model = load_model()
    emb = model.encode([index_text(p) for p in passages], batch_size=64,
                       normalize_embeddings=True, show_progress_bar=True)
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    np.save(EMB_PATH, emb.astype(np.float32))
    PIDS_PATH.write_text(json.dumps([p["pid"] for p in passages]))
    print(f"dense: {emb.shape} on {model.device} ({time.time() - t0:.1f}s) -> {EMB_PATH}")


class DenseRetriever:
    name = "dense"

    def __init__(self, model=None):
        self.model = model or load_model()
        self.emb = np.load(EMB_PATH)
        self.pids = json.loads(PIDS_PATH.read_text())
        self._pid_idx = {p: i for i, p in enumerate(self.pids)}
        self._cache: dict[str, np.ndarray] = {}

    def encode_query(self, query: str) -> np.ndarray:
        if query not in self._cache:
            self._cache[query] = self.model.encode(QUERY_PREFIX + query, normalize_embeddings=True)
        return self._cache[query]

    def search(self, query: str, k: int = 10) -> list[tuple[str, float]]:
        scores = self.emb @ self.encode_query(query)
        k = min(k, len(scores))
        top = np.argpartition(-scores, k - 1)[:k]
        top = top[np.argsort(-scores[top], kind="stable")]
        return [(self.pids[i], float(scores[i])) for i in top]

    def score(self, query: str, pids: list[str]) -> dict[str, float]:
        q = self.encode_query(query)
        idx = [self._pid_idx[p] for p in pids if p in self._pid_idx]
        vals = self.emb[idx] @ q
        return {self.pids[i]: float(v) for i, v in zip(idx, vals)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true")
    if ap.parse_args().build:
        build()
