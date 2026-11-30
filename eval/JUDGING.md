# Relevance judging: how to do it

**You need:** access to https://github.com/aabravoo1/CS410 (accept the collaborator invite), git, and Excel or Google Sheets. No Python needed.

**1. Get the repo**
```bash
git clone https://github.com/aabravoo1/CS410.git
cd CS410
```
If you already have it, run `git pull`.

**2. Your sheet** is `eval/judging/<your name>.csv` (`gustavo.csv`, `andres.csv` or `amaan.csv`), about 240–250 rows.
- **Edit only your own file.** That is why there are no merge conflicts.

**3. Open it**
- **Google Sheets:** File → Import → Upload → *Replace spreadsheet*. When done: File → Download → CSV, rename it back to `<your name>.csv`, and overwrite the file in `eval/judging/`.
- **Excel:** open the CSV. To save: File → Save As → **CSV UTF-8 (Comma delimited)**.
- Sorting and filtering are fine. Don't add or delete rows, and don't change `qid` or `pid`.

**4. Grade each row.** Read the `query` and the passage `text`; use `title` and `section` for context. Open `url` only if the passage alone isn't clear.

| Column | What to enter |
|---|---|
| `grade` | **2** = answers the question · **1** = related, but doesn't answer it · **0** = not relevant |
| `incorrect_or_outdated` | `x` if the passage looks wrong or outdated (optional) |
| `notes` | Short reason for hard calls (optional) |

- Judge **relevance only**: a forum answer that states the rule correctly gets a 2.
- If unsure, choose the lower grade and add a note.
- Full rules and examples: `eval/GUIDELINES.md`.

**5. Calibration first.** Grade the rows with `calibration = yes` (3 queries, 27 rows, at the top of your sheet), then push by **[DATE]**. We meet to compare grades, and you may update your calibration grades afterwards. Then grade the rest by **[DATE]**.

**6. Save and push** (as often as you like)
```bash
git pull
git add eval/judging/<your name>.csv
git commit -m "Relevance judgments"
git push
```

**7. Adjudication.** After the merge, you may get `eval/judging/adjudicate_<your name>.csv`. It lists the few rows where two other judges disagreed. Fill `final` with 0, 1 or 2, then push the same way.

---

**Coordinator only:**
- `make judge-status`: progress per judge.
- `make judge-calibration`: agreement on the calibration rows.
- `make judge-merge`: Cohen's kappa (`eval/judging/agreement.md`), adjudication sheets, and `eval/qrels.tsv` for fully resolved queries.
