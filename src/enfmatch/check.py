"""Answering the demo's questions about a clip (build step 6, reworked in D40 part 2).

Three questions, each answered from the clip's ENF curve and the reference:
1. **When was it recorded?** `date_clip` (D44): the whole clip is placed, and
   so is each 5-minute piece on its own. Real recordings carry grid hum only
   in stretches (D40), so the whole clip's answer only counts when no
   confident piece lands somewhere else, and two pieces that agree on the
   same start can date the clip without it. Otherwise: "no confident match".
2. **Is a claimed time right?** `check_claim` (D35): the claim is *supported*
   when the clip's date lands within a tolerance of it, *contradicted* when it
   lands somewhere else, and *inconclusive* when the clip can't be dated.
   Weak or absent hum never contradicts a claim: it only means the clip
   can't say.
3. **Has it been edited?** `check_edits` (D36, stricter in D45): in an
   unedited clip, piece k sits exactly k x 5 minutes after piece 0, so every
   piece implies the same start time. "Edited" needs two different starts,
   each backed by at least two agreeing pieces: one lone confident piece can
   be a lucky fit (about 1 % of pieces), which is how an unedited live stream
   (Chester) was once called edited.

Readings: the command cleans them (D42 B): readings far from the median of the
31 s around them are dropped (`extract.clean`), and the thresholds measured
for cleaned readings apply. `Readings` keeps which seconds were dropped, so
the over-half-wild guard (D42 C, D46) can refuse confidence to a stretch of 5
minutes or less where most readings were wild: there the median the cleanup
trusts is wild too.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from enfmatch.extract import Enf, wild_mask
from enfmatch.match import Located, match
from enfmatch.reference import load_span

AGREE_S = 2  # D35/D36: times within this many seconds count as the same
CONTRADICT_S = 30  # D44: a piece this far from the whole clip's time disagrees
SEGMENT_S = 300  # D36: 5 minutes, the shortest length step 4 found reliable
WILD_GUARD_SHARE = 0.5  # D42 C: more wild readings than this: never confident
GUARD = True  # D42 C's switch: on since D46 part b passed its fixed rule
GUARD_MAX_S = 301  # D46 b: only stretches up to 5 minutes (a 5-min clip has 301)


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


@dataclass(frozen=True)
class Readings:
    """A clip's ENF curve as it is matched, and which seconds the cleanup dropped.

    freq: Hz per clip second (NaN = no reading, or dropped).
    wild: True where the cleanup dropped a reading; None if not cleaned.
    """

    freq: np.ndarray
    wild: np.ndarray | None = None

    @classmethod
    def of(cls, x: Readings | Enf | np.ndarray, cleanup: bool = False) -> Readings:
        """Readings from an Enf or a bare curve, cleaned if asked (D40)."""
        if isinstance(x, Readings):
            return x
        f = np.asarray(x.freq if isinstance(x, Enf) else x, dtype=np.float64)
        if not cleanup:
            return cls(f)
        wild = wild_mask(f)
        return cls(np.where(wild, np.nan, f), wild)

    @property
    def cleaned(self) -> bool:
        return self.wild is not None

    @property
    def wild_share(self) -> float:
        """Share of the readings (before cleaning) that the cleanup dropped."""
        if self.wild is None:
            return 0.0
        n_wild = int(self.wild.sum())
        n = n_wild + int((~np.isnan(self.freq)).sum())
        return n_wild / n if n else float("nan")

    def piece(self, a: int, b: int) -> Readings:
        return Readings(self.freq[a:b], None if self.wild is None else self.wild[a:b])

    def __len__(self) -> int:
        return len(self.freq)


def locate(x: Readings | np.ndarray, span: Span, guard: bool = GUARD) -> Located:
    """Best place for the whole curve in the span (see match.match).

    With guard, a curve of at most GUARD_MAX_S seconds whose readings were
    more than half wild is never confident (D42 C, D46). Longer whole clips
    are left alone: D46 found no effect on them, and their pieces check them.
    """
    rd = Readings.of(x)
    found = Located(match(rd.freq, span.ref, cleaned=rd.cleaned), span.start)
    vetoed = (
        guard
        and rd.cleaned
        and len(rd) <= GUARD_MAX_S
        and rd.wild_share > WILD_GUARD_SHARE
    )
    return Located(found.match, found.span_start, guarded=vetoed)


@dataclass(frozen=True)
class Segment:
    index: int
    offset_s: int  # where the segment starts in the clip, seconds
    found: Located

    @property
    def confident(self) -> bool:
        return self.found.confident

    @property
    def implied_start(self) -> pd.Timestamp:
        """The clip's start time if this segment is where it should be."""
        return self.found.time - pd.Timedelta(seconds=self.offset_s)


def segment_starts(n: int, segment_s: int = SEGMENT_S) -> list[int]:
    """Start of each whole segment in an n-second curve. A tail shorter than a
    segment is left out: it would be too short to place (step 4)."""
    return list(range(0, n - segment_s + 1, segment_s))


def place_segments(
    x: Readings | np.ndarray,
    span: Span,
    segment_s: int = SEGMENT_S,
    guard: bool = GUARD,
) -> list[Segment]:
    """Place each whole segment on its own, over the whole span.

    Not just near the clip's best match: a segment from elsewhere must be free
    to land elsewhere.
    """
    rd = Readings.of(x)
    segs = []
    for i, a in enumerate(segment_starts(len(rd), segment_s)):
        part = rd.piece(a, a + segment_s)
        if np.count_nonzero(~np.isnan(part.freq)) < 2:
            continue
        segs.append(Segment(i, a, locate(part, span, guard)))
    return segs


def _seconds(d) -> float:
    return d.total_seconds() if hasattr(d, "total_seconds") else float(d)


def group_by_start(segs, tolerance_s: float = AGREE_S) -> list[list]:
    """Confident segments grouped by implied start, in clip order.

    Sorted by implied start, a segment joins the group before it when it is
    within tolerance_s of that group's last member. Works on anything with
    `index`, `confident` and `implied_start` (a time or a number of seconds).
    """
    groups: list[list] = []
    for s in sorted((s for s in segs if s.confident), key=lambda s: s.implied_start):
        if groups and _seconds(s.implied_start - groups[-1][-1].implied_start) <= (
            tolerance_s
        ):
            groups[-1].append(s)
        else:
            groups.append([s])
    groups.sort(key=lambda g: min(s.index for s in g))
    return groups


def edit_verdict(groups: list[list], strict: bool = True) -> str:
    """ "edited", "consistent" or "cannot tell" from the groups (D36, D45).

    strict (D45, the default): "edited" needs two starts each backed by at
    least two pieces; one group of two or more with nothing else confident is
    "consistent"; anything else, including a lone piece disagreeing with a
    group, is "cannot tell". Not strict (D36 as first built): any two groups
    are "edited".
    """
    backed = [g for g in groups if len(g) >= 2]
    if not strict:
        if len(groups) >= 2:
            return "edited"
        return "consistent" if backed else "cannot tell"
    if len(backed) >= 2:
        return "edited"
    if len(backed) == 1 and len(groups) == 1:
        return "consistent"
    return "cannot tell"


@dataclass(frozen=True)
class EditCheck:
    verdict: str  # "consistent", "edited" or "cannot tell"
    segments: list[Segment]
    groups: list[list[Segment]]  # confident segments agreeing on one start

    @property
    def n_confident(self) -> int:
        return sum(len(g) for g in self.groups)

    @property
    def lone(self) -> list[Segment]:
        """Confident segments that no other segment agrees with."""
        return [g[0] for g in self.groups if len(g) == 1]


def check_edits(
    x: Readings | np.ndarray,
    span: Span,
    segment_s: int = SEGMENT_S,
    tolerance_s: float = AGREE_S,
    segments: list[Segment] | None = None,
    guard: bool = GUARD,
) -> EditCheck:
    """Place each segment on its own and compare the start times they imply.

    Confident segments are grouped by implied start (within tolerance_s);
    unconfident ones say nothing either way. Verdict: `edit_verdict` (D45).
    """
    segs = (
        segments if segments is not None else place_segments(x, span, segment_s, guard)
    )
    groups = group_by_start(segs, tolerance_s)
    return EditCheck(edit_verdict(groups), segs, groups)


def decide(
    whole_time,
    whole_confident: bool,
    segs,
    tolerance_s: float = AGREE_S,
    contradict_s: float = CONTRADICT_S,
):
    """The dating rule (D44), on plain values so the sweep can use it too.

    whole_time / whole_confident: the whole clip's best match.
    segs: placed pieces (anything with index, confident, implied_start).
    Returns (time or None, basis, groups). A candidate start is:
    - the whole clip's time, if it is confident and no confident piece lands
      more than contradict_s from it ("whole clip");
    - the implied start of a group of two or more agreeing pieces ("pieces").
    Exactly one candidate (candidates within tolerance_s count as one): that
    is the answer. None, or several: no confident match.
    """
    groups = group_by_start(segs, tolerance_s)
    cands: list[tuple[object, str]] = []
    if whole_confident and all(
        abs(_seconds(s.implied_start - whole_time)) <= contradict_s
        for g in groups
        for s in g
    ):
        cands.append((whole_time, "whole clip"))
    for g in groups:
        if len(g) < 2:
            continue
        t = g[len(g) // 2].implied_start  # the middle member (they agree anyway)
        if not any(abs(_seconds(t - c)) <= tolerance_s for c, _ in cands):
            cands.append((t, "pieces"))
    if len(cands) == 1:
        return cands[0][0], cands[0][1], groups
    return None, ("pieces disagree" if cands else "none"), groups


@dataclass(frozen=True)
class Dating:
    """When the clip was recorded, by the whole clip and its pieces (D44)."""

    time: pd.Timestamp | None  # UTC start, or None: no confident match
    basis: str  # "whole clip", "pieces", "pieces disagree" or "none"
    whole: Located
    segments: list[Segment]
    groups: list[list[Segment]]

    @property
    def confident(self) -> bool:
        return self.time is not None

    @property
    def backing(self) -> int:
        """Confident pieces that agree with the answer (within AGREE_S)."""
        if self.time is None:
            return 0
        return sum(
            1
            for g in self.groups
            for s in g
            if abs((s.implied_start - self.time).total_seconds()) <= AGREE_S
        )

    @property
    def dissent(self) -> int:
        """Confident pieces more than CONTRADICT_S from the answer."""
        if self.time is None:
            return 0
        return sum(
            1
            for g in self.groups
            for s in g
            if abs((s.implied_start - self.time).total_seconds()) > CONTRADICT_S
        )


def date_clip(
    x: Readings | np.ndarray,
    span: Span,
    guard: bool = GUARD,
    segment_s: int = SEGMENT_S,
    segments: list[Segment] | None = None,
) -> Dating:
    """Date a clip by its whole curve and its agreeing pieces (D44)."""
    rd = Readings.of(x)
    whole = locate(rd, span, guard)
    segs = (
        segments if segments is not None else place_segments(rd, span, segment_s, guard)
    )
    t, basis, groups = decide(whole.time, whole.confident, segs)
    return Dating(t, basis, whole, segs, groups)


@dataclass(frozen=True)
class ClaimCheck:
    verdict: str  # "supported", "contradicted" or "inconclusive"
    claimed: pd.Timestamp  # UTC
    found: Located  # the whole clip's best match
    r_at_claim: float  # the clip's score at the claimed time (NaN = outside span)
    dated: pd.Timestamp | None = None  # the clip's date (D44), None if undated
    tolerance_s: float = AGREE_S

    @property
    def error_s(self) -> float:
        """Dated (or else best-match) minus claimed, seconds (positive: later)."""
        t = self.dated if self.dated is not None else self.found.time
        return (t - self.claimed).total_seconds()


def check_claim(
    x: Readings | np.ndarray,
    span: Span,
    claimed: pd.Timestamp,
    tolerance_s: float = AGREE_S,
    dating: Dating | None = None,
    guard: bool = GUARD,
) -> ClaimCheck:
    """Test a claimed UTC start time against the clip's date (D35, D44).

    tolerance_s: how far the date may be from the claim and still support it.
    2 s by default; claims from YouTube's recorded live start need about 30 s
    (they ran 12-21 s late on the first real clips).
    """
    dating = dating if dating is not None else date_clip(x, span, guard)
    found = dating.whole
    k = (claimed - span.start).total_seconds()
    scores = found.match.scores
    r = float(scores[int(k)]) if k == int(k) and 0 <= k < len(scores) else np.nan
    if not dating.confident:
        verdict = "inconclusive"
    elif abs((dating.time - claimed).total_seconds()) <= tolerance_s:
        verdict = "supported"
    else:
        verdict = "contradicted"
    return ClaimCheck(verdict, claimed, found, r, dating.time, tolerance_s)
