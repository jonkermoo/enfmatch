"""GB known-answer check: Heaton's enf-matching vs ours, on NESO data (steps 2-3).

Usage:
    uv run scripts/heaton_gb_check.py [--day 2020-12-22] [--lengths 300 600 1200]
        [--per-length 5] [--seed 0]

What it does:
1. Loads one UTC day of NESO's 1-second grid frequency (2020-12 CSV).
2. Picks clip start times whose stretch has no frozen seconds (D10: a run of
   15 s or more with the same value), with a 30 s margin each side.
3. Builds a synthetic clip for each: a 50 Hz hum whose frequency follows NESO
   second by second (plus a 100 Hz harmonic and white noise), sampled at
   1000 Hz, saved as a 16-bit WAV. The true start second is known.
4. Runs Heaton's extraction and matching on it, from his own folder and his
   own environment, through `scripts/heaton_driver.py` (we never copy his code).
5. Measures: match error in seconds, the score margin over the best wrong
   position, the sub-second lag of his extracted track against the truth, and
   how bad the first and last frames are.
6. Repeats one clip against a reference with the frozen seconds set to NaN
   (D10), to see how his scoring copes with missing values.
7. Runs our extraction and matching (src/enfmatch, step 3) on the same WAV
   files: against the same day with D10/D13 masks, and against the whole
   month. Lag is measured with `enfmatch.synth.best_lag`, which compares
   against the truth smoothed like a 16 s reading (the step 2 estimate rewarded
   +-0.45 s shifts; see the journal's step 3 entry).

Outputs go to out/heaton-gb/ (gitignored). Needs Heaton's clone and venv at
../third_party/ (see decisions D14 and D15).
"""

from __future__ import annotations

import argparse
import itertools
import json
import subprocess
import time
import wave
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

from enfmatch.extract import extract_enf
from enfmatch.match import Match, match
from enfmatch.reference import clean, frozen_mask, read_neso_csv
from enfmatch.synth import best_lag, synth_hum

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # after matplotlib.use(): backend must be chosen first

ROOT = Path(__file__).resolve().parent.parent
HEATON_DIR = ROOT.parent / "third_party" / "enf-matching"
HEATON_PY = (
    ROOT.parent / "third_party" / "venvs" / "enf-matching-py310" / "bin" / "python"
)
DRIVER = ROOT / "scripts" / "heaton_driver.py"
OUT = ROOT / "out" / "heaton-gb"

FS = 1000  # clip sample rate (Hz): well above 2 x 100 Hz, and keeps Heaton's STFT small
MARGIN_S = 30  # keep clips this far from any frozen second
HALF_WINDOW = (
    8  # Heaton's STFT window is 16 s, so 8 frames at each end are part-padding
)
WRONG_GAP_S = 60  # "wrong position" = more than this far from the true start


def load_month_raw(day: str) -> tuple[int, np.ndarray]:
    """Raw (unmasked) NESO values for the day's month, and the day's first index."""
    start, f = read_neso_csv(ROOT / "data" / "reference" / "uk" / f"f-{day[:7]}.csv")
    first = int((pd.Timestamp(day, tz="UTC") - start).total_seconds())
    return first, f


def pick_starts(
    mask: np.ndarray, length: int, n: int, rng: np.random.Generator
) -> list[int]:
    """n start seconds whose clip (plus margin) has no frozen seconds, spread over the day."""
    lo, hi = MARGIN_S + HALF_WINDOW, len(mask) - length - MARGIN_S - HALF_WINDOW
    bounds = np.linspace(lo, hi, n + 1).astype(int)  # one pick per slice of the day
    starts = []
    for a, b in itertools.pairwise(bounds):
        for _ in range(1000):
            s = int(rng.integers(a, b))
            if not mask[s - MARGIN_S : s + length + MARGIN_S].any():
                starts.append(s)
                break
    return starts


def synth_clip(
    f_day: np.ndarray, start: int, length: int, rng: np.random.Generator
) -> np.ndarray:
    """Hum following NESO from `start` (enfmatch.synth.synth_hum, D17), as int16."""
    x = synth_hum(f_day, start, length, FS, rng)
    return np.clip(x * 20_000, -32_768, 32_767).astype(np.int16)


def write_wav(path: Path, samples: np.ndarray) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(FS)
        w.writeframes(samples.tobytes())


def run_heaton(
    wav: Path, ref: Path, out: Path, harmonic: int = 1
) -> tuple[dict, np.ndarray]:
    """Run Heaton's extraction + search via the driver. Returns (result, score per position)."""
    scores = out.with_suffix(".scores.npy")
    cmd = [str(HEATON_PY), str(DRIVER), "gb", "--wav", str(wav), "--ref", str(ref)]
    cmd += ["--out", str(out), "--scores", str(scores), "--harmonic", str(harmonic)]
    subprocess.run(cmd, cwd=HEATON_DIR, check=True, capture_output=True, text=True)
    return json.loads(out.read_text()), np.load(scores)


def run_ours(wav: Path, ref: np.ndarray) -> tuple[np.ndarray, Match, float]:
    """Our extraction + match on the WAV Heaton gets. Returns (enf, match,
    seconds taken). Offsets are indices into `ref`."""
    with wave.open(str(wav), "rb") as w:
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    t0 = time.perf_counter()
    enf = extract_enf(x.astype(np.float64), FS).freq
    m = match(enf, ref)
    return enf, m, time.perf_counter() - t0


def lag_estimate(enf: np.ndarray, f_day: np.ndarray, start: int) -> tuple[float, float]:
    """Sub-second lag of the extracted track behind the truth, on interior frames.

    Frame k is labelled as clip time k. Try shifting the truth by d seconds
    (in 0.05 s steps) and keep the d where the shapes agree best (Pearson r).
    Returns (lag in seconds, RMS error in mHz after removing the mean offset).
    """
    k = np.arange(HALF_WINDOW, len(enf) - HALF_WINDOW)
    best = (-2.0, 0.0, 0.0)
    for d in np.arange(-10, 10.001, 0.05):
        truth = np.interp(start + k - d, np.arange(len(f_day)), f_day)
        r = np.corrcoef(enf[k], truth)[0, 1]
        if r > best[0]:
            resid = (enf[k] - truth) - np.mean(enf[k] - truth)
            best = (r, float(d), float(np.sqrt(np.mean(resid**2)) * 1000))
    return best[1], best[2]


def edge_rms(
    enf: np.ndarray, f_day: np.ndarray, start: int, lag: float
) -> tuple[float, float]:
    """RMS error (mHz) of the first/last HALF_WINDOW frames vs interior, after the lag."""
    k = np.arange(len(enf))
    truth = np.interp(start + k - lag, np.arange(len(f_day)), f_day)
    err = (enf - truth) * 1000
    err -= np.mean(err[HALF_WINDOW:-HALF_WINDOW])
    edges = np.concatenate((err[:HALF_WINDOW], err[-HALF_WINDOW:]))
    interior = err[HALF_WINDOW:-HALF_WINDOW]
    return float(np.sqrt(np.mean(edges**2))), float(np.sqrt(np.mean(interior**2)))


def best_wrong(scores: np.ndarray, true_start: int) -> tuple[int, float]:
    """Best-scoring position more than WRONG_GAP_S from the truth: the runner-up
    that a noisier clip could promote to first place."""
    wrong = scores.copy()
    wrong[max(0, true_start - WRONG_GAP_S) : true_start + WRONG_GAP_S + 1] = np.nan
    i = int(np.nanargmax(wrong))
    return i, float(wrong[i])


def plot_track(
    path: Path, enf: np.ndarray, f_day: np.ndarray, start: int, lag: float
) -> None:
    k = np.arange(len(enf))
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.plot(
        k, f_day[start : start + len(enf)], label="NESO (truth, labelled times)", lw=1.2
    )
    ax.plot(k, enf, label="Heaton's extracted track", lw=1.2)
    ax.axvspan(0, HALF_WINDOW, color="grey", alpha=0.2)
    ax.axvspan(len(enf) - 1 - HALF_WINDOW, len(enf) - 1, color="grey", alpha=0.2)
    ax.set_xlabel("seconds into clip (grey: half-window edges)")
    ax.set_ylabel("frequency (Hz)")
    ax.set_title(f"Extracted track lags the truth by {lag:.2f} s")
    ax.legend()
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--day", default="2020-12-22")
    p.add_argument("--lengths", type=int, nargs="+", default=[300, 600, 1200])
    p.add_argument("--per-length", type=int, default=5)
    p.add_argument("--seed", type=int, default=0)
    args = p.parse_args()

    for need in (HEATON_DIR / "main.py", HEATON_PY):
        if not need.exists():
            raise SystemExit(f"missing {need} (see decisions D14, D15)")
    OUT.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(args.seed)

    first, f_month = load_month_raw(args.day)
    f_day = f_month[first : first + 86_400]
    mask = frozen_mask(f_day)
    print(f"{args.day}: {mask.sum()} frozen seconds (D10)")
    month_clean, _ = clean(f_month)  # what we store and search (D10, D13)
    month_clean = month_clean.astype(np.float64)
    day_clean = month_clean[first : first + 86_400]
    ref_raw = OUT / "ref-raw.npy"
    np.save(ref_raw, f_day)
    ref_nan = OUT / "ref-masked.npy"
    np.save(ref_nan, np.where(mask, np.nan, f_day))

    rows = []
    for length in args.lengths:
        for start in pick_starts(mask, length, args.per_length, rng):
            name = f"L{length}-S{start}"
            wav = OUT / f"{name}.wav"
            write_wav(wav, synth_clip(f_day, start, length, rng))
            t0 = time.perf_counter()
            res, scores = run_heaton(wav, ref_raw, OUT / f"{name}.json")
            secs = time.perf_counter() - t0
            enf = np.array(res["enf"])
            lag, i_rms = lag_estimate(enf, f_day, start)
            e_rms, _ = edge_rms(enf, f_day, start, lag)
            top_r = res["top"][0][1]
            wrong_i, wrong_r = best_wrong(scores, start)
            pred = res["top"][0][0]
            # Ours, same WAV: against the masked day, then the whole month.
            ours, m_day, o_secs = run_ours(wav, day_clean)
            _, ow_r = best_wrong(m_day.scores, start)
            _, m_mon, mon_secs = run_ours(wav, month_clean)
            _, mw_r = best_wrong(m_mon.scores, first + start)
            ours_cols = {
                "ours_error_s": m_day.offset - start,
                "ours_r_best": round(m_day.score, 4),
                "ours_r_best_wrong": round(ow_r, 4),
                "ours_lag_s": best_lag(ours, f_day, start, 16),
                "ours_run_s": round(o_secs, 2),
                "ours_month_error_s": m_mon.offset - (first + start),
                "ours_month_r_best_wrong": round(mw_r, 4),
                "ours_month_run_s": round(mon_secs, 2),
                "heaton_lag_fair_s": best_lag(enf, f_day, start, 16),
            }
            h2 = {}
            if length == 600:  # same clip through Heaton's harmonic-2 (100 Hz) path
                r2, _ = run_heaton(wav, ref_raw, OUT / f"{name}-h2.json", harmonic=2)
                h2 = {"h2_error_s": r2["top"][0][0] - start}
            rows.append(
                {
                    "clip": name,
                    "length_s": length,
                    "true_start": start,
                    "utc": str(
                        pd.Timestamp(args.day, tz="UTC") + pd.Timedelta(seconds=start)
                    ),
                    "predicted": pred,
                    "error_s": pred - start,
                    "r_best": round(top_r, 4),
                    "r_best_wrong": round(wrong_r, 4),
                    "wrong_at": wrong_i,
                    "lag_s": round(lag, 2),
                    "interior_rms_mHz": round(i_rms, 2),
                    "edge_rms_mHz": round(e_rms, 2),
                    "n_frames": res["n_frames"],
                    "run_s": round(secs, 1),
                    **h2,
                    **ours_cols,
                }
            )
            print(rows[-1])
            if length == 600 and not (OUT / "track.png").exists():
                plot_track(OUT / "track.png", enf, f_day, start, lag)
                print(
                    f"stft t[:3] = {res['stft_t_first']} (frame k labelled k seconds)"
                )

    table = pd.DataFrame(rows)
    table.to_csv(OUT / "summary.csv", index=False)
    print(table.to_string(index=False))
    for col in ("error_s", "ours_error_s", "ours_month_error_s"):
        print(f"\n{col} by length:")
        print(
            table.groupby("length_s")[col].describe()[["count", "mean", "min", "max"]]
        )
    print("\nlags (fair estimate), Heaton:", table["heaton_lag_fair_s"].tolist())
    print("lags (fair estimate), ours:  ", table["ours_lag_s"].tolist())

    print(
        "\nharmonic-2 error_s (600 s clips):",
        table["h2_error_s"].dropna().astype(int).tolist(),
    )

    # NaN experiment: reference with the D10 frozen seconds set to NaN, and a
    # 600 s clip that ends just before the freeze, so positions right next to
    # the true one have NaN scores. Does his ranking still put the best first?
    freeze = int(np.flatnonzero(mask)[0]) if mask.any() else None
    if freeze is None:
        print("no frozen seconds on this day; NaN experiment skipped")
        return
    start = freeze - 600 - 20
    wav = OUT / f"nan-S{start}.wav"
    write_wav(wav, synth_clip(f_day, start, 600, rng))
    for label, ref in (("raw", ref_raw), ("masked", ref_nan)):
        res, scores = run_heaton(wav, ref, OUT / f"nan-S{start}-{label}.json")
        his = res["top"][0][0]
        true_best = int(np.nanargmax(scores))
        print(
            f"NaN test, {label} reference: true start {start}, his pick {his},"
            f" highest real score at {true_best} ({np.nanmax(scores):.4f}),"
            f" NaN scores: {int(np.isnan(scores).sum())},"
            f" his first 5: {[i for i, _ in res['top'][:5]]}"
        )
    m = run_ours(wav, day_clean)[1]
    print(
        f"NaN test, ours (D10/D13-masked day): pick {m.offset} (true {start}),"
        f" score {m.score:.4f}, unscored offsets {int(np.isnan(m.scores).sum())}"
    )


if __name__ == "__main__":
    main()
