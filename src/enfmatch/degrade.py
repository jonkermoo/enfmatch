"""Realistic damage for synthetic clips: what a phone or a website does to hum.

Step 4's suite (D25) applies these in the order a real recording meets them:
hum (with clock drift, `enfmatch.synth.synth_hum`), background noise, the
microphone and preamp (distortion), the phone's high-pass filter, saving as
16-bit samples, then a lossy codec (AAC or Opus, via ffmpeg).
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np
from scipy import signal

HIGHPASS_HZ = 150.0  # a typical phone voice high-pass corner (D25)
HIGHPASS_ORDER = 4
FFMPEG_TIMEOUT_S = 120  # a stalled encoder fails loudly instead of hanging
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
) -> np.ndarray:
    """Apply the chosen damage in recording order; returns float samples."""
    x = hum if snr_db is None else add_noise(hum, fs, amp, snr_db, rng)
    if distort:
        x = soft_clip(x)
    if highpass:
        x = phone_highpass(x, fs)
    q = to_int16(x)
    if codec is None:
        return q.astype(np.float64) / 32767
    return codec_roundtrip(q, fs, codec)
