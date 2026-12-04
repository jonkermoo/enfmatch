"""D40 part 2: dating by agreeing pieces, cleaned thresholds, the guard, --tolerance.

Guard tests (D24 sabotage-checked, see the journal):
- the cleaned-reading thresholds are D42 B's, keyed by clip length; a slip back
  to D27's table (or to keying by valid readings) would show;
- a confident whole clip is overruled by one confident piece landing far from
  it (the tone-edge danger, D40), but not by a piece a few seconds off;
- one lone piece never dates a clip; two agreeing pieces do;
- the over-half-wild guard is on by default (D46 b), vetoes only over half
  wild, and only stretches of 5 minutes or less;
- a claim 15 s from the date is contradicted at the default 2 s and supported
  with a 30 s tolerance.
The rule is a pure function (`check.decide`), so most cases are exact
inputs; the rest use the fake June of test_check.
"""

import json
import wave
from types import SimpleNamespace

import numpy as np
import pytest
from test_check import DAY, T1, T2, at, readings

from enfmatch.check import (
    Readings,
    check_claim,
    date_clip,
    decide,
    edit_verdict,
    group_by_start,
    locate,
)
from enfmatch.cli import main
from enfmatch.degrade import have_ffmpeg
from enfmatch.match import confidence_threshold
from enfmatch.synth import synth_hum

# --- cleaned thresholds (D42 B) -----------------------------------------------


@pytest.mark.parametrize(
    ("slots", "z"), [(120, 0.370), (300, 0.256), (600, 0.194), (1200, 0.173)]
)
def test_cleaned_thresholds_are_d42s_by_clip_length(slots: int, z: float) -> None:
    # Keyed by slots: the same answer whatever share of readings survived.
    assert confidence_threshold(10, cleaned=True, n_slots=slots) == pytest.approx(z)
    assert confidence_threshold(slots, cleaned=True, n_slots=slots) == pytest.approx(z)


def test_cleaned_clips_under_two_minutes_are_never_confident() -> None:
    assert np.isinf(confidence_threshold(100, cleaned=True, n_slots=119))
    assert confidence_threshold(5000, cleaned=True, n_slots=5000) == pytest.approx(
        0.173
    )


def test_uncleaned_thresholds_are_unchanged() -> None:
    assert confidence_threshold(285) == pytest.approx(0.193)


def test_cleaned_readings_use_the_cleaned_table(june) -> None:
    _, f, span = june
    rd = Readings.of(readings(f, T2, 600), cleanup=True)
    assert rd.cleaned
    loc = locate(rd, span)
    assert loc.match.cleaned and loc.match.threshold == pytest.approx(
        float(confidence_threshold(0, cleaned=True, n_slots=600))
    )


# --- Readings and the guard (D42 C) ---------------------------------------------


def test_cleanup_marks_wild_readings() -> None:
    f = 50 + 0.001 * np.sin(np.arange(600) / 30)
    f[100:110] += 0.3  # a burst: 10 wild readings
    rd = Readings.of(f, cleanup=True)
    assert rd.wild[100:110].all() and rd.wild.sum() == 10
    assert np.isnan(rd.freq[100:110]).all()
    assert rd.wild_share == pytest.approx(10 / 600)
    assert not Readings.of(f).cleaned and Readings.of(f).wild_share == 0


def _wild(f: np.ndarray, share: float) -> Readings:
    """Grid readings where `share` of them were dropped as wild (spread out)."""
    wild = np.random.default_rng(3).random(len(f)) < share
    return Readings(np.where(wild, np.nan, f), wild)


def test_guard_vetoes_over_half_wild_only_when_on(june) -> None:
    _, f, span = june
    rd = _wild(readings(f, T1, 300), 0.6)
    assert rd.wild_share > 0.5
    assert locate(rd, span, guard=False).confident
    on = locate(rd, span, guard=True)
    assert on.match.confident and on.guarded and not on.confident


def test_guard_is_on_by_default(june) -> None:
    _, f, span = june
    assert locate(_wild(readings(f, T1, 300), 0.6), span).guarded


def test_guard_leaves_under_half_wild_alone(june) -> None:
    _, f, span = june
    rd = _wild(readings(f, T1, 300), 0.4)
    assert rd.wild_share < 0.5
    assert locate(rd, span, guard=True).confident


def test_guard_covers_five_minute_stretches_only(june) -> None:
    """D46 b tested 2- and 5-minute stretches; longer whole clips keep no guard."""
    _, f, span = june
    assert locate(_wild(readings(f, T1, 301), 0.6), span, guard=True).guarded
    long = locate(_wild(readings(f, T1, 1200), 0.6), span, guard=True)
    assert long.confident and not long.guarded


# --- the dating rule (D44) -------------------------------------------------------


def seg(i: int, start: float, confident: bool = True) -> SimpleNamespace:
    return SimpleNamespace(index=i, implied_start=start, confident=confident)


def test_whole_clip_dates_when_no_piece_is_confident() -> None:
    t, basis, _ = decide(1000, True, [seg(0, 5, False), seg(1, 9, False)])
    assert (t, basis) == (1000, "whole clip")


def test_one_confident_piece_far_away_overrules_the_whole_clip() -> None:
    t, basis, _ = decide(1000, True, [seg(0, 1000 + 600), seg(1, 0, False)])
    assert t is None and basis == "none"


def test_a_piece_a_few_seconds_off_does_not_overrule_it() -> None:
    t, basis, _ = decide(1000, True, [seg(0, 1000 + 10)])
    assert (t, basis) == (1000, "whole clip")


def test_one_lone_piece_never_dates_a_clip() -> None:
    assert decide(1000, False, [seg(0, 50), seg(1, 0, False)])[0] is None


def test_two_agreeing_pieces_date_a_clip_and_beat_a_wrong_whole() -> None:
    # Tone-edge case: the whole clip confidently wrong, the grid pieces right.
    t, basis, _ = decide(9999, True, [seg(0, 500), seg(1, 501), seg(2, 0, False)])
    assert (t, basis) == (501, "pieces")


def test_pieces_backing_the_whole_survive_a_lone_dissenter() -> None:
    t, _, _ = decide(1000, True, [seg(0, 1000), seg(1, 1001), seg(2, 77_000)])
    assert t is not None and abs(t - 1000) <= 2


def test_two_backed_times_mean_no_date() -> None:
    t, basis, _ = decide(None, False, [seg(0, 0), seg(1, 1), seg(2, 900), seg(3, 900)])
    assert t is None and basis == "pieces disagree"


def test_strict_edit_verdict_needs_two_pieces_per_time() -> None:
    lone = group_by_start([seg(0, 0), seg(1, 900)])  # Chester: one piece each
    assert edit_verdict(lone, strict=False) == "edited"  # as first built (D36)
    assert edit_verdict(lone) == "cannot tell"
    two = group_by_start([seg(0, 0), seg(1, 0), seg(2, 900), seg(3, 900)])
    assert edit_verdict(two) == "edited"


def test_unedited_clip_is_dated_whole_with_its_pieces(june) -> None:
    _, f, span = june
    d = date_clip(Readings.of(readings(f, T1, 1200), cleanup=True), span)
    assert d.time == at(T1) and d.basis == "whole clip"
    assert d.backing == 4 and d.dissent == 0


def test_spliced_clip_is_not_dated(june) -> None:
    _, f, span = june
    joined = np.concatenate([readings(f, T1, 600, 1), readings(f, T2, 600, 2)])
    d = date_clip(Readings.of(joined, cleanup=True), span)
    assert d.time is None


def test_noise_pieces_do_not_stop_the_grid_pieces(june) -> None:
    """A stretch with no grid hum (pieces 2-3 noise) is dated by pieces 0-1."""
    _, f, span = june
    x = readings(f, T1, 1200)
    x[600:] = 50 + np.random.default_rng(8).normal(0, 0.05, 600)
    d = date_clip(Readings.of(x), span)
    assert d.time == at(T1) and d.backing == 2


# --- claims and --tolerance --------------------------------------------------------


def test_claim_tolerance(june) -> None:
    _, f, span = june
    x = readings(f, T1, 1200)
    late = at(T1 - 15)  # the claim says 15 s earlier than the truth
    assert check_claim(x, span, late).verdict == "contradicted"
    c = check_claim(x, span, late, tolerance_s=30)
    assert c.verdict == "supported" and c.error_s == 15
    assert check_claim(x, span, at(T1 - DAY), tolerance_s=30).verdict == "contradicted"


def test_claim_uses_the_date_not_just_the_whole_clip(june) -> None:
    """Pieces date it even when the whole clip isn't confident."""
    _, f, span = june
    x = readings(f, T1, 1200)
    x[600:] = 50 + np.random.default_rng(8).normal(0, 0.05, 600)
    c = check_claim(x, span, at(T1))
    assert c.verdict == "supported" and c.dated == at(T1)


@pytest.mark.skipif(not have_ffmpeg(), reason="ffmpeg not installed")
def test_command_cleans_by_default_and_takes_a_tolerance(june, tmp_path, capsys):
    d, f, _ = june
    fs = 8000
    x = synth_hum(f, T1, 1200, fs, np.random.default_rng(9), noise=0.2)
    wav = tmp_path / "clip.wav"
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(fs)
        w.writeframes((x / np.abs(x).max() * 0.9 * 32767).astype("<i2").tobytes())
    # 13:40:00 UTC is 14:40:00 UK; claim it 15 s early, as YouTube's start is.
    base = [str(wav), "--claim", "2021-06-17 14:39:45", "--ref-dir", str(d), "--json"]
    assert main(base) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["cleanup"] is True
    n = out["best"]["n_valid"]
    assert out["best"]["threshold_z"] < 1  # finite: a 20-minute clip
    assert out["best"]["threshold_z"] == pytest.approx(0.173, abs=0.001)
    assert n > 0 and out["dated"]["basis"] == "whole clip"
    assert out["claim"]["verdict"] == "contradicted" and out["claim"]["error_s"] == 15
    assert main([*base, "--tolerance", "30"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["claim"]["verdict"] == "supported"
    assert out["claim"]["tolerance_s"] == 30
    assert main([*base, "--no-cleanup"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["cleanup"] is False
    assert out["best"]["threshold_z"] == pytest.approx(0.189, abs=0.001)
