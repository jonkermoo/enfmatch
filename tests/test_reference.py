"""NESO parsing (D7, D12 guard) and the bad-second masks (D10, D13)."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from enfmatch.reference import (
    ReferenceFormatError,
    clean,
    default_after_hold_mask,
    frozen_mask,
    ingest_csv,
    load_month,
    read_neso_csv,
    spike_mask,
)

FEB_2021_S = 28 * 86_400  # a short month keeps the fixture small


def write_csv(path: Path, times: list[str], values: np.ndarray) -> Path:
    pd.DataFrame({"dtm": times, "f": values}).to_csv(path, index=False)
    return path


def feb_2021(fmt: str, offset: str = "") -> list[str]:
    t = pd.date_range("2021-02-01", periods=FEB_2021_S, freq="s")
    return list(t.strftime(fmt) + offset)


def wander(n: int, seed: int = 0) -> np.ndarray:
    """Values that change every second, so no frozen run or spike by accident."""
    rng = np.random.default_rng(seed)
    return np.round(50 + np.cumsum(rng.choice([-0.001, 0.001], n)), 3)


# --- parsing ---------------------------------------------------------------


def test_utc_file_lands_on_the_second_grid(tmp_path: Path) -> None:
    f = wander(FEB_2021_S)
    csv = write_csv(tmp_path / "f.csv", feb_2021("%Y-%m-%d %H:%M:%S"), f)
    start, out = read_neso_csv(csv)
    assert start == pd.Timestamp("2021-02-01", tz="UTC")
    np.testing.assert_array_equal(out, f)


def test_bare_date_midnights_mean_00_00_00(tmp_path: Path) -> None:
    """From 2026-08 NESO writes each midnight as a bare date. Each must land
    on that day's first second, not be dropped or shift the day after it."""
    times = [t[:10] if t.endswith("00:00:00") else t
             for t in feb_2021("%Y-%m-%d %H:%M:%S")]  # fmt: skip
    f = wander(FEB_2021_S)
    start, out = read_neso_csv(write_csv(tmp_path / "f.csv", times, f))
    assert start == pd.Timestamp("2021-02-01", tz="UTC")
    np.testing.assert_array_equal(out, f)


def test_bare_dates_in_an_offset_file_are_still_refused(tmp_path: Path) -> None:
    times = feb_2021("%Y-%m-%d %H:%M:%S", " +0000")
    times[86_400] = "2021-02-02"
    with pytest.raises(ReferenceFormatError, match="mixed"):
        read_neso_csv(write_csv(tmp_path / "f.csv", times, wander(FEB_2021_S)))


def test_offset_file_is_converted_to_utc(tmp_path: Path) -> None:
    # Local summer time (+0100) one hour ahead: 01:00 local is 00:00 UTC.
    t = pd.date_range("2021-02-01 01:00", periods=FEB_2021_S, freq="s")
    times = list(t.strftime("%Y-%m-%d %H:%M:%S") + " +0100")
    f = wander(FEB_2021_S)
    start, out = read_neso_csv(write_csv(tmp_path / "f.csv", times, f))
    assert start == pd.Timestamp("2021-02-01", tz="UTC")
    np.testing.assert_array_equal(out, f)


def test_rows_are_placed_by_time_not_by_order(tmp_path: Path) -> None:
    times = feb_2021("%Y-%m-%d %H:%M:%S")
    f = wander(FEB_2021_S)
    times[0], times[1] = times[1], times[0]  # swap the first two rows' times
    _, out = read_neso_csv(write_csv(tmp_path / "f.csv", times, f))
    assert out[0] == f[1] and out[1] == f[0]


def test_day_first_2014_format_is_rejected(tmp_path: Path) -> None:
    csv = write_csv(
        tmp_path / "f.csv", feb_2021("%d/%m/%Y %H:%M:%S"), wander(FEB_2021_S)
    )
    with pytest.raises(ReferenceFormatError, match="2014"):
        read_neso_csv(csv)


def test_missing_row_fails_loudly(tmp_path: Path) -> None:
    times, f = feb_2021("%Y-%m-%d %H:%M:%S"), wander(FEB_2021_S)
    csv = write_csv(tmp_path / "f.csv", times[:-1], f[:-1])
    with pytest.raises(ReferenceFormatError, match="rows"):
        read_neso_csv(csv)


def test_duplicate_second_fails_loudly(tmp_path: Path) -> None:
    times, f = feb_2021("%Y-%m-%d %H:%M:%S"), wander(FEB_2021_S)
    times[5] = times[4]  # right row count, but one second twice and one missing
    with pytest.raises(ReferenceFormatError, match="duplicate"):
        read_neso_csv(write_csv(tmp_path / "f.csv", times, f))


def test_row_from_another_month_fails_loudly(tmp_path: Path) -> None:
    times, f = feb_2021("%Y-%m-%d %H:%M:%S"), wander(FEB_2021_S)
    times[-1] = "2021-03-01 00:00:00"
    with pytest.raises(ReferenceFormatError, match="outside"):
        read_neso_csv(write_csv(tmp_path / "f.csv", times, f))


def test_ingest_writes_float32_month_with_nan_masks(tmp_path: Path) -> None:
    f = wander(FEB_2021_S)
    f[1000:1020] = f[1000]  # 20 s frozen stretch
    f[5000] = f[4999] + 0.030  # one-second spike
    f[5001] = f[4999] + 0.001
    csv = write_csv(tmp_path / "f.csv", feb_2021("%Y-%m-%d %H:%M:%S"), f)
    report = ingest_csv(csv, tmp_path / "uk")
    assert report.path == tmp_path / "uk" / "2021-02.npy"
    assert (report.frozen_s, report.spike_s) == (20, 1)
    out = load_month(tmp_path / "uk", "2021-02")
    assert out.dtype == np.float32 and len(out) == FEB_2021_S
    assert np.isnan(out[1000:1020]).all() and np.isnan(out[5000])
    assert np.isnan(out).sum() == 21
    # Unmasked values are stored as the nearest float32, nothing else changed.
    keep = ~np.isnan(out)
    np.testing.assert_array_equal(out[keep], f[keep].astype(np.float32))


# --- D10 frozen stretches ---------------------------------------------------


def test_frozen_mask_threshold_is_15_seconds() -> None:
    f = wander(200)
    f[50:64] = f[50]  # 14 s: natural, kept
    f[100:115] = f[100]  # 15 s: fault, masked
    m = frozen_mask(f)
    assert not m[50:64].any()
    assert m[100:115].all() and m.sum() == 15


def test_coarse_data_uses_20_seconds() -> None:
    rng = np.random.default_rng(1)
    f = np.round(50 + np.cumsum(rng.choice([-0.0025, 0.0025], 300)), 4)
    f[100:118] = f[100]  # 18 s: under the coarse threshold
    f[200:220] = f[200]  # 20 s
    m = frozen_mask(f)
    assert not m[100:118].any() and m[200:220].all()


def test_nan_does_not_join_a_run() -> None:
    f = wander(100)
    f[10:40] = np.nan
    assert not frozen_mask(f).any()


# --- D13 spikes -----------------------------------------------------------------


@pytest.mark.parametrize("sign", [1, -1])
def test_spike_up_or_down_is_masked(sign: int) -> None:
    f = wander(50)
    f[20] = f[19] + sign * 0.025
    f[21] = f[19] + 0.002  # neighbours agree to 2 mHz
    m = spike_mask(f)
    assert m[20] and m.sum() == 1


def test_small_spike_is_kept() -> None:
    f = wander(50)
    f[20] = f[19] + 0.019
    f[21] = f[19]
    assert not spike_mask(f).any()


def test_step_change_is_not_a_spike() -> None:
    f = wander(50)
    f[20:] += 0.040  # a real jump that stays: neighbours of 20 disagree
    assert not spike_mask(f).any()


def test_spike_with_disagreeing_neighbours_is_kept() -> None:
    f = wander(50)
    f[20] = f[19] + 0.040
    f[21] = f[19] + 0.015  # neighbours 15 mHz apart: a fast move, not a glitch
    assert not spike_mask(f).any()


def test_hold_ended_by_50_000_is_masked_with_the_hold() -> None:
    # The 6 Mar 2020 15:46:54 signature: 13 s at 49.956, then 50.000, then 49.940.
    f = wander(60) - 0.05
    f[20:33] = 49.956
    f[33] = 50.000
    f[34] = 49.940
    m = default_after_hold_mask(f)
    assert m[20:34].all() and m.sum() == 14
    _, masks = clean(f)
    assert masks.any[20:34].all()


def test_50_000_after_ordinary_readings_is_kept() -> None:
    f = wander(60) - 0.05
    f[33] = 50.000
    assert not default_after_hold_mask(f).any()
