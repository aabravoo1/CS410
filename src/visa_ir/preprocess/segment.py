"""Split documents into retrieval passages (~200 words, sentence-aligned, 50-word overlap)."""
import re
from urllib.parse import quote

TARGET, MAX_WORDS, OVERLAP, MIN_WORDS = 200, 220, 50, 40


def split_sentences(text: str) -> list[str]:
    """Sentence split that also treats line breaks (list items, table rows) as boundaries."""
    out = []
    for line in text.split("\n"):
        parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9(\"'])", " ".join(line.split()))
        out.extend(p.strip() for p in parts if p.strip())
    return out


def window(text: str, target: int = TARGET, max_words: int = MAX_WORDS,
           overlap: int = OVERLAP) -> list[str]:
    """Sliding window over sentences: chunks of ~target words, consecutive chunks share
    ~overlap words. Text at or below max_words is returned as one chunk."""
    if len(text.split()) <= max_words:
        return [text]
    sents = split_sentences(text)
    chunks, start = [], 0
    while start < len(sents):
        end, n = start, 0
        while end < len(sents) and (n == 0 or n + len(sents[end].split()) <= target):
            n += len(sents[end].split())
            end += 1
        chunks.append("\n".join(sents[start:end]))
        if end >= len(sents):
            break
        # step back so the next chunk starts ~overlap words before `end`
        back, m = end, 0
        while back > start + 1 and m < overlap:
            back -= 1
            m += len(sents[back].split())
        start = back if back > start else end
    return chunks


def text_fragment(text: str, n_words: int = 7) -> str:
    """URL text fragment (#:~:text=...) that makes the browser scroll to and highlight the passage."""
    words = re.sub(r"^[-•\s]+", "", text).split()[:n_words]
    return "#:~:text=" + quote(" ".join(words), safe="")


def _merge_short(sections: list[dict], key=None) -> list[dict]:
    """Merge sections under MIN_WORDS into the following section (same `key` group only)."""
    out, carry = [], None
    for s in sections:
        s = dict(s)
        if carry is not None and (key is None or carry.get(key) == s.get(key)):
            s["text"] = carry["text"] + "\n" + s["text"]
            s["heading_path"] = carry["heading_path"] or s["heading_path"]
            for k in ("cite", "anchor"):
                if k in carry:
                    s[k] = carry[k]
            carry = None
        elif carry is not None:
            out.append(carry)
            carry = None
        if len(s["text"].split()) < MIN_WORDS:
            carry = s
        else:
            out.append(s)
    if carry is not None:
        if out and (key is None or out[-1].get(key) == carry.get(key)):
            out[-1]["text"] += "\n" + carry["text"]
        else:
            out.append(carry)
    return out


def _merge_regulation(sections: list[dict]) -> list[dict]:
    """Merge consecutive CFR paragraphs up to ~TARGET words without crossing a level-2 group
    such as (f)(10) -> (f)(11). The merged unit is cited by its first paragraph."""
    out = []
    for s in sections:
        if (out and out[-1]["group"] == s["group"]
                and len(out[-1]["text"].split()) + len(s["text"].split()) <= TARGET):
            out[-1]["text"] += "\n" + s["text"]
        else:
            out.append(dict(s))
    return out


def segment(doc: dict) -> list[dict]:
    sections = doc["sections"]
    if doc["tier"] == "regulation":
        sections = _merge_regulation(sections)
    else:
        sections = _merge_short(sections)

    meta = doc.get("meta", {})
    passages = []
    for s in sections:
        for chunk in window(s["text"]):
            if len(chunk.split()) < 8:
                continue
            anchor = s.get("anchor") or text_fragment(chunk)
            passages.append({
                "pid": f"{doc['doc_id']}-p{len(passages):03d}",
                "doc_id": doc["doc_id"], "source_id": doc["source_id"], "tier": doc["tier"],
                "publisher": doc["publisher"], "title": doc["title"],
                "heading_path": s.get("heading_path", ""), "text": chunk,
                "url": doc["url"], "anchor": anchor, "cite": s.get("cite"),
                "last_updated": doc.get("last_updated"), "snapshot_ts": doc.get("snapshot_ts"),
                "se_score": meta.get("se_score"), "se_accepted": meta.get("se_accepted"),
                "question_id": meta.get("question_id"), "author": meta.get("author"),
            })
    return passages
