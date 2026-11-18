"""Query-independent source-authority prior A(d) in [0, 1].

Plays the role PageRank/HITS authority plays in web search: a document-level feature combined
with query-dependent relevance scores. Tier weights live in config/sources.yaml.
"""
import math
from datetime import date

from visa_ir.config import load_sources


class Authority:
    def __init__(self, cfg: dict | None = None, today: date | None = None):
        self.cfg = cfg or load_sources()["authority"]
        self.today = today or date.today()

    def __call__(self, p: dict) -> float:
        c, tier = self.cfg, p["tier"]
        if tier == "community":
            base = c["community_accepted"] if p.get("se_accepted") else c["community_other"]
            votes = max(0, p.get("se_score") or 0)
            a = base + c["community_score_bonus"] * min(1.0, math.log1p(votes) / math.log1p(50))
        else:
            a = c[tier]
        updated = p.get("last_updated")
        if updated:
            try:
                age_years = (self.today - date.fromisoformat(updated[:10])).days / 365.25
                if age_years > c["stale_years"]:
                    a -= c["stale_penalty"]
            except ValueError:
                pass
        return max(0.0, min(1.0, a))
