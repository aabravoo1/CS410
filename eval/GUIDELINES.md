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

1. **Calibration:** all three judges grade the same 5 queries, then discuss disagreements and add
   clarifications to this file.
2. **Double judging:** every query is graded by two judges (rotating pairs: Gustavo + Andres,
   Andres + Amaan, Amaan + Gustavo). Fill `judge1` / `judge2` with 0, 1 or 2.
3. **Agreement:** compute Cohen's kappa (`sklearn.metrics.cohen_kappa_score`) on judge1 vs judge2,
   overall and per category, before adjudication.
4. **Adjudication:** the third member resolves disagreements and writes `final`. Rows where both
   judges agree get `final` = their grade.
5. `final` grades are exported to `eval/qrels.tsv` (`qid 0 pid grade`). Unjudged passages count as
   non-relevant.
6. After tuning, a second pool (`pool_round2.csv`) contains only newly retrieved, unjudged
   passages; judge it the same way.
