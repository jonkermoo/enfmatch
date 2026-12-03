"""Realistic damage and the cleanup: accuracy and confidence (D40, D41).

Usage:
    uv run scripts/realistic_report.py [out/realistic/results.csv]
        [--extra out/realistic-extra/results.csv]

Reads a sweep run by `scripts/degradation_sweep.py --no-level --out
out/realistic` (every search done on the readings as extracted, cleanup 0,
and with wild readings dropped, cleanup 1) and prints:
1. how many readings each damage makes wild (the real clips: 11-48 %);
2. how often the month search is right (within +-1 s), per damage, with and
   without the cleanup;
3. confidence with today's thresholds (`match.confidence`, D27): how many
   searches of a month the clip isn't in ("absent") pass, and how many
   answers are wrong but confident;
4. the thresholds re-measured on all the damage (99th percentile of the
   absent Fisher-z margin per clip length, as D27), set on even-numbered
   clips and checked on odd ones, and on the extra run if given (more clips
   of the new damage, none used to set anything);
5. the same accuracy and confidence counts under the re-measured thresholds.
"Whole clips" are 20 minutes; "pieces" are 5-minute clips, the length the
next session will date pieces at.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from enfmatch.match import CONFIDENCE_FP_TARGET, confidence, fisher_margin

ROOT = Path(__file__).resolve().parent.parent
LENGTHS = [30, 60, 120, 300, 600, 1200]
KEY = [300, 1200]  # 5-minute pieces, 20-minute whole clips
NEW = ["bursts", "non-grid tone", "bursts + tone", "partial tone"]
CLEAR = [30, 20, 10]  # band SNRs where step 4's clips had a usable hum


def pct(x) -> str:
    return "  -  " if pd.isna(x) else f"{100 * x:5.1f}"


def show(title: str, t: pd.DataFrame) -> None:
    print(title)
    print(t.map(pct).to_string(), "\n")


def margin(d: pd.DataFrame) -> pd.Series:
    """Fisher-z margin; no wrong offset left counts as passing nothing."""
    m = pd.Series(fisher_margin(d["r_best"], d["r_wrong"]), index=d.index)
    return m.fillna(-np.inf)


def thresholds(absent: pd.DataFrame) -> pd.DataFrame:
    """99th percentile of the absent margin, per cleanup and clip length."""
    return (
        margin(absent)
        .groupby([absent["cleanup"], absent["length_s"]])
        .quantile(1 - CONFIDENCE_FP_TARGET)
    )


def passes(d: pd.DataFrame, thr: pd.Series) -> pd.Series:
    key = pd.MultiIndex.from_arrays([d["cleanup"], d["length_s"]])
    return pd.Series(margin(d).to_numpy() > thr.reindex(key).to_numpy(), index=d.index)


def by_cond(s: pd.Series, d: pd.DataFrame, lengths=KEY) -> pd.DataFrame:
    """Mean of s per condition (rows) x cleanup and length (columns)."""
    t = s.groupby([d["condition"], d["cleanup"], d["length_s"]]).mean().unstack([1, 2])
    cols = [(c, n) for n in lengths for c in (0, 1) if (c, n) in t.columns]
    t = t.reindex(columns=cols)
    t.columns = [
        f"{n // 60 or n}{'m' if n >= 60 else 's'} {'clean' if c else 'raw'}"
        for c, n in cols
    ]
    order = [c for c in dict.fromkeys(d["condition"])]
    return t.reindex(order)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument(
        "path", nargs="?", type=Path, default=ROOT / "out/realistic/results.csv"
    )
    p.add_argument(
        "--extra", type=Path, action="append", help="a held-out run (repeatable)"
    )
    a = p.parse_args()
    d = pd.read_csv(a.path)
    d = d[d["r_best"].notna()].copy()
    d["right"] = d["error_s"].abs() <= 1
    d["conf_now"] = pd.Series(
        confidence(d["r_best"], d["r_wrong"], d["n_valid"]) >= 1, index=d.index
    )
    month, absent = d[d.search == "month"], d[d.search == "absent"]
    print(
        f"{month.rep.size // 2} clips, {len(absent) // 2} absent searches (x2: raw, cleaned) from {a.path}\n"
    )

    # 1. Wild readings ----------------------------------------------------------
    raw = month[month.cleanup == 0]
    w = raw[raw.snr_db.isin(CLEAR)]
    q = (
        w.groupby("condition")[["wild_share", "wild_truth"]]
        .quantile([0.1, 0.5, 0.9])
        .unstack()
    )
    print(
        "Wild readings, band SNR +10 to +30 dB (share of readings; 10th/50th/90th pct)"
    )
    print(
        "  wild_share: >20 mHz from their 31 s median (what the cleanup drops; real clips 11-48 %)"
    )
    print("  wild_truth: >20 mHz from the true grid curve")
    print(
        (100 * q).round(1).reindex(list(dict.fromkeys(w.condition))).to_string(), "\n"
    )
    tone = raw[raw.condition.isin(["non-grid tone", "bursts + tone"])]
    print(
        "Tone share of the clip, mean by length:",
        (tone.groupby("length_s").tone_share.mean().round(2).to_dict()),
        "\n",
    )

    # 2. Accuracy ----------------------------------------------------------------
    for label, snrs in (("+10 to +30 dB", CLEAR), ("0 dB", [0]), ("all SNRs", None)):
        m = month if snrs is None else month[month.snr_db.isin(snrs)]
        show(
            f"Right within +-1 s, month search, band SNR {label} (% of clips):",
            by_cond(m["right"], m),
        )

    # 3. Confidence with today's thresholds (D27) --------------------------------
    show(
        "Today's thresholds: absent searches passing as confident (target 1 %):",
        by_cond(absent["conf_now"], absent),
    )
    show(
        "Today's thresholds: month search wrong but confident (% of clips, all SNRs):",
        by_cond(~month["right"] & month["conf_now"], month),
    )

    # 4. Thresholds re-measured on all the damage ---------------------------------
    thr = thresholds(absent)
    print(
        "Re-measured thresholds (99th pct of absent Fisher-z margin, all 10 conditions):"
    )
    print(thr.unstack(0).rename(columns={0: "raw", 1: "cleaned"}).round(3).to_string())
    print(
        "  today's table (D27):",
        dict(zip(LENGTHS, ["never", "never", 0.246, 0.193, 0.196, 0.189], strict=True)),
        "\n",
    )
    even, odd = absent[absent.rep % 2 == 0], absent[absent.rep % 2 == 1]
    held = passes(odd, thresholds(even))
    show(
        "Held out (set on even clips, tested on odd): absent passing (%):",
        by_cond(held, odd, LENGTHS),
    )
    old = absent[~absent.condition.isin(NEW)]
    thr_old = thresholds(old)
    print("Thresholds from step 4's damage only (the 7 old conditions):")
    print(
        thr_old.unstack(0)
        .rename(columns={0: "raw", 1: "cleaned"})
        .round(3)
        .to_string(),
        "\n",
    )
    new_abs = absent[absent.condition.isin(NEW)]
    show(
        "New damage's absent searches passing step-4-only thresholds (%):",
        by_cond(passes(new_abs, thr_old), new_abs, LENGTHS),
    )
    extras = []
    for path in a.extra or []:
        x = pd.read_csv(path)
        x = x[x["r_best"].notna()].copy()
        x["right"] = x["error_s"].abs() <= 1
        xa, xm = x[x.search == "absent"], x[x.search == "month"]
        print(
            f"Held-out run {path}: {xm.rep.size // 2} clips, "
            f"{len(xa) // 2} absent searches x2"
        )
        show(
            "  absent passing the re-measured thresholds (%):",
            by_cond(passes(xa, thr), xa),
        )
        today = confidence(xa.r_best, xa.r_wrong, xa.n_valid) >= 1
        show(
            "  absent passing today's thresholds (%):",
            by_cond(pd.Series(today, index=xa.index), xa),
        )
        extras.append(x)
    every = pd.concat([d, *extras], ignore_index=True)
    both = every[every.search == "month"].copy()

    # 5. Under the re-measured thresholds -----------------------------------------
    # Wrong splits in two: "near" is the right place a few seconds off (2-30 s),
    # harmless for dating; "elsewhere" is a different time altogether.
    conf = passes(both, thr)
    err = both["error_s"].abs()
    near, elsewhere = (err > 1) & (err <= 30), err > 30
    for label, snrs in (("+10 to +30 dB", CLEAR), ("all SNRs", None)):
        k = both.index if snrs is None else both.index[both.snr_db.isin(snrs)]
        b, c = both.loc[k], conf.loc[k]
        show(
            f"Re-measured: right (+-1 s) and confident, band SNR {label} (%):",
            by_cond(b["right"] & c, b),
        )
        show(
            f"Re-measured: confident, right place but 2-30 s off, {label} (%):",
            by_cond(near.loc[k] & c, b),
        )
        show(
            f"Re-measured: confident and ELSEWHERE (> 30 s off), {label} (%):",
            by_cond(elsewhere.loc[k] & c, b),
        )
    sw = both[both.tone_share >= 1]
    if len(sw):
        c = conf.loc[sw.index]
        print(
            "Clips taken over whole by the tone (no grid hum to find): "
            f"{len(sw) // 2} clips; confident (all wrong): "
            f"raw {100 * c[sw.cleanup == 0].mean():.1f} %, "
            f"cleaned {100 * c[sw.cleanup == 1].mean():.1f} %\n"
        )

    # 6. Summary over every condition ---------------------------------------------
    # A possible guard (not in the code, D42): with more than half the readings
    # wild, the median the cleanup trusts is itself wild, so refuse confidence.
    guard = both["wild_share"] <= 0.5
    ab = every[every.search == "absent"]
    ab_pass = passes(ab, thr)
    ab_guard = ab_pass & (ab["wild_share"] <= 0.5)
    rows = {}
    for cl in (0, 1):
        for n in KEY:
            m = (both.cleanup == cl) & (both.length_s == n)
            am = (ab.cleanup == cl) & (ab.length_s == n)
            ho = (odd.cleanup == cl) & (odd.length_s == n)
            name = f"{n // 60} min {'cleaned' if cl else 'raw'}"
            rows[name] = {
                "clips": int(m.sum()),
                "absent passing (held out, even->odd)": held[ho].mean(),
                "absent passing (all runs)": ab_pass[am].mean(),
                "right+conf": (both.right & conf)[m].mean(),
                "near+conf": (near & conf)[m].mean(),
                "elsewhere+conf": (elsewhere & conf)[m].mean(),
                "elsewhere+conf, guard": (elsewhere & conf & guard)[m].mean(),
                "absent passing, guard": ab_guard[am].mean(),
                "right+conf, guard": (both.right & conf & guard)[m].mean(),
            }
    t = pd.DataFrame(rows)
    t.loc["clips"] = t.loc["clips"] / 100  # printed as a plain count by pct()
    print("Summary, all conditions and SNRs pooled (%; 'clips' is a count):")
    print(t.map(pct).to_string(), "\n")
    n = both.groupby(["condition", "cleanup", "length_s"]).size().unstack([1, 2])
    print("Clips per cell above (month search):")
    print(n.reindex(columns=[(c, L) for L in KEY for c in (0, 1)]).to_string())


if __name__ == "__main__":
    main()
