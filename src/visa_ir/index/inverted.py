"""In-memory inverted index (dictionary + postings lists), persisted with pickle.

    vocab[term] -> term_id
    postings[term_id] = [(doc_idx, tf), ...]   sorted by doc_idx
    df[term_id], doc_len[doc_idx], avgdl, N

python -m visa_ir.index.inverted   builds indexes/inverted.pkl from passages.jsonl
"""
import pickle
import time
from collections import Counter
from dataclasses import dataclass, field

from visa_ir.config import INDEX_DIR
from visa_ir.corpus import index_text, load_passages
from visa_ir.text import tokenize

INDEX_PATH = INDEX_DIR / "inverted.pkl"


@dataclass
class InvertedIndex:
    pids: list[str] = field(default_factory=list)
    vocab: dict[str, int] = field(default_factory=dict)
    postings: list[list[tuple[int, int]]] = field(default_factory=list)
    df: list[int] = field(default_factory=list)
    doc_len: list[int] = field(default_factory=list)

    @property
    def N(self) -> int:
        return len(self.pids)

    @property
    def avgdl(self) -> float:
        return sum(self.doc_len) / max(1, self.N)

    def add(self, pid: str, tokens: list[str]) -> None:
        doc_idx = len(self.pids)
        self.pids.append(pid)
        self.doc_len.append(len(tokens))
        # documents arrive in increasing doc_idx order, so every postings list stays sorted
        for term, tf in Counter(tokens).items():
            tid = self.vocab.get(term)
            if tid is None:
                tid = self.vocab[term] = len(self.postings)
                self.postings.append([])
                self.df.append(0)
            self.postings[tid].append((doc_idx, tf))
            self.df[tid] += 1

    @classmethod
    def build(cls, docs: list[tuple[str, str]], tokenizer=tokenize) -> "InvertedIndex":
        idx = cls()
        for pid, text in docs:
            idx.add(pid, tokenizer(text))
        return idx

    def save(self, path=INDEX_PATH) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "wb") as f:
            pickle.dump(self, f)

    @staticmethod
    def load(path=INDEX_PATH) -> "InvertedIndex":
        with open(path, "rb") as f:
            return pickle.load(f)


def main() -> None:
    # import through the package so pickle records visa_ir.index.inverted, not __main__
    from visa_ir.index.inverted import InvertedIndex as Index
    t0 = time.time()
    passages = load_passages()
    idx = Index.build([(p["pid"], index_text(p)) for p in passages])
    idx.save()
    n_post = sum(len(p) for p in idx.postings)
    print(f"inverted index: N={idx.N} vocab={len(idx.vocab)} postings={n_post} "
          f"avgdl={idx.avgdl:.1f} ({time.time() - t0:.1f}s) -> {INDEX_PATH}")


if __name__ == "__main__":
    main()
