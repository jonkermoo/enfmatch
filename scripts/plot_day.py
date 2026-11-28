"""Plot one UTC day of NESO grid frequency, plus a close-up of a few minutes.

Usage:
    uv run scripts/plot_day.py 2020-12-22 [--zoom 14:28] [--minutes 4]

Reads data/reference/uk/f-YYYY-MM.csv (run download_neso.py first) and writes
out/frequency-YYYY-MM-DD.png. The close-up draws every reading as a dot so the
1-second sampling and the 0.001 Hz steps are visible.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # file output only; no window
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
INK, MUTED, GRID, SERIES, FLAG = "#0b0b0b", "#52514e", "#e4e3df", "#2a78d6", "#eb6834"


def load_day(day: pd.Timestamp) -> pd.Series:
    path = ROOT / "data" / "reference" / "uk" / f"f-{day:%Y-%m}.csv"
    df = pd.read_csv(path, dtype={"dtm": str})
    has_offset = df["dtm"].str.contains(r"[+-]\d{4}$", regex=True).any()
    if has_offset:
        t = pd.to_datetime(df["dtm"], format="%Y-%m-%d %H:%M:%S %z", utc=True)
    else:  # 2020+ files: no offset, and the data are UTC (see docs/journal.md)
        t = pd.to_datetime(df["dtm"], format="%Y-%m-%d %H:%M:%S").dt.tz_localize("UTC")
    s = pd.Series(df["f"].to_numpy(), index=t)
    return s[day.strftime("%Y-%m-%d")]


def frozen_runs(
    s: pd.Series, min_len: int = 30
) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    """Stretches where the value doesn't change for min_len seconds or more."""
    run_id = (s.diff() != 0).cumsum()
    runs = s.groupby(run_id).agg(lambda x: (x.index[0], x.index[-1], len(x)))
    return [(a, b) for a, b, n in runs if n >= min_len]


def style(ax: plt.Axes) -> None:
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.tick_params(colors=MUTED, labelsize=9)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("day", help="UTC date, YYYY-MM-DD")
    p.add_argument(
        "--zoom", default="14:28", help="UTC start time of the close-up, HH:MM"
    )
    p.add_argument("--minutes", type=int, default=4, help="length of the close-up")
    args = p.parse_args()

    day = pd.Timestamp(args.day)
    s = load_day(day)
    z0 = pd.Timestamp(f"{args.day} {args.zoom}", tz="UTC")
    zoom = s[z0 : z0 + pd.Timedelta(minutes=args.minutes)]
    flags = frozen_runs(s)

    fig, (top, bottom) = plt.subplots(2, 1, figsize=(12, 7.5), height_ratios=[3, 2])
    fig.patch.set_facecolor("white")

    top.plot(s.index, s.to_numpy(), color=SERIES, linewidth=0.6)
    top.axhline(50, color=MUTED, linewidth=0.8, linestyle=(0, (4, 3)))
    top.axvspan(zoom.index[0], zoom.index[-1], color=GRID, alpha=0.9, zorder=0)
    top.set_title(
        f"GB grid frequency, {day:%a %d %b %Y} (UTC), one reading per second",
        loc="left",
        color=INK,
        fontsize=12,
    )
    top.set_ylabel("Hz", color=MUTED)
    top.xaxis.set_major_locator(mdates.HourLocator(byhour=range(0, 24, 3), tz="UTC"))
    top.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M", tz="UTC"))
    top.set_xlim(s.index[0], s.index[-1])
    top.annotate(
        "50 Hz nominal",
        (s.index[-1], 50),
        xytext=(-4, 4),
        textcoords="offset points",
        ha="right",
        color=MUTED,
        fontsize=9,
        bbox={"facecolor": "white", "edgecolor": "none", "pad": 1.5},
    )
    style(top)

    bottom.step(zoom.index, zoom.to_numpy(), where="mid", color=SERIES, linewidth=1.2)
    bottom.plot(zoom.index, zoom.to_numpy(), "o", color=SERIES, markersize=2.5)
    for a, b in flags:
        if b >= zoom.index[0] and a <= zoom.index[-1]:
            bottom.axvspan(a, b, color=FLAG, alpha=0.15, zorder=0)
            n = int((b - a).total_seconds()) + 1
            bottom.annotate(
                f"value frozen for {n} s\n(likely a logger gap, filled)",
                (a, zoom.max()),
                xytext=(4, -4),
                textcoords="offset points",
                va="top",
                color=INK,
                fontsize=9,
            )
    bottom.set_title(
        f"Close-up {z0:%H:%M}-{z0 + pd.Timedelta(minutes=args.minutes):%H:%M} UTC: "
        "each dot is one reading; values move in 0.001 Hz steps",
        loc="left",
        color=INK,
        fontsize=11,
    )
    bottom.set_ylabel("Hz", color=MUTED)
    bottom.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M:%S", tz="UTC"))
    style(bottom)

    fig.tight_layout()
    out = ROOT / "out" / f"frequency-{day:%Y-%m-%d}.png"
    out.parent.mkdir(exist_ok=True)
    fig.savefig(out, dpi=150)
    print(
        f"saved {out.relative_to(ROOT)}; frozen runs >= 30 s that day: "
        + (
            ", ".join(
                f"{a:%H:%M:%S} ({int((b - a).total_seconds()) + 1} s)" for a, b in flags
            )
            or "none"
        )
    )


if __name__ == "__main__":
    main()
