"""Turn cached raw files (HTML, PDF, eCFR XML, Stack Exchange JSON) into structured documents.

Each document: {doc_id, source_id, tier, publisher, title, url, snapshot_ts, last_updated,
                sections: [{heading_path, text, cite?, anchor?, group?}], meta?}
"""
import html as htmllib
import io
import json
import re
from datetime import datetime, timezone

from bs4 import BeautifulSoup, NavigableString, Tag
from lxml import etree

from visa_ir.config import RAW_DIR

HEADINGS = ["h1", "h2", "h3", "h4"]
BLOCKS = ["p", "li", "tr", "dt", "dd", "blockquote", "pre", "div", "section", "td"]
DROP_TAGS = ["nav", "header", "footer", "aside", "script", "style", "form", "noscript",
             "iframe", "svg", "button", "select"]
DROP_PATTERN = re.compile(
    r"(breadcrumb|sidebar|side-nav|sidenav|menu|skip-link|share|social|cookie|"
    r"site-header|site-footer|pager|pagination|related-links|feedback|banner|alert)", re.I)
SKIP_HEADINGS = re.compile(
    r"^(updates|footnotes?|resources|related resources|legal authorities|contact us|"
    r"share this page|on this page|table of contents|you might also be interested)\b", re.I)
JUNK_LINE = re.compile(r"^(last\s+(reviewed|updated|modified)\b.*|back to top|print|share)$", re.I)
TOC_LINE = re.compile(r"^(on this page|in this section|table of contents|jump to)\s*:?$", re.I)


def _strip_toc(lines: list[str]) -> list[str]:
    """Drop in-page tables of contents: an "On This Page:" line plus the short list items
    that follow it. The real content after the list is kept."""
    out, skipping = [], False
    for line in lines:
        if TOC_LINE.match(line):
            skipping = True
            continue
        if skipping and line.startswith("- ") and len(line) <= 90:
            continue
        skipping = False
        out.append(line)
    return out
UPDATED = re.compile(
    r"Last\s+(?:Reviewed/Updated|Reviewed|Updated|Modified)\s*:?\s*"
    r"(\d{1,2}/\d{1,2}/\d{2,4}|[A-Z][a-z]+\.? \d{1,2}, \d{4})")
US_F1 = re.compile(
    r"\b(f-?1|opt|cpt|sevis|i-?20|uscis|stem opt|dso|h-?1b|cap[- ]gap|ead|i-?765|"
    r"practical training|united states|u\.s\.|usa)\b", re.I)


def _clean_ws(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def _parse_date(s: str | None) -> str | None:
    if not s:
        return None
    for fmt in ("%m/%d/%Y", "%m/%d/%y", "%B %d, %Y", "%b %d, %Y", "%b. %d, %Y"):
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            continue
    return None


# --------------------------------------------------------------------------- HTML
def _content_root(soup: BeautifulSoup, selector: str | None) -> Tag:
    for sel in (selector or "main").split(","):
        node = soup.select_one(sel.strip())
        if node and len(node.get_text(" ", strip=True)) > 200:
            return node
    return soup.body or soup


def _strip_boilerplate(root: Tag) -> None:
    for t in root.find_all(DROP_TAGS):
        t.decompose()
    for t in root.find_all(True):
        if getattr(t, "decomposed", False):
            continue
        attrs = " ".join([" ".join(t.get("class", []) or []), t.get("id", "") or "",
                          t.get("role", "") or ""])
        if attrs.strip() and DROP_PATTERN.search(attrs) and t.name not in ("main", "article", "body"):
            t.decompose()


def _block_text(el: Tag) -> str:
    if el.name == "tr":
        cells = [_clean_ws(c.get_text(" ")) for c in el.find_all(["td", "th"])]
        return " | ".join(c for c in cells if c)
    return _clean_ws(el.get_text(" "))


def html_sections(html: str, selector: str | None) -> tuple[str, list[dict], str | None]:
    soup = BeautifulSoup(html, "lxml")
    page_title = _clean_ws(soup.title.get_text()) if soup.title else ""
    updated = UPDATED.search(soup.get_text(" "))
    root = _content_root(soup, selector)
    _strip_boilerplate(root)

    sections, path, buf = [], [], []
    title = None

    def flush():
        lines = _strip_toc([re.sub(r"\s*\[\d+\]", "", line) for line in buf])
        text = "\n".join(line for line in lines if not JUNK_LINE.match(line)).strip()
        if text and not any(SKIP_HEADINGS.match(h) for _, h in path):
            sections.append({"heading_path": " > ".join(h for _, h in path), "text": text})
        buf.clear()

    tags = HEADINGS + BLOCKS
    for el in root.find_all(tags):
        if el.name in HEADINGS:
            heading = _clean_ws(el.get_text(" "))
            if not heading:
                continue
            level = int(el.name[1])
            if title is None and level == 1:
                title = heading
                continue
            flush()
            path[:] = [(lv, h) for lv, h in path if lv < level] + [(level, heading)]
            continue
        # only leaf blocks: skip containers whose block children will be visited
        if el.find(tags) is not None and el.name not in ("tr", "li", "p"):
            continue
        if el.name in ("td",) and el.find_parent("tr"):
            continue
        if el.name == "p" and el.find_parent("li"):
            continue
        if el.name == "li" and el.find("li"):
            # nested list: keep only the li's own leading text
            own = "".join(c if isinstance(c, NavigableString) else
                          (c.get_text(" ") if c.name not in ("ul", "ol") else "")
                          for c in el.children)
            text = _clean_ws(own)
        else:
            text = _block_text(el)
        if text and (not buf or buf[-1] != text):
            buf.append(("- " if el.name == "li" else "") + text)
    flush()

    if not sections or sum(len(s["text"]) for s in sections) < 300:
        sections = _trafilatura_sections(html) or sections
    title = title or re.split(r"\s+[|\-–]\s+", page_title)[0] or page_title
    return title, sections, _parse_date(updated.group(1)) if updated else None


def _trafilatura_sections(html: str) -> list[dict]:
    import trafilatura
    md = trafilatura.extract(html, output_format="markdown", include_tables=True) or ""
    sections, heading, buf = [], "", []
    for line in md.splitlines():
        m = re.match(r"^(#{1,4})\s+(.*)", line)
        if m:
            if buf:
                sections.append({"heading_path": heading, "text": "\n".join(buf)})
            heading, buf = m.group(2).strip(), []
        elif line.strip():
            buf.append(line.strip())
    if buf:
        sections.append({"heading_path": heading, "text": "\n".join(buf)})
    return sections


# ---------------------------------------------------------------------------- PDF
def pdf_sections(data: bytes) -> list[dict]:
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(data))
    out = []
    for i, page in enumerate(reader.pages, 1):
        text = page.extract_text() or ""
        if re.search(r"\(c\)\s*\(3\)|student", text, re.I):
            out.append({"heading_path": f"Page {i}", "text": _clean_ws(text)})
    return out


# --------------------------------------------------------------------------- eCFR
ROMAN = {"i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x", "xi", "xii", "xiii",
         "xiv", "xv", "xvi", "xvii", "xviii", "xix", "xx", "xxi", "xxii", "xxiii", "xxiv", "xxv"}
DESIG = re.compile(r"^\s*\((<I>)?([0-9]+|[a-z]+|[A-Z]+)(</I>)?\)\s*")


CAPTION = re.compile(r"^\s*<I>(.*?)</I>\s*(?:[—–-]\s*(?=\())?")


def _level(token: str, italic: bool, path: list) -> int:
    """CFR paragraph levels: (a) > (1) > (i) > (A) > (<I>1</I>) > (<I>i</I>)."""
    if italic:
        return 5 if token.isdigit() else 6
    if token.isdigit():
        return 2
    if token.isupper():
        return 4
    if token in ROMAN and path and path[-1][0] >= 2:
        return 3
    return 1


def ecfr_sections(xml: bytes, section: str, keep: list[str]) -> list[dict]:
    root = etree.fromstring(xml)
    out = []
    path: list[list] = []          # [level, token, caption]
    for p in root.iter("P"):
        inner = (p.text or "") + "".join(etree.tostring(c, encoding="unicode") for c in p)
        rest, new = inner, False
        while True:
            m = DESIG.match(rest)
            if not m:
                break
            tok, italic = m.group(2), bool(m.group(1))
            lvl = _level(tok, italic, path)
            path[:] = [e for e in path if e[0] < lvl] + [[lvl, tok, ""]]
            rest, new = rest[m.end():], True
            cap = CAPTION.match(rest)
            if cap:  # "(1) <I>Admission of student</I>—(i) <I>Eligibility</I>. ..."
                path[-1][2] = _clean_ws(re.sub(r"<[^>]+>", "", cap.group(1))).rstrip(".")[:70]
                if cap.group(0).rstrip().endswith(("—", "–", "-")):
                    rest = rest[cap.end():]
                    continue
                break
        if not path:
            continue
        text = _clean_ws(htmllib.unescape(re.sub(r"<[^>]+>", "", inner)))
        cite_suffix = "".join(f"({t})" for _, t, _ in path)
        if not any(cite_suffix.startswith(k) for k in keep) or not text:
            continue
        heading = " > ".join(f"({t}) {c}".strip() for _, t, c in path)
        if new or not out:
            out.append({"heading_path": heading, "text": text,
                        "cite": f"8 CFR {section}{cite_suffix}",
                        "anchor": f"#p-{section}{cite_suffix}",
                        "group": "".join(f"({t})" for _, t, _ in path[:2])})
        else:  # undesignated continuation paragraph
            out[-1]["text"] += "\n" + text
    return out


# ------------------------------------------------------------------ Stack Exchange
def _html_to_text(body: str) -> str:
    soup = BeautifulSoup(body, "lxml")
    for br in soup.find_all("br"):
        br.replace_with("\n")
    parts = [_clean_ws(el.get_text(" ")) for el in soup.find_all(["p", "li", "blockquote", "pre",
                                                                  "h1", "h2", "h3"])
             if not el.find_parent(["li", "blockquote"]) or el.name in ("li",)]
    text = "\n".join(p for p in parts if p)
    return text or _clean_ws(soup.get_text(" "))


def se_documents(dump: dict, min_answer_score: int) -> list[dict]:
    site = dump["site"]
    questions = {q["question_id"]: q for q in dump["questions"]}
    docs = []
    for a in dump["answers"]:
        q = questions.get(a["question_id"])
        if q is None or not (a.get("is_accepted") or a.get("score", 0) >= min_answer_score):
            continue
        q_title = htmllib.unescape(q["title"])
        q_text = _html_to_text(q.get("body", ""))
        tags = set(q.get("tags", []))
        if not (US_F1.search(q_title + " " + q_text) or tags & {"f1-visas", "f1-visa", "usa"}):
            continue
        created = datetime.fromtimestamp(a["creation_date"], tz=timezone.utc).date().isoformat()
        docs.append({
            "doc_id": f"se-{site}-a{a['answer_id']}",
            "title": q_title,
            "url": f"https://{site}.stackexchange.com/a/{a['answer_id']}",
            "last_updated": created,
            "sections": [{"heading_path": "", "text": _html_to_text(a["body"])}],
            "meta": {"question_id": f"{site}:{q['question_id']}",
                     "question_url": q["link"], "question_body": q_text[:1500],
                     "se_score": a.get("score", 0), "se_accepted": bool(a.get("is_accepted")),
                     "author": a.get("owner", {}).get("display_name"),
                     "license": a.get("content_license", "CC BY-SA 4.0"), "tags": sorted(tags)},
        })
    return docs


def read_raw(path: str) -> bytes:
    return (RAW_DIR / path).read_bytes()


def load_json(path: str) -> dict:
    return json.loads(read_raw(path))
