"""Fetch DNC answer-key HTMLs and Wayback CDX indexes into sources/.

- 2023-2025: download HTML directly from the DNC website.
- 2021-2022: download HTML via the Wayback Machine (no longer on DNC).
- 2021-2022: also download a CDX listing of every PDF snapshot, so that
  collect_links.py can map each PDF to a valid Wayback timestamp.
"""
import json
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "sources"
SRC.mkdir(parents=True, exist_ok=True)


def fetch(url, dest, retries=3):
    if dest.exists() and dest.stat().st_size > 500:
        print(f"  cached: {dest.name}")
        return
    last_err = None
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            if len(data) < 500:
                raise RuntimeError(f"too small ({len(data)} bytes)")
            dest.write_bytes(data)
            print(f"  saved : {dest.name} ({len(data):,} bytes)")
            return
        except Exception as e:
            last_err = e
            time.sleep(3 + i * 4)
    raise RuntimeError(f"failed to fetch {url}: {last_err}")


def main():
    targets = [
        # (output_path, url)
        # 2023-2025: live DNC pages
        (SRC / "html" / "r5.html",
         "https://www.dnc.ac.jp/kyotsu/kakomondai/r5/r5_honsiken_seikai.html"),
        (SRC / "html" / "r6.html",
         "https://www.dnc.ac.jp/kyotsu/kakomondai/r6/r6_honsiken_seikai.html"),
        (SRC / "html" / "r7.html",
         "https://www.dnc.ac.jp/kyotsu/kakomondai/r7/r7_honsiken_seikai.html"),
        # 2021, 2022: snapshots from the Wayback Machine
        (SRC / "html" / "r3_dai1.html",
         "https://web.archive.org/web/20240408161538/"
         "https://www.dnc.ac.jp/kyotsu/kakomondai/r3/r3_dai1_seikai.html"),
        (SRC / "html" / "r4.html",
         "https://web.archive.org/web/20221207222506/"
         "https://www.dnc.ac.jp/kyotsu/kakomondai/r4/r4_honshiken_seikai.html"),
    ]

    print("=== Fetching HTML index pages ===")
    for dest, url in targets:
        dest.parent.mkdir(parents=True, exist_ok=True)
        fetch(url, dest)

    # Wayback CDX listings of the 2021/2022 PDFs
    cdx_targets = [
        # 2021 lives under d=89, 2022 under d=68 in DNC's "albums" CMS
        (SRC / "cdx" / "cdx_2021.json",
         "https://web.archive.org/cdx/search/cdx"
         "?url=dnc.ac.jp%2Falbums%2Fabm.php%3Fd%3D89&matchType=prefix"
         "&filter=mimetype:application/pdf&filter=statuscode:200"
         "&output=json&collapse=urlkey"),
        (SRC / "cdx" / "cdx_2022.json",
         "https://web.archive.org/cdx/search/cdx"
         "?url=dnc.ac.jp%2Falbums%2Fabm.php%3Fd%3D68&matchType=prefix"
         "&filter=mimetype:application/pdf&filter=statuscode:200"
         "&output=json&collapse=urlkey"),
    ]
    print("\n=== Fetching Wayback CDX indexes ===")
    for dest, url in cdx_targets:
        dest.parent.mkdir(parents=True, exist_ok=True)
        fetch(url, dest)
        try:
            json.loads(dest.read_text())
        except json.JSONDecodeError as e:
            raise RuntimeError(f"{dest} is not valid JSON: {e}")

    print("\nDone. Sources saved under sources/.")


if __name__ == "__main__":
    main()
