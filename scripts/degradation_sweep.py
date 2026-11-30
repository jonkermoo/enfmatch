"""Step 4 suite: accuracy under realistic damage, and the false-match baseline.

Usage:
    uv run scripts/degradation_sweep.py [--per-cell 8] [--workers 14] [--quick]

For every damage condition x band SNR x clip length (D25), it builds
`--per-cell` synthetic clips from real NESO data (random months and start
times, masked seconds and all), extracts ENF at the best harmonic (D26), and
searches:
- the UTC day the clip started on ("day"),
- the clip's whole month ("month"),
- three other months the clip is *not* in ("absent"): every answer there is
  wrong, so these runs measure how high a false match scores.

Writes one row per search to out/step4/results.csv. `scripts/step4_report.py`
turns it into charts and the confidence threshold (D27).
"""

from __future__ import annotations

import argparse
import itertools
import os
import time
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from enfmatch import degrade as dg
from enfmatch.extract import extract_best_harmonic
from enfmatch.match import best_of, gate, score_and_level
from enfmatch.reference import SECONDS_PER_DAY, load_month
from enfmatch.synth import synth_hum

ROOT = Path(__file__).resolve().parent.parent
REF = ROOT / "data" / "reference" / "uk"
OUT = ROOT / "out" / "step4"
FS = 16_000  # phone-call rate; both codecs accept it
AMP, AMP2, AMP3 = 0.5, 0.15, 0.05  # hum at 50, 100, 150 Hz
N_ABSENT = 3
# Level gates tried (D38), Hz: the clip's average frequency must be within this
# of the grid's over the same seconds. 0.0025 Hz is what a 50 ppm clock error
# alone shifts it by.
LEVEL_TOLS = {"L2": 0.002, "L5": 0.005, "L10": 0.010, "L20": 0.020}

CONDITIONS = {
    "noise only": {},
    "clock drift": {"drift": True},
    "distortion": {"distort": True},
    "high-pass": {"highpass": True},
    "AAC 64k": {"codec": "aac"},
    "Opus 24k": {"codec": "opus"},
    "phone (all)": {"drift": True, "distort": True, "highpass": True, "codec": "opus"},
}
SNRS = [30, 20, 10, 0, -5, -10]
LENGTHS = [30, 60, 120, 300, 600, 1200]

_months: dict[str, np.ndarray] = {}


def months() -> dict[str, np.ndarray]:
    if not _months:
        for p in sorted(REF.glob("????-??.npy")):
            _months[p.stem] = load_month(REF, p.stem, mmap=True)
    return _months


def one_clip(task: tuple[str, int, int, int]) -> list[dict]:
    cond, snr, length, rep = task
    # crc32, not hash(): Python randomises hash() per process, which would
    # make every run (and every worker) draw different clips.
    seed = zlib.crc32(f"{cond}|{snr}|{length}|{rep}".encode())
    rng = np.random.default_rng(seed)
    ms = months()
    names = sorted(ms)
    month = names[rng.integers(len(names))]
    ref = ms[month]
    start = int(rng.integers(0, len(ref) - length - 1))
    opts = CONDITIONS[cond]
    ppm = float(rng.choice([-50.0, 50.0])) if opts.get("drift") else 0.0
    t0 = time.perf_counter()
    hum = synth_hum(
        np.asarray(ref, dtype=np.float64)[start : start + length + 2].copy(),
        0, length, FS, rng, amp=AMP, amp2=AMP2, amp3=AMP3, noise=0.0, clock_ppm=ppm,
    )  # fmt: skip
    # synth interpolates linearly, so a NaN second spoils the hum near it. A
    # real recording has real hum there, so fill masked seconds from their
    # neighbours for the *audio* only; the reference keeps its NaN.
    if np.isnan(hum).any():
        seg = np.asarray(ref, dtype=np.float64)[start : start + length + 2].copy()
        k = np.arange(len(seg))
        ok = ~np.isnan(seg)
        seg = np.interp(k, k[ok], seg[ok])
        hum = synth_hum(
            seg, 0, length, FS, rng, amp=AMP, amp2=AMP2, amp3=AMP3, noise=0.0,
            clock_ppm=ppm,
        )  # fmt: skip
    x = dg.degrade(
        hum, FS, rng, amp=AMP, snr_db=snr,
        distort=opts.get("distort", False), highpass=opts.get("highpass", False),
        codec=opts.get("codec"),
    )  # fmt: skip
    enf = extract_best_harmonic(x, FS)
    t_extract = time.perf_counter() - t0
    base = {
        "condition": cond, "snr_db": snr, "length_s": length, "rep": rep,
        "month": month, "start": start, "clock_ppm": ppm,
        "harmonic": enf.harmonic, "peak_snr_db": float(np.nanmedian(enf.snr_db)),
        "n_valid": int(enf.valid.sum()), "extract_s": t_extract,
    }  # fmt: skip
    rows = []
    d0 = start // SECONDS_PER_DAY * SECONDS_PER_DAY
    searches = [
        ("day", month, d0, ref[d0 : min(len(ref), d0 + SECONDS_PER_DAY + length + 1)]),
        ("month", month, 0, ref),
    ]
    others = [m for m in names if m != month]
    for m in rng.choice(others, N_ABSENT, replace=False):
        searches.append(("absent", str(m), 0, ms[str(m)]))
    for kind, m_name, off0, r in searches:
        t1 = time.perf_counter()
        try:
            r_all, gap = score_and_level(enf.freq, r)
            mt = best_of(r_all, base["n_valid"])
        except ValueError as e:  # e.g. nothing scorable
            rows.append({**base, "search": kind, "searched": m_name, "failed": str(e)})
            continue
        s = mt.scores[~np.isnan(mt.scores)]
        found = mt.offset + off0
        row = {
            **base, "search": kind, "searched": m_name,
            "found": found, "error_s": found - start if kind != "absent" else np.nan,
            "r_best": mt.score, "r_wrong": mt.wrong_score,
            "wrong_error_s": mt.wrong_offset + off0 - start,
            "scores_mean": float(s.mean()), "scores_std": float(s.std()),
            "n_scored": len(s), "match_s": time.perf_counter() - t1,
        }  # fmt: skip
        if kind != "absent":  # the level gap at the true start (D38)
            row["level_gap_hz"] = float(gap[start - off0])
        for name, tol in LEVEL_TOLS.items():
            g = gate(r_all, gap, tol)
            row[f"kept_{name}"] = float(np.mean(~np.isnan(g[~np.isnan(r_all)])))
            if np.isnan(g).all():
                continue
            mg = best_of(g, base["n_valid"])
            row |= {
                f"error_s_{name}": mg.offset + off0 - start if kind != "absent" else np.nan,
                f"r_best_{name}": mg.score, f"r_wrong_{name}": mg.wrong_score,
            }  # fmt: skip
        rows.append(row)
    return rows


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--per-cell", type=int, default=8)
    p.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 4))
    p.add_argument("--quick", action="store_true", help="2 clips, few cells")
    p.add_argument("--out", type=Path, default=OUT, help="output folder")
    a = p.parse_args()
    if not dg.have_ffmpeg():
        raise SystemExit("ffmpeg is needed for the codec conditions")
    conds, snrs, lengths, n = list(CONDITIONS), SNRS, LENGTHS, a.per_cell
    if a.quick:
        conds, snrs, lengths, n = ["noise only", "phone (all)"], [20, 0], [60, 300], 2
    tasks = list(itertools.product(conds, snrs, lengths, range(n)))
    # Longest first, so the pool doesn't end waiting on one 20-minute clip.
    tasks.sort(key=lambda t: -t[2])
    a.out.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    rows: list[dict] = []
    with ProcessPoolExecutor(a.workers) as ex:
        for i, r in enumerate(ex.map(one_clip, tasks, chunksize=2), 1):
            rows.extend(r)
            if i % 100 == 0:
                print(f"{i}/{len(tasks)} clips, {time.perf_counter() - t0:.0f} s")
    out = a.out / ("results-quick.csv" if a.quick else "results.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(
        f"{len(tasks)} clips, {len(rows)} searches in {time.perf_counter() - t0:.0f} s -> {out}"
    )


if __name__ == "__main__":
    main()
