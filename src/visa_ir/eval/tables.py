"""Small helpers: write result tables as CSV and print them readably."""
import csv
from pathlib import Path


def write_table(path: Path, rows: list[dict], columns: list[str] | None = None) -> None:
    columns = columns or list(rows[0])
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def show(rows: list[dict], columns: list[str] | None = None, width: int = 28) -> str:
    """Aligned plain-text view of a table, for the terminal."""
    columns = columns or list(rows[0])
    cell = lambda v: str(v)[:width]
    widths = [max(len(c), *(len(cell(r.get(c, ""))) for r in rows)) for c in columns]
    lines = ["  ".join(c.ljust(w) for c, w in zip(columns, widths))]
    lines += ["  ".join(cell(r.get(c, "")).ljust(w) for c, w in zip(columns, widths)) for r in rows]
    return "\n".join(lines)
