# Evaluation data

| File | Contents |
|---|---|
| `queries.tsv` | **Frozen 2026-11-30.** 60 questions (`qid, query, category, source, split, se_question_id`), 20 dev / 40 test, stratified by category. Rows with `se_question_id` come from Stack Exchange titles; those threads are excluded from the corpus at preprocessing time. |
| `FROZEN.json` | SHA-256 hashes of the frozen `passages.jsonl` and `queries.tsv`. `make check` verifies them. |
| `pools/pool_round1.csv` | Round-1 judgment pool: union of the top-5 of all four untuned systems (617 passages), shuffled. Not edited directly. |
| `judging/<name>.csv` | One sheet per judge (`gustavo`, `andres`, `amaan`), at most 250 rows each, created by `python -m visa_ir.eval.judging split`. Each judge edits only their own. |
| `judging/assignment.tsv` | Who grades each query: `calibration` (all three), `double` (a pair, for kappa) or `single`. |
| `judging/calibration_before.tsv` | Created by `make judge-calibration`: calibration grades before the discussion (used for kappa). |
| `judging/adjudicate_<name>.csv` | Created by `make judge-merge`: disagreements for that person to resolve (`final`). |
| `judging/agreement.csv`, `judging/flags.tsv` | Created by `make judge-merge`: Cohen kappa table; passages flagged incorrect/outdated. |
| `runs/*.round1.trec` | TREC run files that produced the round-1 pool. |
| `qrels.tsv` | Created by `make judge-merge`: final grades, `qid 0 pid grade`, for fully resolved queries. |
| `results/*_test.csv` | Test-split tables from `make evaluate-test`: `summary` (strict and lenient), `category_mrr`, `significance`, `disagreements` (BM25 vs dense, with the cause for each, from `causes.tsv`), and `per_query`. |
| `results/tune_*.tsv`, `results/tune_*.png` | Tuning grids and heatmaps from `make tune` (dev split only). |
| `results/citation_review_*.csv` | Citation-review summaries by system and tier, and the citations that need a browser check. The per-citation sheet is `citation_review/citation_review.csv`; the scoring rubric and worked examples are in `citation_review/citation_review_rubric.csv` and `citation_review_examples.csv`. |

Do not edit `queries.tsv` or regenerate the pool while judging is under way. Changing either means re-freezing (`make preprocess` with `--force`, then `make index embed pool freeze`) and discarding existing judgments.
