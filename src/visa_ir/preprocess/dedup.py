"""Exact and near-duplicate passage removal.

Exact duplicates (after whitespace/case normalization) and near-duplicates (Jaccard similarity of
word 5-gram shingles >= 0.9) are dropped within the same source, e.g. boilerplate blocks repeated
on every page of a site. Cross-source duplicates are kept on purpose: a university page quoting
USCIS is exactly the case the authority prior should resolve.
"""
import hashlib
import re
from collections import defaultdict


def _norm(text: str) -> str:
    return re.sub(r"\W+", " ", text.lower()).strip()


def shingles(text: str, k: int = 5) -> set[str]:
    w = _norm(text).split()
    return {" ".join(w[i:i + k]) for i in range(max(1, len(w) - k + 1))}


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


def dedup(passages: list[dict], threshold: float = 0.9) -> tuple[list[dict], dict]:
    seen, kept, stats = set(), [], {"exact": 0, "near": 0}
    for p in passages:
        h = (p["source_id"], hashlib.sha1(_norm(p["text"]).encode()).hexdigest())
        if h in seen:
            stats["exact"] += 1
            continue
        seen.add(h)
        kept.append(p)

    by_source = defaultdict(list)
    for i, p in enumerate(kept):
        by_source[p["source_id"]].append(i)
    drop = set()
    for idxs in by_source.values():
        sh = {i: shingles(kept[i]["text"]) for i in idxs}
        # inverted index over shingles -> candidate pairs only (avoids all-pairs comparison)
        post = defaultdict(list)
        for i in idxs:
            for s in sh[i]:
                post[s].append(i)
        for i in idxs:
            if i in drop:
                continue
            cands = {j for s in sh[i] for j in post[s] if j > i and j not in drop}
            for j in cands:
                if jaccard(sh[i], sh[j]) >= threshold:
                    shorter = i if len(kept[i]["text"]) < len(kept[j]["text"]) else j
                    drop.add(shorter)
                    if shorter == i:
                        break
    stats["near"] = len(drop)
    return [p for i, p in enumerate(kept) if i not in drop], stats
