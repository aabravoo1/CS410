"""Shared text processing: identifier normalization + Lucene English analyzer.

The same functions are used to build the inverted index, the Lucene index and to process queries,
so all of them see identical terms.

Lucene's StandardTokenizer splits immigration identifiers into meaningless pieces
("F-1" -> "f", "1"; "I-20" -> "i", "20"), so we first collapse them into single tokens.
"""
import re
from functools import lru_cache

_RULES = [
    # 8 CFR / 8 C.F.R.
    (re.compile(r"\b8\s*C\.?\s*F\.?\s*R\.?", re.I), " 8cfr "),
    # paragraph designators: (f)(10)(ii)(A) -> f10iia ; (c)(3)(B) -> c3b
    (re.compile(r"(?:\(\s*[A-Za-z0-9]{1,5}\s*\)){2,}"),
     lambda m: " " + re.sub(r"[()\s]", "", m.group(0)).lower() + " "),
    # forms: I-20, I-765, I-983, I-94, DS-2019, DS-160 (also "I 20" for the common form numbers)
    (re.compile(r"\b(I|DS)(?:\s?-\s?|\s(?=(?:20|94|765|983|539|901|2019|160)\b))?"
                r"(\d{2,4}[A-Z]?)\b", re.I),
     lambda m: f"{m.group(1)}{m.group(2)}".lower()),
    # visa classes: F-1, J-1, M-1, H-1B, F-2, J-2, H-4 (any case), O-1, L-1
    (re.compile(r"\b(?:([FJMH])|(?-i:([OL])))-?(\d)(b)?\b", re.I),
     lambda m: f"{m.group(1) or m.group(2)}{m.group(3)}{m.group(4) or ''}".lower()),
]


def normalize(text: str) -> str:
    for pattern, repl in _RULES:
        text = pattern.sub(repl, text)
    return re.sub(r"\s+", " ", text).strip()


@lru_cache(maxsize=1)
def _analyzer():
    from pyserini.analysis import Analyzer, get_lucene_analyzer
    return Analyzer(get_lucene_analyzer())


def tokenize(text: str) -> list[str]:
    """normalize -> Lucene StandardTokenizer + lowercase + English stopwords + Porter stemmer."""
    return list(_analyzer().analyze(normalize(text)))
