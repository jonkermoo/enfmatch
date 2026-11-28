"""Extract the mains-hum frequency (ENF) from audio, one reading per second.

Pipeline, each step explained where it's done:
1. Resample to a working rate (1000 Hz): fewer samples, same hum.
2. Zero-phase bandpass around the hum (D16): keeps the hum, removes the rest,
   and doesn't delay it.
3. STFT: cut into 16 s Hann windows, one centred on every whole second of the
   clip that has a full window around it. Each reading is labelled by its
   window's centre. Seconds too near the ends for a full window are NaN.
4. In each window, the strongest frequency in the band, refined between FFT
   bins with quadratic interpolation on the log magnitude.

Index k of the result is the frequency at k seconds after the clip's first
sample, so it lines up with the reference by position (D12).
"""

from __future__ import annotations

from dataclasses import dataclass
from math import gcd

import numpy as np
from scipy import fft, signal

WORK_FS = 1000  # Hz. Above 2 x 100 Hz (Nyquist) with room for harmonics 1-4
WINDOW_S = 16  # STFT window length (s): bins 1/16 Hz apart before padding
HALF_BAND_HZ = 0.5  # keep nominal +- 0.5 Hz (x harmonic): GB's statutory limits
FILTER_ORDER = 4  # Butterworth order; filtfilt doubles its effect to 8
PAD_FACTOR = 4  # zero-pad each window to >= 4x its length: bins 4x closer
CHUNK_FRAMES = 64  # frames per FFT batch, to bound memory
HARMONICS = (1, 2, 3)  # 50, 100, 150 Hz: the ones phones and mains hum carry


@dataclass(frozen=True)
class Enf:
    freq: np.ndarray  # Hz at clip second k (NaN = no reading)
    harmonic: int
    window_s: int
    snr_db: np.ndarray  # peak vs the band's median bin, per reading (NaN = none)

    @property
    def valid(self) -> np.ndarray:
        return ~np.isnan(self.freq)


def to_work_rate(
    x: np.ndarray, fs: int, work_fs: int = WORK_FS
) -> tuple[np.ndarray, int]:
    """Resample down to work_fs with a polyphase filter (scipy resample_poly).

    resample_poly applies an anti-aliasing low-pass first (without it, sound
    above the new Nyquist limit would fold down into the band and fake a hum)
    and compensates the filter's delay, so it doesn't shift time. Rates at or
    below work_fs are left alone.
    """
    if fs <= work_fs:
        return x, fs
    g = gcd(work_fs, fs)
    return signal.resample_poly(x, work_fs // g, fs // g), work_fs


def bandpass(x: np.ndarray, fs: int, lo: float, hi: float) -> np.ndarray:
    """Zero-phase Butterworth bandpass (D16).

    sosfiltfilt runs the filter forwards, then backwards over the result: the
    second pass undoes the first one's delay at every frequency, so the hum's
    frequency changes come out where they went in. "sos" (second-order
    sections) splits the filter into small stages, which stays numerically
    stable for a band this narrow; the single-polynomial form doesn't.
    """
    sos = signal.butter(FILTER_ORDER, [lo, hi], btype="bandpass", fs=fs, output="sos")
    return signal.sosfiltfilt(sos, x)


def quadratic_peak(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> np.ndarray:
    """Offset (in bins, -0.5..0.5) of a parabola's top through three points.

    a, b, c are log magnitudes at bins k-1, k, k+1, with b the largest. On a
    log scale a Hann window's peak is close to a parabola, so this is more
    accurate than fitting the raw magnitudes.
    """
    den = a - 2 * b + c
    with np.errstate(divide="ignore", invalid="ignore"):
        p = 0.5 * (a - c) / den
    return np.where(den < 0, p, 0.0)


def extract_enf(
    x: np.ndarray,
    fs: int,
    *,
    nominal: float = 50.0,
    harmonic: int = 1,
    window_s: int = WINDOW_S,
    half_band: float = HALF_BAND_HZ,
) -> Enf:
    """ENF of a mono clip, one reading per clip second (see module docstring)."""
    x = np.asarray(x, dtype=np.float64)
    if x.ndim != 1:
        raise ValueError("expected mono audio (1-D array)")
    x, fs = to_work_rate(x, fs)
    centre = nominal * harmonic
    lo, hi = centre - half_band * harmonic, centre + half_band * harmonic
    if hi >= fs / 2:
        raise ValueError(f"sample rate {fs} Hz too low for {centre:g} Hz")
    if window_s % 2 or window_s <= 0:
        raise ValueError("window_s must be a positive even number of seconds")
    y = bandpass(x, fs, lo, hi)

    n_seconds = (len(y) - 1) // fs + 1  # seconds 0 .. last whole second
    freq = np.full(n_seconds, np.nan)
    snr = np.full(n_seconds, np.nan)
    half = window_s // 2
    half_n = half * fs  # samples either side of the centre sample
    # The reading for second c uses samples (c - half)*fs .. (c + half)*fs, so
    # it needs `half` seconds of audio on both sides. The first and last
    # `half` seconds get no reading (NaN) rather than a part-empty window.
    centres = np.arange(half, n_seconds)
    centres = centres[centres * fs + half_n <= len(y) - 1]
    if len(centres) == 0:
        raise ValueError(f"clip shorter than one {window_s} s window")

    n_win = 2 * half_n + 1  # odd length: the centre is one exact sample
    win = signal.windows.hann(n_win, sym=True)
    nfft = fft.next_fast_len(PAD_FACTOR * n_win, real=True)
    bin_hz = fs / nfft
    k_lo, k_hi = int(np.floor(lo / bin_hz)), int(np.ceil(hi / bin_hz))

    # frames[j] is the n_win samples starting at second j (a view, no copy);
    # the window centred on second c starts at second c - half.
    frames = np.lib.stride_tricks.sliding_window_view(y, n_win)[::fs]
    for i in range(0, len(centres), CHUNK_FRAMES):
        rows = frames[centres[i : i + CHUNK_FRAMES] - half]
        spec = np.abs(fft.rfft(rows * win, n=nfft, axis=1)[:, k_lo : k_hi + 1])
        k = np.argmax(spec, axis=1)
        inside = (k > 0) & (k < spec.shape[1] - 1)  # peak on the band edge: no reading
        kk = np.clip(k, 1, spec.shape[1] - 2)
        r = np.arange(len(k))
        with np.errstate(divide="ignore"):
            lg = np.log(spec[r[:, None], kk[:, None] + np.array([-1, 0, 1])])
        p = quadratic_peak(lg[:, 0], lg[:, 1], lg[:, 2])
        f = (k_lo + kk + p) * bin_hz / harmonic
        good = inside & (spec.max(axis=1) > 0)
        freq[centres[i : i + CHUNK_FRAMES]] = np.where(good, f, np.nan)
        # How far the peak stands above a typical bin of the band: a hum
        # stands well clear, pure noise only a few dB.
        with np.errstate(divide="ignore", invalid="ignore"):
            ratio = spec[r, k] / np.median(spec, axis=1)
        snr[centres[i : i + CHUNK_FRAMES]] = np.where(
            good, 20 * np.log10(ratio), np.nan
        )
    return Enf(freq=freq, harmonic=harmonic, window_s=window_s, snr_db=snr)


def extract_best_harmonic(
    x: np.ndarray,
    fs: int,
    *,
    nominal: float = 50.0,
    harmonics: tuple[int, ...] = HARMONICS,
    window_s: int = WINDOW_S,
) -> Enf:
    """Extract at each harmonic and keep the one whose hum stands out most.

    Phones and some codecs filter out low frequencies, which can remove the
    50 Hz hum while its 100 or 150 Hz multiples survive. Each harmonic moves
    exactly h times as much as the fundamental, and every Enf reports the
    fundamental, so any of them gives the same curve. The choice is the
    highest median peak SNR over the readings (D26).
    """
    x = np.asarray(x, dtype=np.float64)
    x, fs = to_work_rate(x, fs)  # once, not per harmonic
    best: Enf | None = None
    best_snr = -np.inf
    for h in harmonics:
        if nominal * h + HALF_BAND_HZ * h >= fs / 2:
            continue
        e = extract_enf(x, fs, nominal=nominal, harmonic=h, window_s=window_s)
        s = float(np.nanmedian(e.snr_db)) if e.valid.any() else -np.inf
        if s > best_snr:
            best, best_snr = e, s
    if best is None:
        raise ValueError("no harmonic fits below the Nyquist limit")
    return best
