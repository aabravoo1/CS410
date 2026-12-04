# Project Status & Manual Testing Guide

_Last updated: 2026-11-30 (data frozen; pool cut to depth 5; per-judge sheets ready). Update this file whenever a milestone lands._

## 1. Current state

### Summary

| Area                                    | Owner          | State                     | Notes                                                                                                                                                                                                                                                                 |
| --------------------------------------- | -------------- | ------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Repo scaffold, environment              | Andres         | Done                      | `requirements.txt` pinned; Python 3.10+ and JDK 21+                                                                                                                                                                                                                   |
| Corpus collection                       | Gustavo        | Done                      | 216 cached sources; see the source table below                                                                                                                                                                                                                        |
| Cleaning, segmentation, dedup           | Gustavo        | Done, **frozen**          | 2,346 passages; deterministic; `data/processed/passages.jsonl` committed                                                                                                                                                                                              |
| Tokenizer and inverted index            | Gustavo        | Done                      | 4,845 terms, 152,732 postings, avgdl 107.7 tokens                                                                                                                                                                                                                     |
| Lucene reference index                  | Gustavo        | Done                      | Used for the BM25 parity check                                                                                                                                                                                                                                        |
| BM25                                    | Andres         | Done (untuned)            | k1 = 1.2, b = 0.75; parity with Lucene: overlap@10 = 0.973, top-1 agreement = 98.3% (60 queries)                                                                                                                                                                      |
| Dense retrieval                         | Andres         | Done                      | `BAAI/bge-small-en-v1.5`, 384-d, ~13 s to embed on Apple MPS                                                                                                                                                                                                          |
| Hybrid authority-aware ranker           | Andres         | Done (untuned)            | λ = 0.5, γ = 0.2; tuning needs dev labels                                                                                                                                                                                                                             |
| Metrics                                 | Amaan          | Done                      | P@1/3/5, MRR@5, AP@5, nDCG@5, Authority@5 (unit-tested); cutoff 5 = pool depth                                                                                                                                                                                        |
| Query set                               | Amaan          | Done, **frozen**          | 60 queries, 11 categories, 20 dev / 40 test; frozen 2026-11-30                                                                                                                                                                                                        |
| Judging guidelines                      | Amaan          | Done                      | `eval/GUIDELINES.md`                                                                                                                                                                                                                                                  |
| Freeze record                           | Andres         | Done                      | `eval/FROZEN.json` (SHA-256 of passages and queries); check with `make check`                                                                                                                                                                                         |
| Judgment pool, round 1                  | Amaan          | Generated, **not judged** | Top 5 of each system: 617 passages (6–16 per query, mean 10.3)                                                                                                                                                                                                        |
| Judging sheets and merge script         | Amaan / Andres | Done                      | One CSV per judge in `eval/judging/`, max 250 rows (Gustavo 248, Andres 242, Amaan 241). 3 calibration queries (all three judges), 8 double-judged (kappa), 49 single-judged. `make judge-merge` gives kappa, adjudication and qrels. Instructions: `eval/JUDGING.md` |
| Relevance labels (qrels)                | All            | Not started               | No labels exist yet; none were invented                                                                                                                                                                                                                               |
| Tuning (k1, b, λ, γ) | Andres | Code done, not run | `make tune` (dev split only; writes `eval/tuned.json`, grids and heatmaps). Needs dev qrels |
| Final evaluation and significance tests | Amaan | Code done, not run | `make evaluate-test`: summary, per-category MRR, Wilcoxon and sign tests, BM25-vs-dense disagreements. Needs qrels |
| Citation-quality review                 | All            | Not started               |                                                                                                                                                                                                                                                                       |
| Web interface (FastAPI) | Amaan / Andres | Done (bare bones) | `make serve`: one page, four rankers side by side, disclaimer, JSON at `/api/search` |
| Final report, demo video                | All            | Not started               |                                                                                                                                                                                                                                                                       |

### Corpus

| Tier | Source | Pages / items | Passages | Access method |
|---|---|---|---|---|
| regulation | 8 CFR 214.2(f), 274a.12(b)(6), (c)(3) | 2 sections | 102 | eCFR API (version dated 2026-09-30) |
| federal | USCIS (OPT, STEM OPT, cap-gap, I-765, Policy Manual Vol. 2 Part F ch. 1–9) | 19 | 257 | Internet Archive snapshots |
| federal | SEVP Study in the States | 60 | 246 | Internet Archive snapshots |
| federal | State Dept student visa page | 1 | 22 | Internet Archive snapshot |
| university | UIUC, USC, Purdue, UW, UT Austin | 33 / 23 / 14 / 40 / 15 | 207 / 362 / 279 / 217 / 175 | Live fetch |
| community | Travel, Expatriates and Law Stack Exchange | 916 questions, 332 kept answers | 479 | Stack Exchange API |

- Deduplication removed 141 exact and 49 near-duplicate passages.
- In-page tables of contents ("On This Page:" plus their link lists) are stripped; the content after them is kept.
- 38 passages from the 25 Stack Exchange threads used as test queries were held out of the corpus.
- Median passage length is 158 words; the maximum is 220.

### Early label-free observations (untuned systems, all 60 queries)

| System | Authority@5 (official share of top 5) | Forum answer at rank 1 |
|---|---|---|
| bm25 | 0.627 | 38.3% |
| dense | 0.783 | 26.7% |
| hybrid_noauth | 0.733 | 31.7% |
| hybrid_auth | 0.907 | 10.0% |

Mean top-10 overlap: bm25 vs dense 0.285, bm25 vs hybrid_auth 0.513, dense vs hybrid_auth 0.530.

None of this measures relevance. It needs qrels.

### Repository
- GitHub: https://github.com/aabravoo1/CS410, branch `main`, all commits authored by Andres Bravo.
- Committed data: `data/processed/passages.jsonl` (the frozen corpus), `eval/FROZEN.json`, `eval/pools/pool_round1.csv`, `eval/judging/*.csv`, `data/raw/manifest.jsonl`.
- Gitignored (regenerable): raw HTML/XML/JSON/PDF, `data/processed/documents.jsonl`, `indexes/`.

### The freeze (read before changing data)
Judgments refer to passage IDs, so the passages and queries are frozen as of 2026-11-30.
- **Teammates do not run `make collect` or `make preprocess`.** Live pages change, so a fresh crawl would produce different passages. Use the committed `passages.jsonl` and run only `make index embed`.
- `make check` verifies that `passages.jsonl` and `queries.tsv` match `eval/FROZEN.json`.
- `make preprocess` refuses to overwrite frozen passages if the result differs. Override with `.venv/bin/python -m visa_ir.preprocess.run --force`, then `make freeze`, only if the team agrees to throw away existing judgments.

### Known issues / open decisions
1. ~~18 table-of-contents passages~~ — **fixed 2026-11-30** (TOC blocks stripped before the freeze).
2. **7 seed pages have no Internet Archive snapshot:**
   - USCIS Policy Manual Part F ch. 10–12 (likely "Reserved");
   - SEVP `full-course-of-study`, `obtaining-social-security-number`, `students-and-the-form-i-983`, `employers-and-the-form-i-983`.
   - Left out of the frozen corpus; adding them now would break the freeze.
3. **NYU and UMich were replaced by UW and UT Austin.** Both block scripted access and have sparse snapshots.
4. **Some casual queries still rank forum answers first**, e.g. Q37, a cap-gap question. Expected before tuning; revisit after γ is tuned.
5. **Snapshot staleness.** Federal pages are Oct–Nov 2026 snapshots and may lag the live sites.

### Next steps (in order)
1. ~~Clean up and freeze the data~~ — done 2026-11-30.
2. Each teammate: `git pull`, then `make index embed check`.
3. Invite Gustavo and Amaan as collaborators; send them `eval/JUDGING.md`.
4. Calibration: everyone grades the 3 calibration queries; `make judge-calibration` (commit `calibration_before.tsv`); meet and discuss.
5. Grade the rest; `make judge-merge`; adjudicate; rerun `make judge-merge` to export `eval/qrels.tsv`.
6. `make tune` on dev, commit `eval/tuned.json`; `python -m visa_ir.eval.pool --round 2` (uses tuned parameters); judge it; merge.
7. `make evaluate-test` (summary, significance, disagreements for the error analysis); citation review.
8. Final report, slides, demo.

---

## 2. Manual testing guide

All commands run from the project root. Expected values are the ones observed on 2026-11-30, after the freeze. If the corpus or queries change, counts will differ; behavior should not.

### 2.0 Prerequisites

```bash
java -version                         # must report 21 or newer (Pyserini/Lucene)
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/pip install -e . --no-deps  # makes `python -m visa_ir...` work without PYTHONPATH
```

Java/Lucene and Hugging Face print warnings on stderr. They are harmless. Append `2>/dev/null` to hide them.

### 2.1 Unit tests

```bash
make test
```

**Expect:** `37 passed`. The tests cover:
- identifier normalization;
- sentence windowing and overlap;
- dedup;
- index statistics on a toy corpus;
- BM25 against hand-computed scores;
- every metric against hand-computed values;
- the authority prior and hybrid fusion;
- TOC stripping;
- BM25 parity with Lucene (skipped if indexes are not built);
- the freeze record matching the checked-out data;
- judging: assignment within the 250-row limit, majority vote, adjudication, calibration snapshot, qrels export, rejection of edited rows.

### 2.2 Corpus collection

**Teammates skip this section** (see *The freeze*). It only applies if the team decides to rebuild the corpus.

**Fresh collection** (needs network; about 20 minutes because of politeness delays and Internet Archive lookups):

```bash
make collect
```

**Expect:** per-source page counts close to the table in §1, plus about 7 `[skip]` lines for pages with no snapshot.

**Offline rerun** (machine already has the cache):

```bash
.venv/bin/python -m visa_ir.collect.run --offline
```

**Expect:** it finishes in seconds with no network access. The summary shows `ecfr api 2`, `sevp wayback 60`, `uscis wayback 19`, `uiuc_isss live 33`, and so on.

**Manual checks**
- Open `data/raw/manifest.jsonl`. Every row has `url`, `fetched_from` (`live|wayback|api`), `snapshot_ts` for Wayback rows, and a `sha256`.
- Pick a Wayback row and open `https://web.archive.org/web/<snapshot_ts>/<url>` in a browser. It should show the same page.

### 2.3 Preprocessing and the freeze check

```bash
make check        # expect: OK: data matches the freeze record
make preprocess   # only on a machine that has the raw cache (data/raw)
```

**Expect:**
```
documents: 534   passages: 2346   dedup removed: exact=141 near=49   held-out SE passages removed: 38
```

**Determinism:** on the machine with the original cache, `make preprocess` rebuilds a byte-identical `passages.jsonl`, so the freeze guard passes silently.

**Spot-check 10 random passages:**
```bash
.venv/bin/python -c "
import json, random
ps = [json.loads(l) for l in open('data/processed/passages.jsonl')]
for p in random.sample(ps, 10):
    print(p['tier'], '|', p['source_id'], '|', p.get('cite') or p['heading_path'])
    print('  ', p['text'][:300].replace(chr(10), ' / '), '\n')
"
```

Pass criteria:
- the text is real content (no menus, cookie banners, footers or "On This Page" lists);
- the heading path makes sense;
- regulation passages have a `cite` like `8 CFR 214.2(f)(10)(i)`.

**Leakage check** (must print `leaked: 0`):
```bash
.venv/bin/python -c "
import json, csv
ps = [json.loads(l) for l in open('data/processed/passages.jsonl')]
held = {r['se_question_id'] for r in csv.DictReader(open('eval/queries.tsv'), delimiter='\t') if r['se_question_id']}
print('leaked:', sum(p.get('question_id') in held for p in ps))
"
```

### 2.4 Indexes and the BM25 parity check

```bash
make index
.venv/bin/python -m visa_ir.eval.parity 2>/dev/null
```

**Expect:**
- `inverted index: N=2346 vocab=4845 postings=152732 avgdl=107.7`
- `{'n': 60, 'overlap@10': 0.973, 'top1_agreement': 0.983..., 'min_overlap': 0.9}`

Parity must be ≥ 0.8. Our scores differ from Lucene's by design, because the IDF formulas differ; the rankings should not.

**Tokenizer check:**
```bash
.venv/bin/python -c "from visa_ir.text import tokenize; print(tokenize('Can an F-1 student file the I-765 under 8 CFR 214.2(f)(11)? H-1B cap-gap'))" 2>/dev/null
```

**Expect** identifiers kept whole: `f1`, `i765`, `8cfr`, `214.2`, `f11`, `h1b`. Words are stemmed, e.g. `student`, `file`.

### 2.5 Dense embeddings

```bash
make embed
```

**Expect:** `dense: (2346, 384) on mps:0`, or `cpu`/`cuda` on other machines. The first run downloads the model (~130 MB).

### 2.6 Interactive search (main manual test)

```bash
.venv/bin/python -m visa_ir.search "QUERY" --ranker all -k 3 2>/dev/null   # compare all four systems
.venv/bin/python -m visa_ir.search "QUERY" --explain -k 5 2>/dev/null      # hybrid score breakdown
.venv/bin/python -m visa_ir.search "QUERY" --ranker bm25 --k1 0.9 --b 0.4  # try other parameters
```

Each result shows:
- its tier and publisher;
- its citation or heading path;
- the score (plus BM25, dense and authority components with `--explain`);
- a 350-character excerpt;
- a source link.

**Suggested test queries and expected behavior**

| # | Query | What to look for |
|---|---|---|
| 1 | `lost my job on opt what now` | **Vocabulary mismatch.** BM25's top 3 are unrelated forum answers about job searches. Dense finds OPT FAQ content and the "90 cumulative days of unemployment" rule. hybrid_auth puts university OPT-status pages first. |
| 2 | `I-983 training plan` | **Identifier query.** BM25 rank 1 is `8 CFR 214.2(f)(10)(ii)(C)(7)` (Training Plan for STEM OPT Students, Form I-983). |
| 3 | `how many hours can i work on campus` | All systems should surface "20 hours per week during the semester". With `--explain`, the top USC passage has bm25_norm = 1.00, dense_norm = 1.00, authority = 0.70. |
| 4 | `What is the maximum period of unemployment permitted during post-completion OPT?` | **Formal query.** Dense rank 1 is the USCIS "Unemployment Limits" passage; BM25 misses it. Both hybrids show that passage plus 8 CFR 214.2(f)(10)(ii)(D) in the top 3. |
| 5 | `cpt 1st yr? can i do cpt in my first year` | **Casual query.** Dense/hybrid_noauth rank a Stack Exchange answer first. hybrid_auth replaces it with UW "CPT Eligibility" (the authority effect). |
| 6 | `h1b got picked but opt ends in june can i keep working` | **Known weak spot** (cap-gap). Forum answers dominate all systems; the UIUC cap-gap FAQ appears around rank 3. |
| 7 | `8 CFR 214.2(f)(9)(i)` (with `--ranker bm25`) | A citation as the query returns (f)(9) regulation paragraphs at ranks 1–3; `8 CFR 214.2(f)(9)(i)` (on-campus employment) is at ranks 2 and 3. |

**Authority sweep:** run query 5 with `--ranker hybrid_auth --gamma 0`, then `0.2`, then `0.5`.

**Expect:** the Stack Exchange answer is rank 1 at γ = 0, drops to rank 4 at γ = 0.2, and leaves the top 5 at γ = 0.5. At γ = 0.5, federal (SEVP/USCIS) passages take ranks 1, 3 and 4. Too large a γ starts favoring *source* over *relevance*, which is exactly what dev-set tuning has to balance.

### 2.7 Citation links (browser)

For 5 results from §2.6, copy the printed link into a browser.

**Expect:**
- **eCFR links** (`...section-214.2#p-214.2(f)(10)(i)`) jump to that exact paragraph.
- **Web links** end in `#:~:text=...`, and the browser scrolls to and highlights the passage's first words. Chrome, Edge, Safari 16.1+ and Firefox 131+ support this.
  - If nothing is highlighted, the live page has changed since our snapshot. Record that in the citation review; it is a real finding.
- **Federal pages** (uscis.gov, studyinthestates.dhs.gov, travel.state.gov) open the live site. Our text came from the snapshot whose date is in the manifest.

### 2.8 Judgment pool and labeling workflow

```bash
make pool        # regenerates eval/pools/pool_round1.csv (depth 5; skips pairs already in eval/qrels.tsv)
                 # do not rerun after judging starts: the sheets are built from the committed pool
make judge-status
```

**Expect:** `pool round 1: 60 queries, 617 passages to judge (per query min=6 mean=10.3 max=16)`, then `0/248`, `0/242`, `0/241` graded for gustavo, andres, amaan.

**Manual checks**
- Open `eval/judging/andres.csv` in Excel or Google Sheets. The 27 rows with `calibration = yes` come first.
- `eval/judging/assignment.tsv` lists 3 `calibration`, 8 `double` and 49 `single` queries.
- Columns `grade`, `incorrect_or_outdated` and `notes` are empty. No cell starts with `-`, `=`, `+` or `@` (they would be read as formulas).
- The `url` column opens with the text-fragment highlight.
- `make judge-merge` on the empty sheets reports `final grades: 0/617` and writes an empty `eval/qrels.tsv`. Don't commit that run's output.
- `eval/runs/*.round1.trec` files exist (TREC format: `qid Q0 pid rank score run`).

**Dry run of the labeling → metrics path** (writes only to `/tmp`):
```bash
.venv/bin/python -c "
from visa_ir.eval.metrics import evaluate, mean_metrics
run = {}
for line in open('eval/runs/hybrid_auth.round1.trec'):
    q, _, pid, rank, *_ = line.split(); run.setdefault(q, []).append(pid)
# pretend the 3rd-ranked passage of each query was judged 'answers' (2): MRR must be 1/3
qrels = {q: {pids[2]: 2} for q, pids in run.items()}
print(mean_metrics(evaluate(run, qrels)))
"
```

**Expect:** `RR@5 = 0.333`, `P@1 = 0`, `P@3 = 0.333`, `P@5 = 0.2`. This only checks the plumbing; the labels are fake and must never be committed.

### 2.9 Not testable yet
- **Web UI.** Use §2.6 until FastAPI is built.
- **Tuned parameters, test-split metrics, significance tests.** These need real qrels.

### Troubleshooting

| Symptom | Fix |
|---|---|
| `JavaException` / `No JVM` | Install JDK 21+ and make sure `java -version` works in the same shell |
| `FileNotFoundError: inverted.pkl` or `dense_bge_small.npy` | Run `make index embed` |
| `Refusing to overwrite frozen passages` | Expected: use the committed `passages.jsonl` (`git checkout data/processed/passages.jsonl`) |
| `make check` fails | Your `passages.jsonl` or `queries.tsv` differs from the frozen version: `git checkout` both files |
| `ModuleNotFoundError: visa_ir` | `.venv/bin/pip install -e . --no-deps`, or prefix with `PYTHONPATH=src` |
| Collection 403/429 errors | Wait and rerun; cached pages are not refetched. Federal sites are fetched via the Internet Archive on purpose |
| Search results differ from §2.6 | Expected if the corpus, queries or parameters changed. Check the counts in §2.3–2.4 first |
