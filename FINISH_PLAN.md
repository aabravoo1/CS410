# Plan to Finish the Project

_Written 2026-12-07. Tick boxes as steps land. Update `STATUS.md` when a milestone completes._

## State at the start

Pipeline, rankers, evaluation code and the web page are done and tested (42 tests pass). The corpus and queries are frozen (`make check` passes). All three judging sheets are fully graded (248, 242 and 241 rows). Nothing has been run on real labels yet.

## Steps

### 1. Close out judging
- [x] Run `make judge-calibration`: kappa on the 3 calibration queries.
- [x] Run `make judge-merge`: kappa, adjudication sheets, `eval/qrels.tsv`, `eval/judging/flags.tsv`.
- [x] Commit and push the merge outputs.
- [x] (Confirmed by the owners.) Adjudicate the 6 open rows, 2 per judge-sheet owner (Andres 2, Gustavo 3, Amaan 1). Fill `final` with 0, 1 or 2 in `eval/judging/adjudicate_<name>.csv` and push.
- [x] Re-run `make judge-merge`: 617/617 final, 60/60 queries. Expect `final grades: 617/617` and `qrels: 60/60 queries complete`.
- [x] Commit the final `eval/qrels.tsv` (617 rows, 60/60 queries).
- [ ] Decide what to do with the 2 rows flagged incorrect/outdated (`flags.tsv`).

### 2. Tune on dev (Andres)
- [x] Preliminary run on 19 of 20 dev queries (Q04 is waiting for adjudication). Results are in the report; nothing was committed.
- [x] `make tune` on all 20 dev queries: k1 = 0.9, b = 0.3, λ = 0.2, γ = 0.15 (λ = 0.1 without authority). Dev MRR@5: bm25 0.450, hybrid_noauth 0.679, hybrid_auth 0.742.
- [x] `eval/tuned.json` and `eval/results/tune_*` committed. This is the freeze point before the test split is touched.

### 3. Round 2 pool
- [x] Dry run with the preliminary parameters: 97 passages, 41 queries, but 34 of them belong to the 4 queries still waiting for adjudication.
- [x] `pool --round 2` with the tuned parameters: 68 new passages, 41 queries.
- [x] `make judge-round2` split them: `eval/judging/round2_<name>.csv` (Gustavo 23, Andres 23, Amaan 22 rows, whole queries each, single-judged).
- [x] (Confirmed by the owners.) **Each judge grades their round 2 sheet** (`grade` column 0/1/2, same rules as round 1), pushes it, then Andres runs `make judge-merge` (it adds graded round 2 rows to `qrels.tsv`).
- [x] Merge (685 qrels rows): Passages never judged count as non-relevant (state this in the report).

### 4. Final evaluation (Amaan)
- [x] `make evaluate-test` (run 2026-12-07; results in `eval/results/`): summary tables (strict and lenient), per-category MRR, Wilcoxon and sign tests, BM25-vs-dense disagreements.
- [x] (Causes in `eval/causes.tsv`, shown in `summary_test.md`; owners to confirm.) Error analysis of the 10 largest BM25-vs-dense disagreements.
- [x] Run once, after tuning and round 2 are frozen. The test split must not influence any choice.

### 5. Citation review (all three)
- [x] (Second reader and browser check done; see `eval/results/citation_review.md`.) 15 test queries, top 3 from `hybrid_auth` and `bm25` (about 90 citations), scored 0–2 on five criteria. About 30 each.
- [x] Failure examples included.

### 6. Web page and checks
- [x] Browser check of the web page and result links (confirmed by Andres 2026-12-07).
- [ ] `make serve` works from a fresh clone.
- [x] Reproducibility check (2026-12-07): `make clean`, `make index embed`, `make evaluate-test` gave the same index statistics and identical result tables (2,346 passages, 4,845 terms, 152,732 postings).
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
