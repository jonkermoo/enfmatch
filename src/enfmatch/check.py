"""Answering the demo's questions about a clip (build step 6).

Three questions, each answered from the clip's ENF curve and the reference:
1. **When was it recorded?** `locate`: the best match in a search window, with
   its confidence (D27). The answer is "no confident match" unless it clears
   the measured threshold.
2. **Is a claimed time right?** `check_claim` (D35): the claim is *supported*
   when the confident match lands within a few seconds of it, *contradicted*
   when the confident match lands somewhere else, and *inconclusive* when
   there is no confident match. Weak or absent hum never contradicts a claim:
   it only means the clip can't say.
3. **Has it been edited?** `check_edits` (D36): cut the curve into 5-minute
   segments and place each one on its own. In an unedited clip, segment k
   sits exactly k x 5 minutes after segment 0, so every segment implies the
   same start time. A splice joins audio from two times (or a cut removes a
   stretch), so segments after the join imply a different start.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from enfmatch.match import Located, match
from enfmatch.reference import load_span

AGREE_S = 2  # D35/D36: times within this many seconds count as the same
SEGMENT_S = 300  # D36: 5 minutes, the shortest length step 4 found reliable


@dataclass(frozen=True)
class Span:
    """A loaded search window: reference element 0 is at UTC `start`."""

    start: pd.Timestamp
    ref: np.ndarray

    @classmethod
    def load(cls, ref_dir: Path, start: pd.Timestamp, end: pd.Timestamp) -> Span:
        return cls(*load_span(ref_dir, start, end))

    @property
    def end(self) -> pd.Timestamp:
        return self.start + pd.Timedelta(seconds=len(self.ref))


def locate(freq: np.ndarray, span: Span) -> Located:
    """Best place for the whole curve in the span (see match.match)."""
    return Located(match(freq, span.ref), span.start)


@dataclass(frozen=True)
class ClaimCheck:
    verdict: str  # "supported", "contradicted" or "inconclusive"
    claimed: pd.Timestamp  # UTC
    found: Located
    r_at_claim: float  # the clip's score at the claimed time (NaN = outside span)

    @property
    def error_s(self) -> float:
        """Found minus claimed, seconds (positive: really recorded later)."""
        return (self.found.time - self.claimed).total_seconds()


def check_claim(
    freq: np.ndarray,
    span: Span,
    claimed: pd.Timestamp,
    tolerance_s: float = AGREE_S,
    found: Located | None = None,
) -> ClaimCheck:
    """Test a claimed UTC start time against the clip's best match (D35)."""
    found = found if found is not None else locate(freq, span)
    k = (claimed - span.start).total_seconds()
    scores = found.match.scores
    r = float(scores[int(k)]) if k == int(k) and 0 <= k < len(scores) else np.nan
    if not found.match.confident:
        verdict = "inconclusive"
    elif abs((found.time - claimed).total_seconds()) <= tolerance_s:
        verdict = "supported"
    else:
        verdict = "contradicted"
    return ClaimCheck(verdict, claimed, found, r)


@dataclass(frozen=True)
class Segment:
    index: int
    offset_s: int  # where the segment starts in the clip, seconds
    found: Located

    @property
    def confident(self) -> bool:
        return self.found.match.confident

    @property
    def implied_start(self) -> pd.Timestamp:
        """The clip's start time if this segment is where it should be."""
        return self.found.time - pd.Timedelta(seconds=self.offset_s)


@dataclass(frozen=True)
class EditCheck:
    verdict: str  # "consistent", "edited" or "cannot tell"
    segments: list[Segment]
    groups: list[list[Segment]]  # confident segments agreeing on one start

    @property
    def n_confident(self) -> int:
        return sum(len(g) for g in self.groups)


def segment_starts(n: int, segment_s: int = SEGMENT_S) -> list[int]:
    """Start of each whole segment in an n-second curve. A tail shorter than a
    segment is left out: it would be too short to place (step 4)."""
    return list(range(0, n - segment_s + 1, segment_s))


def check_edits(
    freq: np.ndarray,
    span: Span,
    segment_s: int = SEGMENT_S,
    tolerance_s: float = AGREE_S,
) -> EditCheck:
    """Place each segment on its own and compare the start times they imply (D36).

    Each segment is searched over the whole span, not just near the clip's
    best match: a segment from elsewhere must be free to land elsewhere.
    Confident segments are grouped by implied start (within tolerance_s);
    unconfident ones say nothing either way.
    - two or more groups: **edited** (the clip holds audio from more than one
      time, or a stretch was cut out);
    - one group of two or more: **consistent**;
    - fewer than two confident segments: **cannot tell**.
    """
    freq = np.asarray(freq, dtype=np.float64)
    segs = []
    for i, a in enumerate(segment_starts(len(freq), segment_s)):
        part = freq[a : a + segment_s]
        if np.count_nonzero(~np.isnan(part)) < 2:
            continue
        segs.append(Segment(i, a, locate(part, span)))
    groups: list[list[Segment]] = []
    for s in sorted((s for s in segs if s.confident), key=lambda s: s.implied_start):
        last = groups[-1][-1] if groups else None
        gap = (s.implied_start - last.implied_start).total_seconds() if last else None
        if gap is not None and gap <= tolerance_s:
            groups[-1].append(s)
        else:
            groups.append([s])
    groups.sort(key=lambda g: min(s.index for s in g))  # in clip order
    if len(groups) >= 2:
        verdict = "edited"
    elif groups and len(groups[0]) >= 2:
        verdict = "consistent"
    else:
        verdict = "cannot tell"
    return EditCheck(verdict, segs, groups)
