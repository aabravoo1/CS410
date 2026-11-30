# Evaluation data

| File | Contents |
|---|---|
| `queries.tsv` | **Frozen 2026-11-30.** 60 questions (`qid, query, category, source, split, se_question_id`), 20 dev / 40 test, stratified by category. Rows with `se_question_id` come from Stack Exchange titles; those threads are excluded from the corpus at preprocessing time. |
| `FROZEN.json` | SHA-256 hashes of the frozen `passages.jsonl` and `queries.tsv`. `make check` verifies them. |
| `GUIDELINES.md` | Relevance grading rules (0/1/2) and the double-judging process. |
| `JUDGING.md` | Step-by-step judging instructions (send this to the judges). |
| `pools/pool_round1.csv` | Round-1 judgment pool: union of the top-5 of all four untuned systems (617 passages), shuffled. Not edited directly. |
| `judging/<name>.csv` | One sheet per judge (`gustavo`, `andres`, `amaan`), at most 250 rows each, created by `python -m visa_ir.eval.judging split`. Each judge edits only their own. |
| `judging/assignment.tsv` | Who grades each query: `calibration` (all three), `double` (a pair, for kappa) or `single`. |
| `judging/calibration_before.tsv` | Created by `make judge-calibration`: calibration grades before the discussion (used for kappa). |
| `judging/adjudicate_<name>.csv` | Created by `make judge-merge`: disagreements for that person to resolve (`final`). |
| `judging/agreement.md`, `judging/flags.tsv` | Created by `make judge-merge`: Cohen's kappa report; passages flagged incorrect/outdated. |
| `runs/*.round1.trec` | TREC run files that produced the round-1 pool. |
| `qrels.tsv` | Created by `make judge-merge`: final grades, `qid 0 pid grade`, for fully resolved queries. |

Do not edit `queries.tsv` or regenerate the pool while judging is under way. Changing either means re-freezing (`make preprocess` with `--force`, then `make index embed pool freeze`) and discarding existing judgments.
