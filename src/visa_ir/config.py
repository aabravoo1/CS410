"""Project paths and source configuration."""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = ROOT / "config"
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
INDEX_DIR = ROOT / "indexes"
EVAL_DIR = ROOT / "eval"

MANIFEST = RAW_DIR / "manifest.jsonl"
DOCUMENTS = PROCESSED_DIR / "documents.jsonl"
PASSAGES = PROCESSED_DIR / "passages.jsonl"

USER_AGENT = "CS410-VisaIR/1.0 (student research project; andresb6@illinois.edu)"


def load_sources(path: Path = CONFIG_DIR / "sources.yaml") -> dict:
    with open(path) as f:
        return yaml.safe_load(f)
