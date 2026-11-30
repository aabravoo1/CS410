"""Raw cache -> documents.jsonl -> passages.jsonl.   python -m visa_ir.preprocess.run [--force]"""
import argparse
import csv
import hashlib
import json
import re
import sys
from collections import Counter

from visa_ir import freeze
from visa_ir.config import DOCUMENTS, EVAL_DIR, MANIFEST, PASSAGES, load_sources
from visa_ir.preprocess import clean
from visa_ir.preprocess.dedup import dedup
from visa_ir.preprocess.segment import segment


def heldout_question_ids() -> set[str]:
    """Stack Exchange threads whose question is used as an evaluation query (leakage guard)."""
    path = EVAL_DIR / "queries.tsv"
    if not path.exists():
        return set()
    with open(path) as f:
        return {r["se_question_id"] for r in csv.DictReader(f, delimiter="\t")
                if r.get("se_question_id")}


def build_documents() -> list[dict]:
    cfg = {s["source_id"]: s for s in load_sources()["sources"]}
    records = [json.loads(line) for line in MANIFEST.read_text().splitlines()]
    docs, seen = [], set()
    for rec in records:
        src = cfg.get(rec["source_id"])
        if src is None or (src.get("exclude") and re.search(src["exclude"], rec["url"], re.I)):
            continue
        base = {"source_id": src["source_id"], "tier": src["tier"],
                "publisher": src["publisher"], "url": rec["url"],
                "snapshot_ts": rec["snapshot_ts"] if rec["fetched_from"] == "wayback" else None}
        if src["method"] == "ecfr_api":
            section = rec["url"].rsplit("section-", 1)[1]
            keep = next(s["keep"] for s in src["sections"] if s["section"] == section)
            sections = clean.ecfr_sections(clean.read_raw(rec["path"]), section, keep)
            docs.append({**base, "doc_id": f"ecfr-{section}", "title": f"8 CFR {section}",
                         "last_updated": rec["snapshot_ts"], "sections": sections})
        elif src["method"] == "se_api":
            for d in clean.se_documents(clean.load_json(rec["path"]), src["min_answer_score"]):
                if d["doc_id"] not in seen:
                    seen.add(d["doc_id"])
                    docs.append({**base, **d})
        elif rec["path"].endswith(".pdf"):
            sections = clean.pdf_sections(clean.read_raw(rec["path"]))
            title = "Instructions for Form I-765" if "i-765" in rec["url"] else rec["url"]
            docs.append({**base, "doc_id": f"{src['source_id']}-{_h(rec['url'])}", "title": title,
                         "last_updated": None, "sections": sections})
        else:
            html = clean.read_raw(rec["path"]).decode("utf-8", errors="ignore")
            title, sections, updated = clean.html_sections(html, src.get("content_selector"))
            docs.append({**base, "doc_id": f"{src['source_id']}-{_h(rec['url'])}", "title": title,
                         "last_updated": updated, "sections": sections})
    return [d for d in docs if d["sections"]]


def _h(url: str) -> str:
    return hashlib.sha1(url.encode()).hexdigest()[:10]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true",
                    help="overwrite frozen passages (invalidates existing judgments)")
    force = ap.parse_args().force
    docs = build_documents()
    DOCUMENTS.parent.mkdir(parents=True, exist_ok=True)
    with open(DOCUMENTS, "w") as f:
        for d in docs:
            f.write(json.dumps(d) + "\n")

    heldout = heldout_question_ids()
    passages = [p for d in docs for p in segment(d)]
    leaked = [p for p in passages if p.get("question_id") in heldout]
    passages = [p for p in passages if p.get("question_id") not in heldout]
    passages, stats = dedup(passages)
    content = "".join(json.dumps(p) + "\n" for p in passages)
    frozen = freeze.load()
    if (frozen and not force
            and hashlib.sha256(content.encode()).hexdigest() != frozen["passages_sha256"]):
        sys.exit(f"Refusing to overwrite frozen passages: the rebuilt corpus differs from "
                 f"eval/FROZEN.json (frozen on {frozen['frozen_on']}). Judgments refer to the "
                 f"frozen passage IDs. Use the committed data/processed/passages.jsonl, or rerun "
                 f"with --force and re-freeze (this invalidates existing judgments).")
    PASSAGES.write_text(content)

    print(f"documents: {len(docs)}   passages: {len(passages)}   "
          f"dedup removed: exact={stats['exact']} near={stats['near']}   "
          f"held-out SE passages removed: {len(leaked)}")
    by_doc = Counter(d["tier"] for d in docs)
    by_pas = Counter(p["tier"] for p in passages)
    by_src = Counter(p["source_id"] for p in passages)
    for tier in ("regulation", "federal", "university", "community"):
        print(f"  {tier:11s} docs={by_doc[tier]:4d} passages={by_pas[tier]:5d}")
    for sid, n in sorted(by_src.items()):
        print(f"    {sid:14s} {n}")
    lengths = sorted(len(p["text"].split()) for p in passages)
    print(f"  passage words: median={lengths[len(lengths) // 2]} max={lengths[-1]}")


if __name__ == "__main__":
    main()
