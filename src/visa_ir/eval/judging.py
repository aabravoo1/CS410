"""Relevance judging with one sheet per judge (no shared file, so no merge conflicts).

    python -m visa_ir.eval.judging split        # pool -> eval/judging/<judge>.csv (run once)
    python -m visa_ir.eval.judging status       # progress per judge
    python -m visa_ir.eval.judging calibration  # agreement on the calibration queries
    python -m visa_ir.eval.judging merge        # kappa, adjudication sheets, eval/qrels.tsv
    python -m visa_ir.eval.judging split-round2 # round 2 pool -> eval/judging/round2_<judge>.csv

Assignment (at most MAX_ROWS rows per judge, written to eval/judging/assignment.tsv by `split`):
  calibration  CALIBRATION queries, graded by all three; final grade = majority vote
  double       one query per remaining category, graded by a pair for Cohen's kappa; the third
               judge adjudicates disagreements
  single       every other query, graded by one judge (loads balanced)
"""
import argparse
import csv
import sys
from collections import Counter, defaultdict
from itertools import combinations

from visa_ir.config import EVAL_DIR
from visa_ir.eval.pool import load_queries

JUDGES = ("gustavo", "andres", "amaan")
MAX_ROWS = 250                       # per judge
CALIBRATION = ("Q26", "Q46", "Q52")  # dev queries: CPT, grace period, OPT
TIE_BREAKER = "andres"               # calibration rows with no majority

JUDGING_DIR = EVAL_DIR / "judging"
POOL = EVAL_DIR / "pools" / "pool_round1.csv"
POOL2 = EVAL_DIR / "pools" / "pool_round2.csv"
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


def assignment_path():
    return JUDGING_DIR / "assignment.tsv"


# ------------------------------------------------------------------------------- assignment
def plan(pool: list[dict], queries: list[dict]) -> dict[str, tuple[str, str]]:
    """qid -> (mode, judges). Deterministic; greedy load balancing (largest query first)."""
    size = Counter(r["qid"] for r in pool)
    category = {q["qid"]: q["category"] for q in queries}
    load = dict.fromkeys(JUDGES, 0)
    out = {}

    def give(qid, mode, judges):
        out[qid] = (mode, judges)
        for j in judges:
            load[j] += size[qid]

    for qid in CALIBRATION:
        give(qid, "calibration", JUDGES)
    covered = {category[q] for q in CALIBRATION}
    for cat in sorted({category[q] for q in size} - covered):      # smallest query per category
        qid = min((q for q in size if category[q] == cat and q not in out), key=lambda q: (size[q], q))
        pair = min(combinations(JUDGES, 2), key=lambda p: load[p[0]] + load[p[1]])
        give(qid, "double", pair)
    for qid in sorted((q for q in size if q not in out), key=lambda q: (-size[q], q)):
        give(qid, "single", (min(JUDGES, key=lambda j: load[j]),))
    if max(load.values()) > MAX_ROWS:
        sys.exit(f"Assignment exceeds {MAX_ROWS} rows per judge: {load}")
    return dict(sorted(out.items()))


_ASSIGNMENT = None


def load_assignment() -> dict[str, tuple[str, tuple[str, ...]]]:
    global _ASSIGNMENT
    if _ASSIGNMENT is None:
        with open(assignment_path()) as f:
            rows = list(csv.DictReader(f, delimiter="\t"))
        _ASSIGNMENT = {r["qid"]: (r["mode"], tuple(r["judges"].split(","))) for r in rows}
    return _ASSIGNMENT


def judges_for(qid: str) -> tuple[str, ...]:
    return load_assignment()[qid][1]


def adjudicator(qid: str) -> str:
    """Third judge for double-judged queries; the tie-breaker for calibration."""
    judges = judges_for(qid)
    return TIE_BREAKER if len(judges) == 3 else next(j for j in JUDGES if j not in judges)


# ------------------------------------------------------------------------------------ split
def split(force: bool = False) -> None:
    existing = [j for j in JUDGES if sheet_path(j).exists()]
    if existing and not force:
        sys.exit(f"Sheets already exist for {existing}; refusing to overwrite grades "
                 f"(use --force only before anyone has started).")
    global _ASSIGNMENT
    pool = read_csv(POOL)
    assigned = plan(pool, load_queries())
    JUDGING_DIR.mkdir(parents=True, exist_ok=True)
    with open(assignment_path(), "w") as f:
        f.write("qid\tmode\tjudges\n")
        for qid, (mode, judges) in assigned.items():
            f.write(f"{qid}\t{mode}\t{','.join(judges)}\n")
    _ASSIGNMENT = None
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
    modes = Counter(mode for mode, _ in assigned.values())
    print(f"queries: {dict(modes)} -> {assignment_path()}")


# ------------------------------------------------------------------------------- round 2
def round2_path(judge: str):
    return JUDGING_DIR / f"round2_{judge}.csv"


def plan_round2(pool: list[dict]) -> dict[str, str]:
    """qid -> judge. Round 2 is single-judged; whole queries, largest first, to the lightest judge."""
    size = Counter(r["qid"] for r in pool)
    load = dict.fromkeys(JUDGES, 0)
    out = {}
    for qid in sorted(size, key=lambda q: (-size[q], q)):
        judge = min(JUDGES, key=lambda j: (load[j], JUDGES.index(j)))
        out[qid] = judge
        load[judge] += size[qid]
    return dict(sorted(out.items()))


def split_round2(force: bool = False) -> None:
    if any(round2_path(j).exists() for j in JUDGES) and not force:
        sys.exit("Round 2 sheets already exist; refusing to overwrite grades (use --force).")
    pool = read_csv(POOL2)
    assigned = plan_round2(pool)
    with open(JUDGING_DIR / "round2_assignment.tsv", "w") as f:
        f.write("qid\tjudge\n")
        for qid, judge in assigned.items():
            f.write(f"{qid}\t{judge}\n")
    for judge in JUDGES:
        rows = [_sheet_row(r, grade="", incorrect_or_outdated="", notes="", calibration="")
                for r in pool if assigned[r["qid"]] == judge]
        write_csv(round2_path(judge), sorted(rows, key=lambda r: (r["qid"], r["pid"])), SHEET_COLUMNS)
        print(f"{judge:8s} {len(rows):4d} rows -> {round2_path(judge)}")


def load_round2() -> tuple[dict, list[str]]:
    """Graded round 2 rows as {(qid, pid): grade}, plus problems. Absent until the sheets exist."""
    if not POOL2.exists() or not (JUDGING_DIR / "round2_assignment.tsv").exists():
        return {}, []
    with open(JUDGING_DIR / "round2_assignment.tsv") as f:
        owner = {r["qid"]: r["judge"] for r in csv.DictReader(f, delimiter="\t")}
    expected = {(r["qid"], r["pid"]) for r in read_csv(POOL2)}
    out, problems, seen = {}, [], set()
    for judge in JUDGES:
        if not round2_path(judge).exists():
            problems.append(f"{round2_path(judge).name} is missing (run `split-round2`)")
            continue
        for r in read_csv(round2_path(judge)):
            key = (r["qid"], r["pid"])
            seen.add(key)
            g = (r.get("grade") or "").strip()
            if owner.get(r["qid"]) != judge or key not in expected:
                problems.append(f"{round2_path(judge).name}: unexpected row {key}")
            elif g and g not in GRADES:
                problems.append(f"{round2_path(judge).name}: {key} has invalid grade {g!r}")
            elif g:
                out[key] = g
    if seen != expected:
        problems.append(f"round 2 sheets: {len(expected - seen)} rows missing, {len(seen - expected)} unexpected")
    return out, problems


# --------------------------------------------------------------------------- load & check
def load_sheets() -> tuple[dict, list[str]]:
    """grades[(qid, pid)][judge] = {'grade', 'flag', 'notes'}; plus a list of problems."""
    pool_keys = {(r["qid"], r["pid"]) for r in read_csv(POOL)}
    grades, problems = defaultdict(dict), []
    if not assignment_path().exists():
        return grades, [f"{assignment_path().name} is missing (run `split`)"]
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
    r2, r2_problems = load_round2()
    if POOL2.exists() and (JUDGING_DIR / "round2_assignment.tsv").exists():
        print(f"round 2: {len(r2)}/{len(read_csv(POOL2))} graded")
    for p in r2_problems:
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


def calibration_snapshot_path():
    return JUDGING_DIR / "calibration_before.tsv"


def _calibration_pairs(rows: dict) -> dict[tuple[str, str], list[tuple[int, int]]]:
    """rows: (qid, pid) -> {judge: grade}; pairwise grades for fully graded rows."""
    pairs = defaultdict(list)
    for g in rows.values():
        if len(g) == 3:
            for a, b in combinations(JUDGES, 2):
                pairs[(a, b)].append((g[a], g[b]))
    return pairs


def load_calibration_snapshot() -> dict:
    path = calibration_snapshot_path()
    if not path.exists():
        return {}
    with open(path) as f:
        return {(r["qid"], r["pid"]): {j: int(r[j]) for j in JUDGES}
                for r in csv.DictReader(f, delimiter="\t")}


def calibration(force: bool = False) -> None:
    """Agreement on the calibration rows. The first time all of them are graded, the grades are
    saved to calibration_before.tsv (pre-discussion, used for kappa); --force re-saves."""
    grades, problems = load_sheets()
    for p in problems:
        print("PROBLEM:", p)
    queries = {q["qid"]: q["query"] for q in load_queries()}
    rows = {k: {j: int(v["grade"]) for j, v in by_judge.items() if v["grade"]}
            for k, by_judge in sorted(grades.items()) if k[0] in CALIBRATION}
    pairs = _calibration_pairs(rows)
    done = sum(len(g) == 3 for g in rows.values())
    print(f"calibration rows fully graded: {done}/{len(rows)}")
    for (a, b), ps in pairs.items():
        agree = sum(x == y for x, y in ps) / max(1, len(ps))
        print(f"  {a}-{b}: agreement {agree:.0%}, kappa {_fmt(kappa(ps))}")
    disagreements = [(k, g) for k, g in rows.items() if len(g) == 3 and len(set(g.values())) > 1]
    print(f"\n{len(disagreements)} rows to discuss:")
    for (qid, pid), g in disagreements:
        print(f"  {qid} {pid}  {g}   ({queries.get(qid, '')[:60]})")
    snapshot = calibration_snapshot_path()
    if rows and done == len(rows) and (force or not snapshot.exists()):
        with open(snapshot, "w") as f:
            f.write("qid\tpid\t" + "\t".join(JUDGES) + "\n")
            for (qid, pid), g in rows.items():
                f.write(f"{qid}\t{pid}\t" + "\t".join(str(g[j]) for j in JUDGES) + "\n")
        print(f"\npre-discussion grades saved -> {snapshot} (commit it before the meeting)")


# -------------------------------------------------------------------------------- merge
def merge() -> None:
    grades, problems = load_sheets()
    if problems:
        for p in problems:
            print("PROBLEM:", p)
        sys.exit("Fix the problems above before merging.")
    round2, problems2 = load_round2()
    if problems2:
        for p in problems2:
            print("PROBLEM:", p)
        sys.exit("Fix the problems above before merging.")
    pool = {(r["qid"], r["pid"]): r for r in read_csv(POOL)}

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
    pair_grades = defaultdict(list)          # double-judged rows: (judgeA, judgeB) -> [(a, b)]
    flags = []
    for key, row in pool.items():
        qid = key[0]
        judges = judges_for(qid)
        by_judge = grades.get(key, {})
        g = {j: by_judge[j]["grade"] for j in judges if by_judge.get(j, {}).get("grade")}
        if any(v["flag"] for v in by_judge.values()):
            flags.append(key)
        if len(judges) == 2 and len(g) == 2:
            pair_grades[judges].append(tuple(int(g[j]) for j in judges))
        if len(g) < len(judges):
            continue                                       # not fully graded yet
        votes = Counter(g.values()).most_common()
        if votes[0][1] == len(g) or (len(g) == 3 and votes[0][1] >= 2):
            final[key] = votes[0][0]                       # single, unanimous, or majority
        else:
            notes = "; ".join(f"{j}: {v['notes']}" for j, v in by_judge.items() if v["notes"])
            # resolved rows stay in the sheet with their `final`, so reruns keep the decision
            to_adjudicate[adjudicator(qid)].append(_sheet_row(
                row, judge_notes=notes, final=adjudicated.get(key, ""),
                grades=", ".join(f"{j}={v}" for j, v in g.items())))
            if key in adjudicated:
                final[key] = adjudicated[key]

    for judge in JUDGES:
        path = JUDGING_DIR / f"adjudicate_{judge}.csv"
        rows = sorted(to_adjudicate[judge], key=lambda r: (r["qid"], r["pid"]))
        if rows or path.exists():
            write_csv(path, rows, ADJ_COLUMNS)

    # qrels only for queries whose every round 1 passage has a final grade; graded round 2
    # passages are added (ungraded ones are simply absent, i.e. treated as non-relevant)
    by_query = defaultdict(list)
    for (qid, pid) in pool:
        by_query[qid].append(pid)
    complete = sorted(q for q, pids in by_query.items() if all((q, p) in final for p in pids))
    for (qid, pid), g in round2.items():
        if qid in complete and pid not in by_query[qid]:
            by_query[qid].append(pid)
            final[(qid, pid)] = g
    with open(QRELS, "w") as f:
        for qid in complete:
            for pid in sorted(by_query[qid]):
                f.write(f"{qid} 0 {pid} {final[(qid, pid)]}\n")
    with open(JUDGING_DIR / "flags.tsv", "w") as f:
        f.write("qid\tpid\tflagged_by\n")
        for key in sorted(flags):
            who = ",".join(j for j, v in grades[key].items() if v["flag"])
            f.write(f"{key[0]}\t{key[1]}\t{who}\n")

    # agreement report: double-judged rows + pre-discussion calibration grades
    calib_pairs = _calibration_pairs(load_calibration_snapshot())
    def strict(ps):
        return [(int(x == 2), int(y == 2)) for x, y in ps]
    def line(name, ps):
        agree = sum(x == y for x, y in ps) / max(1, len(ps))
        return f"| {name} | {len(ps)} | {agree:.1%} | {_fmt(kappa(ps))} | {_fmt(kappa(strict(ps)))} |"
    double = [p for ps in pair_grades.values() for p in ps]
    calib = [p for ps in calib_pairs.values() for p in ps]
    lines = ["# Inter-annotator agreement", "",
             "Cohen's kappa on passages graded by more than one judge, before adjudication or discussion.",
             "Double: one query per category graded by a pair. Calibration: all three judges, pairwise,",
             "from `calibration_before.tsv`" + ("" if calib else " (not saved yet: run `make judge-calibration`)") + ".", "",
             "| Scope | Pairs | Agreement | Kappa (0/1/2) | Kappa (strict: 2 vs <2) |", "|---|---|---|---|---|",
             line("**all**", double + calib), line("double-judged", double), line("calibration", calib)]
    by_pair = defaultdict(list)
    for (a, b), ps in list(pair_grades.items()) + list(calib_pairs.items()):
        by_pair[tuple(sorted((a, b), key=JUDGES.index))] += ps
    for (a, b), ps in sorted(by_pair.items()):
        lines.append(line(f"{a} – {b}", ps))
    (JUDGING_DIR / "agreement.md").write_text("\n".join(lines) + "\n")

    pending = sum(1 for v in to_adjudicate.values() for r in v if not r["final"])
    print(f"agreement pairs: {len(double)} double + {len(calib)} calibration   "
          f"kappa (all) = {_fmt(kappa(double + calib))}")
    if round2:
        print(f"round 2: {len(round2)} graded passages merged")
    print(f"final grades: {len(final)}/{len(pool) + len(round2)}   waiting for adjudication: {pending} "
          + str({j: sum(1 for r in v if not r["final"]) for j, v in to_adjudicate.items() if v}))
    print(f"qrels: {len(complete)}/{len(by_query)} queries complete -> {QRELS}")
    print(f"flagged incorrect/outdated: {len(flags)} -> {JUDGING_DIR / 'flags.tsv'}")
    print(f"agreement report -> {JUDGING_DIR / 'agreement.md'}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["split", "status", "calibration", "merge", "split-round2"])
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    {"split": lambda: split(args.force), "status": status,
     "calibration": lambda: calibration(args.force), "merge": merge,
     "split-round2": lambda: split_round2(args.force)}[args.command]()
