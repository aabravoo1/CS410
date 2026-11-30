# Relevance Judging Guidelines

These guidelines are fixed **before** anyone looks at system output, and apply to every pool
(`eval/pools/pool_round*.csv`).

## What you are judging

For each row you see a student question (`query`) and one retrieved passage (`text`, with its
`title` / `heading_path`). Decide how well **this passage by itself** answers **this question**.

## Grades

| Grade | Meaning | Example (query: "how many days of unemployment are allowed on OPT?") |
|---|---|---|
| **2 — answers** | The passage states the rule or fact that answers the question, possibly with conditions or exceptions. A student could act on it (after confirming with a DSO). | "...may not accrue an aggregate of more than 90 days of unemployment during any post-completion OPT..." |
| **1 — related** | Right topic, useful context, but does not answer the specific question. | A general description of post-completion OPT that never mentions unemployment. |
| **0 — not relevant** | Different topic, or only shares keywords. | A passage about the I-901 SEVIS fee. |

## Rules

1. **Judge relevance only, not authority.** A Stack Exchange answer that correctly states the rule
   gets a 2, the same as USCIS text. (Authority is what the hybrid ranker adds; mixing it into the
   labels would make that comparison circular.)
2. **Judge the passage, not the page.** If the answer is elsewhere on the linked page but not in
   this passage, grade 1 at most.
3. **Partial answers:** if the question has two parts and the passage fully answers one, grade 2.
4. **Different school's procedure:** a university page describing *its own* internal process
   (portal names, office hours) for the right rule is a 1 unless it also states the rule.
5. **Wrong or outdated content:** grade relevance as written, and put `x` in
   `incorrect_or_outdated` (e.g., cites a superseded rule, contradicts 8 CFR). This column feeds
   the citation-quality review.
6. Don't look up which system produced a row; pools are shuffled on purpose.
7. When unsure between two grades, pick the lower one and write a short note in `notes`.

## Process

Step-by-step instructions: [`JUDGING.md`](JUDGING.md).

1. **Pool:** the top 5 passages of each of the four systems, per query (617 passages for 60 queries).
2. **One sheet per judge:** `eval/judging/<name>.csv`, containing only that judge's rows (at most
   250 each), with a single `grade` column. Nobody edits anyone else's file or sees their grades.
   Who grades which query is listed in `eval/judging/assignment.tsv`.
3. **Calibration:** all three judges grade the same 3 dev queries (Q26 CPT, Q46 grace period, Q52
   OPT; rows marked `calibration = yes`). `make judge-calibration` saves these grades to
   `calibration_before.tsv` and lists disagreements; then we discuss and add clarifications to this
   file. Final grade for these rows = majority vote; Andres breaks three-way ties.
4. **Double judging (agreement sample):** one query from each of the other 8 categories (60
   passages) is graded by two judges, rotating pairs. The third member adjudicates disagreements.
5. **Single judging:** the remaining 49 queries are graded by one judge each, as in TREC. Loads are
   balanced: Gustavo 248, Andres 242, Amaan 241 rows.
6. **Agreement:** `make judge-merge` reports Cohen's kappa (graded 0/1/2 and strict 2-vs-rest) on
   the double-judged rows plus the pre-discussion calibration grades (141 judge pairs), overall and
   per pair, in `eval/judging/agreement.md`.
7. **Adjudication:** disagreements go to `eval/judging/adjudicate_<name>.csv`; that person fills
   `final`.
8. **qrels:** final grades are exported to `eval/qrels.tsv` (`qid 0 pid grade`) for every query
   whose pooled passages all have a final grade. Unjudged passages count as non-relevant, so
   metrics are reported at cutoff 5 (P@1/3/5, MRR@5, nDCG@5).
9. After tuning, a second pool (`pool_round2.csv`) contains only newly retrieved, unjudged
   passages; it is split and judged the same way.
