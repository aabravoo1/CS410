"""Relevance judging with one sheet per judge (no shared file, so no merge conflicts).

    python -m visa_ir.eval.judging split        # pool -> eval/judging/<judge>.csv (run once)
    python -m visa_ir.eval.judging status       # progress per judge
    python -m visa_ir.eval.judging calibration  # agreement on the calibration queries
    python -m visa_ir.eval.judging merge        # kappa, adjudication sheets, eval/qrels.tsv

Assignment: every query is graded by two judges in rotating pairs; the third judge adjudicates
disagreements. Calibration queries are graded by all three (final grade = majority vote).
"""
import argparse
import csv
import sys
from collections import Counter, defaultdict

from visa_ir.config import EVAL_DIR
from visa_ir.eval.pool import load_queries

JUDGES = ("gustavo", "andres", "amaan")
PAIRS = {  # qid range -> (judge A, judge B, adjudicator)
    range(1, 21): ("gustavo", "andres", "amaan"),
    range(21, 41): ("andres", "amaan", "gustavo"),
    range(41, 61): ("amaan", "gustavo", "andres"),
}
CALIBRATION = ("Q05", "Q26", "Q37", "Q46", "Q52")  # dev queries: travel, CPT, cap-gap, grace period, OPT
TIE_BREAKER = "andres"                            # calibration rows with no majority

JUDGING_DIR = EVAL_DIR / "judging"
POOL = EVAL_DIR / "pools" / "pool_round1.csv"
QRELS = EVAL_DIR / "qrels.tsv"
SHEET_COLUMNS = ["qid", "query", "pid", "title", "section", "text", "url",
                 "grade", "incorrect_or_outdated", "notes", "calibration"]
ADJ_COLUMNS = ["qid", "query", "pid", "title", "section", "text", "url", "grades",
               "judge_notes", "final"]
GRADES = {"0", "1", "2"}


def _display(text: str) -> str:
    """Spreadsheet-safe text: cells starting with - = + @ are parsed as formulas by Excel and
    Google Sheets, so list dashes become bullets. Display only; merging keys on qid/pid."""
    text = (text or "").replace("\n- ", "\n• ")
    if text[:1] in ("-", "=", "+", "@"):
        text = "• " + text.lstrip("-=+@ ")
    return text


def _sheet_row(row: dict, **extra) -> dict:
    return {**row, **{k: _display(row[k]) for k in ("query", "title", "text")},
            "section": _display(row["heading_path"]), **extra}


def assignment(qid: str) -> tuple[str, str, str]:
    n = int(qid[1:])
    return next(v for r, v in PAIRS.items() if n in r)


def judges_for(qid: str) -> tuple[str, ...]:
    a, b, adj = assignment(qid)
    return (a, b, adj) if qid in CALIBRATION else (a, b)


def read_csv(path) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def write_csv(path, rows: list[dict], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def sheet_path(judge: str):
    return JUDGING_DIR / f"{judge}.csv"


# ------------------------------------------------------------------------------------ split
def split(force: bool = False) -> None:
    existing = [j for j in JUDGES if sheet_path(j).exists()]
    if existing and not force:
        sys.exit(f"Sheets already exist for {existing}; refusing to overwrite grades "
                 f"(use --force only before anyone has started).")
    pool = read_csv(POOL)
    per_judge = defaultdict(list)
    for row in pool:
        sheet_row = _sheet_row(row, grade="", incorrect_or_outdated="", notes="",
                               calibration="yes" if row["qid"] in CALIBRATION else "")
        for judge in judges_for(row["qid"]):
            per_judge[judge].append(sheet_row)
    for judge in JUDGES:
        rows = sorted(per_judge[judge], key=lambda r: (r["calibration"] != "yes", r["qid"]))
        write_csv(sheet_path(judge), rows, SHEET_COLUMNS)
        print(f"{judge:8s} {len(rows):4d} rows "
              f"({sum(r['calibration'] == 'yes' for r in rows)} calibration) -> {sheet_path(judge)}")


# --------------------------------------------------------------------------- load & check
def load_sheets() -> tuple[dict, list[str]]:
    """grades[(qid, pid)][judge] = {'grade', 'flag', 'notes'}; plus a list of problems."""
    pool_keys = {(r["qid"], r["pid"]) for r in read_csv(POOL)}
    grades, problems = defaultdict(dict), []
    for judge in JUDGES:
        path = sheet_path(judge)
        if not path.exists():
            problems.append(f"{path.name} is missing (run `split`)")
            continue
        rows = read_csv(path)
        expected = {k for k in pool_keys if judge in judges_for(k[0])}
        got = {(r["qid"], r["pid"]) for r in rows}
        if got != expected:
            problems.append(f"{path.name}: rows were added, removed or edited "
                            f"({len(expected - got)} missing, {len(got - expected)} unexpected)")
        for r in rows:
            g = (r.get("grade") or "").strip()
            if g and g not in GRADES:
                problems.append(f"{path.name}: {r['qid']} {r['pid']} has invalid grade {g!r}")
                continue
            grades[(r["qid"], r["pid"])][judge] = {
                "grade": g, "flag": (r.get("incorrect_or_outdated") or "").strip(),
                "notes": (r.get("notes") or "").strip()}
    return grades, problems


def status() -> None:
    grades, problems = load_sheets()
    for judge in JUDGES:
        mine = [v[judge] for v in grades.values() if judge in v]
        done = sum(bool(x["grade"]) for x in mine)
        print(f"{judge:8s} {done:4d}/{len(mine):4d} graded ({100 * done / max(1, len(mine)):.0f}%)")
    for p in problems:
        print("PROBLEM:", p)


# ---------------------------------------------------------------------------- agreement
def kappa(pairs: list[tuple[int, int]]) -> float | None:
    from sklearn.metrics import cohen_kappa_score
    if len(pairs) < 2:
        return None
    a, b = zip(*pairs)
    if len(set(a) | set(b)) < 2:
        return 1.0
    return float(cohen_kappa_score(a, b))


def _fmt(k: float | None) -> str:
    return "n/a" if k is None else f"{k:.3f}"


def calibration() -> None:
    grades, problems = load_sheets()
    for p in problems:
        print("PROBLEM:", p)
    queries = {q["qid"]: q["query"] for q in load_queries()}
    disagreements = []
    pairs = defaultdict(list)
    for (qid, pid), by_judge in sorted(grades.items()):
        if qid not in CALIBRATION:
            continue
        g = {j: int(v["grade"]) for j, v in by_judge.items() if v["grade"]}
        if len(g) < 3:
            continue
        for i, a in enumerate(JUDGES):
            for b in JUDGES[i + 1:]:
                pairs[(a, b)].append((g[a], g[b]))
        if len(set(g.values())) > 1:
            disagreements.append((qid, pid, g))
    total = sum(1 for (q, _) in grades if q in CALIBRATION)
    print(f"calibration rows fully graded: {len(pairs[(JUDGES[0], JUDGES[1])])}/{total}")
    for (a, b), ps in pairs.items():
        agree = sum(x == y for x, y in ps) / max(1, len(ps))
        print(f"  {a}-{b}: agreement {agree:.0%}, kappa {_fmt(kappa(ps))}")
    print(f"\n{len(disagreements)} rows to discuss:")
    for qid, pid, g in disagreements:
        print(f"  {qid} {pid}  {g}   ({queries.get(qid, '')[:60]})")


# -------------------------------------------------------------------------------- merge
def merge() -> None:
    grades, problems = load_sheets()
    if problems:
        for p in problems:
            print("PROBLEM:", p)
        sys.exit("Fix the problems above before merging.")
    pool = {(r["qid"], r["pid"]): r for r in read_csv(POOL)}
    category = {q["qid"]: q["category"] for q in load_queries()}

    # existing adjudications are preserved across reruns
    adjudicated = {}
    for judge in JUDGES:
        path = JUDGING_DIR / f"adjudicate_{judge}.csv"
        if path.exists():
            for r in read_csv(path):
                f = (r.get("final") or "").strip()
                if f:
                    if f not in GRADES:
                        sys.exit(f"{path.name}: {r['qid']} {r['pid']} has invalid final {f!r}")
                    adjudicated[(r["qid"], r["pid"])] = f

    final, to_adjudicate = {}, defaultdict(list)
    pair_grades = defaultdict(list)          # (judgeA, judgeB) -> [(a, b)]
    cat_grades = defaultdict(list)
    flags = []
    for key, row in pool.items():
        qid = key[0]
        a, b, adj = assignment(qid)
        by_judge = grades.get(key, {})
        g = {j: by_judge[j]["grade"] for j in judges_for(qid) if by_judge.get(j, {}).get("grade")}
        if any(v["flag"] for v in by_judge.values()):
            flags.append(key)
        if a in g and b in g:
            pair_grades[(a, b)].append((int(g[a]), int(g[b])))
            cat_grades[category.get(qid, "?")].append((int(g[a]), int(g[b])))
        if len(g) < len(judges_for(qid)):
            continue                                       # not fully graded yet
        if key in adjudicated:
            final[key] = adjudicated[key]
            continue
        votes = Counter(g.values()).most_common()
        if votes[0][1] == len(g) or (len(g) == 3 and votes[0][1] >= 2):
            final[key] = votes[0][0]                       # unanimous, or calibration majority
        else:
            who = TIE_BREAKER if len(g) == 3 else adj
            notes = "; ".join(f"{j}: {v['notes']}" for j, v in by_judge.items() if v["notes"])
            to_adjudicate[who].append(_sheet_row(
                row, judge_notes=notes, final="",
                grades=", ".join(f"{j}={v}" for j, v in g.items())))

    for judge in JUDGES:
        path = JUDGING_DIR / f"adjudicate_{judge}.csv"
        rows = sorted(to_adjudicate[judge], key=lambda r: (r["qid"], r["pid"]))
        if rows or path.exists():
            write_csv(path, rows, ADJ_COLUMNS)

    # qrels only for queries whose every pooled passage has a final grade
    by_query = defaultdict(list)
    for (qid, pid) in pool:
        by_query[qid].append(pid)
    complete = sorted(q for q, pids in by_query.items() if all((q, p) in final for p in pids))
    with open(QRELS, "w") as f:
        for qid in complete:
            for pid in sorted(by_query[qid]):
                f.write(f"{qid} 0 {pid} {final[(qid, pid)]}\n")
    with open(JUDGING_DIR / "flags.tsv", "w") as f:
        f.write("qid\tpid\tflagged_by\n")
        for key in sorted(flags):
            who = ",".join(j for j, v in grades[key].items() if v["flag"])
            f.write(f"{key[0]}\t{key[1]}\t{who}\n")

    # agreement report
    def strict(ps):
        return [(int(x == 2), int(y == 2)) for x, y in ps]
    all_pairs = [p for ps in pair_grades.values() for p in ps]
    lines = ["# Inter-annotator agreement", "",
             "Cohen's kappa between the two assigned judges, before adjudication.", "",
             "| Scope | Rows | Agreement | Kappa (0/1/2) | Kappa (strict: 2 vs <2) |", "|---|---|---|---|---|"]
    def line(name, ps):
        agree = sum(x == y for x, y in ps) / max(1, len(ps))
        return f"| {name} | {len(ps)} | {agree:.1%} | {_fmt(kappa(ps))} | {_fmt(kappa(strict(ps)))} |"
    lines.append(line("**all**", all_pairs))
    for (a, b), ps in sorted(pair_grades.items()):
        lines.append(line(f"{a} – {b}", ps))
    for cat, ps in sorted(cat_grades.items()):
        lines.append(line(f"category: {cat}", ps))
    (JUDGING_DIR / "agreement.md").write_text("\n".join(lines) + "\n")

    pending = sum(len(v) for v in to_adjudicate.values())
    print(f"graded pairs: {len(all_pairs)}/{len(pool)}   kappa (all) = {_fmt(kappa(all_pairs))}")
    print(f"final grades: {len(final)}/{len(pool)}   waiting for adjudication: {pending} "
          + str({j: len(v) for j, v in to_adjudicate.items() if v}))
    print(f"qrels: {len(complete)}/{len(by_query)} queries complete -> {QRELS}")
    print(f"flagged incorrect/outdated: {len(flags)} -> {JUDGING_DIR / 'flags.tsv'}")
    print(f"agreement report -> {JUDGING_DIR / 'agreement.md'}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["split", "status", "calibration", "merge"])
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    {"split": lambda: split(args.force), "status": status,
     "calibration": calibration, "merge": merge}[args.command]()
