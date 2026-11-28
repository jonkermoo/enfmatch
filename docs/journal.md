# enfmatch journal

The project's running record: where things stand, what happened, what we found, and what I learned. Updated at the end of every working session. Every choice and its reasoning is in [decisions.md](decisions.md).

## Where things stand
_Rewritten each session. Last updated 2026-11-28 (end of step 3)._

> **Nothing needs your call right now.** D23 (CI: a GitHub Actions check on every push) was decided on 2026-11-28 and is the first change of step 4. D24 makes sabotage checks a standing practice.

- **Phase:** Great Britain MVP, step 3 done; step 4 next.
- **Done:**
  - Brief, spec, public repo, MIT license. `uv` project (Python 3.12; numpy, pandas, matplotlib, scipy; dev: pytest, ruff).
  - Step 1: NESO data, UTC (D7), frozen stretches (D10), tests and lint (D11), one `.npy` per month (D12).
  - Step 2: Heaton's enf-matching benchmarked; his causal filter makes GB answers 5-6 s early (D14-D16).
  - Step 3: our own pipeline in `src/enfmatch/`, 44 tests:
    - `reference`: one NESO parser for every script (D8 done), the D10 and D13 masks, ingest to `data/reference/uk/YYYY-MM.npy` with D12's loud checks. 16 months ingested; 2014 refused (unverified time zone).
    - `extract`: resample to 1000 Hz, zero-phase bandpass (D16), 16 s Hann windows centred on whole seconds, NaN edges, log-parabolic peak (D19).
    - `match`: NaN-aware Pearson at every offset via FFT sums (D20): a month in 0.3-0.5 s.
    - `synth`: the known-answer hum, a grid-like test curve, and a fair lag estimate (D22).
    - On Heaton's 15 GB clips: **0 s error on all 15**, searching one day or the whole month; his are -5 to -6 s.
- **Next:** step 4 in its own session: synthetic tests with realistic damage (clock drift, phone high-pass, compression, distortion, noise) and accuracy charts; calibrate the "no confident match" threshold and D10's 80 % from false-positive rates. Start by adding CI (D23), as its own commit. Sabotage-check each new guard test (D24).
- **Open questions:**
  - Margins didn't improve with the better extraction (smallest gap 0.026 on a month search, vs 0.030 for Heaton on a day). Is Pearson's r the right confidence scale, or should step 4 use something like how many standard deviations the best stands above all other offsets?
  - What a NESO value means: an instant or an average (D17). Matters only for sub-second claims.
  - Does the Downing Street clip still have hum, and at what UTC time was it recorded?
  - 2014 files: day-first, no offset, probably UK local; unverified, so not ingested.
  - A clip that crosses midnight at the end of a month can't be found yet: the matcher searches one month's array and needs the whole clip inside it. Joining neighbouring months is a small change, wanted by step 5 at the latest.

## Build order (from the spec)
1. [x] Reference data: download, check time zone, plot a day
2. [x] Run an existing tool (Heaton's enf-matching) end to end as a benchmark
3. [x] Our own extraction + matching
4. [ ] Synthetic tests with realistic degradation; accuracy charts
5. [ ] Real UK clips with known times, graded
6. [ ] Demo: one real clip matched, a wrong date rejected, a splice caught
7. [ ] README + demo video

## Log
Newest first. Each entry: goal, what happened, wins, losses and mistakes, and which decisions were made (full reasoning in [decisions.md](decisions.md)).

### 2026-11-28: Our own extraction and matching (build step 3)
**Goal:** build ENF extraction and matching in `src/enfmatch/`, with known-answer tests, fixing the six things step 2 said to do differently, and compare with Heaton on the same clips.

**What was built** (new concepts are explained in "What I've learned"):
1. **Reference (`enfmatch.reference`):** one parser for all NESO formats (offsets converted, offset-free read as UTC, 2014 refused). Values are placed by their timestamp, and ingest fails unless the file is exactly one value per second of one UTC month. Three masks, each computed on the raw values: frozen stretches (D10), one-second spikes (D13), and a hold ended by a fake 50.000 Hz reading (D13). `scripts/ingest_neso.py --all` wrote 16 months.
2. **Extraction (`enfmatch.extract`):** resample to 1000 Hz, zero-phase bandpass 49.5-50.5 Hz, then a 16 s Hann window centred on every whole second that has 8 s of audio each side. The strongest bin is refined with a parabola through the log magnitudes. Index k is the reading for clip second k; the first and last 8 are NaN. Settings and reasons in D19.
3. **Matching (`enfmatch.match`):** Pearson's r at every offset, using only seconds valid in both curves, and only where 80 % of the clip's readings have a valid reference second. Built from six FFT cross-correlations instead of a loop (D20). It works directly on NESO's curve, with no STFT of the reference. It reports the best score, the best one more than 60 s away, and the gap between them.
4. **Tests (44):** parsing and every rejection path; each mask (thresholds, edges, what must *not* be masked); extraction accuracy, centre labels, NaN edges, 44.1 kHz input, the 100 Hz harmonic, and no lag (on random curves and a sinusoidal swing). Matching is checked against a slow loop to 1e-9 with scattered and long gaps, plus shift-by-k and the 80 % rule. End to end within ±1 s on a made-up curve (always runs) and on real Dec 2020 data searching the whole month (runs when ingested, D21).
5. **Comparison:** `scripts/heaton_gb_check.py` now uses the package's parser, mask and synth, and runs ours on the same WAV files. Heaton's numbers reproduced exactly, so the refactor changed nothing he sees.

**What happened**
- **Ours lands on the true second on all 15 clips**, against one day and against the whole month. Heaton's: -5 to -6 s on the same files. Measured lag of our curve: -0.10 to +0.05 s; of his: 4.75-5.90 s (mean 5.19), which fits his filter's 5.09-6.8 s group delay.
- **Speed:** extraction plus a one-day search, 0.07-0.23 s per clip; with a whole-month search instead, 0.32-0.49 s. His extraction plus one-day search: 3.0-5.6 s.
- **The margin didn't improve.** Our best scores are higher (0.988-1.000 vs his 0.887-0.999), but so are the best wrong ones: a cleaner curve also fits look-alike stretches better. Smallest gap: 0.030 on a day (his: 0.030), 0.026 searching the month. Accurate timing is solved on clean clips; *confidence* isn't, and that's step 4's job.
- **D13 rule settled with measurements:** 20 mHz from both neighbours, neighbours agreeing within 10 mHz. 1-24 s a month, except Dec 2020 (508) and Jun 2024 (88). The 50.000 Hz rule fires twice in 16 months, both in Mar 2020. Table in D13.
- **NaN experiment:** with the 22 Dec freeze masked, ours picks the true second (51585, score 0.9994). No offset went unscored, because the 80 % rule still scores windows that only partly touch the 38 s freeze; Heaton's run left 639 offsets as NaN. His pick is 5 s early either way.
- **A lag-measuring trap (D22).** The first no-lag test said our curve was 0.45 s off. Across 12 clips it was ±0.40-0.45 s with a random sign, and the fit barely improved (0.001-0.005). Cause: shifting the truth by a fraction of a second means interpolating it, which smooths it, and a smoothed truth fits a smoothed reading better whichever way it moves. Comparing against the truth as a 16 s window would see it gives 0.00-0.05 s. Step 2 measured Heaton's lag the old way, so its 5.30-5.65 s was off by up to that much; the fair figure is 4.75-5.90 s. The conclusion stands.
- **Error budget, measured:** against the truth as a 16 s window sees it, our readings are off by 0.4 mHz RMS. Against the raw truth they're off by about 3 mHz. The difference is detail a 16 s window can't resolve by design, not an extraction error.

**Wins**
- The ±1 s known-answer test passes on real NESO data searching a whole month, which is the test that would have caught Heaton's bias. The shift-by-k test catches a sign or offset mistake in the matcher.
- Vectorised matching agrees with the obvious loop to 1e-9, including gaps, and searches a month in under half a second.
- The lag bug was found by a test that failed for an unexpected reason and was investigated rather than loosened. It corrected a step 2 number.
- D8 is closed: one parser, used by every script.

**Losses and mistakes**
- I wrote margin thresholds into two tests (> 0.1, > 0.3) without any basis. They failed with the right answer found: the made-up curve is smoother than the real grid, so wrong offsets score higher on it. The end-to-end check now asserts the offset only, and the masked-gap test uses 0.1. The thresholds were wrong, not the code, but they were my guesses dressed as requirements.
- I picked a real-data test clip at 15 Dec 18:03, inside that day's spike burst (D13 mentions it), so the "clean stretch" check failed. Moved it to 08:20.
- My first ingest test compared values after rounding to 0.001 Hz. One value I'd injected wasn't on that grid, so the test failed. It now checks the actual float32 property.
- The first RMS check compared smoothed readings with the raw truth (3 mHz) and failed on one seed. The fair comparison (0.4 mHz) is stricter and now the test. Same root cause as the lag trap: comparing a smoothed thing with an unsmoothed one.
- The reference tests write full-month CSVs and take about 2-5 s each (25 s total for the suite). Acceptable now; worth shrinking if the suite grows.
- Still a best case: one noise level, no drift, no compression, clean stretches only. These results show the pipeline has no bias. They don't show real-world accuracy.
- The session that wrote all of this was deleted before it committed. The work survived only because it was staged in git. A second session had to check it from scratch (below). Lesson: commit each piece as it passes, not everything at the end.

**Checked by a second session before committing** (the code was written in one session and reviewed in another, so the reviewer had no memory of writing it):
- Read every module against D10-D22. The window centring, frame indexing, NaN edges, Pearson-from-sums algebra, offset sign and the "more than 60 s away" rule are all as described. No bugs found.
- Check command: 44 passed, lint and format clean.
- **Sabotage test:** do the tests fail when the code is broken in the ways they're meant to catch? Swapping in a Heaton-style causal filter made the known-answer clips land -5/-6 s off. Labelling windows by their start instead of their centre put them 8 s off. The ±1 s test fails both, so it guards what it claims to.
- Re-ingested all 17 CSVs into a scratch folder: identical `.npy` files and the same mask counts as the table in Results; 2014 refused.
- Re-ran `scripts/heaton_gb_check.py`: every error, score, gap and lag in Results came out the same. Timings were within about 5 % (ours 0.07-0.24 s per clip for a day, 0.33-0.52 s for the month; Heaton 3.1-5.8 s).
- One fix: D23 said "45 tests"; it's 44 (the deleted smoke test was the 45th).

**Choices made:** D18 (scipy), D19 (extraction settings, provisional), D20 (matching), D21 (known-answer test data), D22 (fair lag measurement); D13's rule settled; D8 done; D11's type checker revisited (still deferred). After the review, the owner decided D23 (CI at the start of step 4) and D24 (sabotage-check guard tests, by hand).

### 2026-11-28: Heaton's enf-matching as a benchmark (build step 2)
**Goal:** run an existing tool end to end, so step 3 has a second opinion to compare against and a list of pitfalls to avoid.

**How his method works** (the concepts are in "What I've learned"):
1. A **bandpass filter** keeps only 49.8-50.2 Hz (or twice that for the 100 Hz harmonic) and throws away everything else in the audio.
2. An **STFT** cuts the audio into 16 s windows, stepping 1 s at a time, and measures the frequency content of each. That gives one reading per second.
3. In each window it takes the strongest frequency bin and refines it with **quadratic interpolation**, because the bins are 0.0625 Hz apart and the grid moves by thousandths of a hertz.
4. It slides that curve along the reference one second at a time and scores each position with **Pearson correlation**. The highest score wins.

**What happened**
- **Environment (D15):** Python 3.10 via `uv` with his exact 2022 pins, in `../third_party/venvs/enf-matching-py310`. All 16 packages had prebuilt wheels; installed with `--only-binary :all:` so nothing ran install scripts.
- **His example:** read `bin/download-example-files` first (two plain `curl -o` downloads from the ENF-WHU dataset, which is MIT-licensed). Both files matched GitHub's hashes. Ran `main.py` with a headless plotting backend. Output: **best prediction 71460, true 71458 (+2 s)**, peak correlation 0.589. It took 18 s and 9.9 GB of memory.
- **Why +2 s:** a causal filter delays its output, and a narrower one delays it more. His reference goes through the 0.4 Hz-wide 50 Hz filter (5.09 s delay). His target goes through the 0.8 Hz-wide 100 Hz filter (2.54 s). The difference, +2.5 s, predicts the +2 s error. I predicted this from the filter design before measuring, so it's a tested explanation, not a fitted one.
- **GB known-answer check** (`scripts/heaton_gb_check.py`): built 15 synthetic clips (5 each of 5, 10 and 20 minutes) from 22 Dec 2020. Each clip is a 50 Hz hum whose frequency follows NESO second by second, plus a 100 Hz harmonic and noise, from stretches with no frozen seconds. Ran his extraction and search against that day's NESO data, from his folder and environment via `scripts/heaton_driver.py`. Numbers in Results.
  - Every clip found the right place, but **5-6 s early** (-5.2 s average). Through his 100 Hz path, **3 s early** on all five 10-minute clips. Against NESO there's no second filtered curve to cancel the delay, so all of it shows.
  - Measured directly, his extracted curve lags the truth by 5.30-5.65 s. That's more than the 5.09 s at exactly 50 Hz because the delay grows away from the band centre, and 22 Dec ran from 49.81 to 50.17 Hz.
- **Time-stamping convention:** scipy's STFT pads the audio with 8 s of zeros at each end and labels each window by its **centre** (frames at 0, 1, 2 ... s). So his labels don't have the half-window offset D11 warned about; the scouting note's guess ("window-start positions") was wrong. The cost of the padding: the first and last 8 readings come from part-empty windows and are 2-15x noisier (edge RMS error 2-40 mHz vs 1.5-3 mHz inside).
- **Missing values:** with the D10 freeze set to NaN, every position whose window touches it scores NaN (639 positions for a 10-minute clip). His ranking still put the right answer first, in the one test where the true position sat right next to the freeze. He doesn't skip NaN on purpose, though: Python's sort makes no promise when NaN is in the list, so this working is luck.
- **How close a wrong answer came:** with 5-minute clips, a wrong time elsewhere in the day scored within 0.03 of the right one (0.943 vs 0.976). That's on a clean synthetic clip searching one day. A month has 31 times as many chances for a lucky wrong match.

**What step 3 should do differently**
1. No delay: zero-phase filtering (D16, decided). A known-answer test within ±1 s guards it.
2. Label each reading by its window's centre, explicitly. Drop or mask (NaN) the half-window of padded readings at each end instead of trusting them.
3. Don't run an STFT on the reference. NESO is already a frequency curve, and STFT-ing a whole day is what cost his example 9.9 GB.
4. Score on the seconds valid in both curves (D10), deliberately, and vectorise it. His Python loop takes 3-8 s per day, which would be minutes per month.
5. Report the gap between the best score and the best wrong one (more than 60 s away). That gap, not the top score alone, is what a "no confident match" threshold should be built on.
6. Optional, for later: interpolate the correlation peak for sub-second answers, once D17 (what a NESO second means) is settled.

Smaller things noticed in his code: his search skips the last possible position (an off-by-one in the loop range). Quadratic interpolation runs on raw magnitudes rather than their logarithm, which is slightly less accurate for the usual window shapes.

**Wins**
- His example reproduced exactly (71460), so the environment is faithful.
- The +2 s in his own example and the -5 s on GB have one cause, and three independent numbers agree with it: example +2 s (5.09 - 2.54 = 2.5 s predicted), GB 50 Hz -5 to -6 s, GB 100 Hz -3 s. This is the kind of bug D11 predicted: no crash, just a confidently wrong time.
- The convention check settled a worry from scouting with evidence: labels are centred; the edges are the real problem.
- Measured how thin the margin is on short clips, which gives step 4's confidence threshold a starting point.

**Losses and mistakes**
- My first version of the check reported the "best wrong position" from his top-20 list. All 20 were neighbours of the peak, so the column came out empty. The first missing-values test also used a clip far from the freeze, so it tested nothing. Both caught by reading the output before writing it up; the driver now saves every position's score.
- Two scouting predictions were wrong: the time stamps aren't window starts, and NaN didn't break his ranking, it only blanked the windows that touch it. Nobody predicted the filter delay, which was the real problem.
- I wrote two `noqa` comments (lint-silencing markers) for rules ruff doesn't enable, and ruff flagged them as unused. Same kind of slip as D11's config comment: assuming ruff's rule set instead of checking.
- `heaton_gb_check.py` holds the third copy of the NESO timestamp parsing and a second copy of the D10 mask. That's D8's own trigger: they move into the package in step 3.
- The synthetic clips are a best case: one noise level, no clock drift, no compression, one day searched. They show his biases, not real-world accuracy.

**Choices made:** D14 (run and read only, outside the repo), D15 (Python 3.10 with exact pins), D17 (a NESO value is an instant, provisional). **Decided later the same day:** D16 (zero-phase filtering) and D13 (mask spikes as NaN).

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

### Heaton's enf-matching benchmark (step 2, 2026-11-28)
**His own example** (ENF-WHU, 8 min target, one-day reference): predicted 71460, true 71458 (**+2 s**); peak correlation 0.589, the top 10 positions all 0.576-0.589; 18 s; 9.9 GB peak memory.

**Filter delay** (group delay of his order-10 Butterworth bandpass, computed from its design):

| Path | Band | Delay at centre | Delay 0.15 Hz (x harmonic) off centre |
|---|---|---|---|
| 50 Hz (harmonic 1) | 49.8-50.2 Hz | 5.09 s | 6.8 s |
| 100 Hz (harmonic 2) | 99.6-100.4 Hz | 2.54 s | 3.4 s |

**GB synthetic clips**, 22 Dec 2020, one-day search, seed 0 (`uv run scripts/heaton_gb_check.py`):

| Clip length | Clips | Error (s), 50 Hz path | Error (s), 100 Hz path | Best score | Best wrong score (>60 s away) | Smallest gap |
|---|---|---|---|---|---|---|
| 5 min | 5 | -5, -5, -5, -5, -6 | - | 0.887-0.979 | 0.646-0.943 | 0.032 |
| 10 min | 5 | -5, -6, -5, -5, -6 | -3 on all 5 | 0.966-0.998 | 0.651-0.963 | 0.030 |
| 20 min | 5 | -5 on all 5 | - | 0.982-0.999 | 0.589-0.933 | 0.091 |

Measured lag of his extracted curve behind the truth: 5.30-5.65 s. Error inside the curve after removing lag and offset: 1.5-3.0 mHz RMS; the 8 readings at each end: 2-40 mHz. Run time 3-8 s per clip for a one-day search. Missing-values test: with the 38 s freeze as NaN, 639 positions scored NaN and his top pick was unchanged.

### Our pipeline vs Heaton's, same 15 clips (step 3, 2026-11-28)
22 Dec 2020, seed 0, the same WAV files for both (`uv run scripts/heaton_gb_check.py`, output `out/heaton-gb/summary.csv`). "Day" = searching 22 Dec only, with D10/D13 masks; "month" = searching all of Dec 2020. Best wrong = best score more than 60 s from the true start.

| Clip length | Error (s), Heaton | Error (s), ours, day | Error (s), ours, month | Best score, Heaton | Best score, ours | Best wrong, ours, day | Best wrong, ours, month | Smallest gap: Heaton / ours day / ours month |
|---|---|---|---|---|---|---|---|---|
| 5 min | -5, -5, -5, -5, -6 | 0 on all 5 | 0 on all 5 | 0.887-0.979 | 0.988-0.998 | 0.650-0.953 | 0.714-0.969 | 0.032 / 0.045 / 0.029 |
| 10 min | -5, -6, -5, -5, -6 | 0 on all 5 | 0 on all 5 | 0.966-0.998 | 0.998-1.000 | 0.659-0.969 | 0.857-0.973 | 0.030 / 0.030 / 0.026 |
| 20 min | -5 on all 5 | 0 on all 5 | 0 on all 5 | 0.982-0.999 | 0.998-1.000 | 0.610-0.907 | 0.713-0.949 | 0.091 / 0.092 / 0.050 |

Lag of the extracted curve (fair estimate, D22): Heaton 4.75-5.90 s (mean 5.19); ours -0.10 to +0.05 s. Time per clip (extraction + search): Heaton 3.0-5.6 s for one day; ours 0.07-0.23 s for one day, 0.32-0.49 s for the month.

### Our extraction on clean synthetic clips (step 3)
Error RMS against the truth as a 16 s window would see it: 0.39-0.43 mHz (4 random curves). Against the raw truth: 3.0-3.3 mHz, the 16 s window's built-in smoothing. Constant bias: under 0.02 mHz. 44.1 kHz input agrees with 1000 Hz input within the test's 2 mHz limit at every second (RMS error vs raw truth 1.43 mHz at 44.1 kHz, 1.48 mHz at 1000 Hz, on a NESO clip).

### Masked seconds per month, after D10 and D13 (step 3 ingest)
| Month | Frozen (D10) | Spikes (D13) | 50.000 after a hold (D13) | Masked |
|---|---|---|---|---|
| 2015-06 | 0 | 10 | 0 | 0.000 % |
| 2016-06 | 0 | 14 | 0 | 0.001 % |
| 2017-06 | 0 | 8 | 0 | 0.000 % |
| 2018-10 | 48 | 3 | 0 | 0.002 % |
| 2019-10 | 0 | 7 | 0 | 0.000 % |
| 2020-03 | 63 | 3 | 15 | 0.003 % |
| 2020-10 | 0 | 10 | 0 | 0.000 % |
| 2020-11 | 606 | 1 | 0 | 0.023 % |
| 2020-12 | 2,229 | 508 | 0 | 0.102 % |
| 2021-01 | 31 | 8 | 0 | 0.001 % |
| 2021-06 | 22 | 15 | 0 | 0.001 % |
| 2022-06 | 625 | 7 | 0 | 0.024 % |
| 2023-06 | 481 | 24 | 0 | 0.019 % |
| 2024-06 | 47 | 88 | 0 | 0.005 % |
| 2025-10 | 31 | 8 | 0 | 0.001 % |
| 2026-06 | 18 | 23 | 0 | 0.002 % |

2014-06 refused (day-first, no offset, time zone unverified). Ingest takes about 2 s a month.

## What I've learned
_Concepts in my own words, added as they come up._

- **Bandpass filter:** lets through only a band of frequencies (here 49.8-50.2 Hz) and weakens everything else, so speech and rumble don't drown out the hum.
- **Causal filter and group delay:** a filter that only sees the past (works live, sample by sample) holds back slow changes by a fixed-ish time, its group delay. The narrower the band, the longer the delay: 5 s for a 0.4 Hz band. Filtering forwards and then backwards ("zero-phase") cancels it.
- **STFT (short-time Fourier transform):** cut the audio into short overlapping windows and find which frequencies are in each one. You get frequency content over time; picking the loudest bin near 50 Hz in each window gives the ENF curve.
- **Window length vs precision:** a window of T seconds has frequency bins 1/T Hz apart (16 s gives 0.0625 Hz), so longer windows separate frequencies better. But each reading then averages T seconds of change, so the curve gets smoother and blurrier in time. You can't have both; ENF tools pick 8-20 s.
- **Zero padding at the edges:** to give the first and last windows something to stand on, the STFT fills in silence. Readings from half-empty windows are unreliable, so drop or mask the first and last half-window.
- **Quadratic (parabolic) interpolation:** fit a parabola through the peak bin and its two neighbours and take the parabola's top. That estimates the true peak between bins, getting thousandths of a hertz out of 0.0625 Hz bins.
- **Pearson correlation (r):** how well two curves rise and fall together, from -1 to 1, ignoring their average level and scale. That's why a clock offset in the recorder doesn't matter. It's the same as z-scoring both curves and averaging their products.
- **Score margin:** the top score alone says little. What matters is how far it beats the best wrong answer. With 5-minute clips a wrong time scored within 0.03 of the right one.
- **Benchmark bias vs benchmark noise:** a constant error on every test (always 5 s early) is a bias with a cause to find. Scattered errors are noise. Finding a bias is cheap if the tests know the true answer.

- **Zero-phase filtering (filtfilt):** run the filter forwards, then run it again backwards over the result. The backward pass's delay is the exact opposite of the forward one's, so nothing moves in time. It needs the whole recording in memory, which is fine for files.
- **Second-order sections (SOS):** a high-order filter written as a chain of small two-pole stages. A very narrow filter written as one big polynomial loses precision and can blow up; as a chain it stays stable.
- **Resampling and aliasing:** lowering the sample rate lets sound above the new Nyquist limit (half the rate) fold down and pretend to be a lower frequency. A resampler filters that out first. `resample_poly` also corrects its own filter's delay.
- **Hann window:** a smooth bump that tapers each STFT chunk to zero at both ends. Cutting a chunk off abruptly smears a pure tone across many bins; tapering keeps the peak tight.
- **Odd window length:** with an odd number of samples, the window's middle is one exact sample, so "the reading for second k" can mean exactly second k.
- **Zero-padding the FFT:** adding silence to the end of a window before the FFT gives more, closer-spaced bins. It doesn't add information, it interpolates the spectrum, but it gives the parabola fit a better place to start.
- **Log-parabolic peak:** a Hann window's peak is almost exactly a parabola on a log scale, so fit the parabola to log magnitudes for a more accurate in-between frequency.
- **Cross-correlation by FFT (convolution theorem):** sliding one curve along another and summing products at every offset is a cross-correlation. After an FFT that becomes one multiplication per frequency, so a month of offsets takes a fraction of a second instead of minutes.
- **NaN-aware statistics with masks:** set missing values to 0 and carry a separate 1/0 "valid" curve. Correlating with the mask counts how many seconds overlap at each offset, so every sum uses only the seconds valid in both.
- **Smoothing is not error (but it looks like it):** a 16 s reading averages 16 s of change. Compared with the raw truth it looks 3 mHz wrong; compared with the truth as a 16 s window would see it, 0.4 mHz. Judge a measurement against what it can possibly see.
- **Estimator bias:** a way of measuring can have its own bias. Shifting a curve by a fraction of a second also smooths it, which made a no-lag curve look ±0.45 s off. Check the ruler before trusting it.
- **Sabotage (mutation) testing:** break the code on purpose in the way a test is meant to catch, and check the test fails. A test that still passes on broken code is decoration. Now a project rule (D24).
- **CI vs CD:** CI (continuous integration) runs the checks automatically on every push, so a broken change is flagged in minutes. CD (continuous delivery or deployment) automatically packages or ships the software after the checks pass. We need only CI: there's nothing to deploy.
- **Ornstein-Uhlenbeck process:** a random wander with a pull back to the middle: each step adds noise and moves slightly towards the mean. A simple stand-in for grid frequency in tests.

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
