"""Collect the whole corpus: python -m visa_ir.collect.run [--offline] [--only SOURCE_ID ...]"""
import argparse
from collections import Counter

from visa_ir.collect import ecfr, stackexchange, web
from visa_ir.collect.fetch import Fetcher
from visa_ir.config import load_sources


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true", help="use cache only, no network")
    ap.add_argument("--only", nargs="*", help="restrict to these source_ids")
    args = ap.parse_args()

    fetcher = Fetcher(offline=args.offline)
    for src in load_sources()["sources"]:
        if args.only and src["source_id"] not in args.only:
            continue
        if src["method"] == "ecfr_api":
            ecfr.collect(src, fetcher)
        elif src["method"] == "se_api":
            stackexchange.collect(src, fetcher)
        else:
            web.crawl(src, fetcher)

    counts = Counter((r.source_id, r.fetched_from) for r in fetcher.manifest.values())
    for (sid, how), n in sorted(counts.items()):
        print(f"{sid:14s} {how:8s} {n}")


if __name__ == "__main__":
    main()
