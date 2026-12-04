"""Find where an ENF curve best fits the reference, NaN-aware and vectorised.

For each candidate offset o (the clip's first second sits at reference
second o), the score is Pearson's r between the clip's readings and
ref[o : o + n], using only the seconds valid in both (D10). An offset is
scored only if at least 80 % of the clip's valid readings have a valid
reference second under them; otherwise its score is NaN.

Doing that naively is a loop over ~2.7 M offsets x 1,200 seconds per month.
Instead, Pearson's r is rebuilt from six running sums (counts, sums, sums of
squares and of products over the overlap), and each running sum over every
offset at once is one cross-correlation, which the FFT computes in
O(N log N) (the convolution theorem). The reference is used as it is; it is
already a frequency curve, so no STFT of it is needed.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import signal

from enfmatch.reference import load_span

MIN_VALID = 0.80  # D10, provisional; calibrated in step 4
WRONG_GAP_S = 60  # a "wrong" answer is more than this far from the best
MIN_STD_HZ = 1e-6  # below this a window is flat: r is undefined, score NaN

# Confidence (D27, provisional). The measure is the Fisher-z margin between the
# best score and the best one more than 60 s away. Fisher's z = atanh(r)
# stretches the scale near 1, where our scores live, so a 0.99 vs 0.98 gap
# counts for more than 0.50 vs 0.49. The threshold is the margin that only
# CONFIDENCE_FP_TARGET of searches exceed when the clip is NOT in the searched
# month, measured in step 4 (7,560 such searches, synthetic clips under every
# damage condition). It depends on how many valid readings the clip has: few
# readings fit some stretch of a month well by luck. Measured at these counts
# and interpolated between them (on a log scale); valid for a one-month search.
CONFIDENCE_FP_TARGET = 0.01
CONF_N = (15, 45, 105, 285, 585, 1185)  # valid readings (30 s .. 20 min clips)
CONF_Z = (0.546, 0.317, 0.246, 0.193, 0.196, 0.189)  # 99th percentile margin
# Clips with fewer readings than this (about 2 minutes) are never confident:
# at 30-60 s no right answer cleared the threshold, but 1-2 % of wrong ones did.
MIN_CONFIDENT_READINGS = 105
# Cleaned readings (D42 B, measured in D40 part 1 on 3,600 synthetic clips with
# realistic damage). The cleanup (extract.clean) leaves fewer, smoother
# readings, so a lucky fit in the wrong month scores higher and the bar must be
# higher. How many readings survive varies with the damage, so this table is
# keyed by the clip's length in reading slots (len of the curve, one per
# second: a 5-minute clip gives 301, a 5-minute piece of a longer clip 300),
# not by its valid readings. 30 s and 1 min clips stay "never".
CONF_CLEAN_SLOTS = (120, 300, 600, 1200)  # 2, 5, 10, 20 minute clips
CONF_CLEAN_Z = (0.370, 0.256, 0.194, 0.173)


@dataclass(frozen=True)
class Match:
    offset: int  # reference second of the clip's first sample
    score: float  # Pearson r at that offset
    wrong_offset: int  # best offset more than WRONG_GAP_S away
    wrong_score: float
    scores: np.ndarray  # r for every offset 0 .. len(ref) - len(clip), NaN = not scored
    n_valid: int  # the clip's valid readings
    n_slots: int = 0  # the curve's length, valid or not (keys the cleaned table)
    cleaned: bool = False  # readings went through the cleanup: use D42's table

    @property
    def margin(self) -> float:
        """How far the best beats the best wrong answer, in r."""
        return self.score - self.wrong_score

    @property
    def confidence(self) -> float:
        """Fisher-z margin over the threshold for this many readings (D27).

        1.0 is the threshold: at or above it, the match is confident.
        """
        return float(
            confidence(
                self.score,
                self.wrong_score,
                self.n_valid,
                cleaned=self.cleaned,
                n_slots=self.n_slots,
            )
        )

    @property
    def threshold(self) -> float:
        """The Fisher-z margin this match had to beat (inf: never confident)."""
        return float(confidence_threshold(self.n_valid, self.cleaned, self.n_slots))

    @property
    def confident(self) -> bool:
        return self.confidence >= 1.0


def fisher_margin(r_best, r_wrong):
    """atanh(r_best) - atanh(r_wrong), with r kept off +-1 (atanh(1) is infinite)."""
    lim = 1 - 1e-6
    return np.arctanh(np.clip(r_best, -lim, lim)) - np.arctanh(
        np.clip(r_wrong, -lim, lim)
    )


def confidence_threshold(n_valid, cleaned: bool = False, n_slots=None):
    """The Fisher-z margin a clip must beat.

    Uncleaned readings (D27): keyed by the valid readings. Below
    MIN_CONFIDENT_READINGS (about a 2 minute clip) nothing is confident; above
    the largest measured count the last value holds (it had levelled off).
    Cleaned readings (D42 B): keyed by the curve's length in slots (n_slots),
    interpolated on a log scale the same way; under 2 minutes, never.
    """
    if cleaned:
        if n_slots is None:
            raise ValueError("cleaned readings need n_slots (the curve's length)")
        s = np.asarray(n_slots, dtype=np.float64)
        z = np.interp(np.log(np.maximum(s, 1)), np.log(CONF_CLEAN_SLOTS), CONF_CLEAN_Z)
        return np.where(s < CONF_CLEAN_SLOTS[0], np.inf, z)
    n = np.asarray(n_valid, dtype=np.float64)
    z = np.interp(np.log(np.maximum(n, 1)), np.log(CONF_N), CONF_Z)
    return np.where(n < MIN_CONFIDENT_READINGS, np.inf, z)


def confidence(r_best, r_wrong, n_valid, cleaned: bool = False, n_slots=None):
    """Fisher-z margin / threshold: >= 1 means confident (works on arrays)."""
    m = fisher_margin(r_best, r_wrong)
    thr = confidence_threshold(n_valid, cleaned, n_slots)
    return np.where(np.isnan(r_wrong), np.nan, m / thr)


def _xcorr(ref: np.ndarray, clip: np.ndarray) -> np.ndarray:
    """out[o] = sum_k clip[k] * ref[o + k], for every full overlap o."""
    return signal.correlate(ref, clip, mode="valid", method="fft")


def score_and_level(
    clip: np.ndarray, ref: np.ndarray, min_valid: float = MIN_VALID
) -> tuple[np.ndarray, np.ndarray]:
    """Shape score and level gap of clip against ref at every offset.

    Returns (r, gap): r is Pearson's r (NaN where not scorable); gap is the
    clip's average frequency minus the reference's average over the same
    seconds, in Hz (D38). Pearson's r ignores the average on purpose, so the
    two measure different things: r how the curves move, gap where they sit.
    """
    clip = np.asarray(clip, dtype=np.float64)
    ref = np.asarray(ref, dtype=np.float64)
    n = len(clip)
    if n > len(ref):
        raise ValueError("clip is longer than the reference")
    mc, mr = ~np.isnan(clip), ~np.isnan(ref)
    n_clip = int(mc.sum())
    if n_clip < 2:
        raise ValueError("clip has fewer than 2 valid readings")
    # Subtract a typical level first: the sums then stay small and the FFT's
    # rounding error doesn't swamp the tiny variations we care about.
    clip_mean, ref_mean = np.nanmean(clip), np.nanmean(ref)
    a = np.where(mc, clip - clip_mean, 0.0)
    b = np.where(mr, ref - ref_mean, 0.0)
    wc, wr = mc.astype(np.float64), mr.astype(np.float64)

    count = _xcorr(wr, wc)  # seconds valid in both
    sa = _xcorr(wr, a)  # sum of clip values over the overlap
    sb = _xcorr(b, wc)  # sum of ref values over the overlap
    saa = _xcorr(wr, a * a)
    sbb = _xcorr(b * b, wc)
    sab = _xcorr(b, a)
    count = np.rint(count)  # it's an integer; the FFT leaves ~1e-12 dust

    with np.errstate(divide="ignore", invalid="ignore"):
        cov = sab - sa * sb / count
        va = saa - sa * sa / count
        vb = sbb - sb * sb / count
        r = cov / np.sqrt(va * vb)
        flat = (va <= count * MIN_STD_HZ**2) | (vb <= count * MIN_STD_HZ**2)
        gap = (clip_mean + sa / count) - (ref_mean + sb / count)
    ok = (count >= min_valid * n_clip) & (count >= 2) & ~flat
    return np.where(ok, np.clip(r, -1.0, 1.0), np.nan), np.where(ok, gap, np.nan)


def score_offsets(
    clip: np.ndarray, ref: np.ndarray, min_valid: float = MIN_VALID
) -> np.ndarray:
    """Pearson r of clip against ref at every offset, NaN where not scorable."""
    return score_and_level(clip, ref, min_valid)[0]


def gate(r: np.ndarray, gap: np.ndarray, level_tol: float | None) -> np.ndarray:
    """Scores with every offset whose level gap exceeds level_tol (Hz) removed."""
    if level_tol is None:
        return r
    with np.errstate(invalid="ignore"):
        return np.where(np.abs(gap) <= level_tol, r, np.nan)


def best_of(
    scores: np.ndarray, n_valid: int, n_slots: int = 0, cleaned: bool = False
) -> Match:
    """The best offset and the best one more than WRONG_GAP_S away."""
    if np.isnan(scores).all():
        raise ValueError("no offset had enough valid seconds to score")
    best = int(np.nanargmax(scores))
    wrong = scores.copy()
    wrong[max(0, best - WRONG_GAP_S) : best + WRONG_GAP_S + 1] = np.nan
    if np.isnan(wrong).all():
        w, ws = -1, float("nan")
    else:
        w = int(np.nanargmax(wrong))
        ws = float(wrong[w])
    return Match(best, float(scores[best]), w, ws, scores, n_valid, n_slots, cleaned)


def match(
    clip: np.ndarray,
    ref: np.ndarray,
    min_valid: float = MIN_VALID,
    level_tol: float | None = None,
    cleaned: bool = False,
) -> Match:
    """Best offset of clip in ref, plus the best wrong offset (> 60 s away).

    With level_tol (Hz), only offsets where the clip's average frequency is
    within level_tol of the reference's are considered (D38). cleaned says
    the readings went through the cleanup, so D42's thresholds apply.
    """
    r, gap = score_and_level(clip, ref, min_valid)
    n_valid = int((~np.isnan(np.asarray(clip, dtype=np.float64))).sum())
    return best_of(gate(r, gap, level_tol), n_valid, len(clip), cleaned)


@dataclass(frozen=True)
class Located:
    """A match placed in UTC: the search span's start plus the best offset."""

    match: Match
    span_start: pd.Timestamp  # UTC time of reference element 0
    guarded: bool = False  # vetoed by the over-half-wild guard (check.py, D42 C)

    @property
    def confident(self) -> bool:
        """The match clears its threshold and no guard vetoed it."""
        return self.match.confident and not self.guarded

    @property
    def time(self) -> pd.Timestamp:
        """UTC time of the clip's first sample, by the best match."""
        return self.span_start + pd.Timedelta(seconds=self.match.offset)


def search(
    clip: np.ndarray,
    ref_dir: Path,
    start: pd.Timestamp,
    end: pd.Timestamp,
    min_valid: float = MIN_VALID,
    cleaned: bool = False,
) -> Located:
    """Find where clip's readings started, searching UTC [start, end).

    The span may cross month boundaries (reference.load_span joins the
    months). The clip must fit inside it entirely, so the last start time
    tried is end minus the clip's length. D27's confidence was measured on
    one-month searches; much longer spans give more chances of a lucky fit.
    """
    t0, ref = load_span(ref_dir, start, end)
    return Located(match(clip, ref, min_valid, cleaned=cleaned), t0)
