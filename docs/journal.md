# enfmatch journal

The project's running record: where things stand, what happened, what we found, and what I learned. Updated at the end of every working session.

## Where things stand
_Rewritten each session. Last updated 2026-11-27._

- **Phase:** Great Britain MVP, step 1 done; step 2 next.
- **Done:** brief, spec, public repo, MIT license. `uv` project (Python 3.12; numpy, pandas, matplotlib). Scripts: `download_neso.py` (fetch months), `inspect_neso.py` (quality checks), `plot_day.py` (one-day plot). NESO time zone answered: **UTC** (evidence in the 2026-11-27 log entry).
- **Next:** step 2, run Heaton's enf-matching end to end as a benchmark. Before matching: frozen stretches in the reference must be treated as missing, not as data (see Results).
- **Open questions:** whether the Downing Street clip still has hum after studio processing and YouTube re-encoding, and at what UTC time it was recorded (22 Dec has a 38 s frozen stretch at 14:30:05). Resolution of 2014-2017 files (not checked yet). Where the reference data should live long-term (spec says SQLite; not built yet).

## Build order (from the spec)
1. [x] Reference data: download, check time zone, plot a day
2. [ ] Run an existing tool (Heaton's enf-matching) end to end as a benchmark
3. [ ] Our own extraction + matching
4. [ ] Synthetic tests with realistic degradation; accuracy charts
5. [ ] Real UK clips with known times, graded
6. [ ] Demo: one real clip matched, a wrong date rejected, a splice caught
7. [ ] README + demo video

## Log
Newest first. Each entry: what was done, what was found, decisions made.

### 2026-11-27: Reference data (build step 1)
- Set up the `uv` project (Python 3.12). Vetted numpy 2.5.5, pandas 3.1.1, matplotlib 3.11.2 on PyPI: the real projects, BSD-style licenses, current releases. Chose **pandas** over polars: more beginner material, and a month is only 2.7 M rows, so polars' speed doesn't matter yet.
- Wrote `scripts/download_neso.py` (stdlib only). It asks NESO's data portal API (CKAN) for the list of files instead of scraping the web page. NESO publishes every month from 2014-01 to 2026-10, none missing. File formats: plain CSV to 2018, zipped CSV 2019-2022, plain CSV again later; file names `f-` until 2019, `fnew-` from 2020.
- Downloaded six months: 2020-12 (demo), 2020-03 and 2020-10 (clock changes), plus 2018-10, 2019-10 and 2025-10 to compare formats across years and see three more clock changes.
- **Time zone answer: UTC.** Evidence:
  - 2018 and 2019 files write the offset in every timestamp (`2018-10-01 01:00:00 +0100`). Converted to UTC, each file covers exactly one UTC month: starts 00:00:00 UTC on the 1st, ends 23:59:59 UTC on the 31st.
  - 2020 onward drop the offset (`2020-10-01 00:00:00`). On all three clock-change days checked (2020-03-29, 2020-10-25, 2025-10-26) the timestamps run 00:59:58, 00:59:59, 01:00:00 with no hole and no repeat, and the day has exactly 86,400 rows. UK local time would show a missing hour in March (82,800 rows) and a repeated hour in October (90,000 rows).
  - Every month checked has exactly 31 × 86,400 = 2,678,400 rows. A local-time October would have 3,600 more.
  - What this doesn't prove: that the offset-free files aren't on some other *fixed* offset. Unlikely (the files start and end on UTC month boundaries like the labelled ones), and the known-time clips in step 5 will confirm it independently.
- **Data quality:** no gaps, no duplicates, no missing values, all within 49.6-50.3 Hz. Two real findings:
  - **Frozen stretches.** Normally the value changes within a few seconds (99.9 % of runs are ≤ 6 s). December 2020 has five stretches where it doesn't change for 38-927 s (8, 14 ×2, 17 and 22 Dec), and March 2020 has one of 31 s. That's almost certainly the logger dropping out and the last value being repeated: the 22 Dec one ends with a 34 mHz jump. Matching must treat these as missing, or a flat stretch could match a flat-looking clip by accident.
  - **Resolution changed.** 2018 values move in 0.0025 Hz steps (last digits mostly 0, 2, 5, 7); from 2019 they move in 0.001 Hz steps.
- Wrote `scripts/inspect_neso.py` (the checks above) and `scripts/plot_day.py`. Plotted 22 Dec 2020 to `out/frequency-2020-12-22.png`. The day stays within 49.81-50.17 Hz and crosses 50 Hz constantly; the close-up shows the 1-second steps and the frozen stretch at 14:30:05.
- Fixed one bug in my own check: comparing a time-zone-aware timestamp with a plain one raises an error in pandas; used the Series' own `searchsorted`.

### 2026-11-27: Planning and setup
- Took over a project brief from an earlier session ([brief.md](brief.md)) and interviewed the plan into a spec ([specs/mvp.md](specs/mvp.md)).
- **Decisions:** portfolio/learning project; write our own extraction and matching, using Heaton's code as a benchmark; public repo, MIT; I'm US-based, so UK ground truth comes from archives (e.g. parliamentlive.tv), not my own recordings; Python 3.12 via `uv`.
- **Dropped the deepfake demos** (Starmer, Khan). The clips are about 25 s, too short to match, and AI audio usually has no hum, so "fake not matched" would be true whether or not the tool works. Replaced with one real clip shown three ways.
- **Tightened the synthetic test plan:** clean injected hum would overstate accuracy, so tests add clock drift, phone high-pass filtering, lossy compression and harmonic distortion.
- Named the tool `enfmatch` (`enf` was taken on PyPI; I wanted plain and descriptive).
- No AI attribution in commits or PRs; enforced by friday's guard.

## Results
_Measured numbers go here as they come in: accuracy tables, demo outcomes, failures and why._

### NESO reference data (checked 2026-11-27)
| Month | Rows | Timestamps | Step size | Range (Hz) | Longest frozen stretch |
|---|---|---|---|---|---|
| 2018-10 | 2,678,400 | local + offset | 0.0025 Hz | 49.598-50.256 | 18 s |
| 2019-10 | 2,678,400 | local + offset | 0.001 Hz | 49.637-50.292 | 9 s |
| 2020-03 | 2,678,400 | UTC, no offset | 0.001 Hz | 49.696-50.273 | 31 s |
| 2020-10 | 2,678,400 | UTC, no offset | 0.001 Hz | 49.596-50.293 | 12 s |
| 2020-12 | 2,678,400 | UTC, no offset | 0.001 Hz | 49.710-50.299 | **927 s** (14 Dec 11:37:09) |
| 2025-10 | 2,678,400 | UTC, no offset | 0.001 Hz | 49.767-50.235 | 16 s |

December 2020 frozen stretches ≥ 30 s (UTC): 8 Dec 13:16:10 (516 s), 14 Dec 10:55:23 (348 s), 14 Dec 11:37:09 (927 s), 17 Dec 15:09:36 (400 s), 22 Dec 14:30:05 (38 s).

## What I've learned
_Concepts in my own words, added as they come up._

- **ENF (Electric Network Frequency):** the grid's real frequency wanders around 50/60 Hz as supply and demand shift. It's the same everywhere on one grid, so it works as a time fingerprint that recordings pick up as hum.
- **Search window vs accuracy:** a longer clip gives more readings to match, and a bigger search window gives more chances for a wrong position to score well by luck. Accuracy depends on both.
- **Why z-scores:** cheap device clocks are slightly off, which shifts the hum's absolute frequency. Matching on the curve's shape (z-scored) ignores that offset.
- **Sampling rate:** how often a signal is measured. NESO measures grid frequency once per second (1 Hz sampling), so nothing faster than a few seconds shows up, and a match can't place a clip more precisely than about one second.
- **Resolution (quantisation):** the smallest step a value can move in. NESO rounds to 0.001 Hz (0.0025 Hz in 2018), so the curve is a staircase up close, and changes smaller than a step are invisible.
- **Exploratory data analysis (EDA):** look at data before using it: count rows, check for gaps and duplicates, check the range, plot it. Here it found a format change, a resolution change, and frozen stretches that would have quietly hurt matching.
- **Naive vs aware timestamps:** a "naive" time like `2020-10-25 01:30` has no zone, so it means nothing on its own. Decide the zone once when reading data, convert to UTC, and keep everything aware after that.
- **Git history rewrites:** a commit's ID is a hash of its content and its parent's ID, so editing an old commit changes every commit after it, which is why it needs a force push.
