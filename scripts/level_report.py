"""Does checking the hum's level help? (D38)

Usage:
    uv run scripts/level_report.py [out/level/results.csv]

Reads a sweep run with level gates (scripts/degradation_sweep.py --out
out/level) and compares, for the same clips, shape-only matching with each
gate (the clip's average frequency must be within +-tol of the grid's over
the same seconds):
1. how far the level of the extracted hum is from the truth (sets the gate);
2. how often each finds the right second, by clip length and band SNR;
3. confidence: the threshold re-measured for each gate from the absent
   searches (1 % false matches), and how many right answers then pass it;
   thresholds set on even-numbered clips are checked on odd-numbered ones.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from enfmatch.match import CONFIDENCE_FP_TARGET, fisher_margin

ROOT = Path(__file__).resolve().parent.parent
NEW_CONDITIONS = (
    "bursts",
    "non-grid tone",
    "bursts + tone",
    "partial tone",
)  # D41
VARIANTS = {
    "shape": "",
    "+-2 mHz": "_L2",
    "+-5 mHz": "_L5",
    "+-10 mHz": "_L10",
    "+-20 mHz": "_L20",
}
LENGTHS = [30, 60, 120, 300, 600, 1200]


def pct(x) -> str:
    return "  -  " if pd.isna(x) else f"{100 * x:5.1f}"


def table(title: str, t: pd.DataFrame) -> None:
    print(title)
    print(t.map(pct).to_string(), "\n")


def margin(d: pd.DataFrame, suf: str) -> pd.Series:
    return pd.Series(
        fisher_margin(d[f"r_best{suf}"], d[f"r_wrong{suf}"]), index=d.index
    )


def thresholds(absent: pd.DataFrame, suf: str) -> pd.Series:
    """99th percentile of the absent Fisher-z margin at each clip length.

    A missing margin (no wrong offset left, or every offset gated out) counts
    as passing nothing, so it's set to -inf, not dropped."""
    m = margin(absent, suf).fillna(-np.inf)
    return m.groupby(absent["length_s"]).quantile(1 - CONFIDENCE_FP_TARGET)


def main() -> None:
    path = (
        Path(sys.argv[1])
        if len(sys.argv) > 1
        else ROOT / "out" / "level" / "results.csv"
    )
    d = pd.read_csv(path)
    # Later sweeps add cleaned rows and the D41 conditions; this report is
    # about step 4's damage, as extracted.
    if "cleanup" in d:
        d = d[(d.cleanup == 0) & ~d.condition.isin(NEW_CONDITIONS)]
    d = d[d["r_best"].notna()].copy()
    pres, absent = d[d.search == "month"].copy(), d[d.search == "absent"].copy()
    print(f"{len(pres)} clips, {len(absent)} absent searches from {path}\n")

    # 1. Level error at the true start ---------------------------------------
    gap = pres["level_gap_hz"].abs() * 1000
    print("Level gap at the true start, |clip - grid| in mHz (percentiles):")
    q = gap.groupby([pres["condition"], pres["snr_db"]]).quantile([0.5, 0.9, 0.99])
    print(q.unstack().round(2).unstack("snr_db").to_string(), "\n")
    for name, suf in VARIANTS.items():
        if suf:
            tol = {"_L2": 2, "_L5": 5, "_L10": 10, "_L20": 20}[suf]
            print(
                f"  true start kept by {name}: "
                f"{100 * (gap <= tol).mean():.1f} % of clips"
            )
    print()
    for name, suf in VARIANTS.items():
        if suf:
            k = d[f"kept{suf}"].mean()
            print(f"  share of a month's offsets kept by {name}: {100 * k:.1f} %")
    print()

    # 2. Accuracy ----------------------------------------------------------------
    groups = {
        "single damage (all but phone)": pres[pres.condition != "phone (all)"],
        "phone (all)": pres[pres.condition == "phone (all)"],
    }
    for gname, g in groups.items():
        for snr in (30, 20, 10, 0):
            gs = g[g.snr_db == snr]
            if gs.empty:
                continue
            rows = {}
            for name, suf in VARIANTS.items():
                rows[name] = (
                    (gs[f"error_s{suf}"].abs() <= 1).groupby(gs["length_s"]).mean()
                )
            table(
                f"Right within +-1 s, month search, {gname}, band SNR {snr:+d} dB:",
                pd.DataFrame(rows).T.reindex(columns=LENGTHS),
            )
    for name, suf in VARIANTS.items():
        right = pres[f"error_s{suf}"].abs() <= 1
        print(f"  all clips right, {name}: {100 * right.mean():.1f} %")
    print()

    # 3. Confidence, re-measured per gate -----------------------------------------
    for name, suf in VARIANTS.items():
        thr = thresholds(absent, suf)
        m = margin(pres, suf).fillna(-np.inf)
        conf = m > pres["length_s"].map(thr)
        right = pres[f"error_s{suf}"].abs() <= 1
        t = pd.DataFrame(
            {
                "threshold": thr,
                "right": right.groupby(pres["length_s"]).mean(),
                "right+conf": (right & conf).groupby(pres["length_s"]).mean(),
                "wrong+conf": (~right & conf).groupby(pres["length_s"]).mean(),
            }
        ).T.reindex(columns=LENGTHS)
        print(f"Confidence with {name} (threshold = 99th pct of absent margin):")
        print(
            pd.concat(
                [t.loc[["threshold"]].round(3).astype(str),
                 t.drop(index="threshold").map(pct)]
            ).to_string(), "\n",
        )  # fmt: skip
        # held out: thresholds from even reps, false-pass rate on odd reps
        even, odd = absent[absent.rep % 2 == 0], absent[absent.rep % 2 == 1]
        thr_e = thresholds(even, suf)
        mo = margin(odd, suf).fillna(-np.inf)
        fp = (mo > odd["length_s"].map(thr_e)).groupby(odd["length_s"]).mean()
        print(
            "  held out, absent searches passing: "
            + ", ".join(f"{k}s {100 * v:.1f} %" for k, v in fp.items())
            + "\n"
        )


if __name__ == "__main__":
    main()
