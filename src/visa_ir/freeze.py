"""Freeze record for the evaluation data.

Relevance judgments refer to passage IDs, so the passages and the queries must not change once
judging starts. `eval/FROZEN.json` stores their SHA-256 hashes; preprocessing refuses to overwrite
frozen passages, and `--check` verifies a checkout before judging or evaluating.

python -m visa_ir.freeze            # write eval/FROZEN.json for the current data
python -m visa_ir.freeze --check    # verify passages.jsonl and queries.tsv match the record
"""
import argparse
import hashlib
import json
import sys
from datetime import date

from visa_ir.config import EVAL_DIR, PASSAGES
from visa_ir.rank.dense import MODEL_NAME

FROZEN = EVAL_DIR / "FROZEN.json"
QUERIES = EVAL_DIR / "queries.tsv"


def sha256(path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load() -> dict | None:
    return json.loads(FROZEN.read_text()) if FROZEN.exists() else None


def check() -> list[str]:
    """Return a list of problems (empty if the checkout matches the freeze record)."""
    rec = load()
    if rec is None:
        return []
    problems = []
    for key, path in (("passages_sha256", PASSAGES), ("queries_sha256", QUERIES)):
        if not path.exists():
            problems.append(f"{path.name} is missing")
        elif sha256(path) != rec[key]:
            problems.append(f"{path.name} differs from the frozen version ({FROZEN.name})")
    return problems


def write() -> dict:
    passages = PASSAGES.read_text().splitlines()
    queries = QUERIES.read_text().splitlines()[1:]
    rec = {
        "frozen_on": date.today().isoformat(),
        "passages_sha256": sha256(PASSAGES),
        "queries_sha256": sha256(QUERIES),
        "n_passages": len(passages),
        "n_queries": len(queries),
        "embedding_model": MODEL_NAME,
    }
    FROZEN.write_text(json.dumps(rec, indent=2) + "\n")
    return rec


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    if ap.parse_args().check:
        problems = check()
        for p in problems:
            print("FAIL:", p)
        print("OK: data matches the freeze record" if not problems else "")
        sys.exit(1 if problems else 0)
    print(write())
