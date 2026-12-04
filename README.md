# Visa & Immigration Document Assistant

CS 410 (Text Information Systems) course project — Gustavo Higuera (gh31), Andres Bravo (andresb6), Amaan Ghoghawala (amaang2).

A retrieval-based assistant for international students: ask a natural-language question about F-1 status,
OPT/CPT, or work authorization and get back ranked passages from official sources (8 CFR, USCIS, SEVP,
Department of State, university ISSS offices), with citations to the original documents. Community
answers (Stack Exchange) are included but labeled and down-weighted.

> **Disclaimer:** This tool retrieves excerpts from public documents for informational purposes only.
> It is not legal advice. Immigration rules change; confirm with your school's DSO/ISSS or an
> immigration attorney before acting.

See [PROJECT_PLAN.md](PROJECT_PLAN.md) for the full design and work plan.

## Setup

Requirements: Python 3.10+, JDK 21+ (`java -version`) for Pyserini.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Quick start (teammates)

The corpus and evaluation queries are **frozen** (`eval/FROZEN.json`): relevance judgments refer to
passage IDs. Use the committed `data/processed/passages.jsonl`; do not re-collect or re-preprocess.

```bash
make index embed  # build the inverted, Lucene and dense indexes from the frozen passages
make check        # verify the data matches the freeze record
make test
```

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

Current status and a step-by-step manual testing guide: [STATUS.md](STATUS.md).

## Layout

```
config/sources.yaml      seed URLs, source tiers, content selectors
src/visa_ir/collect/     fetchers: eCFR API, web (live / Wayback snapshot), Stack Exchange API
src/visa_ir/preprocess/  HTML cleaning, passage segmentation, de-duplication
src/visa_ir/text.py      shared tokenizer (identifier normalization + Lucene analyzer)
src/visa_ir/index/       inverted index, Lucene index
src/visa_ir/rank/        BM25, dense retrieval, authority prior, hybrid ranker
src/visa_ir/eval/        metrics, pooling, judging (per-judge sheets, merge)
eval/                    queries, judging guidelines and instructions, pools, judging sheets, qrels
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
