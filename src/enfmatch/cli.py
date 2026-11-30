"""The `enfmatch` command (D34).

    enfmatch clip.m4a --month 2026-06
    enfmatch clip.m4a --date 2026-06-17
    enfmatch clip.m4a --claim "2026-06-10 14:40"        # checks the claim too
    enfmatch clip.m4a --month 2026-06 --json

It reads the file, extracts the hum, searches the window for where the hum's
frequency curve fits NESO's log, and answers three questions: when (or "no
confident match"), whether a claimed time holds up (D35), and whether the
clip's 5-minute segments agree with each other (D36).

The window must be named. D27's confidence threshold was measured for a
one-month search; a longer search gives a wrong stretch more chances to fit
by luck, so searching every month at once isn't offered until it's measured.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from enfmatch.audio import DECODE_FS, load_audio, probe
from enfmatch.check import (
    AGREE_S,
    SEGMENT_S,
    ClaimCheck,
    EditCheck,
    Span,
    check_claim,
    check_edits,
    locate,
)
from enfmatch.extract import extract_best_harmonic
from enfmatch.match import Located
from enfmatch.reference import pad_end, uk_to_utc

UK = "Europe/London"
YARDSTICK = "step 4, 5+ min clips: under 10 dB never right, 18 dB and over always"


def parse_time(s: str) -> pd.Timestamp:
    """'YYYY-MM-DD HH:MM[:SS]' as UK local time, or UTC if it ends in Z or UTC."""
    s = s.strip()
    for suffix in ("Z", "UTC"):
        if s.upper().endswith(suffix):
            return pd.Timestamp(s[: -len(suffix)].strip(), tz="UTC")
    return uk_to_utc(s)


def window(args: argparse.Namespace) -> tuple[pd.Timestamp, pd.Timestamp]:
    """The search window [start, end) in UTC, before padding."""
    if args.date:
        start = uk_to_utc(f"{args.date} 00:00:00")
        return start, uk_to_utc(
            f"{pd.Timestamp(args.date) + pd.Timedelta(days=1):%Y-%m-%d} 00:00:00"
        )
    if args.month:
        start = pd.Timestamp(f"{args.month}-01", tz="UTC")
    else:  # --claim alone: the claim's calendar month (UTC), as D27 measured
        start = args.claimed.normalize().replace(day=1)
    return start, start + pd.DateOffset(months=1)


def uk(t: pd.Timestamp) -> str:
    return f"{t:%Y-%m-%d %H:%M:%S} UTC = {t.tz_convert(UK):%H:%M:%S} UK time"


def gap(seconds: float) -> str:
    """A signed duration in words: '+7 d 0 h 0 min 0 s', '-3 s'."""
    sign = "-" if seconds < 0 else "+"
    s = round(abs(seconds))
    d, s = divmod(s, 86_400)
    h, s = divmod(s, 3_600)
    m, s = divmod(s, 60)
    parts = (
        [f"{d} d"] * bool(d)
        + [f"{h} h"] * bool(d or h)
        + [f"{m} min"] * bool(d or h or m)
    )
    return sign + " ".join([*parts, f"{s} s"])


def located_json(loc: Located) -> dict:
    m = loc.match
    return {
        "time_utc": loc.time.isoformat(),
        "r": round(m.score, 4),
        "r_best_wrong": None if np.isnan(m.wrong_score) else round(m.wrong_score, 4),
        "confidence": None if np.isnan(m.confidence) else round(m.confidence, 3),
        "confident": m.confident,
        "n_valid": m.n_valid,
    }


def report_text(
    path: Path, info, enf, span: Span, found: Located,
    claim: ClaimCheck | None, edits: EditCheck | None,
) -> str:  # fmt: skip
    m = found.match
    snr = float(np.nanmedian(enf.snr_db))
    lines = [
        f"enfmatch {path.name}",
        (
            f"  audio:   {info.duration_s:.0f} s, {info.codec} "
            f"{info.sample_rate} Hz, {info.channels} channel(s)"
        ),
        (
            f"  hum:     used {50 * enf.harmonic} Hz, median peak SNR {snr:.1f} dB "
            f"({YARDSTICK})"
        ),
        (
            f"  search:  {span.start:%Y-%m-%d %H:%M} to {span.end:%Y-%m-%d %H:%M}"
            " UTC, UK grid (NESO 1 s frequency log)"
        ),
        (
            f"  best:    {uk(found.time)}, r = {m.score:.3f}, "
            f"confidence {m.confidence:.2f} (1.00 or more is confident)"
        ),
    ]
    if m.confident:
        lines.append(f"  answer:  recorded starting {uk(found.time)}")
    else:
        lines.append(
            "  answer:  no confident match (too little hum, too short, "
            "or recorded outside the search window)"
        )
    if claim is not None:
        r = (
            "outside the search"
            if np.isnan(claim.r_at_claim)
            else f"{claim.r_at_claim:.3f}"
        )
        why = {
            "supported": f"the best match is {gap(claim.error_s)} from it",
            "contradicted": f"the clip fits {gap(claim.error_s)} from it instead",
            "inconclusive": "no confident match, so the clip can't say",
        }[claim.verdict]
        lines.append(
            f"  claim:   {uk(claim.claimed)}: {claim.verdict.upper()}: {why} "
            f"(r at the claimed time {r})"
        )
    if edits is not None:
        lines.append(edits_text(edits))
    return "\n".join(lines)


def edits_text(edits: EditCheck) -> str:
    n = len(edits.segments)
    head = (
        f"  edits:   {n} segment(s) of {SEGMENT_S // 60} min, "
        f"{edits.n_confident} confident: {edits.verdict.upper()}"
    )
    if edits.verdict == "consistent":
        return head + f" (all agree within {AGREE_S} s)"
    if edits.verdict == "cannot tell":
        return (
            head
            + " (needs two confident segments; clips under 10 min can't be checked)"
        )
    out = [head + f": audio from {len(edits.groups)} different times"]
    for g in edits.groups:
        mins = ", ".join(
            f"{s.offset_s // 60}-{(s.offset_s + SEGMENT_S) // 60}" for s in g
        )
        out.append(
            f"           minutes {mins} imply a start of {uk(g[0].implied_start)}"
        )
    return "\n".join(out)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="enfmatch",
        description="Estimate when a UK recording was made from its mains hum (ENF).",
    )
    ap.add_argument("file", type=Path, help="any audio or video file ffmpeg can read")
    ap.add_argument(
        "--grid", default="uk", choices=["uk"], help="power grid (only uk so far)"
    )
    where = ap.add_argument_group("where to search (one is needed)")
    where.add_argument("--month", help="YYYY-MM: search this calendar month (UTC)")
    where.add_argument("--date", help="YYYY-MM-DD: search this day (UK time)")
    where.add_argument(
        "--claim",
        help="'YYYY-MM-DD HH:MM[:SS]' (UK time; end with Z for UTC): check this "
        "claimed start; searches its month unless --month or --date is given",
    )
    ap.add_argument("--no-edits", action="store_true", help="skip the segment check")
    ap.add_argument("--json", action="store_true", help="print JSON instead of text")
    ap.add_argument(
        "--ref-dir",
        type=Path,
        help="folder of YYYY-MM.npy months (default: $ENFMATCH_REF_DIR, "
        "else data/reference/<grid> under the current folder)",
    )
    return ap


def main(argv: list[str] | None = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    if args.month and args.date:
        ap.error("give --month or --date, not both")
    try:
        args.claimed = parse_time(args.claim) if args.claim else None
    except ValueError as exc:
        ap.error(f"--claim: {exc}")
    if not (args.month or args.date or args.claimed is not None):
        ap.error("say where to search: --month, --date or --claim")
    ref_dir = args.ref_dir or Path(
        os.environ.get("ENFMATCH_REF_DIR", Path("data") / "reference" / args.grid)
    )
    if not ref_dir.is_dir():
        ap.error(f"no reference folder {ref_dir} (set --ref-dir or ENFMATCH_REF_DIR)")
    if not args.file.is_file():
        ap.error(f"no such file: {args.file}")

    try:
        info = probe(args.file)
        enf = extract_best_harmonic(load_audio(args.file), DECODE_FS)
        start, end = window(args)
        end = pad_end(ref_dir, end, pd.Timedelta(seconds=len(enf.freq) + 1))
        span = Span.load(ref_dir, start, end)
        found = locate(enf.freq, span)
        claim = (
            check_claim(enf.freq, span, args.claimed, found=found)
            if args.claimed is not None
            else None
        )
        edits = None if args.no_edits else check_edits(enf.freq, span)
    except (ValueError, FileNotFoundError, OSError) as exc:
        print(f"enfmatch: {exc}", file=sys.stderr)
        return 1

    if args.json:
        out = {
            "file": str(args.file),
            "harmonic_hz": 50 * enf.harmonic,
            "median_peak_snr_db": round(float(np.nanmedian(enf.snr_db)), 2),
            "search_utc": [span.start.isoformat(), span.end.isoformat()],
            "best": located_json(found),
        }
        if claim is not None:
            out["claim"] = {
                "claimed_utc": claim.claimed.isoformat(),
                "verdict": claim.verdict,
                "error_s": claim.error_s,
                "r_at_claim": None
                if np.isnan(claim.r_at_claim)
                else round(claim.r_at_claim, 4),
            }
        if edits is not None:
            out["edits"] = {
                "verdict": edits.verdict,
                "segment_s": SEGMENT_S,
                "segments": [
                    {
                        "offset_s": s.offset_s,
                        **located_json(s.found),
                        "implied_start_utc": s.implied_start.isoformat(),
                    }
                    for s in edits.segments
                ],
            }
        print(json.dumps(out, indent=2))
    else:
        print(report_text(args.file, info, enf, span, found, claim, edits))
    return 0


if __name__ == "__main__":
    sys.exit(main())
