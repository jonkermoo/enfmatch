"""D40 part 2's fresh run: dating by agreeing pieces, and the over-half-wild guard.

Usage:
    uv run scripts/agreement_sweep.py [--per-cell 10] [--quick] [--out out/agreement]
    uv run scripts/agreement_report.py out/agreement/results.csv

The second guard test (D46, part b), fixed and committed before it ran:
    uv run scripts/agreement_sweep.py --per-cell 20 --salt "D46b|" \
        --lengths 120,300,1200 --out out/guard-b
    uv run scripts/agreement_report.py out/guard-b/results.csv --guard-test

Clips are built exactly as in `degradation_sweep.py` (D25, D41), but with new
seeds (salt "D46|"): none of them was seen when the guard (D42 C) was devised
or when the dating rule (D44) was chosen. Every clip is cleaned (the command's
path, D42 B) and searched in its own month and in three months it is not in.
In each search, the whole clip is placed, and so is each 5-minute piece on
its own (as `check.place_segments` does). One row per placement, with its
confidence by the cleaned table and the share of its readings that were wild,
so the report can apply the rule with the guard off and on.

Decision rule for the guard, fixed before the run (D46):
turn it on only if, pooled over every condition and band SNR,
1. confident-and-elsewhere (more than 30 s off, own month) falls, for 5-minute
   placements (5-minute clips and pieces of 20-minute clips) and for 20-minute
   clips dated by the rule; and
2. right-and-confident (within 1 s) falls by no more than 0.5 percentage
   points for either (about one clip in 200: the run's sampling noise).
"""

from __future__ import annotations

import argparse
import itertools
import os
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from degradation_sweep import CONDITIONS, MAIN, N_ABSENT, SNRS, make_clip, months

from enfmatch import degrade as dg
from enfmatch.check import SEGMENT_S, Readings, segment_starts
from enfmatch.match import match

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "out" / "agreement"
SALT = "D46|"
LENGTHS = [300, 1200]
CONDS = [*MAIN, "partial tone"]


def one_clip(task: tuple[str, int, int, int]) -> list[dict]:
    try:
        return _one_clip(task)
    except Exception as e:  # noqa: BLE001 (record it, carry on)
        cond, snr, length, rep = task
        return [{"condition": cond, "snr_db": snr, "length_s": length, "rep": rep,
                 "search": "clip", "failed": f"{type(e).__name__}: {e}"}]  # fmt: skip


def _tone_share(tone, a: int, b: int) -> float:
    return sum(max(0, min(b, y) - max(a, x)) for x, y in tone) / (b - a)


def one_clip_salted(task: tuple[str, int, int, int, str]) -> list[dict]:
    *t, salt = task
    try:
        return _one_clip(tuple(t), salt)
    except Exception as e:  # noqa: BLE001 (record it, carry on)
        cond, snr, length, rep = t
        return [{"condition": cond, "snr_db": snr, "length_s": length, "rep": rep,
                 "search": "clip", "failed": f"{type(e).__name__}: {e}"}]  # fmt: skip


def _one_clip(task: tuple[str, int, int, int], salt: str = SALT) -> list[dict]:
    cond, snr, length, rep = task
    raw, info, tone, rng = make_clip(cond, snr, length, rep, salt=salt)
    rd = Readings.of(raw, cleanup=True)
    ms = months()
    names = sorted(ms)
    month = info["month"]
    absent = [str(m) for m in rng.choice([m for m in names if m != month],
                                         N_ABSENT, replace=False)]  # fmt: skip
    items = [("whole", 0, rd)]
    if len(rd) > SEGMENT_S:  # a 5-minute clip is its own (only) piece
        items += [
            (str(i), a, rd.piece(a, a + SEGMENT_S))
            for i, a in enumerate(segment_starts(len(rd)))
        ]
    base = {k: info[k] for k in ("condition", "snr_db", "length_s", "rep", "month",
                                 "start", "wild_share", "peak_snr_db")}  # fmt: skip
    rows = []
    for kind, m_name in [("month", month)] + [("absent", m) for m in absent]:
        ref = ms[m_name]
        for item, a, part in items:
            row = {**base, "search": kind, "searched": m_name, "item": item,
                   "offset_s": a, "n_slots": len(part),
                   "item_wild": part.wild_share,
                   "item_tone": _tone_share(tone, a, a + len(part))}  # fmt: skip
            if np.count_nonzero(~np.isnan(part.freq)) < 2:
                rows.append({**row, "failed": "under 2 readings"})
                continue
            try:
                mt = match(part.freq, ref, cleaned=True)
            except ValueError as e:
                rows.append({**row, "failed": str(e)})
                continue
            implied = mt.offset - a  # the clip's start this placement implies
            rows.append({
                **row, "implied": implied,
                "error_s": implied - info["start"] if kind == "month" else np.nan,
                "r": mt.score, "r_wrong": mt.wrong_score, "n_valid": mt.n_valid,
                "confidence": mt.confidence,
            })  # fmt: skip
    return rows


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--per-cell", type=int, default=10)
    p.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 4))
    p.add_argument("--quick", action="store_true", help="a few clips, to try it")
    p.add_argument("--out", type=Path, default=OUT)
    p.add_argument("--salt", default=SALT, help="seed salt: a new one, new clips")
    p.add_argument("--lengths", help="comma-separated clip lengths (s)")
    a = p.parse_args()
    if not dg.have_ffmpeg():
        raise SystemExit("ffmpeg is needed for the codec conditions")
    conds, snrs, n = CONDS, SNRS, a.per_cell
    if a.quick:
        conds, snrs, n = ["noise only", "partial tone"], [20], 2
    assert set(conds) <= set(CONDITIONS)
    lengths = [int(v) for v in a.lengths.split(",")] if a.lengths else LENGTHS
    tasks = [(*t, a.salt) for t in itertools.product(conds, snrs, lengths, range(n))]
    tasks.sort(key=lambda t: -t[2])
    a.out.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    rows: list[dict] = []
    with ProcessPoolExecutor(a.workers) as ex:
        for i, r in enumerate(ex.map(one_clip_salted, tasks, chunksize=2), 1):
            rows.extend(r)
            if i % 100 == 0:
                print(f"{i}/{len(tasks)} clips, {time.perf_counter() - t0:.0f} s")
    out = a.out / ("results-quick.csv" if a.quick else "results.csv")
    df = pd.DataFrame(rows)
    df.to_csv(out, index=False)
    if "failed" in df and df["failed"].notna().any():
        print(f"{df['failed'].notna().sum()} placements failed:")
        print(df.loc[df["failed"].notna(), "failed"].value_counts().to_string())
    print(f"{len(tasks)} clips, {len(rows)} placements in "
          f"{time.perf_counter() - t0:.0f} s -> {out}")  # fmt: skip


if __name__ == "__main__":
    main()
