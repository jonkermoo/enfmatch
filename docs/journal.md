# enfmatch journal

The project's running record: where things stand, what happened, what we found, and what I learned. Updated at the end of every working session.

## Where things stand
_Rewritten each session. Last updated 2026-11-27._

- **Phase:** Great Britain MVP, step 1 of 7 (get reference data, check its time zone, plot a day).
- **Done:** project brief and MVP spec; public repo [jonkermoo/enfmatch](https://github.com/jonkermoo/enfmatch); MIT license.
- **Next:** download December 2020 NESO frequency data with a script; check UTC vs UK local time around a clock change; plot one day.
- **Open questions:** NESO time zone; whether the Downing Street clip still has hum after studio processing and YouTube re-encoding.

## Build order (from the spec)
1. [ ] Reference data: download, check time zone, plot a day
2. [ ] Run an existing tool (Heaton's enf-matching) end to end as a benchmark
3. [ ] Our own extraction + matching
4. [ ] Synthetic tests with realistic degradation; accuracy charts
5. [ ] Real UK clips with known times, graded
6. [ ] Demo: one real clip matched, a wrong date rejected, a splice caught
7. [ ] README + demo video

## Log
Newest first. Each entry: what was done, what was found, decisions made.

### 2026-11-27: Planning and setup
- Took over a project brief from an earlier session ([brief.md](brief.md)) and interviewed the plan into a spec ([specs/mvp.md](specs/mvp.md)).
- **Decisions:** portfolio/learning project; write our own extraction and matching, using Heaton's code as a benchmark; public repo, MIT; I'm US-based, so UK ground truth comes from archives (e.g. parliamentlive.tv), not my own recordings; Python 3.12 via `uv`.
- **Dropped the deepfake demos** (Starmer, Khan). The clips are about 25 s, too short to match, and AI audio usually has no hum, so "fake not matched" would be true whether or not the tool works. Replaced with one real clip shown three ways.
- **Tightened the synthetic test plan:** clean injected hum would overstate accuracy, so tests add clock drift, phone high-pass filtering, lossy compression and harmonic distortion.
- Named the tool `enfmatch` (`enf` was taken on PyPI; I wanted plain and descriptive).
- No AI attribution in commits or PRs; enforced by friday's guard.

## Results
_Measured numbers go here as they come in: accuracy tables, demo outcomes, failures and why._

(none yet)

## What I've learned
_Concepts in my own words, added as they come up._

- **ENF (Electric Network Frequency):** the grid's real frequency wanders around 50/60 Hz as supply and demand shift. It's the same everywhere on one grid, so it works as a time fingerprint that recordings pick up as hum.
- **Search window vs accuracy:** a longer clip gives more readings to match, and a bigger search window gives more chances for a wrong position to score well by luck. Accuracy depends on both.
- **Why z-scores:** cheap device clocks are slightly off, which shifts the hum's absolute frequency. Matching on the curve's shape (z-scored) ignores that offset.
- **Git history rewrites:** a commit's ID is a hash of its content and its parent's ID, so editing an old commit changes every commit after it, which is why it needs a force push.
