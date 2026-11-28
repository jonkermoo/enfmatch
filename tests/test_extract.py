"""ENF extraction: accuracy, no time shift (D16), centre labels, masked edges."""

import numpy as np
import pytest
from scipy import signal

from enfmatch.extract import WINDOW_S, extract_enf, quadratic_peak
from enfmatch.synth import (
    best_lag,
    grid_like_curve,
    synth_hum,
    windowed_truth,
)

HALF = WINDOW_S // 2


def test_steady_tone_reads_its_frequency() -> None:
    fs = 1000
    t = np.arange(120 * fs + 1) / fs
    enf = extract_enf(np.sin(2 * np.pi * 50.0371 * t), fs)
    assert np.nanmax(np.abs(enf.freq - 50.0371)) < 1e-4  # 0.1 mHz


def test_edges_without_a_full_window_are_nan() -> None:
    fs, length = 1000, 100
    x = synth_hum(np.full(200, 50.0), 0, length, fs, np.random.default_rng(0))
    enf = extract_enf(x, fs)
    assert len(enf.freq) == length + 1  # seconds 0..100
    assert np.isnan(enf.freq[:HALF]).all() and np.isnan(enf.freq[-HALF:]).all()
    assert enf.valid[HALF : length + 1 - HALF].all()


def test_reading_is_labelled_by_window_centre() -> None:
    # A frequency step at clip second 50. A window centred before the step
    # sees mostly the low tone, after it mostly the high one, so the readings
    # cross the midpoint at the step itself only if labels are centres.
    fs = 1000
    f = np.where(np.arange(101) < 50, 49.95, 50.05)
    x = synth_hum(f, 0, 100, fs, np.random.default_rng(0), noise=0.0)
    enf = extract_enf(x, fs)
    assert enf.freq[45] < 50.0 < enf.freq[55]
    assert abs(enf.freq[50] - 50.0) < 0.03


def test_follows_a_grid_curve_with_no_lag() -> None:
    """The guard against Heaton's 5 s bias (D16): the best-fitting shift of the
    (fairly smoothed) truth must be near zero, on several random curves."""
    for seed in range(4):
        rng = np.random.default_rng(seed)
        truth = grid_like_curve(2000, rng)
        enf = extract_enf(synth_hum(truth, 300, 600, 1000, rng), 1000)
        lag = best_lag(enf.freq, truth, 300, WINDOW_S, span=3)
        assert abs(lag) <= 0.1, f"seed {seed}: extracted curve shifted by {lag:+.2f} s"
        # Against the truth as a 16 s window would see it, the error is what
        # extraction adds (~0.4 mHz). Against the raw truth it's ~3 mHz, but
        # that extra is detail no 16 s window can resolve, not an error.
        k = np.flatnonzero(enf.valid)
        err = enf.freq[k] - windowed_truth(truth, 300, len(enf.freq), WINDOW_S)[k]
        assert np.sqrt(np.mean((err - err.mean()) ** 2)) < 0.001  # 1 mHz RMS


def test_sinusoidal_frequency_swing_has_no_phase_lag() -> None:
    """A smooth 90 s swing: a symmetric window shrinks it but can't shift it."""
    t = np.arange(2000)
    truth = 50 + 0.05 * np.sin(2 * np.pi * t / 90)
    enf = extract_enf(synth_hum(truth, 300, 600, 1000, np.random.default_rng(0)), 1000)
    k = np.flatnonzero(enf.valid)
    lags = np.arange(-2, 2.001, 0.01)
    r = [np.corrcoef(enf.freq[k], np.interp(300 + k - d, t, truth))[0, 1] for d in lags]
    assert abs(lags[int(np.argmax(r))]) <= 0.02


def test_44100_hz_clip_matches_1000_hz_clip() -> None:
    """Resampling to the working rate must not shift or bend the curve."""
    rng = np.random.default_rng(4)
    truth = grid_like_curve(400, rng)
    a = extract_enf(synth_hum(truth, 50, 120, 1000, np.random.default_rng(5)), 1000)
    b = extract_enf(synth_hum(truth, 50, 120, 44100, np.random.default_rng(5)), 44100)
    assert np.array_equal(a.valid, b.valid)
    assert np.nanmax(np.abs(a.freq - b.freq)) < 0.002


def test_second_harmonic_reports_the_fundamental() -> None:
    rng = np.random.default_rng(6)
    truth = grid_like_curve(400, rng)
    enf = extract_enf(synth_hum(truth, 50, 120, 1000, rng), 1000, harmonic=2)
    k = np.flatnonzero(enf.valid)
    assert abs(np.median(enf.freq[k] - truth[50 + k])) < 0.002


def test_quadratic_peak_finds_a_parabolas_top() -> None:
    # Points on y = -(x - 0.3)^2 at x = -1, 0, 1: the top is at +0.3.
    y = [-((x - 0.3) ** 2) for x in (-1, 0, 1)]
    assert quadratic_peak(*map(np.array, y)) == pytest.approx(0.3)


def test_zero_phase_filter_does_not_delay() -> None:
    """A narrow causal filter delays a tone burst's envelope by seconds;
    sosfiltfilt must not (D16)."""
    from enfmatch.extract import bandpass

    fs = 1000
    t = np.arange(60 * fs) / fs
    env = np.exp(-(((t - 30) / 3) ** 2))
    y = bandpass(env * np.sin(2 * np.pi * 50 * t), fs, 49.5, 50.5)
    peak = t[np.argmax(np.abs(signal.hilbert(y)))]
    assert abs(peak - 30) < 0.05


def test_rejects_too_short_clip() -> None:
    with pytest.raises(ValueError, match="shorter"):
        extract_enf(np.zeros(10 * 1000), 1000)
