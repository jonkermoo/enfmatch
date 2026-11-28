"""Searching across months: a clip near midnight at a month's end must be found.

Guard tests: the joined span must keep every position equal to a time (an
off-by-one at the join would shift every answer after it), and a clip that
straddles the join must land on its true UTC second. Fake months are built
in a temporary folder so these always run; one more uses real NESO data at
the Nov/Dec 2020 boundary when both months are ingested.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy import signal

from enfmatch.extract import extract_enf
from enfmatch.match import search
from enfmatch.reference import load_span, months_between, uk_to_utc
from enfmatch.synth import synth_hum

REF_DIR = Path(__file__).resolve().parent.parent / "data" / "reference" / "uk"
JAN = pd.Timestamp("2021-01-01", tz="UTC")
N_JAN, N_FEB = 31 * 86_400, 28 * 86_400


def utc(s: str) -> pd.Timestamp:
    return pd.Timestamp(s, tz="UTC")


def test_months_between_stops_before_end() -> None:
    assert months_between(utc("2021-01-31 23:00"), utc("2021-02-01 00:00")) == [
        "2021-01"
    ]
    assert months_between(utc("2021-01-31 23:00"), utc("2021-02-01 00:00:01")) == [
        "2021-01",
        "2021-02",
    ]
    assert months_between(utc("2020-12-15"), utc("2021-02-02")) == [
        "2020-12",
        "2021-01",
        "2021-02",
    ]


@pytest.fixture(scope="module")
def counting_months(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Two months whose value at each second is its seconds since 1 Jan 2021."""
    d = tmp_path_factory.mktemp("count")
    np.save(d / "2021-01.npy", np.arange(N_JAN, dtype=np.float32))
    np.save(d / "2021-02.npy", np.arange(N_JAN, N_JAN + N_FEB, dtype=np.float32))
    return d


def test_span_across_the_join_keeps_position_equal_to_time(counting_months) -> None:
    start, end = utc("2021-01-31 23:59:00"), utc("2021-02-01 00:01:00")
    t0, ref = load_span(counting_months, start, end)
    assert t0 == start
    first = (start - JAN).total_seconds()
    np.testing.assert_array_equal(ref, first + np.arange(120))


def test_span_floors_and_ceils_to_whole_seconds(counting_months) -> None:
    t0, ref = load_span(
        counting_months, utc("2021-01-10 00:00:00.4"), utc("2021-01-10 00:00:02.2")
    )
    assert t0 == utc("2021-01-10")
    assert len(ref) == 3


def test_missing_month_is_an_error_not_a_gap(counting_months) -> None:
    with pytest.raises(FileNotFoundError, match="2021-03 not ingested"):
        load_span(counting_months, utc("2021-02-28 23:00"), utc("2021-03-01 01:00"))


@pytest.fixture(scope="module")
def grid_months(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, np.ndarray]:
    """Two months of a grid-like wander (fast AR(1) filter, like grid_like_curve)."""
    rng = np.random.default_rng(31)
    kicks = rng.normal(0, 0.004, N_JAN + N_FEB)
    f = 50.0 + signal.lfilter([1.0], [1.0, -0.997], kicks)
    f = (np.round(f / 0.001) * 0.001).astype(np.float32)
    d = tmp_path_factory.mktemp("grid")
    np.save(d / "2021-01.npy", f[:N_JAN])
    np.save(d / "2021-02.npy", f[N_JAN:])
    return d, f.astype(np.float64)


@pytest.mark.parametrize("before_midnight_s", [150, 290, 10])
def test_clip_straddling_the_month_join_is_found(
    before_midnight_s: int, grid_months
) -> None:
    d, f = grid_months
    true_start = N_JAN - before_midnight_s  # seconds since 1 Jan
    x = synth_hum(f, true_start, 300, 1000, np.random.default_rng(before_midnight_s))
    loc = search(extract_enf(x, 1000).freq, d, utc("2021-01-31"), utc("2021-02-02"))
    assert loc.time == JAN + pd.Timedelta(seconds=true_start)


@pytest.mark.skipif(
    not all((REF_DIR / f"{m}.npy").exists() for m in ("2020-11", "2020-12")),
    reason="2020-11 and 2020-12 not both ingested",
)
def test_neso_clip_across_nov_dec_2020_is_found() -> None:
    true = utc("2020-11-30 23:55:00")
    t0, ref = load_span(
        REF_DIR, true - pd.Timedelta(hours=1), true + pd.Timedelta(hours=1)
    )
    k = int((true - t0).total_seconds())
    assert not np.isnan(ref[k : k + 601]).any()  # clean stretch
    x = synth_hum(ref, k, 600, 1000, np.random.default_rng(0))
    loc = search(
        extract_enf(x, 1000).freq, REF_DIR, utc("2020-11-30"), utc("2020-12-02")
    )
    assert loc.time == true, f"off by {(loc.time - true).total_seconds()} s"


def test_uk_times_convert_to_utc_by_season() -> None:
    assert uk_to_utc("2020-12-22 14:05:00") == utc("2020-12-22 14:05:00")  # GMT
    assert uk_to_utc("2026-06-17 14:40:00") == utc("2026-06-17 13:40:00")  # BST
    assert uk_to_utc("2025-10-15 15:30:00") == utc("2025-10-15 14:30:00")  # BST
    assert uk_to_utc("2025-10-26 02:00:00") == utc("2025-10-26 02:00:00")  # GMT again
    with pytest.raises(Exception, match="(?i)ambiguous"):
        uk_to_utc("2025-10-26 01:30:00")  # happens twice when clocks go back
    with pytest.raises(Exception, match="(?i)nonexistent|not exist"):
        uk_to_utc("2026-03-29 01:30:00")  # skipped when clocks go forward
