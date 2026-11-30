"""The demo's three answers: when, is the claim right, has it been edited (step 6).

Guard tests (D24 sabotage-checked, see the journal):
- a wrong claim three days off is *contradicted* by exactly +3 days (a sign
  or unit slip in the error would show);
- a clip with no hum is *inconclusive*, never contradicted (absent hum must
  not count as evidence against a claim);
- two stretches joined, or a stretch cut out, give *edited*, with the
  segments split at the join; an unedited clip gives *consistent* (each
  segment's start in the clip must be subtracted, or every clip looks edited).

They run on a fake month of grid-like frequency in a temporary folder, using
curves (reference plus reading noise) for speed; the command-line test goes
through a real audio file and needs ffmpeg.
"""

import json
import wave
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy import signal

from enfmatch.check import Span, check_claim, check_edits, locate, segment_starts
from enfmatch.cli import main
from enfmatch.degrade import have_ffmpeg
from enfmatch.reference import pad_end
from enfmatch.synth import synth_hum

JUNE = pd.Timestamp("2021-06-01", tz="UTC")
N_JUNE = 30 * 86_400
DAY = 86_400


def at(seconds: int) -> pd.Timestamp:
    return JUNE + pd.Timedelta(seconds=seconds)


@pytest.fixture(scope="module")
def june(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, np.ndarray, Span]:
    """A fake June 2021 of grid-like wander (as in test_search), saved as a month."""
    rng = np.random.default_rng(66)
    f = 50.0 + signal.lfilter([1.0], [1.0, -0.997], rng.normal(0, 0.004, N_JUNE))
    f = (np.round(f / 0.001) * 0.001).astype(np.float32)
    d = tmp_path_factory.mktemp("june")
    np.save(d / "2021-06.npy", f)
    span = Span.load(d, JUNE, JUNE + pd.Timedelta(days=30))
    return d, f.astype(np.float64), span


def readings(f: np.ndarray, start: int, n: int, seed: int = 0) -> np.ndarray:
    """What extraction would give: the grid's curve plus a little reading noise."""
    rng = np.random.default_rng(seed)
    return f[start : start + n] + rng.normal(0, 0.002, n)


T1 = 16 * DAY + 13 * 3600 + 40 * 60  # 17 June 13:40:00 UTC
T2 = 9 * DAY + 11 * 3600 + 5 * 60  # 10 June 11:05:00 UTC


def test_right_claim_is_supported(june) -> None:
    _, f, span = june
    c = check_claim(readings(f, T1, 1200), span, at(T1))
    assert c.verdict == "supported"
    assert c.error_s == 0
    assert c.r_at_claim == pytest.approx(c.found.match.score)


def test_wrong_claim_is_contradicted_by_the_true_difference(june) -> None:
    _, f, span = june
    c = check_claim(readings(f, T1, 1200), span, at(T1 - 3 * DAY))
    assert c.verdict == "contradicted"
    assert c.error_s == 3 * DAY  # really recorded 3 days later than claimed
    assert c.r_at_claim < 0.5


def test_clip_without_hum_is_inconclusive_not_contradicted(june) -> None:
    _, _, span = june
    noise = 50 + np.random.default_rng(5).normal(0, 0.05, 1200)
    c = check_claim(noise, span, at(T1))
    assert c.verdict == "inconclusive"


def test_unedited_clip_is_consistent(june) -> None:
    _, f, span = june
    e = check_edits(readings(f, T1, 1200), span)
    assert e.verdict == "consistent"
    assert [s.offset_s for s in e.segments] == [0, 300, 600, 900]
    assert len(e.groups) == 1 and len(e.groups[0]) == 4
    assert e.groups[0][0].implied_start == at(T1)


def test_two_times_joined_are_caught_at_the_join(june) -> None:
    _, f, span = june
    joined = np.concatenate([readings(f, T1, 600, 1), readings(f, T2, 600, 2)])
    e = check_edits(joined, span)
    assert e.verdict == "edited"
    by_start = {g[0].implied_start: sorted(s.index for s in g) for g in e.groups}
    # The second half's segments sit 600 s into the clip, so they imply T2 - 600.
    assert by_start == {at(T1): [0, 1], at(T2 - 600): [2, 3]}


def test_a_cut_out_stretch_is_caught(june) -> None:
    _, f, span = june
    x = readings(f, T1, 1200)
    cut = np.concatenate([x[:300], x[600:]])  # minutes 5-10 removed
    e = check_edits(cut, span)
    assert e.verdict == "edited"
    assert sorted(g[0].implied_start for g in e.groups) == [at(T1), at(T1 + 300)]


def test_short_clip_cannot_be_checked_for_edits(june) -> None:
    _, f, span = june
    assert segment_starts(480) == [0]
    assert check_edits(readings(f, T1, 480), span).verdict == "cannot tell"


def test_locate_reports_utc_time(june) -> None:
    _, f, span = june
    loc = locate(readings(f, T2, 600), span)
    assert loc.time == at(T2) and loc.match.confident


def test_pad_end_stops_at_months_not_ingested(june) -> None:
    d, _, _ = june
    pad = pd.Timedelta(seconds=1201)
    end = pd.Timestamp("2021-06-18", tz="UTC")
    assert pad_end(d, end, pad) == end + pad  # stays inside June
    month_end = pd.Timestamp("2021-07-01", tz="UTC")
    assert pad_end(d, month_end, pad) == month_end  # July isn't there


@pytest.mark.skipif(not have_ffmpeg(), reason="ffmpeg not installed")
def test_command_line_end_to_end(june, tmp_path: Path, capsys) -> None:
    d, f, _ = june
    fs = 8000
    x = synth_hum(f, T1, 1200, fs, np.random.default_rng(9), noise=0.2)
    wav = tmp_path / "clip.wav"
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(fs)
        w.writeframes((x / np.abs(x).max() * 0.9 * 32767).astype("<i2").tobytes())

    # 13:40 UTC in June is 14:40 BST, the UK clock time a claim would give.
    assert main([str(wav), "--claim", "2021-06-17 14:40", "--ref-dir", str(d)]) == 0
    text = capsys.readouterr().out
    assert "2021-06-17 13:40:00 UTC = 14:40:00 UK time" in text
    assert "SUPPORTED" in text and "CONSISTENT" in text

    argv = [str(wav), "--claim", "2021-06-10 14:40", "--ref-dir", str(d), "--json"]
    assert main(argv) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["claim"]["verdict"] == "contradicted"
    assert out["claim"]["error_s"] == 7 * DAY
    assert out["edits"]["verdict"] == "consistent"


def test_command_line_needs_a_search_window(tmp_path: Path) -> None:
    clip = tmp_path / "x.wav"
    clip.touch()
    with pytest.raises(SystemExit) as e:
        main([str(clip), "--ref-dir", str(tmp_path)])
    assert e.value.code == 2
