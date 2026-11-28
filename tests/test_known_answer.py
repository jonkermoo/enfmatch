"""End to end: synthetic hum -> extraction -> match must land within +-1 s.

This is the test that would have caught Heaton's 5 s bias on its first run
(D16). The first runs anywhere, on a made-up grid-like curve. The second uses
real NESO data (Dec 2020) and is skipped when that month hasn't been ingested
(reference data is never committed): run `uv run scripts/download_neso.py
2020-12` and `uv run scripts/ingest_neso.py data/reference/uk/f-2020-12.csv`.
"""

from pathlib import Path

import numpy as np
import pytest

from enfmatch.extract import extract_enf
from enfmatch.match import match
from enfmatch.reference import load_month
from enfmatch.synth import grid_like_curve, synth_hum

REF_DIR = Path(__file__).resolve().parent.parent / "data" / "reference" / "uk"


@pytest.mark.parametrize("start", [1234, 20_000, 51_017])
def test_synthetic_curve_lands_within_one_second(start: int) -> None:
    rng = np.random.default_rng(start)
    ref = grid_like_curve(86_400, rng)
    x = synth_hum(ref, start, 300, 1000, rng)
    m = match(extract_enf(x, 1000).freq, ref)
    assert abs(m.offset - start) <= 1


@pytest.mark.skipif(
    not (REF_DIR / "2020-12.npy").exists(), reason="2020-12 not ingested"
)
@pytest.mark.parametrize(
    ("day", "second", "length"),
    [(22, 40_000, 600), (8, 30_000, 300), (15, 30_000, 1200)],
)
def test_neso_clip_lands_within_one_second_searching_the_month(
    day: int, second: int, length: int
) -> None:
    ref = load_month(REF_DIR, "2020-12").astype(np.float64)
    start = (day - 1) * 86_400 + second
    assert not np.isnan(ref[start : start + length + 1]).any()  # clean stretch
    rng = np.random.default_rng(day)
    x = synth_hum(ref, start, length, 1000, rng)
    m = match(extract_enf(x, 1000).freq, ref)
    assert abs(m.offset - start) <= 1, f"off by {m.offset - start} s"
