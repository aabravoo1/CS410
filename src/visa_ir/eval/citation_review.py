"""Qualitative citation review (plan Step 8/9).

Takes 15 test queries (one per category, plus extras) and the top 3 results of hybrid_auth and
bm25, then scores each citation 0-2 on five criteria:

  link      the cited URL resolves right now (2 = 200, 1 = blocked to scripts: 403/429/redirect
            to another page, 0 = error or 404)
  on_page   the passage text is on the live page, checked by searching the page text for the
            passage's opening words, the same words the #:~:text= fragment highlights
            (2 = opening found, 1 = only a later part found, 0 = not found,
             blank = page could not be fetched, needs a browser check)
  official  2 = regulation or federal, 1 = university international office, 0 = community forum
  current   judged by hand from eval/citation_review/currency.tsv (pid, score, note)
  label     2 = the citation label (cite, or title and heading path) is precise and matches
            the passage, 1 = generic or only partly matching, 0 = misleading

python -m visa_ir.eval.citation_review select      # write the review sheet with automatic scores
python -m visa_ir.eval.citation_review report      # tables for the report (needs the sheet)
"""
import argparse
import csv
import html
import json
import random
import re
import time
from collections import defaultdict
from pathlib import Path

import requests
from urllib.parse import urlparse
from bs4 import BeautifulSoup

from visa_ir.config import EVAL_DIR, USER_AGENT
from visa_ir.corpus import passage_map
from visa_ir.eval.pool import load_queries

SYSTEMS = ("hybrid_auth", "bm25")
TOP = 3
N_QUERIES = 15
SEED = 410
REVIEW_DIR = EVAL_DIR / "citation_review"
SHEET = REVIEW_DIR / "citation_review.csv"
CACHE = REVIEW_DIR / "live_cache.json"
CURRENCY = REVIEW_DIR / "currency.tsv"
CRITERIA = ("link", "on_page", "official", "current", "label")
OFFICIAL = {"regulation": 2, "federal": 2, "university": 1, "community": 0}
DELAY = 1.5


def norm(text: str) -> str:
    text = html.unescape(text).replace("’", "'").replace("‘", "'")
    text = text.replace("“", '"').replace("”", '"').replace("—", "-").replace("–", "-")
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def pick_queries() -> list[dict]:
    test = sorted((q for q in load_queries() if q["split"] == "test"), key=lambda q: q["qid"])
    rng = random.Random(SEED)
    by_cat = defaultdict(list)
    for q in test:
        by_cat[q["category"]].append(q)
    chosen = [rng.choice(qs) for _, qs in sorted(by_cat.items())]
    rest = [q for q in test if q not in chosen]
    chosen += rng.sample(rest, N_QUERIES - len(chosen))
    return sorted(chosen, key=lambda q: q["qid"])


def read_run(system: str) -> dict[str, list[str]]:
    run = defaultdict(list)
    for line in open(EVAL_DIR / "runs" / f"{system}.test.trec"):
        qid, _, pid, *_ = line.split()
        run[qid].append(pid)
    return run


# ----------------------------------------------------------------------------- live checks
def _load_cache() -> dict:
    return json.loads(CACHE.read_text()) if CACHE.exists() else {}


def fetch_live(url: str, cache: dict) -> dict:
    """{'status': int|None, 'final_url': str, 'text': normalized page text} for a citation URL."""
    base = url.split("#")[0]
    if base in cache:
        return cache[base]
    se = re.match(r"https://(\w+)\.stackexchange\.com/a/(\d+)", base)
    ecfr = re.match(r"https://www\.ecfr\.gov/current/title-(\d+)/section-([\d.]+)", base)
    try:
        if ecfr:  # eCFR serves a bot-check page to scripts; the versioner API returns the current text
            part = ecfr[2].split(".")[0]
            titles = requests.get("https://www.ecfr.gov/api/versioner/v1/titles.json", timeout=30).json()["titles"]
            issued = next(t["latest_issue_date"] for t in titles if str(t["number"]) == ecfr[1])
            r = requests.get(f"https://www.ecfr.gov/api/versioner/v1/full/{issued}/title-{ecfr[1]}.xml",
                             params={"part": part, "section": ecfr[2]}, timeout=60,
                             headers={"User-Agent": USER_AGENT})
            text = norm(BeautifulSoup(r.text, "xml").get_text(" ")) if r.ok else ""
            out = {"status": r.status_code, "final_url": base, "text": text, "via": f"api {issued}"}
        elif se:    # Stack Exchange blocks scripted page loads; its API gives the answer body
            r = requests.get(f"https://api.stackexchange.com/2.3/answers/{se[2]}",
                             params={"site": se[1], "filter": "withbody"}, timeout=30)
            items = r.json().get("items", []) if r.ok else []
            body = BeautifulSoup(items[0]["body"], "lxml").get_text(" ") if items else ""
            out = {"status": 200 if items else 404, "final_url": base, "text": norm(body), "via": "api"}
        else:
            r = requests.get(base, timeout=30, headers={"User-Agent": USER_AGENT}, allow_redirects=True)
            text = norm(BeautifulSoup(r.text, "lxml").get_text(" ")) if r.ok else ""
            out = {"status": r.status_code, "final_url": r.url, "text": text, "via": "http"}
    except requests.RequestException as e:
        out = {"status": None, "final_url": base, "text": "", "via": type(e).__name__}
    time.sleep(DELAY)
    cache[base] = out
    return out


def score_link(live: dict, url: str) -> int:
    s = live["status"]
    if s == 200:
        moved = urlparse(live["final_url"]).netloc != urlparse(url).netloc
        return 1 if moved else 2
    if s in (401, 403, 429):
        return 1
    return 0


def score_on_page(live: dict, passage_text: str) -> int | None:
    if live["status"] != 200 or not live["text"]:
        return None
    words = norm(re.sub(r"^[-•\s]+", "", passage_text)).split()
    if " ".join(words[:7]) in live["text"]:
        return 2
    later = [" ".join(words[i:i + 7]) for i in range(7, max(8, len(words) - 6), 7)]
    return 1 if any(w in live["text"] for w in later) else 0


def score_label(p: dict) -> tuple[int, str]:
    if p.get("cite"):
        return 2, ""
    label = norm(" ".join(x for x in (p["title"], p.get("heading_path") or "") if x)).split()
    stop = {"the", "and", "for", "of", "to", "a", "in", "on", "f", "1", "or", "your", "you", "i"}
    label = [w for w in label if w not in stop and len(w) > 2]
    body = set(norm(p["text"]).split())
    hit = sum(w in body for w in label) / max(1, len(label))
    if p["tier"] == "community":
        return 2, ""                       # label = the question title; link goes to the answer
    if p.get("heading_path") and hit >= 0.25:
        return 2, ""
    return 1, f"label words found in passage: {hit:.0%}"


def load_currency() -> dict[str, tuple[str, str]]:
    if not CURRENCY.exists():
        return {}
    with open(CURRENCY, encoding="utf-8") as f:
        return {r["pid"]: (r["score"], r["note"]) for r in csv.DictReader(f, delimiter="\t")}


# ------------------------------------------------------------------------------------ commands
def select() -> None:
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    passages = passage_map()
    runs = {s: read_run(s) for s in SYSTEMS}
    qrels = defaultdict(dict)
    for line in open(EVAL_DIR / "qrels.tsv"):
        q, _, pid, g = line.split()
        qrels[q][pid] = g
    cache, currency = _load_cache(), load_currency()
    rows = []
    for q in pick_queries():
        for system in SYSTEMS:
            for rank, pid in enumerate(runs[system][q["qid"]][:TOP], 1):
                p = passages[pid]
                url = p["url"] + (p.get("anchor") or "")
                live = fetch_live(url, cache)
                label, label_note = score_label(p)
                cur = currency.get(pid, ("", ""))
                on_page = score_on_page(live, p["text"])
                rows.append({
                    "qid": q["qid"], "category": q["category"], "query": q["query"], "system": system,
                    "rank": rank, "pid": pid, "tier": p["tier"], "publisher": p["publisher"],
                    "label": p.get("cite") or " > ".join(x for x in (p["title"], p.get("heading_path")) if x),
                    "grade": qrels[q["qid"]].get(pid, ""), "url": url,
                    "http_status": live["status"] or "", "snapshot_ts": p.get("snapshot_ts") or "",
                    "link": score_link(live, url), "on_page": "" if on_page is None else on_page,
                    "official": OFFICIAL[p["tier"]], "current": cur[0], "label_score": label,
                    "notes": "; ".join(x for x in (label_note, cur[1]) if x),
                    "excerpt": " ".join(p["text"].split())[:200]})
        CACHE.write_text(json.dumps(cache))
    with open(SHEET, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} citations, {len({r['pid'] for r in rows})} unique passages -> {SHEET}")


def _mean(vals):
    vals = [float(v) for v in vals if v != ""]
    return f"{sum(vals) / len(vals):.2f}" if vals else "n/a"


def report() -> None:
    rows = list(csv.DictReader(open(SHEET, encoding="utf-8")))
    cols = {"link": "link", "on_page": "on_page", "official": "official", "current": "current",
            "label": "label_score"}
    lines = [f"# Citation review: {len({r['qid'] for r in rows})} test queries, {len(rows)} citations", "",
             "Mean score per criterion (0-2). `on_page` ignores citations whose page could not be fetched; "
             "`current` ignores citations not yet scored by hand.", "",
             "| System | n | " + " | ".join(cols) + " |", "|---|---|" + "---|" * len(cols)]
    for s in SYSTEMS:
        sub = [r for r in rows if r["system"] == s]
        lines.append(f"| {s} | {len(sub)} | " + " | ".join(_mean(r[c] for r in sub) for c in cols.values()) + " |")
    lines += ["", "## By source tier", "", "| Tier | n | " + " | ".join(cols) + " |", "|---|---|" + "---|" * len(cols)]
    for t in ("regulation", "federal", "university", "community"):
        sub = [r for r in rows if r["tier"] == t]
        if sub:
            lines.append(f"| {t} | {len(sub)} | " + " | ".join(_mean(r[c] for r in sub) for c in cols.values()) + " |")
    lines += ["", "## Citations that need a browser check", "",
              "| qid | system | rank | label | status | problem |", "|---|---|---|---|---|---|"]
    for r in rows:
        problem = []
        if r["link"] != "2":
            problem.append(f"link={r['link']}")
        if r["on_page"] in ("", "0", "1"):
            problem.append("on_page=" + (r["on_page"] or "unchecked"))
        if problem:
            lines.append(f"| {r['qid']} | {r['system']} | {r['rank']} | {r['label'][:60]} | "
                         f"{r['http_status']} | {', '.join(problem)} |")
    out = EVAL_DIR / "results" / "citation_review_tables.md"
    out.write_text("\n".join(lines) + "\n")
    print(f"-> {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["select", "report"])
    args = ap.parse_args()
    {"select": select, "report": report}[args.command]()
