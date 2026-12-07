PY := .venv/bin/python
export PYTHONPATH := src

.PHONY: setup judge-round2 tune evaluate-dev evaluate-test all collect preprocess index embed pool freeze check judge-status judge-calibration judge-merge test serve clean

all: collect preprocess index embed

# First-time setup: checks Python and Java, creates .venv, installs everything, builds the
# indexes from the frozen corpus, then runs the freeze check and the tests.
setup:
	@python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else "Python 3.10 or newer is required")'
	@java -version 2>&1 | head -1 | sed -E 's/.*"([0-9]+).*/\1/' | awk '{ if ($$1 + 0 < 21) { print "JDK 21 or newer is required (java -version did not report 21 or newer)"; exit 1 } }'
	@test -d .venv || python3 -m venv .venv
	.venv/bin/pip install -r requirements.txt
	.venv/bin/pip install -e . --no-deps
	$(MAKE) index embed check test
	@echo "\nSetup done. Start the web page with:  make serve   then open http://127.0.0.1:8000"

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
