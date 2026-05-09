"""Extract (subject, PDF URL) pairs from the cached DNC index HTMLs.

- 2023-2025 are taken from the live DNC pages.
- 2021-2022 are taken from Wayback snapshots; the PDFs themselves are
  rewritten to point at the matching Wayback timestamp (looked up via the
  CDX listings under sources/cdx/).
"""
import re
import sys
import urllib.parse
from pathlib import Path


# Subject name normalization: maps any spelling variant to a canonical name.
# Subjects from the *transitional* (former) curriculum are kept under
# "kyu-" ("旧", old) prefixes so that both can coexist in 2025.
SUBJECT_NORMALIZE = [
    (r"^(英語\s*[（(]?)?リーディング[)）]?$", "英語(リーディング)"),
    (r"^(英語\s*[（(]?)?リスニング[)）]?$", "英語(リスニング)"),
    (r"^英語リーディング$", "英語(リーディング)"),
    (r"^英語リスニング$", "英語(リスニング)"),
    (r"^数学Ⅰ$", "数学Ⅰ"),
    (r"^数学Ⅰ[・,]?数学[ＡA]$|^数学ⅠA$", "数学Ⅰ・数学A"),
    (r"^数学Ⅰ[,,]数学[ＡA]$", "数学Ⅰ・数学A"),
    (r"^数学Ⅱ$", "数学Ⅱ"),
    (r"^数学Ⅱ[・,]?数学[ＢB]$|^数学ⅡB$", "数学Ⅱ・数学B"),
    (r"^数学Ⅱ[,,]数学[ＢB][,,]数学[ＣC]$", "数学Ⅱ・数学B・数学C"),
    (r"^情報[Ⅰ1]?$", "情報I"),
    (r"^世界史[ＡA]$", "世界史A"),
    (r"^世界史[ＢB]$", "世界史B"),
    (r"^日本史[ＡA]$", "日本史A"),
    (r"^日本史[ＢB]$", "日本史B"),
    (r"^地理[ＡA]$", "地理A"),
    (r"^地理[ＢB]$", "地理B"),
    (r"^倫理[,,、]政治[・]?経済$", "倫理,政治・経済"),
    (r"^政治[・]?経済$", "政治・経済"),
    (r"^地理総合[,,]?地理探究$|^地理総合・地理探究$", "地理総合,地理探究"),
    (r"^歴史総合[,,]?日本史探究$|^歴史総合・日本史探究$", "歴史総合,日本史探究"),
    (r"^歴史総合[,,]?世界史探究$|^歴史総合・世界史探究$", "歴史総合,世界史探究"),
    (r"^公共[,,]?倫理$|^公共・倫理$", "公共,倫理"),
    (r"^公共[,,]?政治[・]?経済$|^公共・政治・経済$", "公共,政治・経済"),
    # Transitional ("kyu-") curriculum (used in 2025 alongside the new one)
    (r"^旧世界史[ＡA]$", "旧世界史A"),
    (r"^旧世界史[ＢB]$", "旧世界史B"),
    (r"^旧日本史[ＡA]$", "旧日本史A"),
    (r"^旧日本史[ＢB]$", "旧日本史B"),
    (r"^旧地理[ＡA]$", "旧地理A"),
    (r"^旧地理[ＢB]$", "旧地理B"),
    (r"^旧倫理[,,]?旧政治[・]?経済$", "旧倫理,旧政治・経済"),
    (r"^旧数学Ⅰ$", "旧数学Ⅰ"),
    (r"^旧数学Ⅰ[・,]?旧数学[ＡA]$", "旧数学Ⅰ・旧数学A"),
    (r"^旧数学Ⅱ$", "旧数学Ⅱ"),
    (r"^旧数学Ⅱ[・,]?旧数学[ＢB]$", "旧数学Ⅱ・旧数学B"),
]

# Subjects to skip entirely: errata sheets, audio transcripts, second
# foreign languages, and write-in style subjects (math/informatics) where
# the concept of "which choice was correct" doesn't apply.
EXCLUDE_PATTERNS = [
    r"問題訂正",   # errata
    r"スクリプト", # listening transcript
    r"音声",       # audio
    r"訂正",       # corrections
    r"補足説明",   # supplementary explanation
    r"^ドイツ語",  # German
    r"^フランス語",# French
    r"^中国語",    # Chinese
    r"^韓国語",    # Korean
    r"外国語",     # second foreign language wrappers
    r"^簿記|^旧簿記",   # bookkeeping (vocational)
    r"情報関係基礎",    # legacy "Informatics fundamentals"
    r"／",         # bundle pages such as "Physics/Chemistry/Biology basics"
    # Math/informatics use a numeric grid-in format, not multiple choice.
    r"^数学",
    r"^旧数学",
    r"^情報",
    r"^旧情報",
]


def normalize_subject(name):
    name = name.strip()
    for pat, repl in SUBJECT_NORMALIZE:
        if re.match(pat, name):
            return repl
    return name


def is_excluded(name):
    for pat in EXCLUDE_PATTERNS:
        if re.search(pat, name):
            return True
    return False


def load_cdx_index(cdx_path):
    """Read a Wayback CDX JSON file and return {pdf_id: (timestamp, url)}.

    The first occurrence of each PDF id (e.g. "abm00001302.pdf") is kept.
    """
    if not Path(cdx_path).exists():
        return {}
    import json
    data = json.loads(Path(cdx_path).read_text())
    out = {}
    for row in data[1:]:
        urlkey, ts, original = row[0], row[1], row[2]
        m = re.search(r"f=(abm\d+\.pdf)", original)
        if m:
            fid = m.group(1)
            if fid not in out:
                out[fid] = (ts, original)
    return out


def extract_from_html(html, year_label, wayback_ts=None, cdx_index=None):
    """Extract (subject, pdf_url) pairs from an index HTML.

    The DNC pages use two slightly different conventions:
    - 2022 (R4) puts the subject name in the URL's "n=" query parameter;
      the visible link text is generic.
    - 2021 / 2023+ use "<a ...>SUBJECT</a>" for the visible text.

    When a CDX index is provided, the returned URL is rewritten to a
    Wayback "id_" (raw) URL so that the PDF bytes are fetched directly.
    """
    results = []
    pattern = re.compile(
        r'<a[^>]+href="([^"]*abm\.php[^"]*pdf[^"]*)"[^>]*>(.*?)</a>',
        re.DOTALL,
    )
    for m in pattern.finditer(html):
        url, label = m.group(1), m.group(2)
        # Strip nested <span class="cp-attach-content">...</span> noise
        label = re.sub(r"<[^>]+>", "", label)
        # Strip trailing decorations like " (PDF)" / " (12.3 KB)"
        label = re.sub(r"\s*\(PDF\)\s*", "", label)
        label = re.sub(r"\s*\(\d+(\.\d+)?\s*KB\)\s*", "", label)
        label = re.sub(r"\s*\(\d+(\.\d+)?\s*MB\)\s*", "", label)
        label = label.strip()

        # Try the URL's "n=" parameter (which holds a descriptive filename)
        n_match = re.search(r"n=([^&\"]+)", url)
        n_label = ""
        if n_match:
            try:
                n_label = urllib.parse.unquote(n_match.group(1))
            except Exception:
                pass

        # If the visible label is too short, prefer the URL-encoded name
        chosen = label
        if n_label and len(label) < 5:
            chosen = n_label

        # Various filename conventions across years:
        #   R3: "R3_化学（１月16日・17日）の正解.pdf"
        #   R4: "R4_化学_本試験の正解.pdf"
        #   R7: "R7_【化学】本試験の正解.pdf" or "R7_外国語【韓国語】本試験の正解.pdf"
        if (chosen.startswith("R") and "正解" in chosen) or (
            n_label and "正解" in n_label and len(label) > len(n_label) - 5
        ):
            src = chosen if (chosen.startswith("R") and "正解" in chosen) else n_label
            mm7 = re.search(r"【([^】]+)】", src)  # R7 style
            if mm7:
                chosen = mm7.group(1)
            else:
                mm3 = re.match(r"R\d_([^_（(]+)", src)  # R3 style
                if mm3:
                    chosen = mm3.group(1).strip()
                else:
                    mm4 = re.match(r"R\d_(.+?)_(本試験|追・?再試験|問題訂正)", src)  # R4 style
                    if mm4:
                        chosen = mm4.group(1)

        chosen = normalize_subject(chosen)
        if is_excluded(chosen):
            continue

        # Strip Wayback path prefix if present
        url = re.sub(r"^/web/\d+/", "", url)
        if url.startswith("//web.archive.org") or "archive.org" in url:
            url = re.sub(r".*?(https://www\.dnc\.ac\.jp.*)", r"\1", url)
        url = url.replace("&amp;", "&")

        # The "n=" parameter is descriptive only; not needed by the server
        url_clean = re.sub(r"&n=[^&]*", "", url)
        if url_clean.startswith("/"):
            url_clean = "https://www.dnc.ac.jp" + url_clean
        elif url_clean.startswith("//"):
            url_clean = "https:" + url_clean

        # 2021/2022 PDFs are no longer served by DNC; rewrite to Wayback.
        if cdx_index:
            mfid = re.search(r"f=(abm\d+\.pdf)", url_clean)
            if mfid:
                fid = mfid.group(1)
                if fid in cdx_index:
                    ts, original = cdx_index[fid]
                    # The "id_" suffix tells Wayback to return the raw bytes
                    # (without its HTML wrapper), so we get a real PDF.
                    url_clean = f"https://web.archive.org/web/{ts}id_/{original}"
                else:
                    print(f"WARN: {fid} not in CDX, fallback to ts={wayback_ts}",
                          file=sys.stderr)
                    url_clean = f"https://web.archive.org/web/{wayback_ts}id_/{url_clean}"
        elif wayback_ts:
            url_clean = f"https://web.archive.org/web/{wayback_ts}id_/{url_clean}"

        results.append((chosen, url_clean))

    # Deduplicate (same URL listed multiple times in some pages)
    seen = set()
    unique = []
    for s, u in results:
        if u in seen:
            continue
        seen.add(u)
        unique.append((s, u))
    return unique


if __name__ == "__main__":
    base = Path(__file__).resolve().parent.parent / "sources"
    sources = [
        # (year, html_path, fallback_wayback_ts, cdx_index_path)
        ("2021", str(base / "html" / "r3_dai1.html"),
         "20240408161538", str(base / "cdx" / "cdx_2021.json")),
        ("2022", str(base / "html" / "r4.html"),
         "20221207222506", str(base / "cdx" / "cdx_2022.json")),
        ("2023", str(base / "html" / "r5.html"), None, None),
        ("2024", str(base / "html" / "r6.html"), None, None),
        ("2025", str(base / "html" / "r7.html"), None, None),
    ]
    out_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/links.tsv")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as wf:
        wf.write("year\tsubject\turl\n")
        for src in sources:
            label, fn, wb, cdx_path = src
            try:
                html = Path(fn).read_text(encoding="utf-8", errors="ignore")
            except FileNotFoundError:
                print(f"WARN: missing {fn}", file=sys.stderr)
                continue
            cdx = load_cdx_index(cdx_path) if cdx_path else None
            year = label.split("-")[0]
            links = extract_from_html(html, label, wayback_ts=wb, cdx_index=cdx)
            print(f"{label}: {len(links)} links", file=sys.stderr)
            for subj, url in links:
                wf.write(f"{year}\t{subj}\t{url}\n")
    print(f"wrote {out_path}", file=sys.stderr)
