"""Exploratory checks on downloaded NESO frequency CSVs.

Usage:
    uv run scripts/inspect_neso.py data/reference/uk/f-2020-10.csv [...]

For each file: format (header, time zone offsets), row count vs the expected
86,400 per UTC day, duplicate and missing seconds, value range, value step
size (resolution), and the longest run of an unchanging value (a frozen logger
would show up there). Then it prints the timestamps around 01:00 on the UK
clock-change day, if the month has one.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd


def load(path: Path) -> tuple[pd.DataFrame, bool]:
    """Read one month. Returns the frame (dtm as raw text, f) and whether offsets are present."""
    df = pd.read_csv(path, dtype={"dtm": str, "f": float})
    has_offset = df["dtm"].str.contains(r"[+-]\d{4}$", regex=True).any()
    return df, bool(has_offset)


def to_utc(raw: pd.Series, has_offset: bool) -> pd.Series:
    # Older files carry "+0100"/"+0000"; newer ones carry none and are treated
    # as UTC (see the clock-change check below for why that holds).
    if has_offset:
        return pd.to_datetime(raw, format="%Y-%m-%d %H:%M:%S %z", utc=True)
    return pd.to_datetime(raw, format="%Y-%m-%d %H:%M:%S").dt.tz_localize("UTC")


def longest_constant_run(f: np.ndarray) -> int:
    changes = np.flatnonzero(np.diff(f) != 0)
    edges = np.concatenate(([-1], changes, [len(f) - 1]))
    return int(np.diff(edges).max())


def report(path: Path) -> None:
    df, has_offset = load(path)
    t = to_utc(df["dtm"], has_offset)
    f = df["f"].to_numpy()
    first, last = t.iloc[0], t.iloc[-1]
    expected = int((last - first).total_seconds()) + 1

    step = t.diff().dt.total_seconds().iloc[1:]
    gaps = step[step > 1]
    dups = int(t.duplicated().sum())
    backwards = int((step <= 0).sum())

    nonzero = np.abs(np.diff(f))
    nonzero = nonzero[nonzero > 0]

    print(f"== {path.name}")
    print(f"  header: {list(df.columns)}   offsets in timestamps: {has_offset}")
    print(f"  first row: {df['dtm'].iloc[0]!r} -> {first}")
    print(f"  last row:  {df['dtm'].iloc[-1]!r} -> {last}")
    print(
        f"  rows: {len(df):,}   seconds spanned: {expected:,}   UTC days: {expected / 86400:g}"
    )
    print(
        f"  duplicate times: {dups}   steps <= 0 s: {backwards}   gaps: {len(gaps)}"
        + (
            f" (missing {int(gaps.sum() - len(gaps)):,} s, largest {gaps.max():.0f} s)"
            if len(gaps)
            else ""
        )
    )
    print(f"  missing values: {int(df['f'].isna().sum())}")
    print(
        f"  f: min {np.nanmin(f):.3f}  max {np.nanmax(f):.3f}  mean {np.nanmean(f):.4f}  std {np.nanstd(f):.4f} Hz"
    )
    print(
        f"  outside 49.8-50.2 Hz (operational limits): {np.mean((f < 49.8) | (f > 50.2)):.4%} of seconds"
    )
    print(
        f"  smallest non-zero change: {nonzero.min():.4f} Hz   decimals seen: {df['f'].astype(str).str.split('.').str[1].str.len().max()}"
    )
    print(f"  longest run of an unchanged value: {longest_constant_run(f)} s")
    clock_change(df, t)


def clock_change(df: pd.DataFrame, t: pd.Series) -> None:
    """UK clocks change at 01:00 UTC on the last Sunday of March and of October."""
    year, month = t.iloc[0].year, t.iloc[len(t) // 2].month
    if month not in (3, 10):
        return
    last_day = pd.Timestamp(year=year, month=month, day=31)
    sunday = last_day - pd.Timedelta(days=(last_day.weekday() - 6) % 7)
    change = sunday.tz_localize("UTC") + pd.Timedelta(hours=1)
    i = int(t.searchsorted(change))
    print(f"  clock change {change:%Y-%m-%d %H:%M} UTC; raw rows around it:")
    for j in (i - 2, i - 1, i, i + 1):
        print(f"    {df['dtm'].iloc[j]}  -> {t.iloc[j]}")
    # If timestamps were UK local without an offset, this day would have
    # 23 h (March) or 25 h (October) of rows, or a hole/duplicate hour.
    day = t.dt.floor("D") == sunday.tz_localize("UTC")
    print(f"  rows on {sunday:%Y-%m-%d}: {int(day.sum()):,} (24 h = 86,400)")


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        report(Path(arg))
