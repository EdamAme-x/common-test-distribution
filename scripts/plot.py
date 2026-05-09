"""Render a single, easy-to-read heatmap of correct-choice frequency.

Subject names are kept in Japanese (they are the canonical identifiers in
the source data); axis labels and legends are in English.
"""
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
import numpy as np

ROOT = Path(__file__).resolve().parent.parent

# Register Noto Sans CJK so that subject names render correctly
for f in fm.findSystemFonts():
    if "NotoSansCJK" in f:
        fm.fontManager.addfont(f)
plt.rcParams["font.family"] = ["Noto Sans CJK JP"]
plt.rcParams["axes.unicode_minus"] = False


# Featured subjects: keep the most representative one per discipline
# (skip transitional-curriculum duplicates and supplementary handouts).
FEATURED = [
    "英語(リーディング)",   # English (Reading)
    "英語(リスニング)",     # English (Listening)
    "国語",                 # Japanese (Kokugo)
    "世界史B",              # World History B
    "日本史B",              # Japanese History B
    "地理B",                # Geography B
    "現代社会",             # Modern Society
    "倫理",                 # Ethics
    "政治・経済",           # Politics & Economics
    "物理",                 # Physics
    "化学",                 # Chemistry
    "生物",                 # Biology
    "地学",                 # Earth Science
]


def load():
    data = {}
    with open(ROOT / "data" / "distribution.tsv", encoding="utf-8") as f:
        reader = csv.DictReader(f, delimiter="\t")
        for r in reader:
            if int(r["total"]) == 0:
                continue
            data[r["subject"]] = r
    return data


def main():
    data = load()
    rows = [data[s] for s in FEATURED if s in data]

    n_choices = 9
    pct = np.full((len(rows), n_choices), np.nan)
    for i, r in enumerate(rows):
        total = int(r["total"])
        used = [j for j in range(1, n_choices + 1)
                if int(r.get(f"choice_{j}", 0)) > 0]
        max_used = max(used) if used else 0
        for j in range(1, max_used + 1):
            c = int(r.get(f"choice_{j}", 0))
            pct[i, j - 1] = c / total * 100

    fig, ax = plt.subplots(figsize=(10, 6.5))
    cmap = plt.cm.Reds.copy()
    cmap.set_bad("#f2f2f2")
    im = ax.imshow(pct, cmap=cmap, vmin=0, vmax=32, aspect="auto")

    ax.set_xticks(range(n_choices))
    ax.set_xticklabels([str(i + 1) for i in range(n_choices)], fontsize=12)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([r["subject"] for r in rows], fontsize=11)
    ax.set_xlabel("Answer choice", fontsize=12)
    ax.set_title("Common Test - Correct-choice frequency (2021-2025)",
                 fontsize=14, pad=12, weight="bold")

    for i in range(len(rows)):
        for j in range(n_choices):
            v = pct[i, j]
            if np.isnan(v):
                continue
            color = "white" if v > 18 else "#333"
            ax.text(j, i, f"{v:.0f}", ha="center", va="center",
                    fontsize=10, color=color)

    # Outline the most frequent choice in each row
    for i in range(len(rows)):
        valid = [(j, pct[i, j]) for j in range(n_choices) if not np.isnan(pct[i, j])]
        if not valid:
            continue
        max_j = max(valid, key=lambda t: t[1])[0]
        ax.add_patch(plt.Rectangle(
            (max_j - 0.46, i - 0.46), 0.92, 0.92,
            fill=False, edgecolor="#1a3a8a", linewidth=2.2,
        ))

    cbar = plt.colorbar(im, ax=ax, fraction=0.03, pad=0.02)
    cbar.set_label("Frequency (%)", fontsize=10)

    fig.text(0.5, 0.02,
             "Numbers = frequency (%);  navy outline = most frequent;  "
             "gray = choice not used by this subject",
             ha="center", fontsize=10, color="#555")

    plt.tight_layout(rect=[0, 0.04, 1, 1])
    out_dir = ROOT / "docs" / "images"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / "distribution_simple.png"
    plt.savefig(out, dpi=160, bbox_inches="tight")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
