"""Grade real clips with known start times (build step 5).

Usage:
    uv run scripts/grade_clips.py                 # every clip in docs/step5-clips.csv
    uv run scripts/grade_clips.py 2026-06-17-eac  # just these names
    uv run scripts/grade_clips.py --file data/samples/x.m4a --start-uk "2026-06-17 14:40:00"

Each clip is listed in docs/step5-clips.csv with the start time asked for in
the download form, in UK local time (GMT in winter, BST = UTC+1 in summer).
That is converted to UTC and taken as the claimed time of the file's first
sample (D32). The audio file is data/samples/<name>.<any extension> (media is
never committed). For each clip it:
1. decodes the audio (enfmatch.audio) and extracts the ENF at the harmonic with
   the clearest hum (D26), reporting every harmonic's median peak SNR;
2. searches the clip's UTC day and its calendar month, each extended by the
   clip's length so a clip running past midnight still fits;
3. reports the error (found minus claimed, seconds), the score, the
   confidence (D27) and whether the file is as long as the section asked for.

Writes out/step5/grades.csv and, per clip, out/step5/<name>.png: the clip's
readings drawn over the reference at the claimed time.
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from enfmatch.audio import DECODE_FS, load_audio, probe
from enfmatch.extract import HARMONICS, extract_enf, to_work_rate
from enfmatch.match import search
from enfmatch.reference import load_span, uk_to_utc

ROOT = Path(__file__).resolve().parent.parent
CLIPS = ROOT / "docs" / "step5-clips.csv"
SAMPLES = ROOT / "data" / "samples"
REF = ROOT / "data" / "reference" / "uk"
OUT = ROOT / "out" / "step5"

# Step 4 (5-20 minute clips, month search): share right to +-1 s by the
# clip's median peak SNR. Pure noise scores about 8.4 dB.
STEP4_BY_PEAK = (
    "step 4, 5+ min clips: <10 dB never right, 10-14 dB ~40 %, >=18 dB always"
)


def find_file(name: str) -> Path | None:
    hits = sorted(p for p in SAMPLES.glob(f"{name}.*") if p.is_file())
    return hits[0] if hits else None


def padded(end: pd.Timestamp, pad: pd.Timedelta) -> pd.Timestamp:
    """end + pad, so a clip starting just before `end` still fits; but not
    into a month that isn't ingested (then such a clip can't be found)."""
    nxt = end + pad - pd.Timedelta(seconds=1)
    if (
        nxt.month != (end - pd.Timedelta(seconds=1)).month
        and not (REF / f"{nxt:%Y-%m}.npy").exists()
    ):
        return end
    return end + pad


def grade(name: str, path: Path, claimed: pd.Timestamp, asked_s: float | None) -> dict:
    p = probe(path)
    x = load_audio(path)
    x, fs = to_work_rate(x, DECODE_FS)
    by_h = {h: extract_enf(x, fs, harmonic=h) for h in HARMONICS}
    snr = {
        h: float(np.nanmedian(e.snr_db)) if e.valid.any() else float("nan")
        for h, e in by_h.items()
    }
    best_h = max(snr, key=lambda h: -np.inf if np.isnan(snr[h]) else snr[h])
    e = by_h[best_h]  # same choice as extract_best_harmonic (D26)
    length_s = len(x) / fs
    pad = pd.Timedelta(seconds=int(np.ceil(length_s)) + 1)
    day = claimed.normalize()
    month = day.replace(day=1)
    row = {
        "name": name,
        "file": path.name,
        "codec": p.codec,
        "rate_hz": p.sample_rate,
        "channels": p.channels,
        "length_s": round(length_s, 2),
        "asked_s": asked_s,
        "claimed_utc": claimed.isoformat(),
        "harmonic": best_h,
        **{f"peak_snr_{50 * h}hz": round(snr[h], 1) for h in HARMONICS},
        "snr_p10": round(float(np.nanpercentile(e.snr_db, 10)), 1),
        "snr_p90": round(float(np.nanpercentile(e.snr_db, 90)), 1),
        "n_valid": int(e.valid.sum()),
    }
    for label, start, end in (
        ("day", day, day + pd.Timedelta(days=1)),
        ("month", month, month + pd.DateOffset(months=1)),
    ):
        loc = search(e.freq, REF, start, padded(end, pad))
        m = loc.match
        row |= {
            f"{label}_found_utc": loc.time.isoformat(),
            f"{label}_error_s": (loc.time - claimed).total_seconds(),
            f"{label}_r": round(m.score, 4),
            f"{label}_r_wrong": round(m.wrong_score, 4),
            f"{label}_confidence": round(m.confidence, 2),
            f"{label}_confident": m.confident,
        }
    plot(name, e.freq, claimed, row)
    return row


def plot(name: str, freq: np.ndarray, claimed: pd.Timestamp, row: dict) -> None:
    n = len(freq)
    _, ref = load_span(REF, claimed, claimed + pd.Timedelta(seconds=n))
    t = np.arange(n) / 60
    fig, ax = plt.subplots(figsize=(9, 3.2), layout="constrained")
    ax.plot(t, ref, color="#888888", lw=1.2, label="NESO at the claimed time")
    off = np.nanmean(ref) - np.nanmean(freq)
    ax.plot(t, freq + off, color="#1f6fb4", lw=1, label="clip (level-matched)")
    ax.set_xlabel(f"minutes after {claimed:%Y-%m-%d %H:%M:%S} UTC")
    ax.set_ylabel("Hz")
    ax.set_title(
        f"{name}: harmonic {row['harmonic']}, "
        f"median peak SNR {row[f'peak_snr_{50 * row["harmonic"]}hz']} dB, "
        f"month error {row['month_error_s']:+.0f} s"
    )
    ax.legend(loc="best", fontsize=8)
    fig.savefig(OUT / f"{name}.png", dpi=110)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("names", nargs="*")
    ap.add_argument("--file", type=Path, help="grade one file not in the list")
    ap.add_argument("--start-uk", help="its start, UK local time (with --file)")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)

    jobs: list[tuple[str, Path | None, pd.Timestamp, float | None]] = []
    if args.file:
        if not args.start_uk:
            sys.exit("--file needs --start-uk")
        jobs.append((args.file.stem, args.file, uk_to_utc(args.start_uk), None))
    else:
        with CLIPS.open() as f:
            for r in csv.DictReader(f):
                if args.names and r["name"] not in args.names:
                    continue
                s, e = uk_to_utc(r["start_uk"]), uk_to_utc(r["end_uk"])
                asked = (e - s).total_seconds()
                jobs.append((r["name"], find_file(r["name"]), s, asked))

    rows = []
    for name, path, claimed, asked in jobs:
        if path is None:
            print(f"{name}: no file in data/samples/, skipped")
            continue
        try:
            row = grade(name, path, claimed, asked)
        except Exception as exc:  # noqa: BLE001 (one bad file shouldn't stop the rest)
            print(f"{name}: FAILED: {type(exc).__name__}: {exc}")
            continue
        rows.append(row)
        h = row["harmonic"]
        print(
            f"{name}: {row['length_s']:.0f} s ({row['asked_s']} asked), "
            f"{row['codec']} {row['rate_hz']} Hz x{row['channels']}; "
            f"peak SNR 50/100/150 Hz = {row['peak_snr_50hz']}/"
            f"{row['peak_snr_100hz']}/{row['peak_snr_150hz']} dB, used {50 * h} Hz\n"
            f"    day:   error {row['day_error_s']:+.0f} s, r {row['day_r']}, "
            f"confidence {row['day_confidence']} "
            f"({'confident' if row['day_confident'] else 'not confident'})\n"
            f"    month: error {row['month_error_s']:+.0f} s, r {row['month_r']}, "
            f"confidence {row['month_confidence']} "
            f"({'confident' if row['month_confident'] else 'not confident'})"
        )
    if rows:
        out = OUT / (
            "grades.csv" if not args.names and not args.file else "grades-partial.csv"
        )
        pd.DataFrame(rows).to_csv(out, index=False)
        print(
            f"\n{STEP4_BY_PEAK}\nwrote {out.relative_to(ROOT)} and plots in out/step5/"
        )


if __name__ == "__main__":
    main()
