"""Collect F-1 related questions and answers through the Stack Exchange API (CC BY-SA 4.0)."""
import json
import time

from visa_ir.collect.fetch import Fetcher, Record

API = "https://api.stackexchange.com/2.3"
MAX_PAGES = 5


def _paged(fetcher: Fetcher, path: str, params: dict) -> list[dict]:
    items, page = [], 1
    while page <= MAX_PAGES:
        data = fetcher.get(f"{API}/{path}", params={**params, "page": page, "pagesize": 100}).json()
        if "error_id" in data:
            raise RuntimeError(f"Stack Exchange API error: {data}")
        items.extend(data.get("items", []))
        if data.get("backoff"):
            time.sleep(data["backoff"] + 1)
        if not data.get("has_more") or data.get("quota_remaining", 1) < 10:
            break
        page += 1
    return items


def collect(src: dict, fetcher: Fetcher) -> list[Record]:
    records = []
    for q in src["queries"]:
        site = q["site"]
        key = f"{API}/{site}?" + ("tagged=" + q["tagged"] if "tagged" in q else "q=" + q["q"])
        rec = fetcher.cached(src["source_id"], key)
        if rec is None and not fetcher.offline:
            common = {"site": site, "filter": "withbody", "sort": "votes", "order": "desc"}
            if "tagged" in q:
                questions = _paged(fetcher, "questions", {**common, "tagged": q["tagged"]})
            else:
                questions = _paged(fetcher, "search/advanced", {**common, "q": q["q"]})
            ids = [x["question_id"] for x in questions if x.get("answer_count", 0) > 0]
            answers = []
            for i in range(0, len(ids), 100):
                batch = ";".join(map(str, ids[i:i + 100]))
                answers.extend(_paged(fetcher, f"questions/{batch}/answers", common))
            payload = json.dumps({"site": site, "query": q, "questions": questions,
                                  "answers": answers}).encode()
            rec = fetcher.store(src["source_id"], key, payload, "application/json", "api", key)
            print(f"  {site} {q}: {len(questions)} questions, {len(answers)} answers")
        if rec:
            records.append(rec)
    print(f"[{src['source_id']}] {len(records)} query dumps")
    return records
