"""Extract (answer_number -> correct_choice) pairs from a DNC answer-key PDF.

Output format (dict):
    {1: '4', 2: '1', ..., 46: '2-3', 47: '2-3', ...}

Unordered combination answers (for example, "questions 46-47 -> 2-3" meaning
that the two marks together must be 2 and 3 in any order) are stored as a
combined string ("2-3") on both keys. The downstream aggregator expands them.
"""
import json
import re
import subprocess
import sys
from collections import defaultdict


# Map fullwidth digits to ASCII for easier regex / int() handling
ZEN2HAN = str.maketrans("０１２３４５６７８９", "0123456789")


def normalize(s):
    return s.translate(ZEN2HAN).strip()


def extract_items(pdf_path):
    """Run mutool stext.json and return a list of (x, y, text) per page."""
    out = subprocess.run(
        ["mutool", "draw", "-F", "stext.json", "-o", "-", str(pdf_path)],
        capture_output=True, text=True
    )
    if out.returncode != 0:
        return []
    try:
        data = json.loads(out.stdout)
    except json.JSONDecodeError:
        return []
    pages_items = []
    for page in data.get("pages", []):
        items = []
        for b in page.get("blocks", []):
            if b.get("type") != "text":
                continue
            for ln in b.get("lines", []):
                bx = ln["bbox"]
                items.append((bx["x"], bx["y"], ln.get("text", "")))
        pages_items.append(items)
    return pages_items


def cluster_xs(xs, tol=8):
    """Group nearby x coordinates and return their averages."""
    if not xs:
        return []
    xs = sorted(xs)
    clusters = [[xs[0]]]
    for x in xs[1:]:
        if x - clusters[-1][-1] <= tol:
            clusters[-1].append(x)
        else:
            clusters.append([x])
    return [sum(c) / len(c) for c in clusters]


def parse_page(items):
    """Build {answer_number: correct_choice} for a single page.

    Strategy:
      1. Find the column headers "解答番号" (answer number) and "正解"
         (correct answer) and remember their X positions.
      2. Look at every "data" item below the header row and cluster their X
         coordinates into columns; label each column as belonging to either
         the answer-number column or the correct-answer column based on
         which header it sits closest to.
      3. Group items into rows by Y coordinate; within each row, pair the
         answer-number cell with the correct-answer cell that share the same
         logical column.
    """
    result = {}
    if not items:
        return result

    hdr_ans_xs, hdr_cor_xs = [], []
    hdr_max_y = 0
    for x, y, t in items:
        s = t.replace(" ", "")
        if s == "解答番号":
            hdr_ans_xs.append(x)
            hdr_max_y = max(hdr_max_y, y)
        elif s == "正解":
            hdr_cor_xs.append(x)
            hdr_max_y = max(hdr_max_y, y)
    if not hdr_ans_xs or not hdr_cor_xs:
        return result

    header_y = hdr_max_y + 6
    data = [(x, y, t) for x, y, t in items if y > header_y]

    # Keep only cells that look like an answer number, a correct choice, or
    # an unordered-combination marker like "2-3" or "2,3".
    parsed = []
    for x, y, t in data:
        s = normalize(t)
        if not s:
            continue
        if re.fullmatch(r"\d+", s):
            parsed.append((x, y, s, "num"))
        elif re.fullmatch(r"\d+[\-－・,,&＆]\d+([\-－・,,&＆]\d+)*", s):
            parsed.append((x, y, s, "combo"))
        elif re.fullmatch(r"[①-⑩]+", s):
            parsed.append((x, y, s, "circle"))

    if not parsed:
        return result

    xs = [p[0] for p in parsed]
    clusters = cluster_xs(xs, tol=10)

    def nearest_hdr(c):
        d_ans = min(abs(c - h) for h in hdr_ans_xs)
        d_cor = min(abs(c - h) for h in hdr_cor_xs)
        if d_ans < d_cor:
            return ("ans", min(hdr_ans_xs, key=lambda h: abs(h - c)), d_ans)
        return ("cor", min(hdr_cor_xs, key=lambda h: abs(h - c)), d_cor)

    cluster_label = {}
    for c in clusters:
        kind, hdr, dist = nearest_hdr(c)
        # Allow some slack: data cells are often centered, headers are not.
        if dist <= 35:
            cluster_label[c] = (kind, hdr)

    sorted_ans_hdr = sorted(set(hdr_ans_xs))
    sorted_cor_hdr = sorted(set(hdr_cor_xs))
    n_col = min(len(sorted_ans_hdr), len(sorted_cor_hdr))
    col_id = {}
    for i in range(n_col):
        col_id[sorted_ans_hdr[i]] = i
        col_id[sorted_cor_hdr[i]] = i

    # Group items into rows
    parsed.sort(key=lambda t: (t[1], t[0]))
    rows, cur, cur_y = [], [], None
    for it in parsed:
        if cur_y is None or abs(it[1] - cur_y) <= 4:
            cur.append(it)
            cur_y = cur_y if cur_y is not None else it[1]
        else:
            rows.append(cur)
            cur = [it]
            cur_y = it[1]
    if cur:
        rows.append(cur)

    for row in rows:
        per_col = defaultdict(dict)
        for x, y, val, kind_val in row:
            c = min(clusters, key=lambda cc: abs(cc - x))
            if abs(c - x) > 12:
                continue
            lab = cluster_label.get(c)
            if not lab:
                continue
            kind, hdr_x = lab
            cid = col_id.get(hdr_x)
            if cid is None:
                continue
            if kind == "ans":
                if kind_val in ("num", "combo"):
                    per_col[cid]["ans"] = val
            else:
                per_col[cid]["cor"] = val

        for cid, d in per_col.items():
            if "ans" in d and "cor" in d:
                ans_str = d["ans"]
                cor = d["cor"]
                if re.fullmatch(r"\d+", ans_str):
                    result[int(ans_str)] = cor
                else:
                    # Range like "46-47" -> apply same answer to both keys
                    nums = [int(n) for n in re.findall(r"\d+", ans_str)]
                    for n in nums:
                        result[n] = cor
    return result


def parse_pdf(pdf_path):
    pages = extract_items(pdf_path)
    merged = {}
    for p in pages:
        merged.update(parse_page(p))
    return merged


def classify(cor):
    """Classify a correct-answer string for aggregation.

    Returns:
        ('simple', n)         - a single mark, n in 1..9
        ('combo',  [n1, n2])  - an unordered combination
        ('skip',   None)      - other (e.g. text, multi-digit numeric)
    """
    s = normalize(cor)
    if re.fullmatch(r"\d", s) and int(s) <= 9:
        return "simple", int(s)
    if re.fullmatch(r"\d+[\-－・,,&＆]\d+([\-－・,,&＆]\d+)*", s):
        nums = [int(n) for n in re.findall(r"\d", s)]
        return "combo", nums
    return "skip", None


if __name__ == "__main__":
    for pdf in sys.argv[1:]:
        print(f"=== {pdf} ===")
        m = parse_pdf(pdf)
        for k in sorted(m):
            print(f"  Q{k:3d} -> {m[k]}")
        print(f"  total: {len(m)}")
