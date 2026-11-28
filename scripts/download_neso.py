"""Download Great Britain grid frequency logs (1 reading per second) from NESO.

Source: NESO Data Portal, "System Frequency Data"
https://www.neso.energy/data-portal/system-frequency-data (NESO Open Data Licence).
Each month is one file: plain CSV up to 2018 and from 2023, a zipped CSV for 2019-2022.

Usage:
    uv run scripts/download_neso.py 2020-12 2020-03 2020-10
    uv run scripts/download_neso.py --list

Files land in data/reference/uk/ (gitignored) as f-YYYY-MM.csv. Existing files are skipped.
Stdlib only on purpose: downloading needs nothing more.
"""

from __future__ import annotations

import argparse
import io
import json
import re
import sys
import urllib.request
import zipfile
from pathlib import Path

API = "https://api.neso.energy/api/3/action/package_show?id=system-frequency-data"
OUT_DIR = Path(__file__).resolve().parent.parent / "data" / "reference" / "uk"
USER_AGENT = "neso-frequency-downloader/1.0"

# Resource file names look like f-2014-1.csv, f-2019-12.zip or fnew-2020-12.zip.
# We match on the file name, not the display name: the display name switched
# from a hyphen to an en dash in later years.
FILENAME = re.compile(r"/f(?:new)?-(\d{4})-(\d{1,2})\.(csv|zip)$")


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as resp:
        return resp.read()


def list_months() -> dict[str, str]:
    """Map 'YYYY-MM' to download URL for every month NESO publishes."""
    package = json.loads(fetch(API))["result"]
    months: dict[str, str] = {}
    for res in package["resources"]:
        m = FILENAME.search(res["url"])
        if m:
            year, month, _ = m.groups()
            months[f"{year}-{int(month):02d}"] = res["url"]
    return dict(sorted(months.items()))


def csv_from_zip(blob: bytes) -> bytes:
    """Return the single CSV inside a NESO zip, refusing anything unexpected."""
    with zipfile.ZipFile(io.BytesIO(blob)) as zf:
        csvs = [n for n in zf.namelist() if n.lower().endswith(".csv")]
        if len(csvs) != 1:
            raise ValueError(f"expected one CSV in zip, found {zf.namelist()}")
        # Read the member's bytes ourselves instead of extractall(), so a
        # malicious path inside the zip ("../../x") can't write outside OUT_DIR.
        return zf.read(csvs[0])


def download(month: str, url: str) -> Path:
    dest = OUT_DIR / f"f-{month}.csv"
    if dest.exists():
        print(f"{month}: already have {dest.name}")
        return dest
    print(f"{month}: downloading {url.rsplit('/', 1)[-1]} ...", flush=True)
    blob = fetch(url)
    data = csv_from_zip(blob) if url.endswith(".zip") else blob
    tmp = dest.with_suffix(".part")
    tmp.write_bytes(data)
    tmp.rename(dest)  # only a complete file ever gets the final name
    print(f"{month}: saved {dest.name} ({len(data) / 1e6:.1f} MB)")
    return dest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("months", nargs="*", help="months to fetch, as YYYY-MM")
    parser.add_argument("--list", action="store_true", help="list available months")
    args = parser.parse_args(argv)

    available = list_months()
    if args.list:
        print(f"{len(available)} months: {min(available)} to {max(available)}")
        missing = [
            m
            for m in _every_month(min(available), max(available))
            if m not in available
        ]
        if missing:
            print("missing:", ", ".join(missing))
        return 0
    if not args.months:
        parser.error("give at least one month (YYYY-MM), or --list")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    unknown = [m for m in args.months if m not in available]
    if unknown:
        print(f"not published by NESO: {', '.join(unknown)}", file=sys.stderr)
        return 1
    for month in args.months:
        download(month, available[month])
    return 0


def _every_month(first: str, last: str) -> list[str]:
    y, m = map(int, first.split("-"))
    out = []
    while f"{y}-{m:02d}" <= last:
        out.append(f"{y}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


if __name__ == "__main__":
    sys.exit(main())
