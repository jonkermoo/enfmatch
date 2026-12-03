"""Realistic damage for synthetic clips: what a phone or a website does to hum.

Step 4's suite (D25) applies these in the order a real recording meets them:
hum (with clock drift, `enfmatch.synth.synth_hum`), background noise, the
microphone and preamp (distortion), the phone's high-pass filter, saving as
16-bit samples, then a lossy codec (AAC or Opus, via ffmpeg).

Two more kinds, added after the first real recordings (D40, D41), happen in
the room, before the microphone: bursts of loud non-hum sound (speech, a
cough, a knock), which make some readings jump far from the grid, and
stretches where a steady tone near 50 Hz that is *not* the grid drowns the
hum (Chester's case).
"""

from __future__ import annotations

import itertools
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np
from scipy import signal

from enfmatch.synth import grid_like_curve

HIGHPASS_HZ = 150.0  # a typical phone voice high-pass corner (D25)
HIGHPASS_ORDER = 4
FFMPEG_TIMEOUT_S = 120  # a stalled encoder fails loudly instead of hanging
# Bursts (D41): phrases of 0.3-3 s, each 10-30 dB above the hum in its band.
BURST_DUR_S = (0.3, 3.0)
BURST_LEVEL_DB = (10.0, 30.0)
# Non-grid tone (D41): 5-minute pieces taken over by a tone 6-12 dB above the
# hum, centred anywhere from 49.9 to 50.1 Hz, wandering about 10 mHz.
TONE_PIECE_S = 300
TONE_LEVEL_DB = (6.0, 12.0)
TONE_CENTRE_HZ = (49.9, 50.1)
TONE_WANDER_HZ = 0.010
CODECS = {
    # name: (file extension, ffmpeg encoder arguments)
    # ffmpeg's own AAC encoder. Its default bit-allocation search ("twoloop")
    # stalls for minutes on this ffmpeg (9.1) at 16 kHz, even on 5 s of
    # noise; "fast" is the simpler search (D25).
    "aac": (".m4a", ["-c:a", "aac", "-aac_coder", "fast", "-b:a", "64k"]),
    "opus": (".ogg", ["-c:a", "libopus", "-b:a", "24k", "-application", "voip"]),
}


def noise_sigma(fs: int, amp: float, snr_db: float, band_hz: float = 1.0) -> float:
    """White-noise standard deviation giving `snr_db` in a `band_hz` band.

    SNR here compares the hum's fundamental (power amp^2 / 2) with the noise
    inside a 1 Hz band around it, not across the whole recording. White noise
    of standard deviation s spreads its power s^2 evenly over 0 .. fs/2 Hz, so
    a 1 Hz band holds s^2 * band_hz / (fs / 2). A whole-recording SNR would
    depend on the sample rate and mostly measure noise far from 50 Hz, which
    the bandpass throws away anyway.
    """
    hum_power = amp**2 / 2
    band_noise = hum_power / 10 ** (snr_db / 10)
    return float(np.sqrt(band_noise * (fs / 2) / band_hz))


def add_noise(
    x: np.ndarray, fs: int, amp: float, snr_db: float, rng: np.random.Generator
) -> np.ndarray:
    """x plus white noise at `snr_db` in the hum's 1 Hz band (see noise_sigma)."""
    return x + rng.normal(0, noise_sigma(fs, amp, snr_db), len(x))


def add_bursts(
    x: np.ndarray,
    fs: int,
    rng: np.random.Generator,
    *,
    amp: float,
    cover: float,
    level_db: tuple[float, float] = BURST_LEVEL_DB,
    dur_s: tuple[float, float] = BURST_DUR_S,
) -> np.ndarray:
    """x plus short loud bursts of noise covering about `cover` of the time.

    Speech-like: each burst is a phrase of dur_s seconds with a smooth start
    and end, and loudness that swells and fades at a syllable rate (about
    4 per second). Only the part of a burst inside the hum's band matters to
    the reading, and noise has some everywhere, so its level is set like the
    steady noise's: dB above the hum in a 1 Hz band around 50 Hz, drawn per
    burst from level_db. While a loud burst lasts, it outweighs the hum
    inside that band, and the 16 s windows that contain it read the wrong
    frequency: a burst of wild readings, as in the real clips (D40).
    """
    n = len(x)
    y = np.array(x, dtype=np.float64, copy=True)
    total = cover * n / fs  # seconds of burst to place
    placed = 0.0
    while placed < total:
        d = float(rng.uniform(*dur_s))
        m = max(2, int(d * fs))
        if m >= n:
            m = n - 1
        i = int(rng.integers(0, n - m))
        t = np.arange(m) / fs
        rate = rng.uniform(3.0, 5.0)  # syllables per second
        env = np.hanning(m) * (0.55 + 0.45 * np.sin(2 * np.pi * rate * t))
        sigma = noise_sigma(fs, amp, -float(rng.uniform(*level_db)))
        y[i : i + m] += env * rng.normal(0, sigma, m)
        placed += d
    return y


def tone_pieces(
    length_s: int, rng: np.random.Generator, piece_s: int = TONE_PIECE_S
) -> list[tuple[int, int]]:
    """Which stretches of a clip a non-grid tone takes over (start, end in s).

    The clip is cut into pieces of piece_s (5 minutes; the last may be
    shorter). A clip of one piece is taken over whole half the time, else
    left alone. A longer clip keeps at least one piece of grid hum and loses
    at least one: 1 to n-1 of its n pieces, chosen at random (the real clips
    had 0 to 3 of 4 pieces that didn't follow the grid).
    """
    edges = list(range(0, length_s, piece_s)) + [length_s]
    pieces = list(itertools.pairwise(edges))
    if len(pieces) == 1:
        return pieces if rng.random() < 0.5 else []
    k = int(rng.integers(1, len(pieces)))
    pick = sorted(rng.choice(len(pieces), k, replace=False))
    return [pieces[j] for j in pick]


def tone_part(length_s: int, rng: np.random.Generator) -> list[tuple[int, int]]:
    """A tone stretch that starts or ends inside the clip: 20-80 % of it.

    Real stretches don't line up with the 5-minute pieces we cut, so a piece
    can be part grid, part tone; this is that piece (D41).
    """
    n = round(length_s * rng.uniform(0.2, 0.8))
    return [(0, n)] if rng.random() < 0.5 else [(length_s - n, length_s)]


def add_tone(
    x: np.ndarray,
    fs: int,
    rng: np.random.Generator,
    *,
    amp: float,
    stretches: list[tuple[float, float]],
    level_db: tuple[float, float] = TONE_LEVEL_DB,
    centre_hz: tuple[float, float] = TONE_CENTRE_HZ,
    wander_hz: float = TONE_WANDER_HZ,
    harmonics: tuple[float, ...] = (1.0, 0.3, 0.1),
) -> np.ndarray:
    """x plus, in each stretch (start, end in s), a tone near 50 Hz that
    doesn't follow the grid, louder than the hum.

    Each stretch gets its own tone: a centre drawn from centre_hz, plus a slow
    wander of its own (the same kind of random drift as the test grid curve,
    scaled to about wander_hz), so it has a shape that could fit somewhere
    in a month by luck, like a recording from another day. A perfectly steady
    tone would be easier: a flat line fits nothing. It carries harmonics in
    the hum's proportions, so picking 100 or 150 Hz doesn't escape it, and is
    level_db above the hum's fundamental. The hum is still there underneath,
    swamped. Ends fade over 0.2 s.
    """
    y = np.array(x, dtype=np.float64, copy=True)
    for a, b in stretches:
        i, j = int(a * fs), min(len(y), int(b * fs) + 1)
        if j - i < 2:
            continue
        secs = int(np.ceil((j - i) / fs)) + 2
        # grid_like_curve wanders with a spread of about 52 mHz.
        wander = (grid_like_curve(secs, rng, step=1e-9) - 50.0) * (wander_hz / 0.052)
        f = float(rng.uniform(*centre_hz)) + wander
        t = np.arange(j - i) / fs
        freq = np.interp(t, np.arange(secs), f)
        phase = 2 * np.pi * np.cumsum(freq) / fs + rng.uniform(0, 2 * np.pi)
        level = amp * 10 ** (float(rng.uniform(*level_db)) / 20)
        tone = sum(h * np.sin((k + 1) * phase) for k, h in enumerate(harmonics))
        fade = np.minimum(1.0, np.minimum(t, t[-1] - t) / 0.2)
        y[i:j] += level * fade * tone
    return y


def soft_clip(x: np.ndarray, drive: float = 3.0) -> np.ndarray:
    """An overdriven preamp: tanh squashes the loud parts smoothly.

    Squashing a sine bends its shape, and a bent periodic wave is the original
    frequency plus whole multiples of it (harmonics). drive is how hard: the
    signal is scaled so its 99.9th percentile hits `drive` before tanh.
    """
    peak = np.percentile(np.abs(x), 99.9) or 1.0
    return np.tanh(drive * x / peak) / np.tanh(drive)


def phone_highpass(
    x: np.ndarray, fs: int, cutoff: float = HIGHPASS_HZ, order: int = HIGHPASS_ORDER
) -> np.ndarray:
    """A phone's low-cut: a causal Butterworth high-pass, as a device runs it.

    Causal (forwards only), because the phone can't look ahead. It delays the
    hum by a few milliseconds at most, which is far below our 1 s resolution.
    At 150 Hz, order 4: 50 Hz loses about 38 dB, 100 Hz about 14 dB.
    """
    sos = signal.butter(order, cutoff, btype="highpass", fs=fs, output="sos")
    return signal.sosfilt(sos, x)


def to_int16(x: np.ndarray, peak: float = 0.9) -> np.ndarray:
    """Scale to `peak` of full scale and round to 16-bit, like a saved file."""
    m = np.max(np.abs(x)) or 1.0
    return np.round(x / m * peak * 32767).astype(np.int16)


def have_ffmpeg() -> bool:
    return shutil.which("ffmpeg") is not None


def codec_roundtrip(x: np.ndarray, fs: int, codec: str) -> np.ndarray:
    """Encode int16 samples with a lossy codec and decode them back (float).

    A lossy codec keeps what a listener would notice and drops the rest; a
    quiet steady tone under louder sound is exactly what it may drop. Saved
    in the usual container (.m4a for AAC, .ogg for Opus), whose header records
    the codec's start-up padding so the decoder trims it: without that the
    audio would come back delayed by 20-130 ms. Output length matches input.
    """
    if x.dtype != np.int16:
        raise TypeError("codec_roundtrip expects int16 samples (use to_int16)")
    ext, enc = CODECS[codec]
    with tempfile.TemporaryDirectory() as d:
        src, mid, out = Path(d, "in.wav"), Path(d, "mid" + ext), Path(d, "out.raw")
        _write_wav(src, x, fs)
        base = ["ffmpeg", "-nostdin", "-loglevel", "error", "-y"]
        subprocess.run(
            [*base, "-i", str(src), *enc, str(mid)],
            check=True,
            timeout=FFMPEG_TIMEOUT_S,
        )
        subprocess.run(
            [
                *base,
                "-i",
                str(mid),
                "-f",
                "s16le",
                "-ac",
                "1",
                "-ar",
                str(fs),
                str(out),
            ],
            check=True,
        )
        y = np.fromfile(out, dtype="<i2").astype(np.float64) / 32767
    if len(y) < len(x):
        y = np.pad(y, (0, len(x) - len(y)))
    return y[: len(x)]


def _write_wav(path: Path, x: np.ndarray, fs: int) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(fs)
        w.writeframes(x.astype("<i2").tobytes())


def degrade(
    hum: np.ndarray,
    fs: int,
    rng: np.random.Generator,
    *,
    amp: float,
    snr_db: float | None = None,
    distort: bool = False,
    highpass: bool = False,
    codec: str | None = None,
    tone: list[tuple[float, float]] | None = None,
    bursts: float | None = None,
) -> np.ndarray:
    """Apply the chosen damage in recording order; returns float samples.

    tone: stretches (start, end in s) taken over by a non-grid tone;
    bursts: the share of time covered by speech-like bursts. Both happen in
    the room, so they come before the noise and the recording chain.
    """
    x = hum
    if tone:
        x = add_tone(x, fs, rng, amp=amp, stretches=tone)
    if bursts:
        x = add_bursts(x, fs, rng, amp=amp, cover=bursts)
    x = x if snr_db is None else add_noise(x, fs, amp, snr_db, rng)
    if distort:
        x = soft_clip(x)
    if highpass:
        x = phone_highpass(x, fs)
    q = to_int16(x)
    if codec is None:
        return q.astype(np.float64) / 32767
    return codec_roundtrip(q, fs, codec)
