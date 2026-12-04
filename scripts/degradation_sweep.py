"""Step 4 suite: accuracy under realistic damage, and the false-match baseline.

Usage:
    uv run scripts/degradation_sweep.py [--per-cell 8] [--workers 14] [--quick]
        [--conditions "bursts,non-grid tone"] [--lengths 300,1200] [--no-level]

For every damage condition x band SNR x clip length (D25), it builds
`--per-cell` synthetic clips from real NESO data (random months and start
times, masked seconds and all), extracts ENF at the best harmonic (D26), and
searches:
- the UTC day the clip started on ("day"),
- the clip's whole month ("month"),
- three other months the clip is *not* in ("absent"): every answer there is
  wrong, so these runs measure how high a false match scores.

Every search is run twice: on the readings as extracted (cleanup 0) and with
wild readings dropped (cleanup 1, `extract.clean`, D40). Writes one row per
search to out/step4/results.csv. `scripts/step4_report.py` turns the
uncleaned rows into charts and the confidence threshold (D27);
`scripts/realistic_report.py` compares the two and re-measures the threshold
with the damage seen in real recordings (D41).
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
from enfmatch.extract import clean, extract_best_harmonic, wild_share
from enfmatch.match import MIN_VALID, best_of, gate, score_and_level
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
    # Seen in the first real recordings (D40, D41): bursts of loud non-hum
    # sound, and 5-minute pieces where a non-grid tone drowns the hum.
    "bursts": {"bursts": True},
    "non-grid tone": {"tone": True},
    "bursts + tone": {"bursts": True, "tone": True},
    # Not in the main run: a tone over part of the clip, its edge inside it.
    "partial tone": {"tone": "part"},
}
MAIN = [c for c in CONDITIONS if c != "partial tone"]
BURST_COVER = (0.05, 0.30)  # share of time under bursts: 10-50 % wild readings
SNRS = [30, 20, 10, 0, -5, -10]
LENGTHS = [30, 60, 120, 300, 600, 1200]

_months: dict[str, np.ndarray] = {}


def months() -> dict[str, np.ndarray]:
    if not _months:
        for p in sorted(REF.glob("????-??.npy")):
            _months[p.stem] = load_month(REF, p.stem, mmap=True)
    return _months


def one_clip(task: tuple[str, int, int, int, bool]) -> list[dict]:
    """One clip's searches; a clip that fails is a row saying why, not a crash
    that loses the whole run."""
    try:
        return _one_clip(task)
    except Exception as e:  # noqa: BLE001 (any failure: record it, carry on)
        cond, snr, length, rep, _ = task
        return [{"condition": cond, "snr_db": snr, "length_s": length, "rep": rep,
                 "search": "clip", "failed": f"{type(e).__name__}: {e}"}]  # fmt: skip


def make_clip(cond: str, snr: int, length: int, rep: int, salt: str = ""):
    """Build one damaged synthetic clip and extract its readings.

    Returns (raw Enf, clip_info, tone stretches, rng). salt "" gives the clips
    of every sweep so far; any other salt gives fresh ones (D46).
    """
    # crc32, not hash(): Python randomises hash() per process, which would
    # make every run (and every worker) draw different clips.
    seed = zlib.crc32(f"{salt}{cond}|{snr}|{length}|{rep}".encode())
    rng = np.random.default_rng(seed)
    ms = months()
    names = sorted(ms)
    month = names[rng.integers(len(names))]
    ref = ms[month]
    start = int(rng.integers(0, len(ref) - length - 1))
    # NESO's log has holes (Sep 2026: 3.1 hours). A clip there has no truth to
    # grade against, so draw again until 80 % of its seconds are logged (D10).
    while np.isnan(ref[start : start + length + 2]).mean() > 1 - MIN_VALID:
        start = int(rng.integers(0, len(ref) - length - 1))
    opts = CONDITIONS[cond]
    ppm = float(rng.choice([-50.0, 50.0])) if opts.get("drift") else 0.0
    cover = float(rng.uniform(*BURST_COVER)) if opts.get("bursts") else 0.0
    tone = (
        dg.tone_part(length, rng)
        if opts.get("tone") == "part"
        else dg.tone_pieces(length, rng)
        if opts.get("tone")
        else []
    )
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
        codec=opts.get("codec"), tone=tone, bursts=cover,
    )  # fmt: skip
    raw = extract_best_harmonic(x, FS)
    t_extract = time.perf_counter() - t0
    truth = np.asarray(ref, dtype=np.float64)[start : start + len(raw.freq)]
    with np.errstate(invalid="ignore"):
        off = np.abs(raw.freq - truth) > 0.020
    clip_info = {
        "condition": cond, "snr_db": snr, "length_s": length, "rep": rep,
        "month": month, "start": start, "clock_ppm": ppm,
        "burst_cover": cover,
        "tone_share": sum(b - a for a, b in tone) / length,
        "wild_share": wild_share(raw),
        "wild_truth": float(off[raw.valid].mean()) if raw.valid.any() else np.nan,
        "harmonic": raw.harmonic, "peak_snr_db": float(np.nanmedian(raw.snr_db)),
        "extract_s": t_extract,
    }  # fmt: skip
    return raw, clip_info, tone, rng


def _one_clip(task: tuple[str, int, int, int, bool]) -> list[dict]:
    cond, snr, length, rep, level = task
    raw, clip_info, _, rng = make_clip(cond, snr, length, rep)
    ms = months()
    names = sorted(ms)
    month = clip_info["month"]
    # The same absent months for the cleaned and uncleaned readings.
    others = [m for m in names if m != month]
    absent = [str(m) for m in rng.choice(others, N_ABSENT, replace=False)]
    rows = []
    for cleaned, enf in ((0, raw), (1, clean(raw))):
        base = {**clip_info, "cleanup": cleaned, "n_valid": int(enf.valid.sum())}
        rows += _searches(enf, base, ms, month, absent, level)
    return rows


def _searches(enf, base, ms, month, absent, level) -> list[dict]:
    """Day, month and absent searches of one ENF curve."""
    start, length, ref = base["start"], base["length_s"], ms[month]
    rows = []
    d0 = start // SECONDS_PER_DAY * SECONDS_PER_DAY
    searches = [
        ("day", month, d0, ref[d0 : min(len(ref), d0 + SECONDS_PER_DAY + length + 1)]),
        ("month", month, 0, ref),
    ]
    for m in absent:
        searches.append(("absent", m, 0, ms[m]))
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
        for name, tol in LEVEL_TOLS.items() if level else ():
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
    p.add_argument("--conditions", help="comma-separated subset of conditions")
    p.add_argument("--lengths", help="comma-separated clip lengths (s)")
    p.add_argument("--first-rep", type=int, default=0, help="first rep number")
    p.add_argument("--no-level", action="store_true", help="skip the level gates (D38)")
    a = p.parse_args()
    if not dg.have_ffmpeg():
        raise SystemExit("ffmpeg is needed for the codec conditions")
    conds, snrs, lengths, n = MAIN, SNRS, LENGTHS, a.per_cell
    if a.conditions:
        conds = [c.strip() for c in a.conditions.split(",")]
        unknown = set(conds) - set(CONDITIONS)
        if unknown:
            raise SystemExit(f"unknown conditions: {sorted(unknown)}")
    if a.lengths:
        lengths = [int(v) for v in a.lengths.split(",")]
    if a.quick:
        conds, snrs, lengths, n = ["noise only", "bursts + tone"], [20, 0], [60, 300], 2
    reps = range(a.first_rep, a.first_rep + n)
    tasks = [
        (*t, not a.no_level) for t in itertools.product(conds, snrs, lengths, reps)
    ]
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
    df = pd.DataFrame(rows)
    df.to_csv(out, index=False)
    if "failed" in df and df["failed"].notna().any():
        print(f"{df['failed'].notna().sum()} searches failed:")
        print(df.loc[df["failed"].notna(), "failed"].value_counts().to_string())
    print(
        f"{len(tasks)} clips, {len(rows)} searches in {time.perf_counter() - t0:.0f} s -> {out}"
    )


if __name__ == "__main__":
    main()
