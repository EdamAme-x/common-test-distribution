"""Render a human-readable Markdown report from data/distribution*.tsv."""
import csv
import sys
from pathlib import Path
from collections import defaultdict

ROOT = Path(__file__).resolve().parent.parent


def chi_square(counts):
    """Chi-square statistic against a uniform distribution.

    Higher value means stronger deviation from "all choices equally likely".
    Degrees of freedom = (number of choices - 1).
    """
    n = sum(counts)
    k = len(counts)
    if n == 0 or k == 0:
        return 0
    expected = n / k
    if expected == 0:
        return 0
    return sum((c - expected) ** 2 / expected for c in counts)


def fmt_bar(pct, width=20):
    n = int(round(pct / 100 * width))
    return "█" * n + "·" * (width - n)


def render():
    dist_path = ROOT / "data" / "distribution.tsv"
    by_year_path = ROOT / "data" / "distribution_by_year.tsv"
    if not dist_path.exists():
        print("distribution.tsv not found - run run_all.py first", file=sys.stderr)
        return

    out = []
    out.append("# Common Test - Correct-Choice Distribution (2021-2025)\n")
    out.append("Source: official answer-key PDFs published by the National Center "
               "for University Entrance Examinations (DNC). 2021-2022 are "
               "retrieved through the Wayback Machine because DNC only "
               "retains the latest 3 years.\n")
    out.append("Unordered combination answers (e.g. \"questions 46-47 -> 2-3\") "
               "are credited to each underlying choice.\n")
    out.append("Math and informatics use a numeric grid-in format and are "
               "excluded from the aggregation.\n\n")

    rows = []
    with open(dist_path, encoding="utf-8") as f:
        reader = csv.DictReader(f, delimiter="\t")
        for r in reader:
            rows.append(r)

    out.append("## All subjects, 5-year totals\n\n")
    out.append("| Subject | n | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | chi^2 | top |\n")
    out.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|\n")
    for r in rows:
        subj = r["subject"]
        total = int(r["total"])
        if total == 0:
            continue
        counts = [int(r.get(f"choice_{i}", 0)) for i in range(1, 10)]
        used_n = max((i for i in range(1, 10) if counts[i-1] > 0), default=4)
        cells = []
        for i in range(1, 10):
            if i <= used_n:
                pct = counts[i-1] / total * 100 if total else 0
                cells.append(f"{counts[i-1]} ({pct:.0f}%)")
            else:
                cells.append("-")
        chi = chi_square(counts[:used_n])
        max_i = max(range(used_n), key=lambda i: counts[i])
        top = f"{max_i+1} ({counts[max_i] / total * 100:.0f}%)"
        out.append(
            "| " + " | ".join([subj, str(total)] + cells + [f"{chi:.1f}", top]) + " |\n"
        )

    out.append("\n## Visualization (5-year totals)\n\n")
    out.append("```\n")
    for r in rows:
        subj = r["subject"]
        total = int(r["total"])
        if total == 0:
            continue
        counts = [int(r.get(f"choice_{i}", 0)) for i in range(1, 10)]
        used_n = max((i for i in range(1, 10) if counts[i-1] > 0), default=4)
        out.append(f"{subj}  (n={total})\n")
        for i in range(used_n):
            pct = counts[i] / total * 100 if total else 0
            out.append(f"  {i+1}: {fmt_bar(pct)} {counts[i]:3d} ({pct:5.1f}%)\n")
        out.append("\n")
    out.append("```\n\n")

    if by_year_path.exists():
        out.append("## Most-frequent choice per year\n\n")
        per_subj_year = defaultdict(dict)
        with open(by_year_path, encoding="utf-8") as f:
            reader = csv.DictReader(f, delimiter="\t")
            for r in reader:
                subj = r["subject"]
                year = r["year"]
                total = int(r["total"])
                if total == 0:
                    continue
                counts = [int(r.get(f"choice_{i}", 0)) for i in range(1, 10)]
                used_n = max((i for i in range(1, 10) if counts[i-1] > 0), default=4)
                if used_n == 0:
                    continue
                ranked = sorted(range(used_n), key=lambda i: -counts[i])
                top1 = ranked[0]
                pct = counts[top1] / total * 100
                per_subj_year[subj][year] = f"{top1+1}({pct:.0f}%)"
        years = sorted({y for d in per_subj_year.values() for y in d})
        out.append("| Subject | " + " | ".join(years) + " |\n")
        out.append("|---|" + "|".join(["---:" for _ in years]) + "|\n")
        for subj in sorted(per_subj_year):
            row = [per_subj_year[subj].get(y, "-") for y in years]
            out.append(f"| {subj} | " + " | ".join(row) + " |\n")

    out_path = ROOT / "data" / "report.md"
    out_path.write_text("".join(out), encoding="utf-8")
    print(f"wrote {out_path}", file=sys.stderr)


if __name__ == "__main__":
    render()
