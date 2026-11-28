"""Synthetic hum whose frequency follows a known curve: the known-answer input.

Used by the tests and by `scripts/heaton_gb_check.py`. Step 4 adds realistic
damage (clock drift, compression, phone high-pass); this is the clean case.
"""

from __future__ import annotations

import numpy as np
from scipy import signal


def synth_hum(
    f_ref: np.ndarray,
    start: int,
    length: int,
    fs: int,
    rng: np.random.Generator,
    *,
    amp: float = 0.5,
    amp2: float = 0.15,
    amp3: float = 0.0,
    noise: float = 0.2,
    clock_ppm: float = 0.0,
) -> np.ndarray:
    """Hum following f_ref (Hz per second) from second `start` for `length` s.

    Sample 0 is at exactly second `start`. f_ref's value for second n is taken
    as the frequency at instant n, joined by straight lines in between (D17).
    Phase is the running total of frequency x time, and the hum is sin(phase),
    so its frequency at each moment is the interpolated curve. Adds second and
    third harmonics (amp2, amp3) and white noise (noise, standard deviation).
    Returns float64 with length * fs + 1 samples.

    clock_ppm models a recorder whose clock runs fast by that many parts per
    million (negative = slow): it really samples at fs * (1 + ppm/1e6) but the
    file says fs. Sample n is then taken at real time n / (fs * (1 + ppm/1e6)),
    so on playback the clip is slightly short and its hum slightly low.
    """
    n = length * fs + 1
    true_fs = fs * (1 + clock_ppm * 1e-6)
    t = np.arange(n) / true_fs  # real seconds since clip start
    freq = np.interp(start + t, np.arange(len(f_ref)), f_ref)
    phase = 2 * np.pi * np.cumsum(freq) / true_fs
    hum = amp * np.sin(phase) + amp2 * np.sin(2 * phase) + amp3 * np.sin(3 * phase)
    return hum + rng.normal(0, noise, n) if noise else hum


def grid_like_curve(
    n: int, rng: np.random.Generator, *, step: float = 0.001
) -> np.ndarray:
    """A made-up 1-second frequency curve that moves like GB's grid.

    For tests that must run without NESO files. A slow random wander pulled
    back towards 50 Hz (an Ornstein-Uhlenbeck process: each second takes a
    small random step plus a small pull to the mean), rounded to `step` Hz like
    NESO. Typical spread about +-0.05 Hz, changes of a few mHz per second.
    """
    x = np.empty(n)
    x[0] = 0.0
    kicks = rng.normal(0, 0.004, n)
    for i in range(1, n):
        x[i] = 0.997 * x[i - 1] + kicks[i]
    return np.round((50.0 + x) / step) * step


def windowed_truth(
    f_ref: np.ndarray,
    start: int,
    n: int,
    window_s: int,
    shift: float = 0.0,
    sub: int = 20,
) -> np.ndarray:
    """What an ideal reading with a window_s Hann window would see at each
    clip second 0..n-1, if the truth were shifted later by `shift` seconds.

    Used to measure lag fairly. Comparing a smoothed extracted curve with the
    raw truth shifted by a fraction of a second rewards the shift itself:
    linear interpolation between seconds also smooths, so +-0.45 s "fits"
    slightly better whichever way. Smoothing the truth the same way first
    removes that bias. Weights are Hann squared (a reading is roughly
    power-weighted); f_ref is sampled on a 1/sub s grid.
    """
    t = np.arange(-window_s, n + window_s, 1 / sub)
    f = np.interp(start + t - shift, np.arange(len(f_ref)), f_ref)
    w = signal.windows.hann(window_s * sub + 1) ** 2
    smooth = np.convolve(f, w / w.sum(), mode="same")
    return np.interp(np.arange(n), t, smooth)


def best_lag(
    enf: np.ndarray, f_ref: np.ndarray, start: int, window_s: int, span: float = 8.0
) -> float:
    """Shift (s, 0.05 s steps) of the truth that best fits an extracted curve
    (Pearson r on its valid seconds). Positive = the extracted curve is late."""
    k = np.flatnonzero(~np.isnan(enf))
    lags = np.arange(-span, span + 1e-9, 0.05)
    r = [
        np.corrcoef(enf[k], windowed_truth(f_ref, start, len(enf), window_s, d)[k])[
            0, 1
        ]
        for d in lags
    ]
    return float(np.round(lags[int(np.argmax(r))], 2))
