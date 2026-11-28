# enfmatch journal

The project's running record: where things stand, what happened, what we found, and what I learned. Updated at the end of every working session. Every choice and its reasoning is in [decisions.md](decisions.md).

## Where things stand
_Rewritten each session. Last updated 2026-11-27._

> **Needs your call before step 3** (details and recommendations in [decisions.md](decisions.md)):
> - **D10. Frozen stretches:** mark them missing and skip them (recommended), fill them in, or ignore them.
> - **D11. Tests and lint:** add `pytest` + `ruff` at the start of step 3 (recommended).
> - **D12. Storage:** the spec says SQLite; I lean toward one NumPy array per month, since the data has no gaps. That would change the spec.

- **Phase:** Great Britain MVP, step 1 done; step 2 next.
- **Done:** brief, spec, public repo, MIT license. `uv` project (Python 3.12; numpy, pandas, matplotlib). Scripts: `download_neso.py` (fetch months), `inspect_neso.py` (quality checks), `plot_day.py` (one-day plot). NESO time zone answered: **UTC** (evidence in the 2026-11-27 log entry).
- **Next:** step 2, run Heaton's enf-matching end to end as a benchmark. Then the three calls above before step 3.
- **Open questions:** whether the Downing Street clip still has hum after studio processing and YouTube re-encoding, and at what UTC time it was recorded (22 Dec has a 38 s frozen stretch at 14:30:05). Time zone and resolution of the 2014-2017 files (not checked yet).

## Build order (from the spec)
1. [x] Reference data: download, check time zone, plot a day
2. [ ] Run an existing tool (Heaton's enf-matching) end to end as a benchmark
3. [ ] Our own extraction + matching
4. [ ] Synthetic tests with realistic degradation; accuracy charts
5. [ ] Real UK clips with known times, graded
6. [ ] Demo: one real clip matched, a wrong date rejected, a splice caught
7. [ ] README + demo video

## Log
Newest first. Each entry: goal, what happened, wins, losses and mistakes, and which decisions were made (full reasoning in [decisions.md](decisions.md)).

### 2026-11-27: Reference data (build step 1)
**Goal:** get Great Britain's grid frequency log, find out what time zone it's in, check it's clean, and look at one day, before writing any matching code.

**What happened**
- Set up the Python project with `uv` and three dependencies (D1-D3).
- Wrote `scripts/download_neso.py`, which asks NESO's data portal API for its file list (D4, D5). Every month from 2014-01 to 2026-10 is published, none missing.
- Downloaded six months chosen to answer two questions at once (D6): 2020-12 (demo month), 2020-03 and 2020-10 (clock changes), and 2018-10, 2019-10, 2025-10 (one per file-format era, each with a clock change).
- Wrote `scripts/inspect_neso.py` (quality checks) and `scripts/plot_day.py`, and plotted 22 Dec 2020 to `out/frequency-2020-12-22.png`. The day stays within 49.81-50.17 Hz and crosses 50 Hz constantly.

**Time zone: UTC** (D7). Evidence:
- 2018 and 2019 files write the offset in every timestamp (`2018-10-01 01:00:00 +0100`). Converted to UTC, each covers exactly one UTC month.
- From 2020 the offset is gone (`2020-10-01 00:00:00`). On all three clock-change days checked (2020-03-29, 2020-10-25, 2025-10-26) the timestamps run 00:59:58, 00:59:59, 01:00:00 with no hole or repeat, and the day has exactly 86,400 rows. UK local time would give 82,800 rows in March (a missing hour) and 90,000 in October (a repeated hour).
- Every month has exactly 31 × 86,400 = 2,678,400 rows.
- Not proven: that offset-free files aren't on some other *fixed* offset. Unlikely, and the known-time clips in step 5 will check it independently.

**Wins**
- The time zone question is answered with evidence, not assumed. A one-hour error here would make every summer match wrong by exactly an hour, and the tool would still look confident.
- Found **frozen stretches**: the value normally changes within a few seconds (99.9 % of runs are ≤ 6 s), but December 2020 has five stretches of 38-927 s where it doesn't change at all. They're logger gaps filled with the last value (the 22 Dec one ends with a sudden 34 mHz jump). Unhandled, they'd let a flat stretch "match" a clip by accident. One is on demo day, 22 Dec at 14:30:05 UTC. Handling them is decision D10.
- Found a **resolution change**: 2018 values move in 0.0025 Hz steps, 2019 onward in 0.001 Hz steps. It shows up only by counting last digits, not by looking at the data.
- Picking months from different eras (D6) is what surfaced the format and resolution differences. Downloading only December 2020 would have missed both.

**Losses and mistakes**
- My first version of the clock-change check crashed: it compared a time-zone-aware timestamp with a plain one, which pandas refuses to do. Fixed by using pandas' own `searchsorted`. The crash was useful: pandas refusing to mix aware and naive times is exactly the guard you want.
- The downloader's first draft sent the repo's URL in its User-Agent header (the text that tells a web server who's asking). That's a needless identifying detail sent to an outside server; it now sends a generic name.
- I first wrote in CLAUDE.md that 2014-2019 files carry offsets. I had only checked 2018 and 2019, so I corrected it. 2014-2017 are still unchecked.
- The first plot's "50 Hz nominal" label sat on top of the data line; it now has a white background.
- No tests yet: the scripts were checked by running them and reading the output. Fine for exploration, not for step 3 (D11).

**Choices made:** D1-D9 in [decisions.md](decisions.md). **Waiting on you:** D10-D12.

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
