"""Passage loading and the text representation shared by all retrievers."""
import json
from functools import lru_cache

from visa_ir.config import PASSAGES


@lru_cache(maxsize=1)
def load_passages() -> tuple[dict, ...]:
    with open(PASSAGES) as f:
        return tuple(json.loads(line) for line in f)


def passage_map() -> dict[str, dict]:
    return {p["pid"]: p for p in load_passages()}


def index_text(p: dict) -> str:
    """Title and section heading are indexed with the body: short sections often only make
    sense with their heading ("When to apply")."""
    head = " > ".join(x for x in (p["title"], p.get("heading_path")) if x)
    return f"{head}\n{p['text']}"
