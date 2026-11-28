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

import numpy as np
from scipy import signal

MIN_VALID = 0.80  # D10, provisional; calibrated in step 4
WRONG_GAP_S = 60  # a "wrong" answer is more than this far from the best
MIN_STD_HZ = 1e-6  # below this a window is flat: r is undefined, score NaN


@dataclass(frozen=True)
class Match:
    offset: int  # reference second of the clip's first sample
    score: float  # Pearson r at that offset
    wrong_offset: int  # best offset more than WRONG_GAP_S away
    wrong_score: float
    scores: np.ndarray  # r for every offset 0 .. len(ref) - len(clip), NaN = not scored

    @property
    def margin(self) -> float:
        """How far the best beats the best wrong answer: the confidence signal."""
        return self.score - self.wrong_score


def _xcorr(ref: np.ndarray, clip: np.ndarray) -> np.ndarray:
    """out[o] = sum_k clip[k] * ref[o + k], for every full overlap o."""
    return signal.correlate(ref, clip, mode="valid", method="fft")


def score_offsets(
    clip: np.ndarray, ref: np.ndarray, min_valid: float = MIN_VALID
) -> np.ndarray:
    """Pearson r of clip against ref at every offset, NaN where not scorable."""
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
    a = np.where(mc, clip - np.nanmean(clip), 0.0)
    b = np.where(mr, ref - np.nanmean(ref), 0.0)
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
    ok = (count >= min_valid * n_clip) & (count >= 2) & ~flat
    return np.where(ok, np.clip(r, -1.0, 1.0), np.nan)


def match(clip: np.ndarray, ref: np.ndarray, min_valid: float = MIN_VALID) -> Match:
    """Best offset of clip in ref, plus the best wrong offset (> 60 s away)."""
    scores = score_offsets(clip, ref, min_valid)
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
    return Match(best, float(scores[best]), w, ws, scores)
