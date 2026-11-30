import csv

import pytest

from visa_ir.eval import judging as J

QUERIES = [{"qid": "Q01", "query": "query Q01", "category": "opt"},
           {"qid": "Q02", "query": "query Q02", "category": "opt"},
           {"qid": "Q21", "query": "query Q21", "category": "cpt"},
           {"qid": "Q05", "query": "query Q05", "category": "travel"}]


@pytest.fixture
def env(tmp_path, monkeypatch):
    """Tiny pool: Q05 calibration; Q21 and Q02 (smallest of their category) double; Q01 single."""
    pool = tmp_path / "pool.csv"
    rows = [{"qid": q, "query": f"query {q}", "pid": p, "source_tier": "federal", "publisher": "x",
             "title": "t", "heading_path": "h", "text": "text", "url": "u"}
            for q, p in [("Q01", "a"), ("Q01", "b"), ("Q02", "e"), ("Q21", "c"), ("Q05", "d")]]
    J.write_csv(pool, rows, list(rows[0]))
    monkeypatch.setattr(J, "POOL", pool)
    monkeypatch.setattr(J, "JUDGING_DIR", tmp_path / "judging")
    monkeypatch.setattr(J, "QRELS", tmp_path / "qrels.tsv")
    monkeypatch.setattr(J, "CALIBRATION", ("Q05",))
    monkeypatch.setattr(J, "load_queries", lambda: QUERIES)
    monkeypatch.setattr(J, "_ASSIGNMENT", None)
    J.split()
    return tmp_path


def grade(judge, grades):
    path = J.sheet_path(judge)
    rows = J.read_csv(path)
    for r in rows:
        r["grade"] = grades.get((r["qid"], r["pid"]), r["grade"])
    J.write_csv(path, rows, J.SHEET_COLUMNS)


def qrels(env):
    return sorted(line.split() for line in (env / "qrels.tsv").read_text().splitlines())


def test_split_assigns_calibration_double_and_single(env):
    assert J.load_assignment() == {
        "Q01": ("single", ("andres",)),
        "Q02": ("double", ("gustavo", "amaan")),
        "Q05": ("calibration", J.JUDGES),
        "Q21": ("double", ("gustavo", "andres")),
    }
    keys = {j: {(r["qid"], r["pid"]) for r in J.read_csv(J.sheet_path(j))} for j in J.JUDGES}
    assert keys["gustavo"] == {("Q02", "e"), ("Q21", "c"), ("Q05", "d")}
    assert keys["andres"] == {("Q01", "a"), ("Q01", "b"), ("Q21", "c"), ("Q05", "d")}
    assert keys["amaan"] == {("Q02", "e"), ("Q05", "d")}
    assert J.read_csv(J.sheet_path("andres"))[0]["qid"] == "Q05"      # calibration rows first
    with pytest.raises(SystemExit):
        J.split()                                     # refuses to overwrite existing sheets


def test_plan_respects_row_limit(env, monkeypatch):
    monkeypatch.setattr(J, "MAX_ROWS", 2)
    with pytest.raises(SystemExit):
        J.plan(J.read_csv(J.POOL), QUERIES)


def test_merge_single_majority_and_adjudication(env):
    grade("gustavo", {("Q02", "e"): "2", ("Q21", "c"): "0", ("Q05", "d"): "1"})
    grade("andres", {("Q01", "a"): "2", ("Q01", "b"): "0", ("Q21", "c"): "1", ("Q05", "d"): "1"})
    grade("amaan", {("Q02", "e"): "2", ("Q05", "d"): "2"})
    J.merge()
    # Q21 disagrees -> adjudicated by the third judge (amaan); not in qrels yet
    adj = J.read_csv(J.JUDGING_DIR / "adjudicate_amaan.csv")
    assert [(r["qid"], r["pid"]) for r in adj] == [("Q21", "c")]
    assert qrels(env) == [["Q01", "0", "a", "2"], ["Q01", "0", "b", "0"],   # single judge
                          ["Q02", "0", "e", "2"],                           # pair agrees
                          ["Q05", "0", "d", "1"]]                           # majority

    adj[0]["final"] = "1"
    J.write_csv(J.JUDGING_DIR / "adjudicate_amaan.csv", adj, J.ADJ_COLUMNS)
    J.merge()                                          # adjudication preserved and applied
    assert ["Q21", "0", "c", "1"] in qrels(env)
    assert "| double-judged | 2 |" in (J.JUDGING_DIR / "agreement.md").read_text()


def test_calibration_snapshot_keeps_pre_discussion_grades(env):
    grade("gustavo", {("Q05", "d"): "0"})
    grade("andres", {("Q05", "d"): "1"})
    J.calibration()
    assert not J.calibration_snapshot_path().exists()   # not all three graded yet
    grade("amaan", {("Q05", "d"): "2"})
    J.calibration()
    grade("gustavo", {("Q05", "d"): "1"})               # changed after the discussion
    J.calibration()
    assert J.load_calibration_snapshot() == {("Q05", "d"): {"gustavo": 0, "andres": 1, "amaan": 2}}


def test_merge_rejects_invalid_grades_and_edited_rows(env):
    grade("andres", {("Q01", "a"): "3"})
    with pytest.raises(SystemExit):
        J.merge()
    rows = J.read_csv(J.sheet_path("andres"))[1:]     # a deleted row
    for r in rows:
        r["grade"] = ""
    J.write_csv(J.sheet_path("andres"), rows, J.SHEET_COLUMNS)
    _, problems = J.load_sheets()
    assert any("added, removed or edited" in p for p in problems)


def test_excel_style_bom_is_accepted(env):
    path = J.sheet_path("amaan")
    rows = J.read_csv(path)
    for r in rows:
        r["grade"] = "0"
    with open(path, "w", newline="", encoding="utf-8-sig") as f:    # "CSV UTF-8" from Excel
        w = csv.DictWriter(f, fieldnames=J.SHEET_COLUMNS)
        w.writeheader()
        w.writerows(rows)
    _, problems = J.load_sheets()
    assert problems == []
