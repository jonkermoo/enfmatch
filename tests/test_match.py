"""NaN-aware vectorised matching (D10): agrees with a slow loop, finds shifts."""

import numpy as np
import pytest

from enfmatch.match import match, score_offsets
from enfmatch.synth import grid_like_curve


def slow_scores(clip: np.ndarray, ref: np.ndarray, min_valid: float) -> np.ndarray:
    """The obvious loop: Pearson r on the seconds valid in both, per offset."""
    n_clip = int((~np.isnan(clip)).sum())
    out = np.full(len(ref) - len(clip) + 1, np.nan)
    for o in range(len(out)):
        seg = ref[o : o + len(clip)]
        ok = ~np.isnan(clip) & ~np.isnan(seg)
        if ok.sum() >= max(2, min_valid * n_clip) and seg[ok].std() > 0:
            out[o] = np.corrcoef(clip[ok], seg[ok])[0, 1]
    return out


def test_vectorised_scores_equal_the_slow_loop() -> None:
    rng = np.random.default_rng(0)
    ref = grid_like_curve(3000, rng)
    ref[rng.random(3000) < 0.05] = np.nan  # scattered missing seconds
    ref[1200:1350] = np.nan  # and a long gap
    clip = ref[700:900] + rng.normal(0, 0.002, 200)
    clip[:8] = clip[-8:] = np.nan  # like extraction's edges
    fast, slow = score_offsets(clip, ref), slow_scores(clip, ref, 0.8)
    np.testing.assert_array_equal(np.isnan(fast), np.isnan(slow))
    np.testing.assert_allclose(fast, slow, atol=1e-9, equal_nan=True)


@pytest.mark.parametrize("k", [-37, -1, 1, 5, 600])
def test_shifting_the_clip_by_k_moves_the_answer_by_k(k: int) -> None:
    rng = np.random.default_rng(1)
    ref = grid_like_curve(20_000, rng)
    s = 9000

    def clip(o: int) -> np.ndarray:
        return ref[o : o + 600] + rng.normal(0, 0.002, 600)

    assert match(clip(s + k), ref).offset - match(clip(s), ref).offset == k


def test_offset_survives_a_masked_stretch_under_80_percent() -> None:
    rng = np.random.default_rng(2)
    ref = grid_like_curve(20_000, rng)
    clip = ref[5000:5600] + rng.normal(0, 0.002, 600)
    masked = ref.copy()
    masked[5100:5200] = np.nan  # 100 of 600 seconds missing: 83 % valid
    m = match(clip, masked)
    assert m.offset == 5000
    assert m.margin > 0.1


def test_offset_with_too_few_valid_seconds_is_not_scored() -> None:
    rng = np.random.default_rng(3)
    ref = grid_like_curve(5000, rng)
    clip = ref[2000:2600].copy()
    ref[2000:2200] = np.nan  # 400 of 600 valid: 67 % < 80 %
    assert np.isnan(score_offsets(clip, ref)[2000])


def test_flat_reference_window_is_not_scored() -> None:
    rng = np.random.default_rng(4)
    ref = grid_like_curve(3000, rng)
    clip = ref[1000:1300].copy()
    ref[1000:1300] = 50.0  # a freeze that wasn't masked
    assert np.isnan(score_offsets(clip, ref)[1000])


def test_best_wrong_is_more_than_60_s_away() -> None:
    rng = np.random.default_rng(5)
    ref = grid_like_curve(10_000, rng)
    m = match(ref[4000:4600], ref)
    assert m.offset == 4000 and abs(m.wrong_offset - 4000) > 60
    assert m.score == pytest.approx(1.0)
    assert m.wrong_score < m.score


def test_confidence_threshold_follows_the_measured_table() -> None:
    from enfmatch.match import (
        CONF_N,
        CONF_Z,
        MIN_CONFIDENT_READINGS,
        confidence_threshold,
    )

    for n, z in zip(CONF_N, CONF_Z, strict=True):
        if n >= MIN_CONFIDENT_READINGS:
            assert confidence_threshold(n) == pytest.approx(z)
    assert confidence_threshold(MIN_CONFIDENT_READINGS - 1) == np.inf
    assert confidence_threshold(10_000) == pytest.approx(CONF_Z[-1])


def test_a_clean_five_minute_clip_is_confident_and_absent_is_not() -> None:
    rng = np.random.default_rng(6)
    ref = grid_like_curve(100_000, rng)
    other = grid_like_curve(100_000, np.random.default_rng(7))
    clip = ref[30_000:30_300] + rng.normal(0, 0.002, 300)
    assert match(clip, ref).confident
    assert not match(clip, other).confident


def test_a_one_minute_clip_is_never_confident() -> None:
    rng = np.random.default_rng(8)
    ref = grid_like_curve(20_000, rng)
    m = match(ref[5000:5060].copy(), ref)
    assert m.offset == 5000 and not m.confident


def test_level_gap_is_clip_minus_grid_and_the_gate_uses_it() -> None:
    """D38 guard: a clip read 0.008 Hz high (a recorder clock ~160 ppm slow)
    shows a gap of +0.008 Hz at its true place; a 5 mHz gate then rules the
    true place out, a 10 mHz gate keeps it."""
    from enfmatch.match import gate, score_and_level

    rng = np.random.default_rng(38)
    ref = grid_like_curve(20_000, rng)
    clip = ref[7000:7600] + 0.008
    r, gap = score_and_level(clip, ref)
    assert gap[7000] == pytest.approx(0.008, abs=1e-9)
    assert np.isnan(gate(r, gap, 0.005)[7000])
    assert match(clip, ref, level_tol=0.010).offset == 7000
    assert match(clip, ref, level_tol=0.005).offset != 7000
