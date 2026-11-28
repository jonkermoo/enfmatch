"""Drive Heaton's enf-matching (unlicensed, cloned outside this repo) as a benchmark.

This file is ours (MIT). It never copies Heaton's code: it imports his
`main.py` from his own folder and calls its functions. It must run under
Heaton's own environment (Python 3.10, numpy 1.23, scipy 1.9; decision D15),
with the working directory set to his clone, for example:

    cd ../third_party/enf-matching
    ../venvs/enf-matching-py310/bin/python ../../enfmatch/scripts/heaton_driver.py \
        gb --wav clip.wav --ref ref.npy --out result.json --scores scores.npy

Normally `scripts/heaton_gb_check.py` runs it for you. Subcommands:

- `gb`: extract the clip's ENF with Heaton's `enf_series` and slide it along a
  reference day (a .npy of one value per second) with Heaton's `search`.
- `delay`: measure how much Heaton's bandpass filter delays the hum, by
  reading the filter's phase response (see `filter_delay_s`).

Keep it Python 3.10-compatible and numpy-only (plus scipy), since it runs in
Heaton's 2022 environment, not ours.
"""

import argparse
import json
import os
import sys

import numpy as np
from scipy import signal

NOMINAL_HZ = 50.0
BAND_HZ = 0.2  # Heaton's default: keep nominal +/- 0.2 Hz (times the harmonic)
FILTER_ORDER = 10  # Heaton's default


def import_heaton():
    """Import Heaton's main.py from the current directory (his clone)."""
    if not os.path.exists("main.py"):
        sys.exit("run this from Heaton's enf-matching folder (main.py not found)")
    sys.path.insert(0, os.getcwd())
    import main as heaton  # imported late on purpose: the path is set just above

    return heaton


def filter_delay_s(fs, harmonic, at_hz):
    """Group delay (seconds) of a Butterworth bandpass built like Heaton's.

    Group delay = how long the filter holds back slow changes (here: changes in
    the hum's frequency) at a given frequency. It's minus the slope of the
    filter's phase response: -d(phase)/d(angular frequency). The design call is
    scipy's standard one (the SciPy Cookbook recipe Heaton also cites), so the
    numbers describe his filter without running his code.
    """
    nyq = fs / 2
    lo = harmonic * (NOMINAL_HZ - BAND_HZ) / nyq
    hi = harmonic * (NOMINAL_HZ + BAND_HZ) / nyq
    sos = signal.butter(FILTER_ORDER, [lo, hi], btype="band", output="sos")
    out = {}
    for hz in at_hz:
        f = np.array([hz - 1e-3, hz + 1e-3])
        _, h = signal.sosfreqz(sos, worN=f, fs=fs)
        dphase = np.unwrap(np.angle(h))
        out[str(hz)] = float(-(dphase[1] - dphase[0]) / (2 * np.pi * (f[1] - f[0])))
    return out


def run_gb(args):
    heaton = import_heaton()
    data, fs = heaton.load_wav(args.wav)
    out = heaton.enf_series(data, fs, NOMINAL_HZ, BAND_HZ, harmonic_n=args.harmonic)
    target = out["enf"]
    reference = list(np.load(args.ref, allow_pickle=False))
    ranked = heaton.search(target, reference)
    result = {
        "fs": fs,
        "harmonic": args.harmonic,
        "stft_t_first": [float(x) for x in out["stft"]["t"][:3]],
        "n_frames": len(target),
        "enf": [float(x) for x in target],
        "top": [(int(i), float(r)) for i, r in ranked[:20]],
        "n_positions": len(ranked),
    }
    # Every position's score, in position order (his list is sorted by score).
    scores = np.full(len(ranked), np.nan)
    for i, r in ranked:
        scores[i] = r
    np.save(args.scores, scores)
    with open(args.out, "w") as fh:
        json.dump(result, fh)


def run_delay(args):
    print(json.dumps(filter_delay_s(args.fs, args.harmonic, args.at)))


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gb")
    g.add_argument("--wav", required=True)
    g.add_argument("--ref", required=True)
    g.add_argument("--out", required=True)
    g.add_argument(
        "--scores", required=True, help="where to save every position's score (.npy)"
    )
    g.add_argument("--harmonic", type=int, default=1)
    g.set_defaults(func=run_gb)
    d = sub.add_parser("delay")
    d.add_argument("--fs", type=float, required=True)
    d.add_argument("--harmonic", type=int, default=1)
    d.add_argument("--at", type=float, nargs="+", required=True)
    d.set_defaults(func=run_delay)
    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
