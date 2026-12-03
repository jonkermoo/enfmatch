"""Damage seen in real recordings (D40, D41) and the cleanup that answers it.

Bursts of loud non-hum sound make some readings wild; a non-grid tone takes
over whole 5-minute pieces; the cleanup drops readings far from the median of
the 31 s around them. All on made-up grid curves, so no NESO files needed.
"""

import numpy as np
import pytest

from enfmatch import degrade as dg
from enfmatch.extract import (
    CLEAN_MAX_DEV_HZ,
    CLEAN_WINDOW_S,
    Enf,
    clean,
    extract_best_harmonic,
    running_median,
    wild_share,
)
from enfmatch.match import score_offsets
from enfmatch.synth import grid_like_curve, synth_hum

FS = 1000  # extraction works at 1000 Hz anyway; keeps the tests fast
AMP = 0.5


def hum_clip(
    length: int, seed: int
) -> tuple[np.ndarray, np.ndarray, np.random.Generator]:
    """A clip of `length` s following a made-up grid curve, and that curve."""
    rng = np.random.default_rng(seed)
    f = grid_like_curve(length + 2, rng)
    x = synth_hum(f, 0, length, FS, rng, amp=AMP, amp2=0.15, amp3=0.05, noise=0.0)
    return x, f, rng


def off_truth(freq: np.ndarray, truth: np.ndarray) -> np.ndarray:
    """Readings more than 20 mHz from the truth (valid readings only)."""
    ok = ~np.isnan(freq)
    return np.abs(freq[ok] - truth[: len(freq)][ok]) > 0.020


# --- the cleanup -------------------------------------------------------------


def test_cleanup_settings_are_the_ones_fixed_on_2026_12_03() -> None:
    """D40: 31 s and 20 mHz, fixed before the sweep; not to be tuned on clips."""
    assert (CLEAN_WINDOW_S, CLEAN_MAX_DEV_HZ) == (31, 0.020)


def test_cleanup_drops_wild_readings_and_keeps_the_rest() -> None:
    rng = np.random.default_rng(0)
    truth = grid_like_curve(1200, rng)
    freq = truth + rng.normal(0, 0.002, 1200)  # a good reading is a few mHz off
    wild = rng.random(1200) < 0.30
    freq[wild] += rng.choice([-1, 1], wild.sum()) * rng.uniform(0.05, 0.4, wild.sum())
    e = clean(Enf(freq, 1, 16, np.full(1200, 20.0)))
    assert np.isnan(e.freq[wild]).mean() > 0.99
    assert (~np.isnan(e.freq[~wild])).mean() > 0.99
    assert np.isnan(e.snr_db[wild]).mean() > 0.99  # dropped from both


def test_running_median_is_centred_on_each_reading() -> None:
    """On a steady 2 mHz/s ramp, a centred median is the reading itself. A
    window lagging by half its length would sit 30 mHz behind and drop it all."""
    ramp = 50.0 + 0.002 * np.arange(300)
    med = running_median(ramp)
    inner = slice(CLEAN_WINDOW_S, 300 - CLEAN_WINDOW_S)
    assert np.allclose(med[inner], ramp[inner], atol=1e-9)
    e = clean(Enf(ramp, 1, 16, np.zeros(300)))
    assert np.isnan(e.freq).mean() < 0.02


def test_running_median_skips_missing_readings() -> None:
    f = np.full(100, 50.0)
    f[::3] = np.nan
    med = running_median(f)
    assert np.allclose(med, 50.0)


def test_cleanup_is_off_by_default() -> None:
    x, _, rng = hum_clip(300, 1)
    x = dg.add_bursts(x, FS, rng, amp=AMP, cover=0.15)
    raw = extract_best_harmonic(x, FS)
    assert wild_share(raw) > 0.05  # there is something to drop
    again = extract_best_harmonic(x, FS)
    assert np.array_equal(raw.freq, again.freq, equal_nan=True)
    cleaned = extract_best_harmonic(x, FS, cleanup=True)
    assert cleaned.valid.sum() < raw.valid.sum()


# --- bursts ------------------------------------------------------------------


def test_bursts_make_wild_readings_like_the_real_clips() -> None:
    """Real clips had 11-48 % wild readings, tens to hundreds of mHz off."""
    x, f, rng = hum_clip(600, 2)
    clean_read = extract_best_harmonic(x, FS)
    assert off_truth(clean_read.freq, f).mean() < 0.01
    y = dg.add_bursts(x, FS, rng, amp=AMP, cover=0.15)
    e = extract_best_harmonic(y, FS)
    bad = off_truth(e.freq, f)
    assert 0.10 < bad.mean() < 0.50
    ok = ~np.isnan(e.freq)
    err = np.abs(e.freq[ok] - f[: len(e.freq)][ok])[bad]
    assert np.median(err) > 0.05


def test_bursts_cover_about_the_asked_share_of_time() -> None:
    rng = np.random.default_rng(3)
    y = dg.add_bursts(np.zeros(600 * FS), FS, rng, amp=AMP, cover=0.2)
    touched = np.abs(y) > 0
    assert 0.15 < touched.mean() < 0.30  # phrases may overlap, ends taper to 0


def test_cleanup_rescues_a_clip_with_bursts() -> None:
    """D40's experiment in miniature: the fit at the true time improves."""
    rng = np.random.default_rng(4)
    ref = grid_like_curve(20_000, rng)
    start, length = 7_000, 300
    x = synth_hum(ref[start:], 0, length, FS, rng, amp=AMP, amp2=0.15, noise=0.0)
    x = dg.add_noise(dg.add_bursts(x, FS, rng, amp=AMP, cover=0.2), FS, AMP, 20, rng)
    raw = extract_best_harmonic(x, FS)
    r_raw = score_offsets(raw.freq, ref)
    r_clean = score_offsets(clean(raw).freq, ref)
    assert r_clean[start] > r_raw[start] + 0.2
    assert np.nanargmax(r_clean) == start


# --- non-grid tone -----------------------------------------------------------


def test_tone_takes_over_its_stretch_and_nothing_else() -> None:
    x, f, rng = hum_clip(600, 5)
    y = dg.add_tone(x, FS, rng, amp=AMP, stretches=[(300, 600)])
    e = extract_best_harmonic(y, FS)

    def r(a: int, b: int) -> float:
        k = np.arange(a, b)
        k = k[~np.isnan(e.freq[k])]
        return float(np.corrcoef(e.freq[k], f[k])[0, 1])

    assert r(20, 280) > 0.95  # before the tone: the grid
    assert r(320, 580) < 0.5  # under the tone: not the grid
    assert off_truth(e.freq[320:580], f[320:580]).mean() > 0.5


def test_tone_is_louder_than_the_hum_at_every_harmonic() -> None:
    """Otherwise the harmonic picker (D26) would escape it at 100 Hz."""
    x, f, rng = hum_clip(300, 6)
    y = dg.add_tone(x, FS, rng, amp=AMP, stretches=[(0, 300)])
    e = extract_best_harmonic(y, FS)
    assert off_truth(e.freq, f).mean() > 0.5


@pytest.mark.parametrize("length", [600, 900, 1200])
def test_long_clips_keep_some_grid_pieces_and_lose_some(length: int) -> None:
    for seed in range(50):
        p = dg.tone_pieces(length, np.random.default_rng(seed))
        assert 1 <= len(p) < -(-length // dg.TONE_PIECE_S)
        assert all(b - a == dg.TONE_PIECE_S and a % dg.TONE_PIECE_S == 0 for a, b in p)


def test_a_five_minute_clip_is_taken_over_whole_or_not_at_all() -> None:
    got = [dg.tone_pieces(300, np.random.default_rng(s)) for s in range(200)]
    assert all(p in ([], [(0, 300)]) for p in got)
    assert 70 < sum(bool(p) for p in got) < 130


def test_partial_tone_has_its_edge_inside_the_clip() -> None:
    """Real stretches don't line up with our pieces: one end is inside."""
    for seed in range(100):
        [(a, b)] = dg.tone_part(300, np.random.default_rng(seed))
        assert (a == 0) != (b == 300)
        assert 0.2 * 300 <= b - a <= 0.8 * 300
