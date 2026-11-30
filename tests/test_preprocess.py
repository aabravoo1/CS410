from visa_ir.preprocess.dedup import dedup
from visa_ir.preprocess.segment import split_sentences, text_fragment, window


def test_window_overlap_and_short_text():
    assert window("short text") == ["short text"]
    text = " ".join(f"Sentence number {i} has exactly seven words." for i in range(100))
    chunks = window(text)
    assert len(chunks) > 1
    assert all(len(c.split()) <= 210 for c in chunks)
    first, second = split_sentences(chunks[0]), split_sentences(chunks[1])
    assert set(first) & set(second)                           # consecutive chunks overlap


def test_text_fragment():
    assert text_fragment("- You may apply for OPT up to 90 days before") == \
        "#:~:text=You%20may%20apply%20for%20OPT%20up%20to"


def test_dedup_exact_and_near_within_source_only():
    base = "Students must maintain a full course of study during each academic term " * 3
    ps = [
        {"pid": "1", "source_id": "a", "text": base},
        {"pid": "2", "source_id": "a", "text": base.upper()},            # exact (normalized)
        {"pid": "3", "source_id": "a", "text": base + " extra"},         # near, same source
        {"pid": "4", "source_id": "b", "text": base + " extra"},         # near, other source: kept
    ]
    kept, stats = dedup(ps)
    assert stats["exact"] == 1 and stats["near"] == 1
    assert {p["source_id"] for p in kept} == {"a", "b"}


def test_strip_toc_keeps_content_after_list():
    from visa_ir.preprocess.clean import _strip_toc
    lines = ["On This Page:", "- Overview", "- Eligibility", "Your adviser can authorize a reduced load.",
             "- This list item belongs to the content"]
    assert _strip_toc(lines) == ["Your adviser can authorize a reduced load.",
                                 "- This list item belongs to the content"]
