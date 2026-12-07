# Plan to Finish the Project

_Written 2026-12-07. Tick boxes as steps land. Update `STATUS.md` when a milestone completes._

## State at the start

Pipeline, rankers, evaluation code and the web page are done and tested (42 tests pass). The corpus and queries are frozen (`make check` passes). All three judging sheets are fully graded (248, 242 and 241 rows). Nothing has been run on real labels yet.

## Steps

### 1. Close out judging
- [x] Run `make judge-calibration`: kappa on the 3 calibration queries.
- [x] Run `make judge-merge`: kappa, adjudication sheets, `eval/qrels.tsv`, `eval/judging/flags.tsv`.
- [ ] **Commit and push** the merge outputs (see "Files to commit" below).
- [x] (Confirmed by the owners.) Adjudicate the 6 open rows, 2 per judge-sheet owner (Andres 2, Gustavo 3, Amaan 1). Fill `final` with 0, 1 or 2 in `eval/judging/adjudicate_<name>.csv` and push.
- [x] Re-run `make judge-merge`: 617/617 final, 60/60 queries. Expect `final grades: 617/617` and `qrels: 60/60 queries complete`.
- [ ] Commit the final `eval/qrels.tsv`.
- [ ] Decide what to do with the 2 rows flagged incorrect/outdated (`flags.tsv`).

### 2. Tune on dev (Andres)
- [x] Preliminary run on 19 of 20 dev queries (Q04 is waiting for adjudication). Results are in the report; nothing was committed.
- [ ] After step 1 is complete, run `make tune` on all 20 dev queries.
- [ ] Commit `eval/tuned.json` and `eval/results/tune_*` (grids and heatmaps). This is the freeze point before the test split is touched.

### 3. Round 2 pool
- [x] Dry run with the preliminary parameters: 97 passages, 41 queries, but 34 of them belong to the 4 queries still waiting for adjudication.
- [ ] After step 2, run `python -m visa_ir.eval.pool --round 2`. Expect roughly 60 new passages.
- [ ] Split the round 2 rows among the three judges, grade them, and merge. Passages never judged count as non-relevant (state this in the report).

### 4. Final evaluation (Amaan)
- [ ] `make evaluate-test`: summary tables (strict and lenient), per-category MRR, Wilcoxon and sign tests, BM25-vs-dense disagreements.
- [ ] Error analysis of the 10 largest BM25-vs-dense disagreements.
- [ ] Run once, after tuning and round 2 are frozen. The test split must not influence any choice.

### 5. Citation review (all three)
- [ ] 15 test queries, top 3 from `hybrid_auth` and `bm25` (about 90 citations), scored 0–2 on five criteria. About 30 each.
- [ ] At least one failure as an example.

### 6. Web page and checks
- [ ] Smoke test `/api/search`; open 5 result links.
- [ ] `make serve` works from a fresh clone.
- [ ] Reproducibility check: rebuild indexes, same counts.
- [x] The page already loads tuned parameters (`app/main.py` calls `tuned_params()`). Recheck after `eval/tuned.json` is committed.

### 7. Deliverables
- [ ] Final report. Gustavo: data. Andres: methods and tuning. Amaan: evaluation, results, error analysis. Everyone reviews.
- [ ] Demo video, about 5 minutes, same query under all four rankers.
- [ ] Slides, if the course requires them.
- [ ] Refresh `STATUS.md`, `PROGRESS_REPORT.md` (still says 2,355 passages) and the README.
- [ ] Confirm the official course deadline (not recorded anywhere in the repo).

## Suggested schedule

| Day | Work |
|---|---|
| Mon 8 Dec | Push merge outputs; adjudicate; final merge; `make tune`; commit `tuned.json` |
| Tue 9 Dec | Round 2 pool; judge it; merge |
| Wed 10 Dec | `make evaluate-test`; error analysis; start citation review |
| Thu 11 Dec | Citation review; web checks; draft report sections |
| Fri 12 – Sun 14 Dec | Report, video, slides, doc cleanup |

## Files to commit after the merge

`eval/qrels.tsv`, `eval/judging/agreement.md`, `eval/judging/calibration_before.tsv`, `eval/judging/flags.tsv`, `eval/judging/adjudicate_{gustavo,andres,amaan}.csv`.

Do not commit `.obsidian/`.

## Risks

- Everything after step 1 depends on adjudication. It is 6 rows, so it should take minutes.
- Dev has only 20 queries, so tuning is noisy. Report it that way.
- Do not re-crawl or re-preprocess: it would invalidate the judgments.
