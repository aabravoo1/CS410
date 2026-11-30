# Evaluation data

| File | Contents |
|---|---|
| `queries.tsv` | **Frozen 2026-11-30.** 60 questions (`qid, query, category, source, split, se_question_id`), 20 dev / 40 test, stratified by category. Rows with `se_question_id` come from Stack Exchange titles; those threads are excluded from the corpus at preprocessing time. |
| `FROZEN.json` | SHA-256 hashes of the frozen `passages.jsonl` and `queries.tsv`. `make check` verifies them. |
| `GUIDELINES.md` | Relevance grading rules (0/1/2) and the double-judging process. |
| `pools/pool_round1.csv` | Round-1 judgment pool: union of the top-10 of all four untuned systems, shuffled. Fill `judge1`, `judge2`, `final`. |
| `runs/*.round1.trec` | TREC run files that produced the round-1 pool. |
| `qrels.tsv` | (to be created) adjudicated grades, `qid 0 pid grade`. |

Do not edit `queries.tsv` or regenerate the pool while judging is under way. Changing either means re-freezing (`make preprocess` with `--force`, then `make index embed pool freeze`) and discarding existing judgments.
