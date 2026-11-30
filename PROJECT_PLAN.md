# Project Plan: Visa & Immigration Document Assistant (CS 410)

Team: Gustavo Higuera (gh31), Andres Bravo (andresb6, coordinator), Amaan Ghoghawala (amaang2)

## Context

International students ask questions like *"can I do a summer internship on F-1?"*. The answers are scattered across federal regulations, USCIS/SEVP pages, university ISSS pages and forums. A wrong answer can put their legal status at risk.

We will build a **retrieval-only** assistant. It returns ranked, citable passages from official sources, never generated advice. It compares three rankers:

1. BM25 over our own inverted index.
2. Dense embedding retrieval.
3. A hybrid ranker that also weights source authority.

We evaluate on hand-labeled student questions using P@k and MRR, plus a qualitative citation review.

The project directory `/Users/c3ai/Documents/Masters/CS 410 Text Information Systems/Project` is empty and is not a git repo. Everything below is new work, plus a small amount of code reused from MP1/MP2.

**Decisions:**
- FastAPI + HTML UI.
- Corpus: UIUC ISSS plus 4 other universities.
- Forum tier: Stack Exchange.
- Rankers: only the three in the proposal (no QL, RM3, cross-encoder or learned-to-rank extensions).

### Environment facts (verified 2026-11-17)
- Python 3.13.9, Java 23 (Pyserini needs JDK ≥ 21).
- Installed: pyserini 2.4.0, torch, fastapi, flask, scikit-learn, numpy, bs4.
- **Not installed:** sentence-transformers, faiss, trafilatura, playwright.
- **travel.state.gov, uscis.gov and studyinthestates.dhs.gov return HTTP 403 to scripted requests**, even with a browser User-Agent.
  - Wayback Machine raw snapshots work, e.g. `https://web.archive.org/web/20260703082505id_/https://travel.state.gov/.../student-visa.html` → 200, title "Student Visa".
  - Wayback has snapshots of the USCIS Policy Manual and SEVP pages from Oct–Nov 2026.
- **isss.illinois.edu**: direct fetch → 200.
- **eCFR API** works but requires an `Accept-Encoding: gzip` header. Without it the API returns 406.
  - `https://www.ecfr.gov/api/versioner/v1/full/2026-09-30/title-8.xml?part=214&section=214.2` → 168 KB XML with 1,992 `<P>` paragraphs.
  - Check the latest date first: `/api/versioner/v1/versions/title-8.json?part=214`.
- **Stack Exchange API** works without a key (300 requests/day/IP; a free key raises this to 10k). All content is licensed CC BY-SA 4.0. Relevant tags:
  - travel: `f1-visas` (202 questions), `student-visas` (109)
  - expatriates: `student-visa` (405), `students` (100)
  - law: `f1-visa` (15)

### Course concepts → where they appear in the project (from the week 1–9 notes PDF and the formula sheet)

| Course topic (week) | Used in |
|---|---|
| Inverted index, postings, df, doc length, term-at-a-time scoring with accumulators (wk 2) | Step 3: our own index and BM25 scorer |
| TF transformation, k1 as the TF upper bound, b for length normalization, IDF `log((M+1)/df)` (wk 2) | Step 4: BM25 formula and the k1/b sweep |
| VSM, cosine similarity (wk 1–2) | Step 5: dense retrieval is VSM over learned embeddings |
| Evaluation: P@k, AP/MAP, MRR = mean of 1/r, nDCG with graded relevance, **pooling**, **statistical significance** (sign test / Wilcoxon) (wk 3) | Steps 7–8 |
| Link analysis: PageRank/HITS "authority" as a query-independent document prior (wk 5) | Step 6: authority prior A(d) |
| Learning to rank as a linear combination of features (wk 6) | Step 6: hybrid = weighted sum of BM25, dense and authority, with weights tuned on a dev split |
| Web crawling and politeness (wk 5) | Step 1: crawler |
| Independence assumption: duplicates add nothing (wk 1), clustering/similarity (wk 9) | Step 2: near-duplicate removal |
| Categorization evaluation: kappa / agreement (wk 9) | Step 7: inter-annotator agreement |

---

## Repository layout (create in `Project/`)

```
Project/
  README.md  requirements.txt  Makefile  .gitignore
  config/sources.yaml            # every seed URL, its source_id, tier, CSS selector
  data/raw/<source_id>/*.html    # cached fetches (gitignored except manifest)
  data/raw/manifest.jsonl        # url, fetched_from (live|wayback|manual|api), snapshot_ts, sha256, retrieved_at
  data/processed/documents.jsonl # cleaned docs with section structure
  data/processed/passages.jsonl  # final retrieval units
  indexes/inverted.pkl  indexes/lucene/  indexes/dense_bge_small.npy
  eval/queries.tsv  eval/qrels.tsv  eval/pools/  eval/runs/  eval/results/
  src/visa_ir/
    collect/{fetch.py, ecfr.py, web.py, stackexchange.py}
    preprocess/{clean.py, segment.py, dedup.py}
    text.py                       # tokenizer, shared by index and query
    index/inverted.py
    rank/{bm25.py, dense.py, authority.py, hybrid.py, base.py}
    eval/{metrics.py, pool.py, run_eval.py, significance.py, tune.py}
    app/{main.py, templates/index.html, templates/results.html, static/style.css}
  scripts/  (thin CLI wrappers; each step is `python -m visa_ir.<module>`)
  tests/
```

**Step 0 (Andres, day 1): set up the repo and environment.**
1. `git init`, create a GitHub repo, add all three members, and protect `main` (changes go through PRs).
2. `python3 -m venv .venv && source .venv/bin/activate`
3. `requirements.txt` (pin exact versions after the first install):
   - pyserini, sentence-transformers, torch, numpy, scipy, scikit-learn, pandas
   - requests, beautifulsoup4, lxml, trafilatura, pypdf, pyyaml, tqdm
   - fastapi, uvicorn, jinja2, pytest
4. Every teammate installs JDK 21+ (`java -version`).
5. `.gitignore`: `.venv/`, `data/raw/**/*.html`, `indexes/`, `*.npy`.

---

## Step 1: Corpus collection (owner: Gustavo)

### 1a. `config/sources.yaml`: one entry per source

Fields: `source_id`, `tier`, `publisher`, `method` (`ecfr_api | live | wayback | se_api | manual`), `seeds`, optional `crawl_prefix`, `max_depth`, `content_selector`.

Seeds:

**Tier `regulation`** (8 CFR via the eCFR API)
- §214.2(f): F-1 students, including CPT/OPT at (f)(10)–(f)(12), on-campus employment (f)(9), grace periods, transfer and reduced course load.
- §274a.12(b)(6) and (c)(3): employment authorization for students.

**Tier `federal`**
- USCIS, fetched via `wayback`:
  - `/working-in-the-united-states/students-and-exchange-visitors/` (students-and-employment, OPT, STEM OPT)
  - the cap-gap page
  - `/i-765` plus the I-765 instructions PDF
  - Policy Manual Vol 2 Part F (Students), all chapters that are not "Reserved"
- SEVP Study in the States, fetched via `wayback`:
  - `/students/maintaining-status`, `/students/full-course-of-study`, `/students/working-united-states`, `/students/work/applying-for-practical-training`
  - `/stem-opt-hub` and its children
  - travel and transfer pages
  - `/students/prepare/students-and-the-form-i-20`
- State Department, fetched via `wayback`:
  - `travel.state.gov/content/travel/en/us-visas/study/student-visa.html`

**Tier `university`** (fetched `live`)
- UIUC ISSS (verified URLs):
  - `/students/employment/{f1-employment,f1-cpt,f1-pre-completion-opt,f1-opt,f1-opt-stem}/`
  - `/students/f1j1-nonimmstatus/` and its children
  - `/students/f1j1-travel/`
  - `/students/transferring-out/`
- Also USC OIS, Purdue ISS, University of Washington ISS and UT Austin ISSS. Seed each with its F-1 employment / status / travel pages and crawl in-scope links (`crawl_prefix`, `max_depth` 0–2). NYU and UMich were dropped: both block scripted access and have few Internet Archive snapshots.

**Tier `community`**
- Stack Exchange (see 1d).

### 1b. `collect/fetch.py`: polite fetching with a cache

- `fetch(url, method)`:
  1. Check robots.txt with `urllib.robotparser`.
  2. Sleep 1.5 s per host between requests.
  3. Send User-Agent `CS410-VisaIR/1.0 (student project; contact <email>)`.
  4. Cache to `data/raw/<source_id>/<sha1(url)>.html`. If the cache file exists, skip the fetch.
  5. Append a row to `manifest.jsonl`.
- **Wayback path**, used for the 403 sites:
  1. Call `GET https://archive.org/wayback/available?url=<url>` and read `archived_snapshots.closest.timestamp`.
  2. Fetch `https://web.archive.org/web/<ts>id_/<url>`. The `id_` suffix returns the original HTML without the Wayback toolbar. `requests` decompresses gzip automatically.
  3. Store `snapshot_ts`.
  4. **Always cite the live canonical URL**, and show "snapshot as of <date>" in the UI.
- **Manual fallback**, if no snapshot exists:
  1. Open the page in a browser and choose File → Save Page As → "Web Page, HTML only".
  2. Save it to `data/raw/manual/` and list it in sources.yaml with `method: manual`.
- **Crawl mode** (universities): BFS from the seeds and follow only links that start with `crawl_prefix`. Keep a page only if its text matches a keyword list:
  - `F-1`, `OPT`, `CPT`, `STEM`, `I-20`, `SEVIS`, `employment`, `status`, `travel`, `transfer`, `grace period`, `full course`, `reduced course`.
- **PDFs** (the I-765 instructions): extract the text with `pypdf`. Keep only the pages that mention "(c)(3)" or "student".

### 1c. `collect/ecfr.py`

1. Fetch the latest version date from `versions/title-8.json?part=214`.
2. Fetch `full/<date>/title-8.xml?part=214&section=214.2` with the header `Accept-Encoding: gzip`. Do the same for 274a.12.
3. Parse with `lxml`. Walk the `<P>` elements and track the paragraph designators `(f)`, `(10)`, `(ii)`, `(A)` to build a hierarchical citation such as `8 CFR 214.2(f)(10)(ii)(A)`.
4. Keep only paragraphs under `(f)` for 214.2, and only the student-related paragraphs of 274a.12.
5. Save each paragraph as `{cite, text, url}`. The URL is `https://www.ecfr.gov/current/title-8/section-214.2#p-214.2(f)(10)(ii)(A)`; eCFR uses `#p-` anchors, so citations deep-link to the paragraph.

### 1d. `collect/stackexchange.py`

1. **Collect questions.** Page through `GET https://api.stackexchange.com/2.3/questions?tagged=<tag>&site=<site>&filter=withbody&pagesize=100&page=N&sort=votes` for each (site, tag) pair in Context.
   - Add `search/advanced?q=OPT|CPT&site=expatriates` to pick up untagged questions.
   - Respect the `backoff` and `quota_remaining` fields in the response.
2. **Collect answers.** Call `GET /2.3/questions/{id1;id2;…}/answers?site=…&filter=withbody` for up to 100 ids per call.
3. **Filter.**
   - Keep questions that mention an F-1/U.S. keyword (or carry an F-1 tag).
   - Keep answers that are accepted or have score ≥ 2.
   - Store author, score, `is_accepted`, link, `creation_date` and license.
4. **Plan for leakage now.** Questions that Amaan later chooses as test queries must be removed from the corpus (see 7a), so keep `question_id` on every SE passage.

**Size target:** about 150–300 official/university pages plus about 400–800 SE answers, giving roughly 3k–8k passages. Brute-force dense search is fine at that size; no faiss needed.

**Done when:** `manifest.jsonl` covers every seed, each source has ≥ 1 fetched doc, and `make collect` reruns from cache with zero network calls.

## Step 2: Preprocessing and passage segmentation (owner: Gustavo)

### `preprocess/clean.py`
For HTML:
1. Parse with BeautifulSoup + lxml.
2. Select `content_selector` from sources.yaml, e.g. `main`, `#main-content`, `article`. If the selector matches nothing, fall back to `trafilatura.extract(html, output_format="markdown", include_tables=True)`.
3. Remove `nav`, `header`, `footer`, `aside`, `script`, `style`, `form` and breadcrumb elements.
4. Keep `h1`–`h4` as section boundaries, keep list items as lines, and flatten tables to "col: val" lines.
5. Extract the "Last Reviewed/Updated" date with a regex when present.

Output one `documents.jsonl` row per document:
`{doc_id, source_id, tier, publisher, title, url, snapshot_ts, last_updated, sections:[{heading_path, text}]}`.

### `preprocess/segment.py`: how passages are formed
- **Web pages:** each section becomes a unit. If a section has more than 220 words, split it with a sliding window of 200 words and a 50-word overlap, breaking only at sentence boundaries. Merge sections under 40 words into the next one.
- **eCFR:** merge consecutive sibling paragraphs until they reach about 200 words. Never cross a level-3 designator such as `(f)(10)` → `(f)(11)`. The citation is the first paragraph's cite.
- **Stack Exchange:** passage = `"Q: <title>\nA: <answer body>"`. Long answers use the same windowing as web pages.
- **Passage record:**
  `{pid, doc_id, source_id, tier, title, heading_path, text, url, anchor, cite, last_updated, se_score, se_accepted, question_id}`
- **`anchor`:**
  - eCFR: the `#p-…` anchor.
  - Web pages: a URL text fragment built from the first 6–8 words of the passage, `#:~:text=<urlencoded words>`, so the browser scrolls to and highlights the cited text.

### `preprocess/dedup.py`
- Exact duplicates: compare the SHA1 of the normalized text and drop repeats.
- Near-duplicates **within the same source**: Jaccard similarity of 5-word shingles ≥ 0.9 means drop the shorter passage. This catches repeated boilerplate such as "Contact your DSO…" blocks.
- **Keep cross-source duplicates.** A university page that quotes USCIS is exactly the case the authority prior has to sort out.
- Log the counts removed so they can go in the report.

**Done when:** `passages.jsonl` is written and every passage has a non-empty `url`, `tier` and `text`. Spot-check 20 random passages for leftover navigation junk.

## Step 3: Tokenizer and inverted index (owner: Gustavo)

### `text.py`: one tokenizer shared by indexing and querying
1. Lowercase the text.
2. Normalize immigration identifiers before tokenizing, using regexes:
   - `F-1`/`F1`/`f 1` → `f1`; `J-1` → `j1`; `I-20` → `i20`; `I-765` → `i765`; `I-983` → `i983`; `H-1B` → `h1b`
   - `8 CFR` → `8cfr`
   - `(c)(3)(B)` → `c3b`
   Without this step, standard tokenization splits these identifiers into meaningless single characters.
3. Tokenize with `pyserini.analysis.Analyzer(get_lucene_analyzer())`, which applies Porter stemming and English stopwords. Using it keeps our tokens identical to Pyserini's, which the parity test relies on.
4. Unit-test the normalization cases above.

### `index/inverted.py`
This mirrors the week 2 lecture: a dictionary plus postings lists.

Data structures:
- `vocab: term → term_id`
- `postings[term_id] = list of (doc_idx, tf)`, sorted by doc_idx
- `df[term_id]`, `doc_len[doc_idx]`, `avgdl`, `N`

Construction:
1. Read the passages in order. For each one, `Counter(tokens)`.
2. Append `(doc_idx, tf)` to that term's postings.
3. Save the whole structure with `pickle` to `indexes/inverted.pkl`.

The corpus fits in memory, so no sort-based merge is needed. The report should still describe the sort-based construction from week 2.

Also build a **Pyserini Lucene index** of the same passages, for a parity check and as a speed reference. Reuse the pattern from `Assignment 1 MP1/CS410-MP1-code/main.py`:
1. `preprocess_corpus`: write `{"id": pid, "contents": text}` JSONL.
2. `build_index`: `python -m pyserini.index.lucene --collection JsonCollection --generator DefaultLuceneDocumentGenerator --storePositions --storeDocvectors --storeRaw`.

Feed it the *normalized* text (step 2 of the tokenizer) so both indexes see the same identifiers.

**Done when:** `tests/test_index.py` passes. On a 3-document toy corpus, check df, tf and avgdl by hand.

## Step 4: BM25 (owner: Andres)

`rank/base.py` defines `Retriever.search(query, k) -> list[(pid, score)]` and `score(query, pids) -> dict`. `score` is needed so the hybrid ranker can score any candidate.

### `rank/bm25.py`
This implements the course formula exactly (formula sheet):
```
score(q,d) = Σ_{w ∈ q∩d} c(w,q) · (k1+1)·c(w,d) / (c(w,d) + k1·(1 − b + b·|d|/avdl)) · log((N+1)/df(w))
```
Scoring is term-at-a-time with an accumulator dict (week 2 "fast search"):
1. Process query terms in increasing df order, so rare terms are scored first.
2. For each posting, add the term's score to `acc[doc]`.
3. Take the top k with `heapq.nlargest`.

Defaults: `k1=1.2, b=0.75` until tuned.

**Parity check** (`tests/test_bm25_parity.py`):
- Run 20 queries through our BM25 and through Pyserini `LuceneSearcher.set_bm25(k1, b)` with the same k1 and b.
- Require top-10 overlap ≥ 0.8 on average.
- Exact scores will differ because Lucene uses IDF `log(1 + (N − df + 0.5)/(df + 0.5))`. Document that in the report as a known difference.

**Tuning** (on the dev split only, after Step 7 provides it):
- Grid: `k1 ∈ {0.6, 0.9, 1.2, 1.5, 2.0}`, `b ∈ {0.3, 0.5, 0.75, 0.9}`.
- Optimize MRR@5.
- Reuse `sweep_k1`/`sweep_b`/`plot_sweep` from `Assignment 1 MP1/CS410-MP1-code/experiment_task1.py` for the plots.
- Expect a smaller b to work better, because our passages have nearly uniform length.

## Step 5: Dense retrieval (owner: Andres)

### `rank/dense.py`
- **Model:** `BAAI/bge-small-en-v1.5` from sentence-transformers. It has 384 dimensions, is tuned for retrieval, and runs fast on Apple MPS.
  - Queries must be prefixed with `"Represent this sentence for searching relevant passages: "`. Passages get no prefix.
- **Passage text to embed:** `f"{title} > {heading_path}\n{text}"`. Including the heading context helps short sections.
- **Encoding:** `model.encode(texts, batch_size=64, normalize_embeddings=True, device="mps" or "cpu", show_progress_bar=True)`.
  - Save to `indexes/dense_bge_small.npy`, plus a `pids.json` file for row order.
- **Search:** `scores = E @ q_vec`. Because the vectors are normalized, this is cosine similarity, i.e. the VSM in a learned space. Take `np.argpartition` for the top k, then sort.
- `score(query, pids)` returns `E[idx] @ q_vec` for any set of candidates.

**Done when:** a query like "can I work off campus my first year" returns CPT/eligibility passages even with no lexical overlap. Note 3–5 such vocabulary-mismatch examples for the report.

## Step 6: Hybrid authority-aware ranker (owner: Andres)

### `rank/authority.py`: query-independent prior A(d) ∈ [0, 1]
This plays the role of PageRank/HITS authority in the week 5–6 LTR feature view.

| tier | A(d) |
|---|---|
| regulation (8 CFR, eCFR) | 1.00 |
| federal (USCIS, SEVP, DOS) | 0.90 |
| university ISSS | 0.70 |
| community, accepted answer | 0.30 + 0.10·min(1, log1p(score)/log1p(50)) |
| community, other answer | 0.15 + 0.10·min(1, log1p(score)/log1p(50)) |

- Keep the tier values in `config/sources.yaml` so they are not hard-coded.
- **Staleness penalty:** −0.1 if `last_updated` is more than 3 years old (SE `creation_date` counts as the update date).

### `rank/hybrid.py`
For each query:
1. **Candidates** = BM25 top-100 ∪ dense top-100.
2. **Complete the scores.** Call `bm25.score(q, C)` and `dense.score(q, C)` so every candidate has both scores. No missing values.
3. **Normalize per query** with min-max over C: `ŝ = (s − min)/(max − min + 1e-9)`.
4. **Combine:** `s_hybrid(d) = (1 − γ)·[λ·ŝ_bm25(d) + (1 − λ)·ŝ_dense(d)] + γ·A(d)`.
5. **Sort** by s_hybrid. Break ties by A(d), then by pid.
6. **Return** each component score (ŝ_bm25, ŝ_dense, A) for UI transparency.

**Tuning** (dev split, `eval/tune.py`):
- Grid: `λ ∈ {0, 0.1, …, 1.0}`, `γ ∈ {0, 0.05, 0.1, 0.15, 0.2, 0.3, 0.4}`. Maximize MRR@5; break ties with P@5.
- Report a λ×γ heatmap.
- **Freeze the weights before touching the test split.**

**Systems compared** (4 runs). Hybrid(γ=0) is the ablation that separates the effect of authority from the effect of fusion.

| Run | Description |
|---|---|
| `bm25` | tuned k1 and b |
| `dense` | bge-small-en-v1.5 |
| `hybrid_noauth` | tuned λ, γ = 0 |
| `hybrid_auth` | tuned λ and γ |

## Step 7: Labeled evaluation set (owner: Amaan, with all three judging)

### 7a. Queries: `eval/queries.tsv` (`qid \t query \t category \t source \t split`)
- **Target 60 queries**: a dev split of 20 for tuning and a test split of 40, stratified by category.
- **Categories** (4–8 queries each):
  - OPT (timing, unemployment days, the 90-day limit)
  - STEM OPT (I-983, employer E-Verify)
  - CPT (first-year eligibility, full-time CPT)
  - on-campus work (20 hours/week)
  - maintaining status and full course of study
  - reduced course load
  - travel / re-entry / visa renewal
  - grace periods
  - SEVIS transfer
  - cap-gap
- **Where the queries come from**, for realism:
  - About 25 Stack Exchange question titles, rewritten minimally.
    - **Remove those `question_id`s from `passages.jsonl` before the final index build.** Otherwise a query finds its own thread.
  - About 15 written by the team in casual student phrasing, with abbreviations and typos ("cpt 1st yr?", "lost job on opt what now").
  - About 10 r/f1visa-style post titles, typed manually as query text only (no Reddit data is stored).
  - About 10 precise, formal questions.
- Freeze the queries **before** looking at any system output.

### 7b. Pooling (`eval/pool.py`, TREC-style, week 3 practical issues)
1. For each query, take the union of the top-5 from all 4 runs, using untuned defaults for the first pool (617 passages).
2. Deduplicate and shuffle so judges can't tell which system ranked what.
3. Write `eval/pools/pool_round1.csv`, then split it into one sheet per judge, `eval/judging/<name>.csv`, with a `grade` column (`python -m visa_ir.eval.judging split`). Separate files avoid merge conflicts.
4. This gives 6–16 passages per query. Each judge grades at most 250 rows: most queries are single-judged, and a sample is double-judged for agreement (7d).

### 7c. Grading guideline (write it in `eval/GUIDELINES.md` before anyone starts judging)
- **2 = answers:** the passage states the rule or fact that answers the question, possibly with a condition.
- **1 = related:** right topic but does not answer, e.g. a general OPT description for a question about unemployment days.
- **0 = not relevant.**
- **Judge relevance only.** Authority is not part of the label, so a forum answer that states the rule correctly gets 2. This lets the evaluation show whether the authority prior helps.
- Add a separate checkbox, `incorrect_or_outdated`, used for the citation review.

### 7d. Agreement
- Budget: at most 250 rows per judge (`eval/judging/assignment.tsv`).
- Calibration: all three judges grade 3 dev queries before splitting up the work; their pre-discussion grades are kept for kappa. Final = majority vote.
- Double judging: one query per remaining category (8 queries, 60 passages) gets 2 judges, rotating pairs. The third member resolves disagreements.
- Single judging: the other 49 queries get one judge each (TREC practice); state this in the report.
- Compute Cohen's kappa with `sklearn.metrics.cohen_kappa_score` on all multi-judged pairs (141), overall and per pair, and report it.

### 7e. Re-pooling
- After tuning (Steps 4 and 6), run the tuned systems again.
- Any top-5 passage that has not been judged goes to `pool_round2.csv` and gets judged the same way.
- Treat passages that were never judged as non-relevant, and say so in the report.

Output: `eval/qrels.tsv` (`qid  0  pid  grade`, TREC format, compatible with `load_qrels` in MP1 `main.py`).

## Step 8: Metrics and experiments (owner: Amaan)

### `eval/metrics.py`
These follow the formula sheet. Write a unit test for each against a hand-computed example.

**Relevance threshold**
- *Strict* (primary) = grade 2. *Lenient* = grade ≥ 1. Report both.

**`precision_at_k(ranked, rel, k)`**
- `|{top-k} ∩ rel| / k`, always dividing by k, as MP1 does.
- Compute k ∈ {1, 3, 5}.

**`reciprocal_rank(ranked, rel, cutoff=10)`**
- `1/r` for the first relevant passage, or 0 if none in the top 5. All metrics use cutoff 5, the pool depth, so no unjudged passage is counted.
- MRR = the mean over queries. This needs new code; MP1 has none.

**Secondary metrics**
- `ndcg_at_k`: adapt `compute_ndcg` from MP1 `main.py` (gain `rel/log2(i+2)`, ideal DCG from that query's qrels).
- `average_precision` → MAP.

**Authority@k** (new; describes behavior, not quality)
- The fraction of top-k results from the regulation, federal or university tiers.
- Also the "forum-at-rank-1 rate".

### `eval/run_eval.py --split {dev,test} --runs bm25,dense,hybrid_noauth,hybrid_auth`
- Write TREC run files to `eval/runs/<run>.<split>.trec` (`qid Q0 pid rank score run`).
- Write per-query metric CSVs.
- Write a summary table to `eval/results/summary_<split>.md`. Rows are runs; columns are P@1, P@3, P@5, MRR@5, nDCG@5 and Authority@5, under both strict and lenient relevance.
- Write a per-category MRR table.

### `eval/significance.py`
- Paired two-sided **Wilcoxon signed-rank** test (`scipy.stats.wilcoxon`) and a **sign test** (`scipy.stats.binomtest`) on per-query RR and P@5. Pairs:
  - hybrid_auth vs bm25
  - hybrid_auth vs dense
  - hybrid_auth vs hybrid_noauth
  - dense vs bm25
- Report p-values. With n = 40, state that power is limited.

### Error analysis
- Pick 10 queries where BM25 and dense disagree most (the largest |RR difference|).
- Classify the cause: vocabulary mismatch, identifier tokenization, passage too long, forum answer outranking official text, etc.

### Qualitative citation review (all three members, Step 9)
- Take 15 test queries and the top-3 results from `hybrid_auth` and from `bm25`, about 90 citations.
- Score each citation 0–2 on:
  1. the link resolves (check in a browser);
  2. the cited text is actually on the target page (the text fragment highlights it);
  3. the source is official;
  4. the content is current, i.e. not superseded and consistent with 8 CFR;
  5. the citation label (cite/section) is precise.
- Summarize as a table plus 3–4 illustrative examples, including at least one failure.

## Step 9: Web interface (owner: Amaan, with Andres for the API)

### `app/main.py` (FastAPI + Jinja2)
- At startup, load passages, `inverted.pkl`, the embeddings and the model once into `app.state`.
- **Routes:**
  - `GET /` serves the search form (question box, ranker dropdown defaulting to hybrid_auth, k selector).
  - `GET /search?q=&ranker=&k=10` renders `results.html`.
  - `GET /api/search?...` returns JSON:
    `{query, ranker, disclaimer, results: [{rank, pid, title, heading_path, snippet, tier, publisher, url_with_anchor, cite, last_updated, snapshot_ts, scores: {bm25, dense, authority, final}}]}`
  - `GET /health`
- **Each result card shows:**
  - rank and title › heading path;
  - a snippet with query terms highlighted (match on stemmed tokens);
  - a colored **source badge**: Regulation / Federal agency / University / Community (unverified);
  - the citation line, e.g. "8 CFR 214.2(f)(10)(ii)(A)" or "USCIS: OPT for F-1 Students, 'When to apply'";
  - a link to the source with its anchor;
  - "Last updated" or "Snapshot as of" date;
  - an expandable score breakdown.
- **Community results** carry: "Community answer: not official guidance. Verify with your DSO." They also show CC BY-SA attribution (author name and a link to the post).
- **Disclaimer banner** on every page, and also in the JSON:
  > "This tool retrieves excerpts from public documents for informational purposes only. It is not legal advice. Immigration rules change; confirm with your school's DSO/ISSS or an immigration attorney before acting."
- **Low-confidence notice:** shown when the top result's raw dense cosine is below τ, or when no official-tier passage appears in the top 5.
  - Calibrate τ on the dev split: the value below which most top-1 results were judged 0.
  - Notice text: "No strong official match found; contact your ISSS office."
- **Run:** `uvicorn visa_ir.app.main:app --reload`, then open http://127.0.0.1:8000.

## Step 10: Documentation and deliverables (owner: Amaan, everyone reviews)

- **README:**
  - setup, including the JDK requirement;
  - `make collect → make preprocess → make index → make embed → make eval → make serve`;
  - the corpus source list with licenses and retrieval dates;
  - the Wayback rationale;
  - the disclaimer.
- **Final report sections:** problem and motivation; corpus statistics (docs and passages per tier, dedup counts); methods with formulas; the evaluation protocol (queries, pooling, guidelines, kappa); results tables and significance tests; the λ×γ heatmap and k1/b plots; error analysis; the citation review; limitations (small n, pool bias, snapshot staleness, regulations change); and future work.
- **Demo video:** about 5 minutes showing the same query under the 4 rankers.
- **Progress report** (once Steps 1–4 are done): corpus stats, a BM25 baseline on the dev split, and status of the labeling pool.

## Suggested schedule (align to official course deadlines)

| Week | Gustavo | Andres | Amaan |
|---|---|---|---|
| 1 (Nov 17–23) | Steps 0 and 1: sources.yaml, fetchers, eCFR, SE | Step 0 repo; base Retriever interface; draft BM25 against a toy index | Write the 60 queries and GUIDELINES.md; metrics.py and its tests |
| 2 (Nov 24–30) | Steps 2–3: clean, segment, dedup, inverted index, Lucene index | BM25 + parity test; dense embeddings | Pool round 1; calibration session; split judging → **progress report** |
| 3 (Dec 1–7) | Help judge; corpus stats for the report | Hybrid + authority; tuning on dev | Finish qrels and kappa; run_eval and significance; FastAPI app |
| 4 (Dec 8–14) | Report: data sections | Report: methods; re-pool round 2 | Test-split results; citation review (all three); README, video |

## Verification (end-to-end)

1. **Unit tests**, `pytest tests/`:
   - tokenizer normalization (`F-1` → `f1`, `I-20` → `i20`);
   - index df/tf/avgdl on the toy corpus;
   - BM25 against hand computation on the toy corpus;
   - metrics against hand-computed cases, e.g. a relevant item at rank 3 → RR = 0.333, P@5 = 0.2;
   - min-max normalization edge cases (all scores equal → no divide-by-zero).
2. **Parity:** our BM25 vs Pyserini, top-10 overlap ≥ 0.8.
3. **Pipeline reproducibility:** delete `indexes/` and `data/processed/`, run `make all`, and confirm that passage counts and the dev-split MRR are identical (fixed seeds, cached raw data).
4. **Leakage check:** assert that no `question_id` belonging to a query is present in `passages.jsonl`.
5. **App smoke test:**
   - `curl 'http://127.0.0.1:8000/api/search?q=can+i+work+on+opt+after+graduation&ranker=hybrid_auth'` returns 10 results, a disclaimer field and component scores.
   - Manually open 5 result links and confirm the text fragment highlights the cited passage.
6. **Sanity expectations** (not guarantees):
   - dense beats BM25 on casual queries, and BM25 is competitive on identifier queries ("I-983", "(c)(3)(C)");
   - hybrid_auth has the highest Authority@5;
   - hybrid_auth MRR ≥ hybrid_noauth on the dev split. If it isn't, report that honestly; it is a legitimate finding.

## Reused code (copy and adapt; don't import across course folders)

- `Assignment 1 MP1/CS410-MP1-code/main.py`: `preprocess_corpus`, `build_index` (Pyserini CLI), `load_qrels`, `compute_ndcg`, `compute_precision`.
- `Assignment 1 MP1/CS410-MP1-code/experiment_task1.py`: `sweep_k1`, `sweep_b`, `plot_sweep`.
- `Assignment 2 MP2/MP2/agent.py`: `_make_snippet` and `_split_sentences`, for UI snippets and sentence-boundary windowing.
