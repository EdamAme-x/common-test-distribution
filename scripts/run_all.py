"""Download every PDF listed in data/links.tsv, parse it, and aggregate.

Outputs:
    pdfs/{year}/{subject}.pdf            cached PDF
    data/answers/{year}_{subject}.tsv    per-PDF (question -> answer) table
    data/distribution.tsv                subject x choice (5-year totals)
    data/distribution_by_year.tsv        year x subject x choice
    data/per_pdf_stats.tsv               questions per source PDF
    data/skipped.tsv                     anything we failed to handle
"""
import csv
import re
import sys
import time
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from parse_pdf import parse_pdf, classify  # noqa: E402


def safe_filename(name):
    return re.sub(r"[\\/:*?\"<>|,,]", "_", name)


def download(url, dest, max_retries=4):
    if dest.exists() and dest.stat().st_size > 1000:
        return True
    dest.parent.mkdir(parents=True, exist_ok=True)
    last_err = None
    for attempt in range(max_retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            if len(data) < 1000:
                return False
            dest.write_bytes(data)
            return True
        except Exception as e:
            last_err = e
            time.sleep(3 + attempt * 4)
    print(f"  ERROR downloading {url}: {last_err}", file=sys.stderr)
    return False


def main():
    links_path = ROOT / "data" / "links.tsv"
    answers_dir = ROOT / "data" / "answers"
    answers_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    with open(links_path, encoding="utf-8") as f:
        reader = csv.DictReader(f, delimiter="\t")
        for r in reader:
            rows.append(r)
    print(f"Total {len(rows)} PDFs to process", file=sys.stderr)

    overall = defaultdict(Counter)              # subject -> Counter({choice: count})
    by_year = defaultdict(lambda: defaultdict(Counter))
    skipped = []
    per_pdf_stats = []

    for i, r in enumerate(rows, 1):
        year, subj, url = r["year"], r["subject"], r["url"]
        pdf_path = ROOT / "pdfs" / year / f"{safe_filename(subj)}.pdf"
        ans_path = answers_dir / f"{year}_{safe_filename(subj)}.tsv"

        if not download(url, pdf_path):
            print(f"[{i}/{len(rows)}] FAIL DL  {year} {subj}", file=sys.stderr)
            skipped.append((year, subj, "download_failed"))
            continue

        try:
            mapping = parse_pdf(pdf_path)
        except Exception as e:
            print(f"[{i}/{len(rows)}] FAIL parse {year} {subj}: {e}", file=sys.stderr)
            skipped.append((year, subj, f"parse_error:{e}"))
            continue

        with open(ans_path, "w", encoding="utf-8") as wf:
            wf.write("question_no\tcorrect\n")
            for k in sorted(mapping):
                wf.write(f"{k}\t{mapping[k]}\n")

        n_simple = n_combo = n_skip = 0
        for k, v in mapping.items():
            kind, payload = classify(v)
            if kind == "simple":
                overall[subj][payload] += 1
                by_year[year][subj][payload] += 1
                n_simple += 1
            elif kind == "combo":
                # Unordered combination: count each constituent choice once
                for n in payload:
                    overall[subj][n] += 1
                    by_year[year][subj][n] += 1
                n_combo += 1
            else:
                n_skip += 1
        per_pdf_stats.append((year, subj, len(mapping), n_simple, n_combo, n_skip))
        print(
            f"[{i}/{len(rows)}] OK {year:4} {subj:30} "
            f"q={len(mapping):3} simple={n_simple} combo={n_combo} skip={n_skip}",
            file=sys.stderr,
        )

    # Output 1: 5-year totals (subject x choice)
    dist_path = ROOT / "data" / "distribution.tsv"
    all_subjects = sorted(overall.keys())
    max_choice = max((max(c.keys()) for c in overall.values() if c), default=5)
    with open(dist_path, "w", encoding="utf-8") as wf:
        header = ["subject", "total"] \
            + [f"choice_{i}" for i in range(1, max_choice + 1)] \
            + [f"pct_{i}" for i in range(1, max_choice + 1)]
        wf.write("\t".join(header) + "\n")
        for s in all_subjects:
            c = overall[s]
            total = sum(c.values())
            counts = [c.get(i, 0) for i in range(1, max_choice + 1)]
            pcts = [f"{(v/total*100):.1f}" if total else "0.0" for v in counts]
            wf.write("\t".join([s, str(total)] + [str(v) for v in counts] + pcts) + "\n")

    # Output 2: year x subject x choice
    yr_path = ROOT / "data" / "distribution_by_year.tsv"
    with open(yr_path, "w", encoding="utf-8") as wf:
        header = ["year", "subject", "total"] \
            + [f"choice_{i}" for i in range(1, max_choice + 1)] \
            + [f"pct_{i}" for i in range(1, max_choice + 1)]
        wf.write("\t".join(header) + "\n")
        for year in sorted(by_year.keys()):
            for s in sorted(by_year[year].keys()):
                c = by_year[year][s]
                total = sum(c.values())
                counts = [c.get(i, 0) for i in range(1, max_choice + 1)]
                pcts = [f"{(v/total*100):.1f}" if total else "0.0" for v in counts]
                wf.write("\t".join([year, s, str(total)] + [str(v) for v in counts] + pcts) + "\n")

    if skipped:
        with open(ROOT / "data" / "skipped.tsv", "w", encoding="utf-8") as wf:
            wf.write("year\tsubject\treason\n")
            for y, s, r in skipped:
                wf.write(f"{y}\t{s}\t{r}\n")

    with open(ROOT / "data" / "per_pdf_stats.tsv", "w", encoding="utf-8") as wf:
        wf.write("year\tsubject\tnum_questions\tn_simple\tn_combo\tn_skip\n")
        for row in per_pdf_stats:
            wf.write("\t".join(map(str, row)) + "\n")

    print(f"\nDone. {len(per_pdf_stats)} parsed, {len(skipped)} skipped.", file=sys.stderr)
    print(f"  -> {dist_path}", file=sys.stderr)
    print(f"  -> {yr_path}", file=sys.stderr)


if __name__ == "__main__":
    main()
