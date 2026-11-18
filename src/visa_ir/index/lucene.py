"""Pyserini/Lucene index over the same passages (reference implementation for the BM25 parity check).

The identifier-normalized text is indexed so Lucene sees the same terms as our own index.
python -m visa_ir.index.lucene
"""
import json
import shutil
import subprocess
import sys

from visa_ir.config import INDEX_DIR
from visa_ir.corpus import index_text, load_passages
from visa_ir.text import normalize

COLLECTION_DIR = INDEX_DIR / "lucene_collection"
LUCENE_DIR = INDEX_DIR / "lucene"


def write_collection() -> None:
    COLLECTION_DIR.mkdir(parents=True, exist_ok=True)
    with open(COLLECTION_DIR / "passages.jsonl", "w") as f:
        for p in load_passages():
            f.write(json.dumps({"id": p["pid"], "contents": normalize(index_text(p))}) + "\n")


def build_index() -> None:
    shutil.rmtree(LUCENE_DIR, ignore_errors=True)
    cmd = [sys.executable, "-m", "pyserini.index.lucene",
           "--collection", "JsonCollection", "--input", str(COLLECTION_DIR),
           "--index", str(LUCENE_DIR), "--generator", "DefaultLuceneDocumentGenerator",
           "--threads", "2", "--storePositions", "--storeDocvectors", "--storeRaw"]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
    print(f"lucene index -> {LUCENE_DIR}")


if __name__ == "__main__":
    write_collection()
    build_index()
