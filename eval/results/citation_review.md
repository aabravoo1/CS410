# Citation review

Review of the citations behind the top 3 results of `hybrid_auth` and `bm25` for 15 test queries
(90 citations, 68 distinct passages). Run on 2026-12-07 by `python -m visa_ir.eval.citation_review`;
the per-citation sheet is `eval/citation_review/citation_review.csv`.

**Queries:** one per category (11), plus 4 more drawn with seed 410: Q01, Q03, Q06, Q16, Q20, Q21, Q23, Q24, Q25, Q28, Q30, Q31, Q39, Q56, Q60.

## How each criterion was scored (0-2)

| Criterion | How | 2 | 1 | 0 |
|---|---|---|---|---|
| link | script, live HTTP request | page loads (200) | blocked to scripts (403) or redirected to another site | error or 404 |
| on_page | script, search the live page text for the passage's opening 7 words (the words the `#:~:text=` fragment highlights) | found | only a later part found | not found |
| official | by source tier | regulation, federal | university international office | community forum |
| current | **by hand**, from `eval/citation_review/currency.tsv` | consistent with 8 CFR and current federal pages | dated, anecdotal or unverifiable | contradicts the current rule |
| label | script heuristic, plus a read of the flagged rows | `cite` present, or title and heading match the passage | generic or only partly matching heading | misleading |

**What the script could not check.** The pages are only fetched as text, so the review shows that the passage is on the live page, not that the browser scrolls to it and highlights it. Text fragments can fail on collapsed accordions and script-rendered pages. Two things still need a person with a browser:
1. open about 10 of the links from the sheet and confirm the highlight (include one eCFR link, one federal, one university, one forum answer);
2. the one unchecked link below (travel.state.gov blocks scripts).

eCFR and Stack Exchange block scripted page loads, so those were checked through their APIs (eCFR: the latest issue date, 2026-11-30; Stack Exchange: the answer body). That shows the content exists, not that the URL opens in a browser.

## Results

Mean score per criterion (0-2). `on_page` ignores citations whose page could not be fetched; `current` ignores citations not yet scored by hand.

| System | n | link | on_page | official | current | label |
|---|---|---|---|---|---|---|
| hybrid_auth | 45 | 1.98 | 2.00 | 1.13 | 1.84 | 1.96 |
| bm25 | 45 | 2.00 | 2.00 | 0.71 | 1.60 | 1.96 |

## By source tier

| Tier | n | link | on_page | official | current | label |
|---|---|---|---|---|---|---|
| regulation | 5 | 2.00 | 2.00 | 2.00 | 2.00 | 2.00 |
| federal | 18 | 1.94 | 2.00 | 2.00 | 2.00 | 2.00 |
| university | 37 | 2.00 | 2.00 | 1.00 | 1.97 | 1.89 |
| community | 30 | 2.00 | 2.00 | 0.00 | 1.20 | 2.00 |

## Citations that need a browser check

| qid | system | rank | label | status | problem |
|---|---|---|---|---|---|
| Q31 | hybrid_auth | 3 | Student Visa > Extending Your Stay | 403 | link=1, on_page=unchecked |

## Findings

- **Links and text are solid.** 89 of 90 citations load and contain the cited text, including all 5 eCFR paragraphs (matching the 2026-11-30 issue) and all 17 federal passages that came from Internet Archive snapshots (snapshots dated 2023 to Nov 2026). Snapshot staleness did not show up in this sample. The one unchecked link is `travel.state.gov` (403).
- **The systems differ in source quality, not in link quality.**
  - `hybrid_auth` cited 38 official-tier sources (regulation, federal, university) and 7 forum answers; `bm25` cited 22 and 23.
  - Official score 1.13 vs 0.71; currency 1.84 vs 1.60.
  - The mean relevance grade of the cited passages is 1.38 vs 0.82.
- **Forum answers drive the currency problems.** Every citation scoring below 2 on currency is a forum answer, except one university page. The 2014-2019 answers describe fees, reciprocity and 2018 change-of-status cases that may have changed.
- **Label problems are small.** One University of Texas at Austin passage, cited three times (Q16 bm25 rank 1, Q30 bm25 rank 1, Q30 hybrid_auth rank 3), carries a heading that does not match its text: "Contacting USCIS" above text about travel documents and visa stamps. The script flagged a fourth citation (a Purdue passage in Q21); on reading, its label is fine, so that 1 in the sheet is a false positive. This is a segmentation issue (the heading above the passage is inherited from the page), not a ranking problem.

### Examples

1. **Failure: outdated forum answer ranked first (Q31, hybrid_auth rank 1).** "how long can i stay in the us after i graduate" returns a 2014 Stack Exchange answer (`se-expatriates-a2429-p000`) that says OPT "can be extended to 29 months for STEM majors". The current STEM extension is 24 months, 36 months in total. The link works and the text is on the page, so only a currency check catches it. It scored 0 on currency. The two federal passages with the correct 60-day rule are at ranks 2 and 3. Its relevance grade was 1.
2. **Possibly outdated university page (Q39, hybrid_auth rank 3).** The UIUC unpaid-internship page (`uiuc_isss-fb61628368-p004`) cites the Department of Labor "Six Factor Test". DOL replaced it in 2018 with the primary-beneficiary test. The passage was graded relevant (2), so relevance does not guarantee currency.
3. **Mislabeled heading (Q16 and Q30).** The label reads "Post-Completion Optional Practical Training > Contacting U.S. Citizenship & Immigration Services (USCIS)" but the text is about travel documents and visa stamps. A user following the label would not expect the content.
4. **Success: regulation deep links (Q56 and Q20).** For Q56, `hybrid_auth` ranks `8 CFR 214.2(f)(6)(iii)(A)`, `(B)` and `(C)` first, second and third, and each cites the exact paragraph with a `#p-214.2(f)(6)(iii)(...)` anchor, and the text matches the 2026-11-30 version of the regulation. The label is precise and the source is official.
5. **Success: old snapshot still matches.** The SEVP E-Verify page (Q21) was collected from a 2023 snapshot, and its text is on the live page today.

### Limits
- 15 queries and 90 citations: illustrative, not a population estimate.
- The `current` score is my reading of each passage against 8 CFR and the federal pages in the corpus. It needs a second reader; a disagreement should be settled in `currency.tsv`.
- Link and `on_page` ran once, in one session. Pages can change later.
- `official` is fixed by tier, so the difference between systems under that column only restates the tier mix.
