# Progress Report — Visa & Immigration Document Assistant

Team: Gustavo Higuera (gh31), Andres Bravo (andresb6, coordinator), Amaan Ghoghawala (amaang2)

## 1. Progress made thus far

**Corpus collection and preprocessing (Gustavo).**
- Built a polite, cached collector (robots.txt, rate limiting, offline reruns) and gathered 216 sources:
  - 8 CFR 214.2(f) and 274a.12 from the eCFR API;
  - 80 federal pages: 19 USCIS (including Policy Manual Vol. 2 Part F, chapters 1–9, and the I-765 instructions), 60 SEVP Study in the States, and 1 State Department;
  - 125 university ISSS pages: UIUC, USC, Purdue, UW, UT Austin;
  - 916 Stack Exchange questions with their answers.
- HTML cleaning and boilerplate removal, section-aware segmentation (~200-word passages), and per-source de-duplication produced **2,355 passages**:
  - 102 regulation, 525 federal, 1,249 university, 479 community.
  - Median length 158 words.
  - Removed 142 exact and 49 near duplicates.
- Regulation passages carry exact citations, such as *8 CFR 214.2(f)(10)(ii)(A)*, and deep links. Web passages link to the source with a text-fragment anchor that highlights the cited text.
- Built our own inverted index: 4,845 terms, 152,956 postings. A tokenizer normalizes identifiers that standard analyzers break apart (F-1, I-20, H-1B, (c)(3)(B)).

**Ranking (Andres).**
- BM25 with term-at-a-time scoring, implementing the course formula.
  - Checked against Pyserini/Lucene on all 60 queries: mean top-10 overlap 0.975, top-1 agreement 98%.
- Dense retrieval with bge-small-en-v1.5 (384-d embeddings, cosine similarity).
- A hybrid ranker: min-max-normalized BM25 + dense scores, combined linearly with a source-authority prior (regulation > federal > university > community, with a staleness penalty).

**Evaluation (Amaan).**
- Drafted 60 test questions across 11 categories (OPT, STEM OPT, CPT, travel, grace period, etc.), split into 20 dev and 40 test.
  - The questions mix Stack Exchange titles, casual student phrasing and formal questions.
- Wrote judging guidelines (0/1/2 grades, double judging, Cohen's kappa).
- Implemented P@k, MRR, AP and nDCG, with 28 passing unit tests.
- Generated the round-1 judgment pool: **1,197 passages**, about 20 per query.

**Early label-free observations (untuned).**
- BM25 and dense top-10 lists overlap only 28%, so the two methods are complementary. For example, "lost my job on opt what now" fails lexically but dense retrieval finds the 90-day unemployment rule.
- The authority prior raises the share of official sources in the top 5:
  - BM25 0.63, dense 0.78, hybrid without authority 0.73, hybrid with authority 0.91.
  - Forum answers at rank 1 drop from 37% (BM25) to 10% (hybrid with authority).

## 2. Remaining tasks
- Team review and freeze of the query set; a calibration session; double-judge the 1,197 pooled passages; compute kappa; adjudicate into qrels.
- Tune BM25 (k1, b) and the hybrid weights (λ, γ) on the dev split; re-pool and judge the new top-10 results.
- Final test-split comparison of BM25, dense, hybrid without authority (ablation) and hybrid with authority:
  - P@1/3/5/10, MRR@10 and nDCG@10;
  - Wilcoxon and sign tests;
  - per-category results and error analysis.
- Qualitative citation-quality review: 15 queries × top-3 results × 2 systems.
- FastAPI web interface: ranked passages, source badges, citations/links, the "not legal advice" disclaimer, and a low-confidence notice.
- README, final report and demo video.

## 3. Challenges / issues
- **Blocked government sites.** uscis.gov, studyinthestates.dhs.gov and travel.state.gov return HTTP 403 to scripted requests.
  - We use Internet Archive snapshots (Oct–Nov 2026), cite the live URLs and record the snapshot dates.
  - 7 pages had no snapshot, and snapshot content can lag the live site.
- **University access.** NYU and UMich also block automated access, so we substituted UW and UT Austin.
- **Legal-text structure.** Precise citations required parsing the nested CFR paragraph hierarchy. Default tokenization also split visa and form identifiers, which we fixed with custom normalization.
- **Forum data quality.** Much Stack Exchange content is off-topic (non-U.S. or tourist visas) or possibly outdated. Filtering helps but is imperfect. Threads used as test queries are excluded to avoid leakage.
- **Labeling effort.** About 2,400 judgments (two judges per passage) is the main schedule risk; work is split across all three members.
- **Authority vs. relevance trade-off.** A strong authority prior could push down a correct forum answer. Some casual queries (e.g., cap-gap) still surface forum answers first. The γ = 0 ablation will measure whether authority helps or hurts.
- **Changing rules.** Several pages mention pending rule changes (duration of status, OPT fees). The corpus is a dated snapshot, which the interface's disclaimer will state.
