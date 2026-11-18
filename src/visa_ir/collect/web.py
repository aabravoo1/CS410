"""Breadth-first crawler for official web sources (federal agencies, university ISSS offices)."""
import re
from collections import deque
from urllib.parse import urljoin, urlparse, urlunparse

from bs4 import BeautifulSoup

from visa_ir.collect.fetch import Fetcher, Record
from visa_ir.config import RAW_DIR

RELEVANCE = re.compile(
    r"\b(f-?1|opt|cpt|stem|i-?20|sevis|employment|practical training|maintain\w* status|"
    r"travel|transfer|grace period|full course|reduced course|dso|unemployment)\b", re.I)


def normalize_url(url: str) -> str:
    p = urlparse(url)
    return urlunparse(("https", p.netloc.lower(), p.path or "/", "", "", ""))


def is_relevant(html: str, min_hits: int = 3) -> bool:
    text = BeautifulSoup(html, "lxml").get_text(" ")
    return len({m.group(0).lower() for m in RELEVANCE.finditer(text)}) >= min_hits


def extract_links(html: str, base_url: str) -> list[str]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if href.startswith(("mailto:", "tel:", "javascript:")):
            continue
        out.append(normalize_url(urljoin(base_url, href)))
    return out


def crawl(src: dict, fetcher: Fetcher) -> list[Record]:
    """Fetch the seeds of one source, then follow in-scope links up to max_depth."""
    source_id, method = src["source_id"], src["method"]
    prefixes = src.get("crawl_prefix", [])
    include = re.compile(src["include"], re.I) if src.get("include") else None
    exclude = re.compile(src["exclude"], re.I) if src.get("exclude") else None
    max_depth, max_pages = src.get("max_depth", 0), src.get("max_pages", 80)

    def in_scope(url: str) -> bool:
        if not any(url.startswith(p) for p in prefixes):
            return False
        if url.lower().endswith((".jpg", ".png", ".gif", ".zip", ".docx", ".xlsx", ".ics")):
            return False
        if include and not include.search(url):
            return False
        return not (exclude and exclude.search(url))

    seeds = [normalize_url(u) if not u.lower().endswith(".pdf") else u for u in src["seeds"]]
    queue = deque((u, 0, True) for u in seeds)
    seen, records = set(seeds), []
    while queue and len(records) < max_pages:
        url, depth, is_seed = queue.popleft()
        rec = fetcher.fetch(url, source_id, method)
        if rec is None:
            continue
        if rec.content_type.startswith("application/pdf") or rec.path.endswith(".pdf"):
            records.append(rec)
            continue
        html = (RAW_DIR / rec.path).read_text(errors="ignore")
        if is_seed or is_relevant(html):
            records.append(rec)
        if depth < max_depth:
            for link in extract_links(html, url):
                if link not in seen and in_scope(link):
                    seen.add(link)
                    queue.append((link, depth + 1, False))
    print(f"[{source_id}] {len(records)} pages")
    return records
