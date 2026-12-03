"""Step 4 report: accuracy tables and charts, and the confidence threshold.

Usage:
    uv run scripts/step4_report.py [out/step4/results.csv]

Reads the sweep's results (scripts/degradation_sweep.py) and:
1. Tabulates how often the answer is right (within +-1 s) by damage, band SNR
   and clip length, for a one-day and a one-month search.
2. Compares candidate confidence measures (D27): for each, the threshold that
   at most 1 % of "absent" searches (clip not in the searched month) pass,
   and how many right answers pass it.
3. Measures how much D10's 80 % rule could matter: the share of offsets in
   each month whose window touches a masked second.
4. Draws the charts into docs/figures/ (committed: they go in the README).
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

from enfmatch.match import CONFIDENCE_FP_TARGET, confidence
from enfmatch.reference import load_month

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # after matplotlib.use(): backend must be chosen first

ROOT = Path(__file__).resolve().parent.parent
NEW_CONDITIONS = (
    "bursts",
    "non-grid tone",
    "bursts + tone",
    "partial tone",
)  # D41
FIG = ROOT / "docs" / "figures"
REF = ROOT / "data" / "reference" / "uk"

# Chart colours (dataviz reference palette): ink, grid, a blue ramp for the
# ordered clip lengths (light = short), categorical blue/orange for two groups.
INK, INK2, GRID, AXIS, SURFACE = "#0b0b0b", "#52514e", "#e1e0d9", "#c3c2b7", "#fcfcfb"
LENGTH_RAMP = ["#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]
BLUE, ORANGE = "#2a78d6", "#eb6834"


def style(ax: plt.Axes) -> None:
    ax.set_facecolor(SURFACE)
    ax.grid(True, color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(AXIS)
    ax.tick_params(colors=INK2, labelsize=8)


def candidates(d: pd.DataFrame) -> dict[str, pd.Series]:
    """Confidence measures computed from what match() reports."""
    n = d["n_valid"].clip(lower=3)
    r1, r2 = (
        d["r_best"].clip(-0.999999, 0.999999),
        d["r_wrong"].clip(-0.999999, 0.999999),
    )
    return {
        "best r": d["r_best"],
        "margin (r best - r best wrong)": d["r_best"] - d["r_wrong"],
        "peak height (sd above all offsets)": (d["r_best"] - d["scores_mean"])
        / d["scores_std"],
        "Fisher-z margin x sqrt(n)": (np.arctanh(r1) - np.arctanh(r2)) * np.sqrt(n),
    }


def main() -> None:
    path = (
        Path(sys.argv[1])
        if len(sys.argv) > 1
        else ROOT / "out" / "step4" / "results.csv"
    )
    d = pd.read_csv(path)
    # Later sweeps add cleaned rows and the D41 conditions; this report is
    # about step 4's damage, as extracted.
    if "cleanup" in d:
        d = d[(d.cleanup == 0) & ~d.condition.isin(NEW_CONDITIONS)]
    d = d[d["r_best"].notna()].copy()
    d["right"] = d["error_s"].abs() <= 1
    d["near"] = d["error_s"].abs() <= 30  # found the right place, not the exact second
    pres, absent = d[d.search == "month"], d[d.search == "absent"]
    day = d[d.search == "day"]
    print(f"{d.groupby(['search']).size().to_dict()} searches from {path.name}\n")

    # 1. Accuracy tables -------------------------------------------------------
    for name, sub in (("month", pres), ("day", day)):
        t = sub.pivot_table(
            index=["condition", "snr_db"],
            columns="length_s",
            values="right",
            aggfunc="mean",
        )
        print(f"Right within +-1 s, searching one {name} (share of clips):")
        print((100 * t).round(0).astype(int).to_string(), "\n")
    t = pres.pivot_table(
        index="snr_db", columns="length_s", values="near", aggfunc="mean"
    )
    print("Within +-30 s, searching one month, all conditions but 'phone (all)':")
    sub = pres[pres.condition != "phone (all)"]
    t = sub.pivot_table(
        index="snr_db", columns="length_s", values="near", aggfunc="mean"
    )
    print((100 * t).round(0).astype(int).to_string(), "\n")
    print("Harmonic chosen (share of clips, all SNRs):")
    h = (
        pres.groupby("condition")["harmonic"]
        .value_counts(normalize=True)
        .unstack(fill_value=0)
    )
    print((100 * h).round(0).astype(int).to_string(), "\n")

    # 2. Confidence measures ---------------------------------------------------
    print(f"Confidence measures at <= {100 * CONFIDENCE_FP_TARGET:g} % false matches:")
    cp, ca = candidates(pres), candidates(absent)
    rows = []
    for k in cp:
        thr = float(np.nanquantile(ca[k], 1 - CONFIDENCE_FP_TARGET))
        passed = cp[k] > thr
        rows.append(
            {
                "measure": k,
                "threshold": round(thr, 3),
                "right and confident %": round(100 * (passed & pres.right).mean(), 1),
                "wrong but confident %": round(100 * (passed & ~pres.right).mean(), 2),
                "absent passing %": round(100 * (ca[k] > thr).mean(), 2),
            }
        )
    print(pd.DataFrame(rows).to_string(index=False), "\n")

    def conf(x: pd.DataFrame) -> pd.Series:
        return pd.Series(confidence(x.r_best, x.r_wrong, x.n_valid), index=x.index)

    conf_p, conf_a = conf(pres), conf(absent)
    ok_p = conf_p >= 1.0
    print("Chosen measure (enfmatch.match.confidence), per clip length:")
    per = pd.DataFrame(
        {
            "absent passing %": (conf_a >= 1.0).groupby(absent.length_s).mean() * 100,
            "right, confident %": (ok_p & pres.right).groupby(pres.length_s).mean()
            * 100,
            "right, not confident %": (~ok_p & pres.right).groupby(pres.length_s).mean()
            * 100,
            "wrong, confident %": (ok_p & ~pres.right).groupby(pres.length_s).mean()
            * 100,
            "absent searches": absent.groupby("length_s").size(),
        }
    ).round(2)
    print(per.to_string(), "\n")
    n_abs = len(absent)
    k_fp = int((conf_a >= 1.0).sum())
    print(f"Absent searches passing: {k_fp} of {n_abs}")
    wrong_conf = pres[ok_p & ~pres.right]
    if len(wrong_conf):
        print("Confident but wrong (month search):")
        cols = [
            "condition",
            "snr_db",
            "length_s",
            "month",
            "error_s",
            "r_best",
            "r_wrong",
        ]
        print(wrong_conf[cols].to_string(index=False))
    print()

    # 3. How often the 80 % rule can bind ---------------------------------------
    print("Offsets whose window touches a masked second (D10's 80 % rule):")
    for m in sorted(p.stem for p in REF.glob("????-??.npy")):
        nan = np.isnan(load_month(REF, m)).astype(np.int32)
        c = np.concatenate(([0], np.cumsum(nan)))
        for L in (300, 1200):
            hit = c[L:] - c[:-L]
            share_any, share_80 = (hit > 0).mean(), (hit > 0.2 * L).mean()
            if share_any > 0.005:
                print(f"  {m} {L:5d} s clips: any masked {100 * share_any:5.2f} %,"
                      f" below 80 % valid {100 * share_80:5.3f} %")  # fmt: skip
    print("  (months not listed: under 0.5 % of offsets touch a masked second)\n")

    # 4. Charts ----------------------------------------------------------------
    FIG.mkdir(parents=True, exist_ok=True)
    conds = list(dict.fromkeys(pres.condition))
    lengths = sorted(pres.length_s.unique())
    fig, axes = plt.subplots(2, 4, figsize=(13, 6.2), sharex=True, sharey=True)
    fig.patch.set_facecolor(SURFACE)
    for ax, c in zip(axes.flat, conds, strict=False):
        style(ax)
        sub = pres[pres.condition == c]
        for L, col in zip(lengths, LENGTH_RAMP, strict=True):
            s = sub[sub.length_s == L].groupby("snr_db")["right"].mean() * 100
            ax.plot(s.index, s.values, color=col, linewidth=2, marker="o", markersize=4)
        ax.set_title(c, fontsize=10, color=INK, loc="left")
        ax.set_ylim(-3, 103)
    ax_leg = axes.flat[len(conds)]
    ax_leg.axis("off")
    for L, col in zip(lengths, LENGTH_RAMP, strict=True):
        label = f"{L // 60} min" if L >= 60 else f"{L} s"
        ax_leg.plot(
            [], [], color=col, linewidth=2, marker="o", markersize=4, label=label
        )
    ax_leg.legend(title="Clip length", loc="center", frameon=False, fontsize=9)
    for ax in axes[1]:
        ax.set_xlabel("Hum SNR in a 1 Hz band (dB)", fontsize=9, color=INK2)
    for ax in axes[:, 0]:
        ax.set_ylabel("Right within ±1 s (%)", fontsize=9, color=INK2)
    fig.suptitle(
        "Accuracy under damage, searching a whole month (synthetic clips from NESO data)",
        fontsize=11, color=INK, x=0.01, ha="left",
    )  # fmt: skip
    fig.tight_layout()
    fig.savefig(FIG / "step4-accuracy.png", dpi=150, facecolor=SURFACE)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4))
    fig.patch.set_facecolor(SURFACE)
    style(ax)
    top = 12.0  # larger values are piled into the last bin, labelled "12+"
    bins = np.linspace(-0.5, top, 51)
    for vals, col, lab in (
        (conf_a, ORANGE, f"clip not in the searched month ({len(conf_a):,} searches)"),
        (conf_p[pres.right], BLUE,
         f"clip in the month, found at the right second ({int(pres.right.sum()):,})"),
    ):  # fmt: skip
        w = np.full(vals.notna().sum(), 100 / max(1, vals.notna().sum()))
        ax.hist(vals.dropna().clip(bins[0], top - 1e-9), bins, weights=w,
                histtype="step", linewidth=2, color=col, label=lab)  # fmt: skip
    ax.set_xticks(
        [0, 1, 2, 4, 6, 8, 10, 12], ["0", "1", "2", "4", "6", "8", "10", "12+"]
    )
    ax.axvline(1.0, color=INK, linewidth=1)
    ax.text(1.05, ax.get_ylim()[1] * 0.92, "confident from here", fontsize=8, color=INK)
    ax.set_xlabel("Confidence (1 = the threshold; see D27)", fontsize=9, color=INK2)
    ax.set_ylabel("Share of searches (%)", fontsize=9, color=INK2)
    ax.legend(frameon=False, fontsize=8, loc="upper right")
    ax.set_title(
        "A false match rarely looks confident", fontsize=11, color=INK, loc="left"
    )
    fig.tight_layout()
    fig.savefig(FIG / "step4-confidence.png", dpi=150, facecolor=SURFACE)
    plt.close(fig)
    print(f"Charts: {FIG.relative_to(ROOT)}/step4-accuracy.png, step4-confidence.png")


if __name__ == "__main__":
    main()
