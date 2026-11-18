"""Command-line search for manual testing.

python -m visa_ir.search "can i work on opt after graduation" [--ranker hybrid_auth] [-k 5]
python -m visa_ir.search "..." --ranker all          # compare the four systems side by side
python -m visa_ir.search "..." --explain             # hybrid score breakdown
"""
import argparse
import textwrap

from visa_ir.corpus import passage_map
from visa_ir.rank.systems import DEFAULTS, RUN_NAMES, build_systems

DISCLAIMER = ("Not legal advice. Excerpts from public documents; confirm with your DSO/ISSS "
              "or an immigration attorney.")


def show(passages, results, explain=None, width=100):
    for rank, (pid, score) in enumerate(results, 1):
        p = passages[pid]
        where = p.get("cite") or " > ".join(x for x in (p["title"], p.get("heading_path")) if x)
        print(f"{rank:2d}. [{p['tier']}] {p['publisher']}")
        print(f"    {where[:width]}")
        print(f"    score={score:.4f}  pid={pid}")
        if explain:
            r = explain[pid]
            print(f"    bm25={r['bm25']:.3f} (norm {r['bm25_norm']:.2f})  "
                  f"dense={r['dense']:.3f} (norm {r['dense_norm']:.2f})  "
                  f"authority={r['authority']:.2f}")
        print(textwrap.indent(textwrap.fill(p["text"][:350], width), "    "))
        print(f"    {p['url']}{p.get('anchor') or ''}\n")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("query")
    ap.add_argument("--ranker", default="hybrid_auth", choices=[*RUN_NAMES, "all"])
    ap.add_argument("-k", type=int, default=5)
    ap.add_argument("--explain", action="store_true", help="hybrid score breakdown")
    for name, val in DEFAULTS.items():
        ap.add_argument(f"--{name}", type=float, default=val)
    args = ap.parse_args()

    systems = build_systems(k1=args.k1, b=args.b, lam=args.lam, gamma=args.gamma)
    passages = passage_map()
    print(f"\nQuery: {args.query}\n{DISCLAIMER}\n")
    for name in (RUN_NAMES if args.ranker == "all" else [args.ranker]):
        print(f"=== {name} ===")
        sys = systems[name]
        if args.explain and hasattr(sys, "explain"):
            rows = sys.explain(args.query, args.k)
            show(passages, [(r["pid"], r["final"]) for r in rows], {r["pid"]: r for r in rows})
        else:
            show(passages, sys.search(args.query, args.k))


if __name__ == "__main__":
    main()
