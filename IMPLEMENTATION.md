# How the project was implemented

This is a walk through the steps we took, in the order we did them. 

## 1. Setting up the project

We started with an empty repository and a Python environment (`.venv`), a list of dependencies (`requirements.txt`), a `Makefile` so each step is one short command, and a `tests/` folder. Java is needed too, because the reference search library we compare against (Pyserini/Lucene) runs on it. Later we added `make setup`, which does all of this for a new user in one go.

## 2. Collecting the documents

Gustavo wrote the collector (`src/visa_ir/collect/`). It gathers four kinds of sources:

- **Regulations:** 8 CFR 214.2(f) and 274a.12, through the eCFR API.
- **Federal pages:** USCIS (including the Policy Manual chapters on F-1 students), SEVP's Study in the States, and the State Department student visa page.
- **University pages:** international student offices at UIUC, USC, Purdue, Washington and UT Austin.
- **Forum answers:** questions and answers from the Travel, Expatriates and Law Stack Exchanges.

The collector is polite: it respects robots.txt, waits between requests and caches every page, so rerunning it doesn't hit the sites again. The federal sites block scripts, so we took those from Internet Archive snapshots and kept the live address for citations. Every page is recorded in `data/raw/manifest.jsonl` with where and when it came from.

## 3. Cleaning and cutting into passages

Raw pages are full of menus, footers and repeated text. The cleaning step (`src/visa_ir/preprocess/`) keeps the real content and strips tables of contents. It then splits each page into passages of about 200 words, following the page's headings so a passage stays on one topic. Duplicates and near-duplicates are removed. The result is 2,346 passages, each with its source type, a citation, and a link that highlights the passage in the browser. 

## 4. Freezing the data

Before anyone labeled anything, we froze the passages and the test questions and saved a fingerprint of both (`eval/FROZEN.json`). Every relevance label points to a passage ID, so changing the passages later would make the labels meaningless. `make check` confirms nothing has changed.

## 5. Building the search index

We wrote our own inverted index (`src/visa_ir/index/`): for each word, the list of passages that contain it. The tokenizer was written so identifiers like "F-1", "I-765" and "H-1B" stay whole. We also built a standard Lucene index, used only to check our work.

## 6. The four rankers

Andres built the rankers (`src/visa_ir/rank/`):

- **BM25** scores passages by the words they share with the question. We checked it against Lucene: the top results match closely.
- **Dense retrieval** turns the question and each passage into a vector with a small language model (bge-small) and compares meaning. It finds relevant text even when the words differ.
- **Hybrid** blends the two scores.
- **Hybrid with authority** adds a bonus based on the source: regulations and federal pages highest, then universities, then forum answers, with a small penalty for old pages.

## 7. Writing the test questions and grading rules

Amaan wrote 60 questions in 11 topics (OPT, CPT, travel, grace periods and so on), mixing forum titles, casual phrasing and formal wording. 20 were set aside for tuning and 40 for the final test. He also wrote the grading rules (2 = answers the question, 1 = related, 0 = not relevant) and the metrics code (`src/visa_ir/eval/metrics.py`).

## 8. Labeling the results

We took the top five results from each ranker for every question, shuffled them so nobody could tell which ranker found what, and gave each of us a spreadsheet. All three graded the same three questions to check we agreed, a few more questions were graded by two people, and the rest by one person. Disagreements went to the third person. A script merges the sheets and computes how well we agreed (Cohen's kappa, about 0.88). The final labels are in `eval/qrels.tsv`.

## 9. Tuning

Using only the 20 tuning questions, we tried different settings for BM25 and for how much weight the hybrid gives to each part and to the authority bonus (`make tune`). The best settings are saved in `eval/tuned.json`, and the charts are in `eval/results/`. We froze them before looking at the test questions.

## 10. Filling gaps in the labels

With the tuned settings the rankers returned some passages nobody had graded. We pooled those (68 passages), graded them the same way, and merged them into the labels. Anything never graded counts as not relevant.

## 11. The final test

We ran the 40 test questions once (`make evaluate-test`) and measured precision, MRR and nDCG for each ranker. We also ran significance tests to see whether the differences are real or luck. The tables are in `eval/results/`.

## 12. Looking at the errors

We picked the 10 questions where BM25 and dense retrieval disagreed most and wrote down why each one happened: for example, casual wording that shares no words with the documents, or a forum answer that outranked an official page. These are in `eval/results/disagreements_test.csv`.

## 13. Checking the citations

For 15 test questions, we looked at the top three results of the best ranker and of BM25 (90 citations). A script checked that each link loads and that the passage text is on the live page. We then checked by hand whether each source was official, current and clearly labeled, and tried the highlighted links in a browser. The results are in `eval/results/citation_review_*.csv`.

## 14. The web page

A small web app (`src/visa_ir/app/`, run with `make serve`) shows the four rankers side by side for any question, with the source type, citation, excerpt and link for each result. A disclaimer appears on the page and in the data it returns. A JSON version of the same search is at `/api/search`.

## 15. Tests and packaging

About 48 automated tests cover the tokenizer, the index, BM25 against hand-computed values, every metric, the hybrid scoring, the judging scripts and the freeze check (`make test`). The README explains setup, and we checked the whole thing from a fresh copy of the repository: `make setup` builds it, the tests pass, and the results match.

## Known limits

Forty test questions is a small sample. Most questions were graded by one person. The federal pages are snapshots, so some text may be out of date. The web page is basic: it doesn't yet show source badges, a low-confidence warning, or Stack Exchange author credit.
