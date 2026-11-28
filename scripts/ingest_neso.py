"""Convert downloaded NESO CSVs to the stored form: data/reference/uk/YYYY-MM.npy.

Usage:
    uv run scripts/ingest_neso.py data/reference/uk/f-2020-12.csv [...]
    uv run scripts/ingest_neso.py --all     # every f-*.csv in data/reference/uk

Each month is placed on the UTC second grid (D7, D12), then frozen stretches
(D10) and one-second spikes (D13) are set to NaN. Prints how many seconds each
rule masked. A file that can't be placed with confidence (wrong row count,
duplicates, the unverified 2014 format) is reported and skipped, never guessed.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from enfmatch.reference import ReferenceFormatError, ingest_csv

ROOT = Path(__file__).resolve().parent.parent
REF = ROOT / "data" / "reference" / "uk"


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("csv", nargs="*", type=Path)
    p.add_argument("--all", action="store_true")
    args = p.parse_args()
    files = sorted(REF.glob("f-*.csv")) if args.all else args.csv
    if not files:
        p.error("give CSV paths or --all")
    failed = 0
    print("month    frozen  spikes  50.000-holds  masked %")
    for csv in files:
        try:
            r = ingest_csv(csv, REF)
        except ReferenceFormatError as e:
            print(f"{csv.name}: SKIPPED: {e}")
            failed += 1
            continue
        total = r.frozen_s + r.spike_s + r.default_s
        print(
            f"{r.month}  {r.frozen_s:6d}  {r.spike_s:6d}  {r.default_s:12d}"
            f"  {100 * total / r.seconds:7.3f}"
        )
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
