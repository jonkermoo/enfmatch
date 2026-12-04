"""Tables from the fresh run (`agreement_sweep.py`): the dating rule and the guard.

Usage:
    uv run scripts/agreement_report.py [out/agreement/results.csv]

1. 5-minute placements (5-minute clips, and the pieces of 20-minute clips),
   guard off and on: right and confident, confident elsewhere, absent passing.
2. 20-minute clips: the whole clip alone (D42 B) against the dating rule (D44,
   `check.decide`, the command's own code), guard off and on.
3. The edit check on these unedited clips: "edited" as first built (D36) and
   with the stricter rule (D45).
4. The guard's verdict by the criteria fixed before the run (D46).
With --guard-test: only the second guard test (D46 part b), applied exactly
as written in D46 before that run.
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from enfmatch.check import WILD_GUARD_SHARE, decide, edit_verdict, group_by_start

ROOT = Path(__file__).resolve().parent.parent
CLEAR = (10, 20, 30)  # band SNRs called "clear hum" in the journal
CLIP = ["condition", "snr_db", "length_s", "rep", "search", "searched"]


def pct(x: float) -> str:
    return "" if pd.isna(x) else f"{100 * x:.1f}"


def classify(err: pd.Series) -> pd.DataFrame:
    e = err.abs()
    return pd.DataFrame(
        {"right": e <= 1, "near": (e > 1) & (e <= 30), "elsewhere": e > 30},
        index=err.index,
    )


def placements(df: pd.DataFrame, guard: bool) -> pd.Series:
    conf = df["confidence"] >= 1
    if guard:
        conf &= ~(df["item_wild"] > WILD_GUARD_SHARE)
    return conf


def table5(df: pd.DataFrame) -> pd.DataFrame:
    """5-minute placements: 5-minute clips (whole) and pieces of 20-minute ones."""
    five = df[
        ((df.length_s == 300) & (df["item"] == "whole"))
        | ((df.length_s == 1200) & (df["item"] != "whole"))
    ].copy()
    five["kind"] = np.where(five.length_s == 300, "5-min clips", "pieces of 20-min")
    out = {}
    for kind, g in five.groupby("kind"):
        mon, ab = g[g.search == "month"], g[g.search == "absent"]
        c = classify(mon["error_s"])
        for guard in (False, True):
            cm, ca = placements(mon, guard), placements(ab, guard)
            out[(kind, "guard on" if guard else "guard off")] = {
                "placements": len(mon),
                "right+conf": (c.right & cm).mean(),
                "near+conf": (c.near & cm).mean(),
                "elsewhere+conf": (c.elsewhere & cm).mean(),
                "absent passing": ca.mean(),
            }
    return pd.DataFrame(out)


def dated(df: pd.DataFrame, guard: bool) -> pd.DataFrame:
    """Apply the dating rule and the edit check to every 20-minute search."""
    rows = []
    long = df[df.length_s == 1200]
    for key, g in long.groupby(CLIP):
        whole = g[g["item"] == "whole"]
        if whole.empty or whole["confidence"].isna().all():
            continue
        w = whole.iloc[0]
        wconf = bool(placements(whole, guard).iloc[0])
        segs = [
            SimpleNamespace(
                index=int(p["item"]), implied_start=int(p.implied), confident=bool(c)
            )
            for (_, p), c in zip(
                g[g["item"] != "whole"].dropna(subset=["implied"]).iterrows(),
                placements(g[g["item"] != "whole"].dropna(subset=["implied"]), guard),
                strict=True,
            )
        ]
        t, basis, groups = decide(int(w.implied), wconf, segs)
        start = int(w.start)
        rows.append(
            dict(zip(CLIP, key, strict=True))
            | {
                "whole_conf": wconf,
                "whole_err": int(w.implied) - start,
                "dated": t is not None,
                "basis": basis,
                "err": (t - start) if t is not None else np.nan,
                "edited_d36": edit_verdict(groups, strict=False) == "edited",
                "edited_d45": edit_verdict(group_by_start(segs)) == "edited",
            }
        )
    return pd.DataFrame(rows)


def table20(d: pd.DataFrame) -> dict:
    mon, ab = d[d.search == "month"], d[d.search == "absent"]
    cw = classify(mon["whole_err"])
    cr = classify(mon["err"].fillna(1e9))
    return {
        "whole alone (D42 B)": {
            "right+conf": (cw.right & mon.whole_conf).mean(),
            "near+conf": (cw.near & mon.whole_conf).mean(),
            "elsewhere+conf": (cw.elsewhere & mon.whole_conf).mean(),
            "absent passing": ab.whole_conf.mean(),
        },
        "rule (D44)": {
            "right+conf": (cr.right & mon.dated).mean(),
            "near+conf": (cr.near & mon.dated).mean(),
            "elsewhere+conf": (cr.elsewhere & mon.dated).mean(),
            "absent passing": ab.dated.mean(),
        },
    }


# D46 part b, fixed before its run (see decisions.md). Percentage points.
B_MIN_FALL_WRONG = 0.20  # 5-minute placements: wrong-but-confident must fall this much
B_MAX_FALL_RIGHT = 0.10  # right-and-confident may fall at most this much (5 and 2 min)


def five_minute(g: pd.DataFrame) -> pd.DataFrame:
    """5-minute clips (whole) and 5-minute pieces of 20-minute clips."""
    return g[
        ((g.length_s == 300) & (g["item"] == "whole"))
        | ((g.length_s == 1200) & (g["item"] != "whole"))
    ]


def guard_test(df: pd.DataFrame) -> bool:
    """D46 part b: does the guard help 5-minute clips and pieces, at no cost?"""
    mon = df[df.search == "month"]
    five = five_minute(mon)
    two = mon[(mon.length_s == 120) & (mon["item"] == "whole")]
    absent5 = five_minute(df[df.search == "absent"])

    def rates(g: pd.DataFrame, guard: bool) -> tuple[float, float]:
        c, e = placements(g, guard), g["error_s"].abs()
        return 100 * ((e > 30) & c).mean(), 100 * ((e <= 1) & c).mean()

    w0, r0 = rates(five, False)
    w1, r1 = rates(five, True)
    t0 = rates(two, False)[1]
    t1 = rates(two, True)[1]
    n5, np_ = (five.length_s == 300).sum(), (five.length_s == 1200).sum()
    print(f"5-minute placements: {len(five)} ({n5} clips, {np_} pieces); "
          f"2-minute clips: {len(two)}")  # fmt: skip
    print(f"  wrong-but-confident: off {w0:.2f} %, on {w1:.2f} %: fall "
          f"{w0 - w1:.2f} pts (needs >= {B_MIN_FALL_WRONG})")  # fmt: skip
    print(f"  right-and-confident: off {r0:.2f} %, on {r1:.2f} %: fall "
          f"{r0 - r1:.2f} pts (allowed <= {B_MAX_FALL_RIGHT})")  # fmt: skip
    print(f"  2-minute clips right-and-confident: off {t0:.2f} %, on {t1:.2f} %: "
          f"fall {t0 - t1:.2f} pts (allowed <= {B_MAX_FALL_RIGHT})")  # fmt: skip
    for kind, g in (("5-min clips", five[five.length_s == 300]),
                    ("pieces", five[five.length_s == 1200])):  # fmt: skip
        a, b = rates(g, False), rates(g, True)
        print(f"  (not decisive) {kind}: wrong {a[0]:.2f} -> {b[0]:.2f}, "
              f"right {a[1]:.2f} -> {b[1]:.2f}")  # fmt: skip
    pa, pb = placements(absent5, False).mean(), placements(absent5, True).mean()
    print(f"  (not decisive) 5-minute placements passing in absent months: "
          f"{100 * pa:.2f} -> {100 * pb:.2f} % ({len(absent5)} searches)")  # fmt: skip
    ok = bool(
        w0 - w1 >= B_MIN_FALL_WRONG
        and r0 - r1 <= B_MAX_FALL_RIGHT
        and t0 - t1 <= B_MAX_FALL_RIGHT
    )
    print("  -> PASS: guard on for stretches of 5 minutes or less" if ok
          else "  -> FAIL: guard stays off")  # fmt: skip
    return ok


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    path = Path(args[0]) if args else ROOT / "out/agreement/results.csv"
    df = pd.read_csv(path, dtype={"item": str})
    if "--guard-test" in sys.argv:
        failed = df["failed"].notna() if "failed" in df else pd.Series(False, df.index)
        print(f"{path}: {len(df)} placements, {int(failed.sum())} failed (left out)")
        guard_test(df[~failed])
        return
    failed = df["failed"].notna() if "failed" in df else pd.Series(False, df.index)
    print(f"{path}: {df[['condition', 'snr_db', 'length_s', 'rep']].drop_duplicates().shape[0]} "
          f"clips, {len(df)} placements, {int(failed.sum())} failed")  # fmt: skip
    if failed.any():
        print(df.loc[failed, ["length_s", "item", "failed"]].value_counts().to_string())
    df = df[~failed]

    print("\n1. 5-minute placements, all conditions and SNRs pooled (%):")
    t5 = table5(df)
    print(t5.map(lambda v: f"{v:.0f}" if v > 1 else pct(v)).to_string())
    clear = df[df.snr_db.isin(CLEAR)]
    print("\n   Clear hum (+10 to +30 dB), by condition, pieces of 20-min clips, "
          "right+conf / elsewhere+conf, guard off -> on (%):")  # fmt: skip
    pieces = clear[(clear.length_s == 1200) & (clear["item"] != "whole")]
    pieces = pieces[pieces.search == "month"]
    c = classify(pieces["error_s"])
    lines = []
    for cond, idx in pieces.groupby("condition").groups.items():
        p = pieces.loc[idx]
        off, on = placements(p, False), placements(p, True)
        lines.append(
            f"   {cond:15s} {pct((c.right & off)[idx].mean()):>5} -> "
            f"{pct((c.right & on)[idx].mean()):>5}   "
            f"{pct((c.elsewhere & off)[idx].mean()):>4} -> "
            f"{pct((c.elsewhere & on)[idx].mean()):>4}"
        )
    print("\n".join(lines))

    res = {}
    for guard in (False, True):
        d = dated(df, guard)
        res[guard] = d
        name = "on" if guard else "off"
        t = pd.DataFrame(table20(d))
        print(f"\n2. 20-minute clips, guard {name}, all pooled (%; "
              f"{(d.search == 'month').sum()} clips, "
              f"{(d.search == 'absent').sum()} absent searches):")  # fmt: skip
        print(t.map(pct).to_string())
    d = res[False]
    mon = d[d.search == "month"]
    print("\n   How the rule dated them (guard off, own month, % of clips):")
    print((mon.basis.value_counts(normalize=True) * 100).round(1).to_string())
    cl = mon[mon.snr_db.isin(CLEAR)]
    by = cl.groupby("condition").apply(
        lambda g: pd.Series({
            "whole right+conf": ((g.whole_err.abs() <= 1) & g.whole_conf).mean(),
            "whole elsewhere+conf": ((g.whole_err.abs() > 30) & g.whole_conf).mean(),
            "rule right+conf": ((g.err.abs() <= 1) & g.dated).mean(),
            "rule elsewhere+conf": ((g.err.abs() > 30) & g.dated).mean(),
        }),
        include_groups=False,
    )  # fmt: skip
    print("\n   Clear hum, by condition (%, guard off):")
    print(by.map(pct).to_string())

    print("\n3. Edit check on unedited 20-minute clips: called 'edited' (%):")
    for guard in (False, True):
        d = res[guard]
        for s in ("month", "absent"):
            g = d[d.search == s]
            print(f"   guard {'on ' if guard else 'off'} {s:6s}: as built (D36) "
                  f"{pct(g.edited_d36.mean())}, stricter (D45) "
                  f"{pct(g.edited_d45.mean())}  ({len(g)} searches)")  # fmt: skip

    print("\n4. The guard by the rule fixed before the run (D46):")
    off5, on5 = t5.xs("guard off", axis=1, level=1), t5.xs("guard on", axis=1, level=1)
    t_off, t_on = table20(res[False])["rule (D44)"], table20(res[True])["rule (D44)"]
    ok = True
    for kind in off5.columns:
        dw = on5.loc["elsewhere+conf", kind] - off5.loc["elsewhere+conf", kind]
        dr = on5.loc["right+conf", kind] - off5.loc["right+conf", kind]
        print(f"   {kind}: elsewhere+conf {100 * dw:+.2f} pts, right+conf "
              f"{100 * dr:+.2f} pts")  # fmt: skip
        ok &= dw < 0 and dr >= -0.005
    dw = t_on["elsewhere+conf"] - t_off["elsewhere+conf"]
    dr = t_on["right+conf"] - t_off["right+conf"]
    print(f"   20-min clips by the rule: elsewhere+conf {100 * dw:+.2f} pts, "
          f"right+conf {100 * dr:+.2f} pts")  # fmt: skip
    ok &= dw < 0 and dr >= -0.005
    print(f"   -> guard {'ON' if ok else 'stays OFF'}")


if __name__ == "__main__":
    main()
