PY := .venv/bin/python
export PYTHONPATH := src

.PHONY: judge-round2 tune evaluate-dev evaluate-test all collect preprocess index embed pool freeze check judge-status judge-calibration judge-merge test serve clean

all: collect preprocess index embed

collect:
	$(PY) -m visa_ir.collect.run

preprocess:
	$(PY) -m visa_ir.preprocess.run

index:
	$(PY) -m visa_ir.index.inverted
	$(PY) -m visa_ir.index.lucene

embed:
	$(PY) -m visa_ir.rank.dense --build

pool:
	$(PY) -m visa_ir.eval.pool --round 1

freeze:
	$(PY) -m visa_ir.freeze

check:
	$(PY) -m visa_ir.freeze --check

judge-status:
	$(PY) -m visa_ir.eval.judging status

judge-calibration:
	$(PY) -m visa_ir.eval.judging calibration

judge-round2:
	$(PY) -m visa_ir.eval.judging split-round2

judge-merge:
	$(PY) -m visa_ir.eval.judging merge

tune:
	$(PY) -m visa_ir.eval.tune

evaluate-dev:
	$(PY) -m visa_ir.eval.run_eval --split dev

evaluate-test:
	$(PY) -m visa_ir.eval.run_eval --split test

test:
	$(PY) -m pytest -q

serve:
	$(PY) -m uvicorn visa_ir.app.main:app

clean:
	rm -rf indexes data/processed/documents.jsonl
