"""Read the sound out of any audio or video file, as mono samples (D32).

Real clips arrive as .mp4, .m4a, .mp3, .wav and so on, each a *container*
(the file format) holding a *codec*'s compressed stream. ffmpeg understands
nearly all of them, so it does the decoding: it unpacks the stream, mixes the
channels down to one and resamples to the rate we ask for, then hands us raw
32-bit float samples through a pipe. Nothing is written to disk.

Why 4000 Hz: the hum and the harmonics we read (50-150 Hz) sit far below its
Nyquist limit of 2000 Hz (the highest frequency a sample rate can represent is
half of it), so ffmpeg's anti-aliasing low-pass stays well clear of them. A
20-minute clip is 4.8 M samples (38 MB as float64) instead of 58 M at 48 kHz.
Extraction then resamples to 1000 Hz itself.
"""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np

DECODE_FS = 4000  # Hz (see module docstring)
FFMPEG_TIMEOUT_S = 600  # a long video can take a while; a stall still fails


@dataclass(frozen=True)
class Probe:
    """What ffprobe says about a file's first audio stream."""

    codec: str
    sample_rate: int
    channels: int
    duration_s: float  # of the audio stream (NaN if the file doesn't say)
    start_s: float  # stream start time in the container (usually 0)


def probe(path: Path) -> Probe:
    """Describe the first audio stream; raise if there is none."""
    out = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "a:0",
            "-show_entries",
            "stream=codec_name,sample_rate,channels,duration,start_time",
            "-of",
            "json",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=60,
    )
    streams = json.loads(out.stdout).get("streams", [])
    if not streams:
        raise ValueError(f"{path}: no audio stream")
    s = streams[0]

    def num(key: str) -> float:
        try:
            return float(s[key])
        except (KeyError, ValueError):
            return float("nan")

    return Probe(
        codec=s.get("codec_name", "?"),
        sample_rate=int(num("sample_rate")),
        channels=int(s.get("channels", 0)),
        duration_s=num("duration"),
        start_s=num("start_time"),
    )


def load_audio(path: Path, fs: int = DECODE_FS) -> np.ndarray:
    """Decode the first audio stream of `path` to mono float64 at `fs` Hz.

    Sample 0 is the stream's first sample as ffmpeg presents it: codec start-up
    padding that the container records is trimmed, which is what keeps timing
    exact (measured in step 4 for AAC and Opus). Channels are averaged; video
    is ignored.
    """
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(path)
    proc = subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-loglevel",
            "error",
            "-i",
            str(path),
            "-map",
            "0:a:0",
            "-vn",
            "-ac",
            "1",
            "-ar",
            str(fs),
            "-f",
            "f32le",
            "-",
        ],
        check=True,
        capture_output=True,
        timeout=FFMPEG_TIMEOUT_S,
    )
    x = np.frombuffer(proc.stdout, dtype="<f4").astype(np.float64)
    if len(x) == 0:
        raise ValueError(f"{path}: decoded to no samples")
    return x
