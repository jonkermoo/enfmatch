"""The step 6 demo: one clip matched, a wrong date rejected, a splice caught.

Usage:
    uv run scripts/demo.py --synthetic     # hum we build from NESO data (runs now)
    uv run scripts/demo.py                 # the real Parliament clips (D37)
    uv run scripts/demo.py --clip 2026-06-17-commons --splice-with 2026-06-17-eac

Both modes run the same checks as the `enfmatch` command (enfmatch.check) and
draw three figures into out/step6/<mode>/ (synthetic ones are also copied to
docs/figures/step6-synthetic-*.png and committed, D37):
1. match.png:  the clip's hum curve over NESO's at the time it was found;
2. claim.png:  the score at every second of the month, with the false claim
   and the true time marked;
3. splice.png: the first 10 minutes of one clip joined to the last 10 of
   another, each segment placed on its own (D36).

Real mode never touches the audio (D31): the splice joins the two clips'
extracted ENF curves. Synthetic mode builds two 20-minute recordings from
NESO's June 2026 log at the real clips' times, damaged as a phone or a
broadcast might (noise, then AAC compression), and saves them as .m4a. Since
that audio is ours, it also splices the audio itself, and runs the installed
`enfmatch` command on the files to show the whole program working.
"""

from __future__ import annotations

import argparse
import csv
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from enfmatch.audio import DECODE_FS, load_audio
from enfmatch.check import (
    SEGMENT_S,
    Readings,
    Span,
    check_claim,
    check_edits,
    date_clip,
)
from enfmatch.degrade import add_noise, to_int16
from enfmatch.extract import extract_best_harmonic
from enfmatch.reference import load_span, pad_end, uk_to_utc
from enfmatch.synth import synth_hum

ROOT = Path(__file__).resolve().parent.parent
REF = ROOT / "data" / "reference" / "uk"
SAMPLES = ROOT / "data" / "samples"
CLIPS = ROOT / "docs" / "step5-clips.csv"
UK = "Europe/London"

SPLICE_FILTER = (
    "[0:a]atrim=0:600,asetpts=N/SR/TB[x];"
    "[1:a]atrim=600:1200,asetpts=N/SR/TB[y];[x][y]concat=n=2:v=0:a=1[o]"
)
GREY, BLUE, ORANGE, RED = "#888888", "#1f6fb4", "#d9822b", "#c0392b"


def clip_list() -> dict[str, dict]:
    with CLIPS.open() as f:
        return {r["name"]: r for r in csv.DictReader(f)}


def find_file(folder: Path, name: str) -> Path:
    hits = sorted(p for p in folder.glob(f"{name}.*") if p.is_file())
    if not hits:
        sys.exit(f"no file for {name} in {folder.relative_to(ROOT)}/")
    return hits[0]


def make_synthetic(name: str, start_uk: str, folder: Path, seed: int) -> Path:
    """20 minutes of hum following NESO from start_uk, noisy and AAC-compressed."""
    out = folder / f"{name}.m4a"
    if out.exists():
        return out
    t = uk_to_utc(start_uk)
    _, ref = load_span(REF, t, t + pd.Timedelta(seconds=1202))
    fs, amp = 8000, 0.02
    rng = np.random.default_rng(seed)
    hum = synth_hum(ref, 0, 1200, fs, rng, amp=amp, amp2=0.006, noise=0)
    # Noise, then one AAC encode. 15 dB hum-to-noise in a 1 Hz band: step 4
    # found 5+ minute clips always right from 10 dB, so this is a fair test,
    # not a flattering one.
    x = add_noise(hum, fs, amp, 15.0, rng)
    wav = folder / f"{name}.wav"
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(fs)
        w.writeframes(to_int16(x, peak=0.5).astype("<i2").tobytes())
    subprocess.run(
        ["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", str(wav),
         "-c:a", "aac", "-b:a", "64k", str(out)],
        check=True, timeout=300,
    )  # fmt: skip
    wav.unlink()
    return out


def audio_splice(a: Path, b: Path, out: Path) -> Path:
    """First 10 minutes of a, then the last 10 of b (only for our own audio)."""
    subprocess.run(
        ["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", str(a), "-i", str(b),
         "-filter_complex",
         SPLICE_FILTER,
         "-map", "[o]", "-c:a", "aac", "-b:a", "64k", str(out)],
        check=True, timeout=300,
    )  # fmt: skip
    return out


def month_span(t: pd.Timestamp, n: int) -> Span:
    start = t.normalize().replace(day=1)
    end = pad_end(REF, start + pd.DateOffset(months=1), pd.Timedelta(seconds=n + 1))
    return Span.load(REF, start, end)


def uk(t: pd.Timestamp) -> str:
    return f"{t.tz_convert(UK):%d %b %Y %H:%M:%S} UK"


def fig_match(freq, span: Span, loc, title: str, path: Path) -> None:
    k = int((loc.time - span.start).total_seconds())
    ref = span.ref[k : k + len(freq)]
    t = np.arange(len(freq)) / 60
    fig, ax = plt.subplots(figsize=(9, 3.2), layout="constrained")
    ax.plot(t, ref, color=GREY, lw=1.4, label="NESO grid log")
    ax.plot(t, freq - np.nanmean(freq) + np.nanmean(ref), color=BLUE, lw=1,
            label="hum in the clip (level-matched)")  # fmt: skip
    ax.set_xlabel(f"minutes after {uk(loc.time)}")
    ax.set_ylabel("Hz")
    ax.set_title(title, fontsize=10)
    ax.legend(fontsize=8, loc="best")
    fig.savefig(path, dpi=110)
    plt.close(fig)


def fig_claim(span: Span, c, path: Path) -> None:
    s = c.found.match.scores
    # The best score in each hour: one point per hour keeps the peak visible
    # (every second's score would be a solid grey block).
    hours = len(s) // 3600
    with np.errstate(all="ignore"):
        best = np.nanmax(s[: hours * 3600].reshape(hours, 3600), axis=1)
    fig, ax = plt.subplots(figsize=(9, 3.2), layout="constrained")
    ax.plot((np.arange(hours) + 0.5) / 24, best, color=GREY, lw=0.8,
            label="best score in each hour")  # fmt: skip
    for t, colour, label in (
        (c.claimed, RED, f"claimed: {uk(c.claimed)} (r {c.r_at_claim:.2f})"),
        (c.found.time, BLUE, f"found: {uk(c.found.time)} (r {c.found.match.score:.2f})"),
    ):  # fmt: skip
        x = (t - span.start).total_seconds() / 86_400
        r = c.r_at_claim if colour == RED else c.found.match.score
        ax.axvline(x, color=colour, lw=0.8, ls=":", zorder=1)
        ax.plot(x, r, "o", color=colour, ms=7, zorder=3, label=label)
    ax.set_xlabel(f"days after {span.start:%d %b %Y} 00:00 UTC")
    ax.set_ylabel("match score r (1 = perfect fit)")
    ax.set_title(f"Claim check: {c.verdict.upper()}", fontsize=10)
    ax.legend(fontsize=8, loc="lower right")
    fig.savefig(path, dpi=110)
    plt.close(fig)


def fig_splice(freq, span: Span, e, title: str, path: Path) -> None:
    fig, axes = plt.subplots(len(e.groups) or 1, 1, figsize=(9, 2.4 * max(1, len(e.groups))),
                             layout="constrained", sharex=True, squeeze=False)  # fmt: skip
    t = np.arange(len(freq)) / 60
    colours = [BLUE, ORANGE, RED, GREY]
    for ax, g, colour in zip(axes[:, 0], e.groups, colours, strict=False):
        k = int((g[0].implied_start - span.start).total_seconds())
        ref = span.ref[k : k + len(freq)] if k >= 0 else np.full(len(freq), np.nan)
        ax.plot(t[: len(ref)], ref, color=GREY, lw=1.4,
                label=f"NESO from {uk(g[0].implied_start)}")  # fmt: skip
        fit = np.zeros(len(freq), bool)  # level-match on this group's segments
        for seg in g:
            fit[seg.offset_s : seg.offset_s + SEGMENT_S] = True
        level = np.nanmean(ref[fit[: len(ref)]]) - np.nanmean(freq[fit])
        ax.plot(t, freq + level, color=colour, lw=1, label="hum in the clip")
        for seg in g:
            ax.axvspan(seg.offset_s / 60, (seg.offset_s + SEGMENT_S) / 60,
                       color=colour, alpha=0.12)  # fmt: skip
        ax.set_ylabel("Hz")
        ax.legend(fontsize=7, loc="upper left")
    axes[0, 0].set_title(title, fontsize=10)
    axes[-1, 0].set_xlabel(
        "minutes into the clip (shaded: segments that fit this time)"
    )
    fig.savefig(path, dpi=110)
    plt.close(fig)


def enf_of(path: Path) -> Readings:
    """The readings as the command uses them: cleaned (D42 B)."""
    e = extract_best_harmonic(load_audio(path), DECODE_FS)
    rd = Readings.of(e, cleanup=True)
    print(f"  {path.name}: hum at {50 * e.harmonic} Hz, "
          f"median peak SNR {np.nanmedian(e.snr_db):.1f} dB, "
          f"{100 * rd.wild_share:.0f} % wild")  # fmt: skip
    return rd


def run_cli(path: Path, *args: str) -> None:
    cmd = ["uv", "run", "enfmatch", str(path.relative_to(ROOT)), *args]
    print("\n$ " + " ".join(cmd[2:]))
    subprocess.run(cmd, cwd=ROOT, check=False, timeout=600)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--clip", default="2026-06-17-eac")
    ap.add_argument("--splice-with", default="2026-06-17-commons")
    ap.add_argument("--wrong", default="2026-06-10 14:40:00",
                    help="the false claim, UK time")  # fmt: skip
    args = ap.parse_args()
    sys.stdout.reconfigure(line_buffering=True)  # keep order with the command's output
    clips = clip_list()
    mode = "synthetic" if args.synthetic else "real"
    out = ROOT / "out" / "step6" / mode
    out.mkdir(parents=True, exist_ok=True)

    names = (args.clip, args.splice_with)
    if args.synthetic:
        paths = [
            make_synthetic(n, clips[n]["start_uk"], out, i) for i, n in enumerate(names)
        ]
    else:
        paths = [find_file(SAMPLES, n) for n in names]
    true = uk_to_utc(clips[args.clip]["start_uk"])
    wrong = uk_to_utc(args.wrong)
    print(f"[{mode}] {args.clip}: recorded from {uk(true)}; false claim {uk(wrong)}")
    ra, rb = enf_of(paths[0]), enf_of(paths[1])
    a, b = ra.freq, rb.freq
    span = month_span(true, max(len(a), len(b)))

    dating = date_clip(ra, span)  # the command's rule (D44)
    loc = dating.whole
    m = loc.match
    print(f"\n1. Match: found {uk(loc.time)}, {(loc.time - true).total_seconds():+.0f} s "
          f"from the asked start; r {m.score:.3f}, confidence {m.confidence:.2f} "
          f"({'confident' if loc.confident else 'NOT confident'}); dated by "
          f"{dating.basis}, {dating.backing} piece(s) agreeing")  # fmt: skip
    fig_match(a, span, loc, f"{args.clip} ({mode}): found {uk(loc.time)}, "
              f"confidence {m.confidence:.1f}", out / "match.png")  # fmt: skip

    c = check_claim(ra, span, wrong, dating=dating)
    print(f"2. Claim {uk(wrong)}: {c.verdict.upper()} "
          f"(found {c.error_s / 86_400:+.2f} days from it; r at the claim "
          f"{c.r_at_claim:.3f})")  # fmt: skip
    fig_claim(span, c, out / "claim.png")

    joined = np.concatenate([a[:600], b[600:1200]])
    wild = np.concatenate([ra.wild[:600], rb.wild[600:1200]])
    e = check_edits(Readings(joined, wild), span)
    print(f"3. Splice (ENF curves: {args.clip} minutes 0-10 + {args.splice_with} "
          f"minutes 10-20): {e.verdict.upper()}")  # fmt: skip
    for g in e.groups:
        print(
            f"     segments {[s.index for s in g]} imply a start of {uk(g[0].implied_start)}"
        )
    fig_splice(joined, span, e, f"Joined hum curves ({mode}): {e.verdict.upper()}",
               out / "splice.png")  # fmt: skip

    if args.synthetic:
        spliced = audio_splice(paths[0], paths[1], out / "spliced-audio.m4a")
        print("\nThe same checks through the installed command, on the files:")
        run_cli(paths[0], "--claim", f"{true.tz_convert(UK):%Y-%m-%d %H:%M:%S}")
        run_cli(paths[0], "--claim", args.wrong)
        run_cli(spliced, "--month", f"{true:%Y-%m}")
    if args.synthetic:  # ours and NESO's data only, so committed (D37)
        for f in ("match", "claim", "splice"):
            shutil.copy(
                out / f"{f}.png", ROOT / "docs" / "figures" / f"step6-synthetic-{f}.png"
            )
    print(f"\nfigures in {out.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()
