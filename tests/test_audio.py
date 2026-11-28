"""Reading real files: ffmpeg decoding must not shift time or lose the hum.

The guard test is end to end: a known hum curve is written to a file in the
formats real clips come in (stereo 44.1 kHz WAV, AAC in .m4a, video in .mp4),
read back with load_audio, extracted and matched. Any delay the decode or
resample adds would show up as an offset. Skipped without ffmpeg.
"""

import subprocess
import wave
from pathlib import Path

import numpy as np
import pytest

from enfmatch.audio import DECODE_FS, load_audio, probe
from enfmatch.degrade import have_ffmpeg
from enfmatch.extract import extract_best_harmonic
from enfmatch.match import match
from enfmatch.synth import grid_like_curve, synth_hum

pytestmark = pytest.mark.skipif(not have_ffmpeg(), reason="ffmpeg not installed")

FS = 44_100
START = 3_000
LENGTH = 240


def _write_stereo_wav(path: Path, left: np.ndarray, right: np.ndarray) -> None:
    peak = max(np.abs(left).max(), np.abs(right).max())
    both = np.stack([left, right], axis=1) / peak * 0.9 * 32767
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(FS)
        w.writeframes(both.astype("<i2").tobytes())


def _ffmpeg(*args: str) -> None:
    subprocess.run(
        ["ffmpeg", "-nostdin", "-loglevel", "error", "-y", *args],
        check=True,
        timeout=120,
    )


@pytest.fixture(scope="module")
def files(tmp_path_factory: pytest.TempPathFactory) -> tuple[np.ndarray, dict]:
    rng = np.random.default_rng(7)
    ref = grid_like_curve(10_000, rng)
    left = synth_hum(ref, START, LENGTH, FS, rng, noise=0.2)
    right = synth_hum(ref, START, LENGTH, FS, rng, noise=0.2)  # same hum, new noise
    d = tmp_path_factory.mktemp("audio")
    wav = d / "clip.wav"
    _write_stereo_wav(wav, left, right)
    m4a = d / "clip.m4a"
    _ffmpeg(
        "-i", str(wav), "-c:a", "aac", "-aac_coder", "fast", "-b:a", "96k", str(m4a)
    )
    mp4 = d / "clip.mp4"
    _ffmpeg(
        "-f",
        "lavfi",
        "-i",
        f"color=c=gray:s=64x64:r=5:d={LENGTH}",
        "-i",
        str(m4a),
        "-c:v",
        "libx264",
        "-c:a",
        "copy",
        "-shortest",
        str(mp4),
    )
    return ref, {"wav": wav, "m4a": m4a, "mp4": mp4}


@pytest.mark.parametrize("kind", ["wav", "m4a", "mp4"])
def test_decoded_file_lands_on_the_true_second(kind: str, files) -> None:
    ref, paths = files
    x = load_audio(paths[kind])
    e = extract_best_harmonic(x, DECODE_FS)
    m = match(e.freq, ref)
    assert m.offset == START, f"{kind}: off by {m.offset - START} s"


def test_decode_keeps_length_and_mixes_to_mono(files) -> None:
    _, paths = files
    x = load_audio(paths["wav"])
    assert x.ndim == 1
    assert abs(len(x) - LENGTH * DECODE_FS) <= 1
    p = probe(paths["wav"])
    assert (p.channels, p.sample_rate) == (2, FS)


def test_probe_and_load_refuse_a_file_without_audio(tmp_path: Path) -> None:
    silent_video = tmp_path / "v.mp4"
    _ffmpeg(
        "-f", "lavfi", "-i", "color=c=gray:s=64x64:r=5:d=2", "-c:v", "libx264",
        str(silent_video),
    )  # fmt: skip
    with pytest.raises(ValueError, match="no audio"):
        probe(silent_video)
    with pytest.raises(subprocess.CalledProcessError):
        load_audio(silent_video)
