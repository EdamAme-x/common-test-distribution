[![Discord](https://img.shields.io/badge/Discord-evex-5865F2?logo=discord&logoColor=white)](https://discord.gg/evex)

# Common Test Answer-Choice Distribution

Statistical analysis of which answer choices appear most often as the correct
answer in Japan's **Daigaku Nyugaku Kyotsu Test** (the standardized university
entrance exam, formerly known as the Center Test) from 2021 to 2025.

Data is extracted directly from the official answer-key PDFs published by the
National Center for University Entrance Examinations (DNC).

> If you had to guess blindly, which number gives you the best odds?

## Result

| Rank | Choice | Count | Share |
|---:|:---:|---:|---:|
| 1   | **2** | **739 / 3,114** | **23.7 %** |
| 2   | 4 | 680 / 3,114 | 21.8 % |
| 3   | 3 | 670 / 3,114 | 21.5 % |
| 4   | 1 | 580 / 3,114 | 18.6 % |
| 5   | 5 | 243 / 3,114 |  7.8 % |

- Aggregated over **3,114 questions** across **5 years** and **21 multiple-choice
  subjects** (26 if you include the 2025 transitional curriculum).
- "Always pick 2" maximizes expected value (27.7 % on a pure 4-choice basis).
- Choices 2, 3, and 4 are nearly tied; choice 1 is clearly behind, and choices
  5 and beyond drop off sharply.
- Choices 6 and beyond only show up meaningfully in science subjects
  (Physics, Chemistry, Biology, Modern Society, Politics & Economics).

## Distribution by Subject (2021-2025 totals)

![distribution heatmap](docs/images/distribution_simple.png)

> Cell value = appearance rate (%); navy outline = most frequent choice for that
> subject; gray = choice does not exist for that subject.

The "best guess" depends on the subject:

| Most frequent | Subjects |
|:---:|---|
| 2 | English (Listening), Japanese (Kokugo), Politics & Economics, Biology |
| 3 | World History B, Geography B, Earth Science |
| 4 | English (Reading), Japanese History B, Ethics, Physics, Chemistry |

A wider version covering all 26 subjects is available at
[`docs/images/distribution_heatmap.png`](docs/images/distribution_heatmap.png).

## Data Sources

| Year | Source |
|---|---|
| 2023-2025 | [DNC official site](https://www.dnc.ac.jp/kyotsu/kakomondai/) |
| 2021-2022 | [Wayback Machine](https://web.archive.org/) (DNC keeps only the latest 3 years) |

Only **paper-and-pencil multiple-choice subjects** are aggregated. Mathematics
and Informatics (numeric grid-in style) are excluded because they don't have
discrete answer choices.

The 2025 transitional curriculum (旧課程, "old curriculum") subjects are
included in the per-subject tables but kept separate from the aggregated
totals.

For "unordered combination" answers (e.g. "questions 46-47 -> 2-3"), each of
the answer choices is counted once.

## Repository Layout

```
.
├── README.md
├── LICENSE
├── Makefile               # one-command pipeline
├── requirements.txt       # Python deps
├── scripts/
│   ├── fetch_sources.py   # download DNC HTML and Wayback CDX indexes
│   ├── collect_links.py   # extract PDF links from those HTMLs
│   ├── parse_pdf.py       # extract (question, answer) pairs from a PDF
│   ├── run_all.py         # download all PDFs, parse, and aggregate
│   ├── report.py          # build a Markdown report
│   └── plot.py            # render the heatmap PNG
├── data/                  # aggregated outputs (committed)
│   ├── distribution.tsv         # 5-year totals: subject x choice
│   ├── distribution_by_year.tsv # year x subject x choice
│   ├── per_pdf_stats.tsv        # questions per source PDF
│   ├── report.md                # human-readable Markdown report
│   └── answers/                 # per-PDF (question -> answer) tables
└── docs/images/           # images referenced from README
```

`pdfs/` (cached PDFs) and `sources/` (cached HTML and CDX) are git-ignored.
Both can be regenerated from scratch.

## Reproducing the Results

### Prerequisites
- Python 3.10+
- `mutool` (the `mupdf-tools` package) for PDF text extraction
- A Japanese font (e.g. Noto Sans CJK JP) for chart labels

```bash
# Debian/Ubuntu
sudo apt install mupdf-tools fonts-noto-cjk

# pip deps
pip install -r requirements.txt
```

### Run
```bash
make all
```

Each step can also be run individually:
```bash
make sources   # fetch DNC HTMLs and Wayback CDX indexes -> sources/
make links     # build data/links.tsv
make pdfs      # download all PDFs and parse -> pdfs/, data/
make report    # write data/report.md
make plot      # write docs/images/distribution_simple.png
```

A full rebuild (including downloads) takes 3-5 minutes. If you hit Wayback
Machine rate limits, wait a bit and re-run.

## How the PDF Parser Works

DNC answer-key PDFs are laid out in two columns, each column containing
"problem number / sub-question / answer-row / correct answer / points".

The parser uses `mutool` to extract each glyph with its bounding box
(`stext.json`), clusters X coordinates into columns, groups items by Y
coordinate into rows, and pairs the answer-row number with the correct-answer
number in the same row.

Edge cases handled:
- Two-column layout
- Multi-line "ordered" combination answers (e.g. `46-47 -> 2-3`)
- Up to 9-choice questions (used by science subjects)

See [`scripts/parse_pdf.py`](scripts/parse_pdf.py) for the implementation.

## Caveats

- This repository is intended as an **observational study of statistical
  trends**, not a guarantee. The differences between top choices are small
  (18-24 % range), and treating "always pick 2" as a winning strategy will
  fail roughly three times out of four.
- The original DNC PDFs are **not redistributed** here; the scripts only
  generate download URLs.

## License

[MIT](LICENSE)
