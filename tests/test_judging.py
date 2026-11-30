import csv

import pytest

from visa_ir.eval import judging as J


@pytest.fixture
def env(tmp_path, monkeypatch):
    """Tiny pool: Q01 (gustavo+andres, adj amaan), Q21 (andres+amaan, adj gustavo),
    Q05 (calibration: all three)."""
    pool = tmp_path / "pool.csv"
    rows = [{"qid": q, "query": f"query {q}", "pid": p, "source_tier": "federal", "publisher": "x",
             "title": "t", "heading_path": "h", "text": "text", "url": "u"}
            for q, p in [("Q01", "a"), ("Q01", "b"), ("Q21", "c"), ("Q05", "d")]]
    J.write_csv(pool, rows, list(rows[0]))
    monkeypatch.setattr(J, "POOL", pool)
    monkeypatch.setattr(J, "JUDGING_DIR", tmp_path / "judging")
    monkeypatch.setattr(J, "QRELS", tmp_path / "qrels.tsv")
    monkeypatch.setattr(J, "CALIBRATION", ("Q05",))
    monkeypatch.setattr(J, "load_queries", lambda: [
        {"qid": "Q01", "query": "query Q01", "category": "opt"},
        {"qid": "Q21", "query": "query Q21", "category": "cpt"},
        {"qid": "Q05", "query": "query Q05", "category": "travel"}])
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


def test_split_assigns_pairs_and_calibration(env):
    keys = {j: {(r["qid"], r["pid"]) for r in J.read_csv(J.sheet_path(j))} for j in J.JUDGES}
    assert keys["gustavo"] == {("Q01", "a"), ("Q01", "b"), ("Q05", "d")}
    assert keys["andres"] == {("Q01", "a"), ("Q01", "b"), ("Q21", "c"), ("Q05", "d")}
    assert keys["amaan"] == {("Q21", "c"), ("Q05", "d")}
    with pytest.raises(SystemExit):
        J.split()                                     # refuses to overwrite existing sheets


def test_merge_agreement_majority_and_adjudication(env):
    grade("gustavo", {("Q01", "a"): "2", ("Q01", "b"): "0", ("Q05", "d"): "1"})
    grade("andres", {("Q01", "a"): "2", ("Q01", "b"): "1", ("Q21", "c"): "0", ("Q05", "d"): "1"})
    grade("amaan", {("Q21", "c"): "0", ("Q05", "d"): "2"})
    J.merge()
    # Q01/b disagrees -> adjudicated by amaan; Q01 is therefore incomplete and not in qrels yet
    adj = J.read_csv(J.JUDGING_DIR / "adjudicate_amaan.csv")
    assert [(r["qid"], r["pid"]) for r in adj] == [("Q01", "b")]
    assert qrels(env) == [["Q05", "0", "d", "1"], ["Q21", "0", "c", "0"]]   # majority 1 for Q05

    adj[0]["final"] = "1"
    J.write_csv(J.JUDGING_DIR / "adjudicate_amaan.csv", adj, J.ADJ_COLUMNS)
    J.merge()                                          # adjudication preserved and applied
    assert ["Q01", "0", "b", "1"] in qrels(env) and ["Q01", "0", "a", "2"] in qrels(env)
    assert "Kappa" in (J.JUDGING_DIR / "agreement.md").read_text()


def test_merge_rejects_invalid_grades_and_edited_rows(env):
    grade("gustavo", {("Q01", "a"): "3"})
    with pytest.raises(SystemExit):
        J.merge()
    rows = J.read_csv(J.sheet_path("gustavo"))[1:]    # a deleted row
    for r in rows:
        r["grade"] = ""
    J.write_csv(J.sheet_path("gustavo"), rows, J.SHEET_COLUMNS)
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
