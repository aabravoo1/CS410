from visa_ir.eval import citation_review as C


def live(text, status=200):
    return {"status": status, "final_url": "https://x.edu/a", "text": C.norm(text)}


def test_on_page_found_partial_missing_and_unfetched():
    text = "One two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen"
    assert C.score_on_page(live(text), "One two three four five six seven eight nine") == 2
    assert C.score_on_page(live("eight nine ten eleven twelve thirteen fourteen fifteen"),
                           "alpha beta gamma delta epsilon zeta eta eight nine ten eleven twelve thirteen fourteen") == 1
    assert C.score_on_page(live("nothing relevant here"), "alpha beta gamma delta epsilon zeta eta theta") == 0
    assert C.score_on_page(live("", status=403), "anything") is None


def test_link_scores():
    assert C.score_link(live("x"), "https://x.edu/a#:~:text=a") == 2
    assert C.score_link(live("", 403), "https://x.edu/a") == 1
    assert C.score_link(live("", 404), "https://x.edu/a") == 0
    assert C.score_link({**live("x"), "final_url": "https://other.org/"}, "https://x.edu/a") == 1


def test_pick_queries_is_deterministic_and_covers_categories(monkeypatch):
    qs = [{"qid": f"Q{i:02d}", "category": c, "query": "q", "split": "test"}
          for i, c in enumerate(list("abcdefgh") * 3)]
    monkeypatch.setattr(C, "load_queries", lambda: qs)
    monkeypatch.setattr(C, "N_QUERIES", 10)
    a = C.pick_queries()
    assert a == C.pick_queries() and len(a) == 10
    assert {q["category"] for q in a} == set("abcdefgh")
