"""Fetch 8 CFR sections from the eCFR versioner API (the API requires gzip; requests sends it)."""
from visa_ir.collect.fetch import Fetcher, Record

API = "https://www.ecfr.gov/api/versioner/v1"


def canonical_url(section: str) -> str:
    return f"https://www.ecfr.gov/current/title-8/section-{section}"


def latest_date(fetcher: Fetcher, part: str, section: str) -> str:
    data = fetcher.get(f"{API}/versions/title-8.json", params={"part": part}).json()
    dates = [v["date"] for v in data["content_versions"] if v["identifier"] == section]
    return max(dates)


def collect(src: dict, fetcher: Fetcher) -> list[Record]:
    records = []
    for sec in src["sections"]:
        url = canonical_url(sec["section"])
        rec = fetcher.cached(src["source_id"], url)
        if rec is None and not fetcher.offline:
            date = latest_date(fetcher, sec["part"], sec["section"])
            api_url = f"{API}/full/{date}/title-8.xml?part={sec['part']}&section={sec['section']}"
            resp = fetcher.get(api_url)
            resp.raise_for_status()
            rec = fetcher.store(src["source_id"], url, resp.content, "application/xml", "api",
                                api_url, snapshot_ts=date)
        if rec:
            records.append(rec)
    print(f"[{src['source_id']}] {len(records)} sections")
    return records
