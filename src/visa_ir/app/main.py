"""Bare-bones comparison UI: one query, the four rankers side by side.

    make serve        # then open http://127.0.0.1:8000
    GET /             page with search box and the four result columns
    GET /api/search   same results as JSON
"""
from contextlib import asynccontextmanager
from functools import lru_cache
from html import escape

from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse

from visa_ir.corpus import passage_map
from visa_ir.rank.systems import RUN_NAMES, build_systems, tuned_params

DISCLAIMER = ("This tool retrieves excerpts from public documents for informational purposes only. "
              "It is not legal advice. Immigration rules change; confirm with your school's DSO/ISSS "
              "or an immigration attorney before acting.")
CSS = ("body{font:14px sans-serif;margin:1em}td{vertical-align:top;width:25%;padding:0 .6em;"
       "border-left:1px solid #ccc}li{margin-bottom:1em}small{color:#555}")



@lru_cache(maxsize=1)
def get_systems() -> dict:
    return build_systems(**tuned_params())


@asynccontextmanager
async def lifespan(_app):
    # The Lucene analyzer (a JVM started through pyjnius) and PyTorch must live on one thread, or
    # the process crashes with SIGBUS. Load and warm everything here, and keep the endpoints
    # `async def` so searches run on this same event-loop thread.
    for system in get_systems().values():
        system.search("warm up", 1)
    yield


app = FastAPI(title="Visa IR comparison", lifespan=lifespan)


def run_query(q: str, k: int) -> dict[str, list[dict]]:
    passages, systems = passage_map(), get_systems()
    results = {name: [(pid, score) for pid, score in systems[name].search(q, k)] for name in RUN_NAMES}
    ranks = {name: {pid: i for i, (pid, _) in enumerate(res, 1)} for name, res in results.items()}
    out = {}
    for name, res in results.items():
        out[name] = []
        for rank, (pid, score) in enumerate(res, 1):
            p = passages[pid]
            out[name].append({
                "rank": rank, "pid": pid, "score": round(score, 4), "tier": p["tier"],
                "publisher": p["publisher"], "title": p["title"],
                "heading_path": p.get("heading_path") or "", "cite": p.get("cite") or "",
                "url": p["url"] + (p.get("anchor") or ""), "snippet": p["text"][:300],
                "also": {o: ranks[o][pid] for o in RUN_NAMES if o != name and pid in ranks[o]}})
    return out


def render(q: str, k: int, results: dict | None) -> str:
    body = [f"<h2>Visa &amp; immigration passage search</h2><p><small>{escape(DISCLAIMER)}</small></p>",
            f'<form><input name="q" size="70" value="{escape(q)}" autofocus> '
            f'<input type="hidden" name="k" value="{k}"><button>Search</button></form>']
    if results:
        body.append("<table><tr>" + "".join(f"<th>{n}</th>" for n in RUN_NAMES) + "</tr><tr>")
        for name in RUN_NAMES:
            items = []
            for r in results[name]:
                label = r["cite"] or " &gt; ".join(escape(x) for x in (r["title"], r["heading_path"]) if x)
                also = ", ".join(f"{o} #{n}" for o, n in r["also"].items()) or "only here"
                items.append(f'<li><small>[{r["tier"]}] {escape(r["publisher"])}</small><br>'
                             f'<a href="{escape(r["url"])}">{label}</a><br>'
                             f'{escape(r["snippet"])}...<br><small>score {r["score"]} · also: {also}</small></li>')
            body.append("<td><ol>" + "".join(items) + "</ol></td>")
        body.append("</tr></table>")
    return f"<!doctype html><meta charset=utf-8><title>Visa IR</title><style>{CSS}</style>" + "".join(body)


@app.get("/")
async def index(q: str = "", k: int = Query(5, ge=1, le=20)):
    return HTMLResponse(render(q, k, run_query(q, k) if q.strip() else None))


@app.get("/api/search")
async def api_search(q: str, k: int = Query(5, ge=1, le=20)):
    return {"query": q, "disclaimer": DISCLAIMER, "k": k, "results": run_query(q, k)}
