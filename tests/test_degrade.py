"""Step 4 damage (D25) and harmonic choice (D26): each does what it claims.

The codec tests need ffmpeg and skip without it (CI doesn't install it).
"""

import numpy as np
import pytest
from scipy import signal

from enfmatch import degrade as dg
from enfmatch.extract import extract_best_harmonic, extract_enf
from enfmatch.match import match
from enfmatch.synth import grid_like_curve, synth_hum

FS = 16_000
needs_ffmpeg = pytest.mark.skipif(not dg.have_ffmpeg(), reason="ffmpeg not installed")


def band_power(x: np.ndarray, fs: int, lo: float, hi: float) -> float:
    """Power of x between lo and hi Hz, from a Welch power spectrum."""
    f, p = signal.welch(x, fs, nperseg=min(16 * fs, len(x)))
    sel = (f >= lo) & (f < hi)
    return float(p[sel].sum() * (f[1] - f[0]))


def test_noise_sigma_gives_the_asked_snr_in_a_1_hz_band() -> None:
    amp = 0.5
    for snr in (10.0, 0.0, -10.0):
        noise = np.random.default_rng(0).normal(
            0, dg.noise_sigma(FS, amp, snr), 300 * FS
        )
        measured = 10 * np.log10((amp**2 / 2) / band_power(noise, FS, 49.5, 50.5))
        assert measured == pytest.approx(snr, abs=0.5)


@pytest.mark.parametrize("ppm", [500.0, -500.0])
def test_fast_clock_lowers_the_hum_by_its_ppm(ppm: float) -> None:
    """A clock fast by e makes 50 Hz play back as 50 / (1 + e)."""
    x = synth_hum(
        np.full(200, 50.0), 0, 120, 1000, np.random.default_rng(0), clock_ppm=ppm
    )
    assert len(x) == 120 * 1000 + 1
    got = np.nanmedian(extract_enf(x, 1000).freq)
    assert got == pytest.approx(50.0 / (1 + ppm * 1e-6), abs=2e-4)


def test_phone_highpass_removes_50_hz_and_keeps_speech() -> None:
    sos = signal.butter(
        dg.HIGHPASS_ORDER, dg.HIGHPASS_HZ, "highpass", fs=FS, output="sos"
    )
    _, h = signal.sosfreqz(sos, worN=[50.0, 100.0, 1000.0], fs=FS)
    gain = 20 * np.log10(np.abs(h))
    assert gain[0] < -35 and -16 < gain[1] < -12 and gain[2] > -0.1


def test_soft_clip_adds_odd_harmonics() -> None:
    t = np.arange(10 * FS) / FS
    x = np.sin(2 * np.pi * 50 * t)
    before = band_power(x, FS, 149, 151)
    after = band_power(dg.soft_clip(x), FS, 149, 151)
    assert after > 1e3 * max(before, 1e-12)


def test_degrade_without_codec_returns_16_bit_steps() -> None:
    x = dg.degrade(np.sin(np.arange(FS) / 10), FS, np.random.default_rng(0), amp=1.0)
    assert np.allclose(x * 32767, np.round(x * 32767))


@needs_ffmpeg
@pytest.mark.parametrize("codec", sorted(dg.CODECS))
def test_codec_roundtrip_keeps_length_and_timing(codec: str) -> None:
    """The container must trim the codec's start-up padding, or every clip
    would come back delayed by tens of milliseconds."""
    x = np.zeros(5 * FS)
    x[FS :: FS // 2] = 1.0  # clicks every 0.5 s
    q = dg.to_int16(x)
    y = dg.codec_roundtrip(q, FS, codec)
    assert len(y) == len(x)
    n = 3 * FS
    lag = np.argmax(np.correlate(y[:n], q[:n].astype(float), "full")) - (n - 1)
    assert abs(lag) <= 2  # samples, i.e. 0.1 ms


def test_best_harmonic_picks_the_one_that_carries_the_hum() -> None:
    rng = np.random.default_rng(1)
    truth = grid_like_curve(400, rng)
    x = synth_hum(truth, 50, 120, 1000, rng, amp=0.0, amp2=0.0, amp3=0.5, noise=0.2)
    e = extract_best_harmonic(x, 1000)
    assert e.harmonic == 3
    k = np.flatnonzero(e.valid)
    assert abs(np.median(e.freq[k] - truth[50 + k])) < 0.002


def test_drift_distortion_and_highpass_still_land_within_one_second() -> None:
    rng = np.random.default_rng(2)
    ref = grid_like_curve(86_400, rng)
    start = 40_000
    hum = synth_hum(ref, start, 300, FS, rng, amp3=0.05, noise=0.0, clock_ppm=-50)
    x = dg.degrade(hum, FS, rng, amp=0.5, snr_db=10, distort=True, highpass=True)
    assert abs(match(extract_best_harmonic(x, FS).freq, ref).offset - start) <= 1


@needs_ffmpeg
def test_highpass_then_opus_needs_a_harmonic_and_still_lands() -> None:
    """High-pass plus Opus wipes out 50 Hz (step 4 finding); 100 Hz survives."""
    rng = np.random.default_rng(3)
    ref = grid_like_curve(86_400, rng)
    start = 20_000
    hum = synth_hum(ref, start, 300, FS, rng, amp3=0.05, noise=0.0)
    x = dg.degrade(hum, FS, rng, amp=0.5, snr_db=20, highpass=True, codec="opus")
    e = extract_best_harmonic(x, FS)
    assert e.harmonic > 1
    assert abs(match(e.freq, ref).offset - start) <= 1
