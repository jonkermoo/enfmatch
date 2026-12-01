"""NESO grid frequency: parse the monthly CSVs, mask bad seconds, store as `.npy`.

The stored form (decision D12) is one float32 array per UTC month at
`data/reference/<grid>/YYYY-MM.npy`. Element 0 is 00:00:00 UTC on the 1st and
element n is n seconds later, so an array position *is* a time. NaN marks a
second we don't trust: a frozen stretch (D10) or a one-second spike (D13).

Timestamp formats seen in NESO files (D7):
- 2015-2019: ``2018-10-01 01:00:00 +0100``, local time with an offset.
- 2020 onward: ``2020-10-01 00:00:00``, no offset, and the values are UTC.
- 2014: ``01/06/2014 01:00:00``, day first, no offset, probably UK local time.
  Unverified, so it is rejected rather than guessed.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

SECONDS_PER_DAY = 86_400

# D10: a run of this many identical readings (or more) is a logger fault.
FROZEN_RUN_S = 15
FROZEN_RUN_COARSE_S = 20  # 2018's 0.0025 Hz steps repeat more often by chance
COARSE_STEP_HZ = 0.002  # smallest change above this means coarse data

# D13 (provisional rule): a spike is a reading at least SPIKE_HZ from both
# neighbours, on the same side of both, while the neighbours agree to within
# SPIKE_AGREE_HZ. See decisions.md for how the agreement limit was chosen.
SPIKE_HZ = 0.020
SPIKE_AGREE_HZ = 0.010

# D13's other signature: a short hold ended by a single reading of exactly
# 50.000 Hz (a logger default value, seen 6 Mar 2020 15:46:54). Masked along
# with the hold.
DEFAULT_HZ = 50.0
DEFAULT_HOLD_S = 8

_OFFSET = r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} [+-]\d{4}$"
_UTC = r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$"
_DAY_FIRST = r"^\d{2}/\d{2}/\d{4} \d{2}:\d{2}:\d{2}$"


class ReferenceFormatError(ValueError):
    """A NESO file we can't place on the UTC second grid with confidence."""


def parse_timestamps(raw: pd.Series) -> pd.Series:
    """Convert NESO timestamp text to UTC (aware) timestamps.

    Every row must be in one known format; a mix, or the 2014 day-first form,
    raises instead of guessing (pandas' guess reads 01/06/2014 as 6 January).
    One exception: from 2026-08, NESO writes each midnight as the bare date
    ('2026-08-02', not '2026-08-02 00:00:00'). A bare date is only accepted
    in a file whose other rows are in the no-offset UTC form, and then means
    00:00:00 of that day.
    """
    date_only = raw.str.fullmatch(r"^\d{4}-\d{2}-\d{2}$")
    if date_only.any() and raw[~date_only].str.fullmatch(_UTC).all():
        raw = raw.where(~date_only, raw + " 00:00:00")
    if raw.str.fullmatch(_OFFSET).all():
        return pd.to_datetime(raw, format="%Y-%m-%d %H:%M:%S %z", utc=True)
    if raw.str.fullmatch(_UTC).all():
        return pd.to_datetime(raw, format="%Y-%m-%d %H:%M:%S").dt.tz_localize("UTC")
    if raw.str.fullmatch(_DAY_FIRST).any():
        raise ReferenceFormatError(
            "day-first timestamps with no offset (the 2014 format): probably UK"
            " local time, unverified (D7), so not ingested"
        )
    bad = raw[~(raw.str.fullmatch(_OFFSET) | raw.str.fullmatch(_UTC))]
    raise ReferenceFormatError(
        f"unrecognised or mixed timestamp formats, e.g. {bad.iloc[0]!r}"
    )


def read_neso_csv(path: Path) -> tuple[pd.Timestamp, np.ndarray]:
    """Read one NESO monthly CSV onto the UTC second grid.

    Returns (start of the UTC month, float64 Hz per second). Fails loudly
    (D12's guard) unless the file holds exactly one value for every second of
    one UTC month: right row count, no duplicates, nothing outside the month.
    Values are placed by their timestamp, never by row order.
    """
    df = pd.read_csv(path, dtype={"dtm": str, "f": float})
    if list(df.columns) != ["dtm", "f"]:
        raise ReferenceFormatError(
            f"{path.name}: unexpected columns {list(df.columns)}"
        )
    t = parse_timestamps(df["dtm"])
    mid = t.iloc[len(t) // 2]
    start = pd.Timestamp(year=mid.year, month=mid.month, day=1, tz="UTC")
    days = start.days_in_month
    expected = days * SECONDS_PER_DAY
    if len(df) != expected:
        raise ReferenceFormatError(
            f"{path.name}: {len(df):,} rows, expected {days} days x 86,400 = {expected:,}"
        )
    idx = ((t - start) // pd.Timedelta(seconds=1)).to_numpy()
    if idx.min() < 0 or idx.max() >= expected:
        raise ReferenceFormatError(f"{path.name}: rows outside {start:%Y-%m} UTC")
    if (t.dt.microsecond != 0).any():
        raise ReferenceFormatError(f"{path.name}: timestamps not on whole seconds")
    f = np.full(expected, np.nan)
    f[idx] = df["f"].to_numpy()
    # Right count + all inside the month + a hole would mean a duplicate.
    if np.isnan(f).sum() != df["f"].isna().sum():
        raise ReferenceFormatError(f"{path.name}: duplicate or missing seconds")
    return start, f


def frozen_mask(f: np.ndarray, min_run: int | None = None) -> np.ndarray:
    """True for every second inside a run of >= min_run identical values (D10).

    min_run defaults to 15 s, or 20 s when the data moves in coarse steps
    (2018's 0.0025 Hz), where equal neighbours happen more often by chance.
    NaN never counts as part of a run (NaN != NaN).
    """
    if min_run is None:
        min_run = FROZEN_RUN_COARSE_S if _is_coarse(f) else FROZEN_RUN_S
    mask = np.zeros(len(f), dtype=bool)
    if len(f) == 0:
        return mask
    changes = np.flatnonzero(f[1:] != f[:-1]) + 1
    starts = np.concatenate(([0], changes))
    ends = np.concatenate((changes, [len(f)]))
    for s, e in zip(starts, ends, strict=True):
        if e - s >= min_run:
            mask[s:e] = True
    return mask


def _is_coarse(f: np.ndarray) -> bool:
    d = np.abs(np.diff(f))
    d = d[d > 0]  # NaN comparisons are False, so NaN drops out too
    return bool(len(d)) and float(d.min()) > COARSE_STEP_HZ


def spike_mask(
    f: np.ndarray, jump: float = SPIKE_HZ, agree: float = SPIKE_AGREE_HZ
) -> np.ndarray:
    """True for one-second spikes (D13).

    Reading i is a spike when it sits at least `jump` Hz above both neighbours
    (or below both), and the neighbours agree to within `agree` Hz: the value
    leaves and snaps straight back, which the grid's inertia doesn't allow.
    A step change (neighbours disagree) is not a spike. The first and last
    readings have one neighbour and are never flagged.
    """
    mask = np.zeros(len(f), dtype=bool)
    if len(f) < 3:
        return mask
    prev, mid, nxt = f[:-2], f[1:-1], f[2:]
    up = (mid - prev >= jump) & (mid - nxt >= jump)
    down = (prev - mid >= jump) & (nxt - mid >= jump)
    calm = np.abs(nxt - prev) <= agree
    mask[1:-1] = (up | down) & calm
    return mask


def default_after_hold_mask(
    f: np.ndarray, min_hold: int = DEFAULT_HOLD_S, jump: float = SPIKE_HZ
) -> np.ndarray:
    """True for a hold of >= min_hold identical values ended by one reading of
    exactly 50.000 Hz that jumps at least `jump` from the hold (D13). Both the
    hold and the 50.000 reading are flagged.
    """
    mask = np.zeros(len(f), dtype=bool)
    changes = np.flatnonzero(f[1:] != f[:-1]) + 1
    starts = np.concatenate(([0], changes))
    ends = np.concatenate((changes, [len(f)]))
    for s, e in zip(starts, ends, strict=True):
        if (
            e - s >= min_hold
            and e < len(f)
            and f[e] == DEFAULT_HZ
            and abs(f[e] - f[s]) >= jump
        ):
            mask[s : e + 1] = True
    return mask


@dataclass(frozen=True)
class IngestReport:
    month: str
    seconds: int
    frozen_s: int
    spike_s: int
    default_s: int
    missing_in_file_s: int
    path: Path


@dataclass(frozen=True)
class Masks:
    frozen: np.ndarray  # D10
    spikes: np.ndarray  # D13, one-second spikes
    default: np.ndarray  # D13, hold ended by a 50.000 Hz reading

    @property
    def any(self) -> np.ndarray:
        return self.frozen | self.spikes | self.default


def clean(f: np.ndarray) -> tuple[np.ndarray, Masks]:
    """Apply D10 and D13 to raw values. Returns (masked float32, the masks).

    Every mask is computed on the raw values, so one doesn't hide another.
    """
    masks = Masks(frozen_mask(f), spike_mask(f), default_after_hold_mask(f))
    out = np.where(masks.any, np.nan, f).astype(np.float32)
    return out, masks


def ingest_csv(csv: Path, out_dir: Path) -> IngestReport:
    """Read a NESO CSV, mask it, and write `<out_dir>/YYYY-MM.npy` (D12)."""
    start, f = read_neso_csv(csv)
    masked, m = clean(f)
    month = f"{start:%Y-%m}"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{month}.npy"
    np.save(path, masked)
    return IngestReport(
        month=month,
        seconds=len(f),
        frozen_s=int(m.frozen.sum()),
        spike_s=int((m.spikes & ~m.frozen).sum()),
        default_s=int((m.default & ~m.frozen & ~m.spikes).sum()),
        missing_in_file_s=int(np.isnan(f).sum()),
        path=path,
    )


def load_month(ref_dir: Path, month: str, *, mmap: bool = False) -> np.ndarray:
    """Load one ingested month (float32, NaN = masked). month is 'YYYY-MM'.

    mmap=True maps the file instead of reading it: pages load on first use,
    and processes that map the same file share one copy in memory.
    """
    f = np.load(ref_dir / f"{month}.npy", mmap_mode="r" if mmap else None)
    start = pd.Timestamp(f"{month}-01", tz="UTC")
    if f.dtype != np.float32 or len(f) != start.days_in_month * SECONDS_PER_DAY:
        raise ReferenceFormatError(f"{month}.npy: wrong dtype or length")
    return f


def months_between(start: pd.Timestamp, end: pd.Timestamp) -> list[str]:
    """'YYYY-MM' of every UTC month touched by the seconds [start, end)."""
    first = start.tz_convert("UTC").tz_localize(None).to_period("M")
    last = (end.tz_convert("UTC") - pd.Timedelta(seconds=1)).tz_localize(None)
    last = last.to_period("M")
    return [str(p) for p in pd.period_range(first, last, freq="M")]


def load_span(
    ref_dir: Path, start: pd.Timestamp, end: pd.Timestamp
) -> tuple[pd.Timestamp, np.ndarray]:
    """Reference seconds from start up to (not including) end, across months.

    Each month is its own file (D12), so a span that crosses midnight at a
    month's end is the tail of one array joined to the head of the next. Both
    are on the same UTC second grid, so joining them end to end keeps every
    position equal to a time. Returns the (whole-second, UTC) start and the
    float64 array; element n is n seconds after it. A missing month is an
    error, not a gap: a silent gap would look like "no match there".
    """
    start = pd.Timestamp(start).tz_convert("UTC").floor("s")
    end = pd.Timestamp(end).tz_convert("UTC").ceil("s")
    if end <= start:
        raise ValueError("end must be after start")
    parts = []
    for month in months_between(start, end):
        if not (ref_dir / f"{month}.npy").exists():
            raise FileNotFoundError(
                f"{month} not ingested: run `uv run scripts/download_neso.py "
                f"{month}` then `uv run scripts/ingest_neso.py "
                f"data/reference/uk/f-{month}.csv`"
            )
        parts.append(load_month(ref_dir, month, mmap=True))
    first_month = start.normalize().replace(day=1)
    a = int((start - first_month).total_seconds())
    b = a + int((end - start).total_seconds())
    joined = np.concatenate(parts)
    return start, joined[a:b].astype(np.float64)


def pad_end(ref_dir: Path, end: pd.Timestamp, pad: pd.Timedelta) -> pd.Timestamp:
    """Extend a search's end by `pad` (a clip's length), so a clip that starts
    just before `end` still fits; but not into a month that isn't ingested
    (then such a clip can't be found, and load_span would refuse the span)."""
    last = end + pad - pd.Timedelta(seconds=1)
    crosses = months_between(
        end - pd.Timedelta(seconds=1), last + pd.Timedelta(seconds=1)
    )
    if any(not (ref_dir / f"{m}.npy").exists() for m in crosses[1:]):
        return end
    return end + pad


def uk_to_utc(s: str) -> pd.Timestamp:
    """A UK wall-clock time 'YYYY-MM-DD HH:MM:SS' -> UTC.

    UK clocks show GMT (= UTC) in winter and BST (UTC+1) from the last Sunday
    of March to the last Sunday of October. Parliament's pages and download
    form show UK times. The hour repeated when clocks go back is ambiguous and
    the hour skipped when they go forward doesn't exist: both are refused.
    """
    t = pd.Timestamp(s)
    if t.tzinfo is not None:
        raise ValueError("expected a time without a zone (UK local)")
    return t.tz_localize(
        "Europe/London", ambiguous="raise", nonexistent="raise"
    ).tz_convert("UTC")
