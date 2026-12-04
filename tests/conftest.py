"""Shared fixtures."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy import signal

from enfmatch.check import Span

JUNE = pd.Timestamp("2021-06-01", tz="UTC")
N_JUNE = 30 * 86_400


@pytest.fixture(scope="session")
def june(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, np.ndarray, Span]:
    """A fake June 2021 of grid-like wander (as in test_search), saved as a month."""
    rng = np.random.default_rng(66)
    f = 50.0 + signal.lfilter([1.0], [1.0, -0.997], rng.normal(0, 0.004, N_JUNE))
    f = (np.round(f / 0.001) * 0.001).astype(np.float32)
    d = tmp_path_factory.mktemp("june")
    np.save(d / "2021-06.npy", f)
    span = Span.load(d, JUNE, JUNE + pd.Timedelta(days=30))
    return d, f.astype(np.float64), span
