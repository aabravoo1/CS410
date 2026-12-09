# Visa & Immigration Document Assistant

CS 410 (Text Information Systems) course project — Gustavo Higuera (gh31), Andres Bravo (andresb6), Amaan Ghoghawala (amaang2).

A retrieval-based assistant for international students: ask a natural-language question about F-1 status,
OPT/CPT, or work authorization and get back ranked passages from official sources (8 CFR, USCIS, SEVP,
Department of State, university ISSS offices), with citations to the original documents. Community
answers (Stack Exchange) are included but labeled and down-weighted.

> **Disclaimer:** This tool retrieves excerpts from public documents for informational purposes only.
> It is not legal advice. Immigration rules change; confirm with your school's DSO/ISSS or an
> immigration attorney before acting.

## How it was built

[IMPLEMENTATION.md](IMPLEMENTATION.md) walks through the steps we took, from collecting the documents to the final evaluation.

## Video Presentation

Link to the video presentation explaining the project and doing a quick demo of setup/execution: https://mediaspace.illinois.edu/media/t/1_t109ahks

## First-time setup

You need Python 3.10+ and a JDK 21+ (`java -version`; Pyserini and Lucene need it). Then, from the
project folder:

```bash
make setup
```

This one command creates `.venv`, installs the dependencies, builds the search indexes from the
frozen corpus, and runs the freeze check and the tests. It takes a few minutes. The first run
downloads the embedding model (about 130 MB), and the Java and Hugging Face warnings it prints
are harmless. It stops with a message if Python or Java is too old.

## Open the web page

After setup, start the server and leave it running:

```bash
make serve
```

Then open http://127.0.0.1:8000 in your browser, type a question, and the four rankers appear
side by side. Stop the server with `Ctrl+C`. The same search is available as JSON at
`/api/search?q=...`.

## Data is frozen

The corpus and evaluation queries are **frozen** (`eval/FROZEN.json`): relevance judgments refer to
passage IDs. Use the committed `data/processed/passages.jsonl`; do not re-collect or re-preprocess.
If you only need to rebuild the indexes later, run `make index embed`, and `make check` verifies
that the data still matches the freeze record.

## Full pipeline (only when rebuilding the corpus)

```bash
make collect      # fetch corpus into data/raw/ (cached; reruns are offline)
make preprocess   # clean, segment, dedup -> data/processed/passages.jsonl
make index        # inverted index (indexes/inverted.pkl) + Lucene index (indexes/lucene/)
make embed        # dense passage embeddings (indexes/dense_bge_small.npy)
make pool         # judgment pool for relevance labeling (eval/pools/)
make judge-merge  # combine the judges' sheets: kappa, adjudication, eval/qrels.tsv
make tune         # tune k1, b, lambda, gamma on the dev split -> eval/tuned.json
make evaluate-test  # test-split metrics, significance tests, error-analysis list -> eval/results/
make serve        # comparison page at http://127.0.0.1:8000 (four rankers side by side)
make test         # unit tests
```

Search from the command line (compare rankers, inspect score breakdowns):

```bash
.venv/bin/python -m visa_ir.search "can i work on opt after graduation" --ranker all -k 3
.venv/bin/python -m visa_ir.search "how many hours can i work on campus" --explain
```

## Layout

```
config/sources.yaml      seed URLs, source tiers, content selectors
src/visa_ir/collect/     fetchers: eCFR API, web (live / Wayback snapshot), Stack Exchange API
src/visa_ir/preprocess/  HTML cleaning, passage segmentation, de-duplication
src/visa_ir/text.py      shared tokenizer (identifier normalization + Lucene analyzer)
src/visa_ir/index/       inverted index, Lucene index
src/visa_ir/rank/        BM25, dense retrieval, authority prior, hybrid ranker
src/visa_ir/eval/        metrics, pooling, judging (per-judge sheets, merge)
eval/                    queries, pools, judging sheets, qrels, results
tests/                   unit tests
```

## Data sources and licensing

| Tier | Source | Access |
|---|---|---|
| regulation | 8 CFR 214.2(f), 274a.12 (eCFR) | eCFR versioner API |
| federal | USCIS, SEVP Study in the States, travel.state.gov | Internet Archive snapshots (sites block scripted access); live URL is cited |
| university | UIUC ISSS and other university international offices | live fetch, robots.txt respected |
| community | Travel / Expatriates / Law Stack Exchange | Stack Exchange API, CC BY-SA 4.0 (attribution shown) |

U.S. federal government works are public domain. University pages are used for non-commercial academic research and cited by URL.
