"""Polite, cached HTTP fetching with an Internet Archive fallback.

Every fetched page is cached under data/raw/<source_id>/<sha1(url)>.<ext> and recorded in
data/raw/manifest.jsonl, so re-running collection is fully offline once the cache is warm.
"""
import hashlib
import json
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from urllib import robotparser
from urllib.parse import urlparse

import requests

from visa_ir.config import MANIFEST, RAW_DIR, USER_AGENT

WAYBACK_CDX = "https://web.archive.org/cdx/search/cdx"
WAYBACK_RAW = "https://web.archive.org/web/{ts}id_/{url}"


@dataclass
class Record:
    source_id: str
    url: str                # canonical (live) URL, used for citations
    fetched_from: str       # live | wayback | api
    fetched_url: str
    snapshot_ts: str | None
    status: int
    path: str               # cache file, relative to data/raw
    sha256: str
    content_type: str
    retrieved_at: str


def url_key(url: str) -> str:
    return hashlib.sha1(url.encode()).hexdigest()


class Fetcher:
    def __init__(self, delay: float = 1.5, timeout: int = 45, offline: bool = False):
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT})
        self.delay = delay
        self.timeout = timeout
        self.offline = offline
        self._last_hit: dict[str, float] = {}
        self._robots: dict[str, robotparser.RobotFileParser | None] = {}
        self.manifest: dict[tuple[str, str], Record] = {}
        if MANIFEST.exists():
            for line in MANIFEST.read_text().splitlines():
                rec = Record(**json.loads(line))
                self.manifest[(rec.source_id, rec.url)] = rec

    # ---------------------------------------------------------------- helpers
    def _throttle(self, url: str) -> None:
        host = urlparse(url).netloc
        wait = self.delay - (time.time() - self._last_hit.get(host, 0))
        if wait > 0:
            time.sleep(wait)
        self._last_hit[host] = time.time()

    def allowed(self, url: str) -> bool:
        parts = urlparse(url)
        base = f"{parts.scheme}://{parts.netloc}"
        if base not in self._robots:
            rp = robotparser.RobotFileParser()
            try:
                resp = self.session.get(base + "/robots.txt", timeout=self.timeout)
                rp.parse(resp.text.splitlines() if resp.status_code == 200 else [])
                self._robots[base] = rp
            except requests.RequestException:
                self._robots[base] = None
        rp = self._robots[base]
        return True if rp is None else rp.can_fetch(USER_AGENT, url)

    def get(self, url: str, **kwargs) -> requests.Response:
        self._throttle(url)
        for attempt in range(3):
            try:
                return self.session.get(url, timeout=self.timeout, **kwargs)
            except requests.RequestException:
                if attempt == 2:
                    raise
                time.sleep(5 * (attempt + 1))

    def latest_snapshot(self, url: str) -> str | None:
        params = {"url": url, "output": "json", "filter": "statuscode:200",
                  "fl": "timestamp", "limit": "-1"}
        try:
            resp = self.get(WAYBACK_CDX, params=params)
            rows = resp.json() if resp.status_code == 200 and resp.text.strip() else []
        except (requests.RequestException, ValueError):
            return None
        return rows[-1][0] if len(rows) > 1 else None

    # ------------------------------------------------------------------- main
    def cached(self, source_id: str, url: str) -> Record | None:
        rec = self.manifest.get((source_id, url))
        if rec and (RAW_DIR / rec.path).exists():
            return rec
        return None

    def fetch(self, url: str, source_id: str, method: str = "live") -> Record | None:
        """method: live | wayback | auto (live, falling back to wayback on failure)."""
        rec = self.cached(source_id, url)
        if rec or self.offline:
            return rec

        resp, fetched_from, ts = None, None, None
        if method in ("live", "auto") and self.allowed(url):
            try:
                r = self.get(url)
                if r.status_code == 200 and r.content:
                    resp, fetched_from = r, "live"
            except requests.RequestException:
                pass
        if resp is None and method in ("wayback", "auto"):
            ts = self.latest_snapshot(url)
            if ts:
                r = self.get(WAYBACK_RAW.format(ts=ts, url=url))
                if r.status_code == 200 and r.content:
                    resp, fetched_from = r, "wayback"
        if resp is None:
            print(f"  [skip] {url} ({method}: no content)")
            return None
        return self.store(source_id, url, resp.content, resp.headers.get("Content-Type", ""),
                          fetched_from, resp.url, ts, resp.status_code)

    def store(self, source_id, url, content: bytes, content_type, fetched_from,
              fetched_url, snapshot_ts=None, status=200) -> Record:
        ctype = content_type.split(";")[0].strip().lower()
        ext = ("pdf" if "pdf" in ctype or url.lower().endswith(".pdf")
               else "json" if "json" in ctype else "xml" if "xml" in ctype else "html")
        rel = f"{source_id}/{url_key(url)}.{ext}"
        (RAW_DIR / source_id).mkdir(parents=True, exist_ok=True)
        (RAW_DIR / rel).write_bytes(content)
        rec = Record(source_id, url, fetched_from, fetched_url, snapshot_ts, status, rel,
                     hashlib.sha256(content).hexdigest(), ctype,
                     datetime.now(timezone.utc).isoformat(timespec="seconds"))
        self.manifest[(source_id, url)] = rec
        self.save_manifest()
        return rec

    def save_manifest(self) -> None:
        MANIFEST.parent.mkdir(parents=True, exist_ok=True)
        rows = sorted(self.manifest.values(), key=lambda r: (r.source_id, r.url))
        MANIFEST.write_text("".join(json.dumps(asdict(r)) + "\n" for r in rows))
