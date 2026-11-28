# enfmatch journal

The project's running record: where things stand, what happened, what we found, and what I learned. Updated at the end of every working session. Every choice and its reasoning is in [decisions.md](decisions.md).

## Where things stand
_Rewritten each session. Last updated 2026-11-27._

> **Needs your call before step 3** (details in [decisions.md](decisions.md)):
> - **D13. One-second spikes:** lone readings 20-60 mHz off that snap back (528 in Dec 2020). Mask, median-filter, or leave? To decide with numbers at the start of step 3.

- **Phase:** Great Britain MVP, step 1 done; D10-D12 decided; step 2 next.
- **Done:**
  - Brief, spec, public repo, MIT license.
  - `uv` project (Python 3.12; numpy, pandas, matplotlib; dev: pytest, ruff).
  - Scripts: `download_neso.py`, `inspect_neso.py`, `plot_day.py`.
  - NESO time zone: **UTC** (D7).
  - Frozen stretches proven to be recording faults; they'll be masked (D10).
  - Tests and lint set up with one check command (D11).
  - Storage: one `.npy` per month, which replaces SQLite in the spec (D12).
- **Next:** step 2 in its own session: run Heaton's enf-matching end to end as a benchmark. Start from the "Step 2 scouting" log entry below.
- **Open questions:**
  - Does the Downing Street clip still have hum after studio processing and YouTube re-encoding, and at what UTC time was it recorded? (22 Dec has a 38 s freeze at 14:30:05.)
  - 2014 files use day-first dates with no offset, probably UK local time; unverified.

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

### 2026-11-27: Step 2 scouting (paused, continues in its own session)
Started step 2, then stopped: from now on each build step gets its own session. What was found, so the next session doesn't redo it:
- **Repo:** [robert/enf-matching](https://github.com/robert/enf-matching). One commit (2022-09), 262-line `main.py`, 103 stars.
- **No license.** By default that means we may read and run it, but not copy its code into our MIT repo. So it's cloned *outside* the repo, at `/Users/larptop/Developer/projects/third_party/enf-matching`, and used only as a benchmark to compare answers. This needs recording as a decision (D14) in the step 2 session.
- **Its method** (useful to compare with ours in step 3):
  1. A Butterworth bandpass filter (keeps only frequencies near 50 Hz or a harmonic), order 10.
  2. An STFT (short-time Fourier transform: frequency content over time) with 16 s windows stepped every 1 s.
  3. Picks the strongest frequency in each window, refined with quadratic peak interpolation.
  4. Slides the clip along the reference and scores each position with Pearson correlation (PMCC).

  It doesn't handle missing values, so NaN in the reference (D10) would break its scoring.
- **Its example:** two WAV files from the ENF-WHU dataset (a Chinese grid, not GB), downloaded by `bin/download-example-files` with curl. Expected output: "True value is 71458", best prediction about 71460.
- **Watch out:**
  - Its pinned dependencies are from 2022 (numpy 1.23, scipy 1.9, matplotlib 3.5), which probably won't install on Python 3.12. It needs its own environment, likely an older Python via `uv`, kept apart from ours.
  - Its built-in GB download uses an old National Grid ESO address and only `fnew-` file names, so it won't work as is. Feed it our NESO data instead.
  - Its time stamps are window-start positions, worth checking against the "half-window offset" bug D11 warned about.
- Nothing run yet; no repo changes besides this entry.

### 2026-11-27: Three open decisions settled (D10-D12)
**Goal:** settle the three calls step 1 left open, each in its own session so you could talk each one through. Full reasoning and numbers are in [decisions.md](decisions.md).

**What happened**
- **D10, frozen stretches:** proved they're recording faults using an independent meter (Elexon's). Surveyed 17 months from 2014-2026: 11 freezes of 30 s or more, all on weekdays, 10 in office hours, 7 of them in Nov-Dec 2020. Lowered the threshold from 30 s to 15 s (20 s for 2018). Decision: mark them missing and score matches on the valid seconds only.
- **D11, tests and lint:** you asked "why?". The answer: DSP bugs give plausible wrong numbers instead of crashing. Set up pytest and ruff now, reformatted the three scripts once (layout only, same output after), and added a single check command. CI, property tests and a type checker are deferred, each with a trigger.
- **D12, storage:** measured five storage formats on the real December file. Chose one float32 `.npy` per month. The spec's SQLite was 5x bigger and ~1,000x slower to load. Spec updated.

**Wins**
- D10 turned an assumption into evidence, and found the 30 s threshold was too loose by half.
- D12 rests on measurements, and the precision check (float32 loses nothing at NESO's resolution) was done on every value, not reasoned about.
- Side findings worth having: 2015-2017 timestamps carry offsets; 2014 uses a different date format; one-second spikes are a separate problem (new open decision D13).

**Losses and mistakes**
- My step 1 recommendations were wrong twice: the 30 s threshold was too loose, and "tests at the start of step 3" was too late once D10 became real logic. That's the reason to put a recommendation through a proper look before accepting it.
- The D12 session's first question to you was too dense; it had to re-ask in plain terms.
- No Elexon data exists for 2020, so the demo month's freezes are judged by signature, not cross-checked.
- One survey parsed 2014 dates wrongly (pandas guessed the format). It didn't affect the run-length counts, but it's a live trap for ingest.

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

### Frozen-stretch survey (D10, 2026-11-27)
17 months sampled, 2014-2026. Freezes of 30 s or more: 11 in total, all on weekdays, 10 of 11 between 08:30 and 17:30 UTC. Nov 2020: 3; Dec 2020: 5; Mar 2020, Jun 2022 and Jun 2023: 1 each; none in the other 12 months. Worst month (Dec 2020): 2,229 s masked at the 15 s threshold, 0.08 % of the month. Independent check (13 Jun 2023 freeze, 481 s): NESO and Elexon agree to a median 3 mHz outside the freeze and differ by a median 107 mHz inside it.

### Storage benchmark (D12, Dec 2020, warm cache)
`.npy` float32: 10.7 MB, 0.5 ms to load a month. CSV: 74.7 MB, 509 ms. SQLite with one row per second: 51.2 MB, 548 ms.

## What I've learned
_Concepts in my own words, added as they come up._

- **ENF (Electric Network Frequency):** the grid's real frequency wanders around 50/60 Hz as supply and demand shift. It's the same everywhere on one grid, so it works as a time fingerprint that recordings pick up as hum.
- **Search window vs accuracy:** a longer clip gives more readings to match, and a bigger search window gives more chances for a wrong position to score well by luck. Accuracy depends on both.
- **Why z-scores:** cheap device clocks are slightly off, which shifts the hum's absolute frequency. Matching on the curve's shape (z-scored) ignores that offset.
- **Sampling rate:** how often a signal is measured. NESO measures grid frequency once per second (1 Hz sampling), so nothing faster than a few seconds shows up, and a match can't place a clip more precisely than about one second.
- **Resolution (quantisation):** the smallest step a value can move in. NESO rounds to 0.001 Hz (0.0025 Hz in 2018), so the curve is a staircase up close, and changes smaller than a step are invisible.
- **Exploratory data analysis (EDA):** look at data before using it: count rows, check for gaps and duplicates, check the range, plot it. Here it found a format change, a resolution change, and frozen stretches that would have quietly hurt matching.
- **Naive vs aware timestamps:** a "naive" time like `2020-10-25 01:30` has no zone, so it means nothing on its own. Decide the zone once when reading data, convert to UTC, and keep everything aware after that.
- **Independent cross-check:** when one data source looks wrong, compare it with a second source that measures the same thing. Where they agree, the odd stretch is believable; where they disagree, one is broken. Elexon vs NESO settled D10.
- **Masking (NaN):** mark bad values as "not a number" rather than deleting or inventing them. Calculations then have to say what to do with gaps, which keeps the choice deliberate.
- **Linter vs formatter vs tests:** a linter flags likely mistakes without running code, a formatter fixes layout only, and tests check answers. Only tests catch a wrong date.
- **Known-answer (synthetic) tests:** build a fake input whose correct answer you already know, run the code, and check it gets that answer. That's the main way to test signal-processing code.
- **Position as time:** when samples come at a fixed rate with no gaps, an item's index tells you its time (start + index × interval), so you don't need to store a time for every reading.
- **float32 vs float64:** a 32-bit decimal number has about 7 significant digits, enough to hold 50.123 Hz exactly at 0.001 Hz steps, in half the space of float64.
- **Git history rewrites:** a commit's ID is a hash of its content and its parent's ID, so editing an old commit changes every commit after it, which is why it needs a force push.
