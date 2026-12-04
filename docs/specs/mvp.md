# Spec: Great Britain MVP

Decided 2026-11-27 after interviewing the owner. Full background: `docs/brief.md`.

## Goal
A portfolio and learning project: a CLI that estimates when a UK audio/video recording was made by matching its mains hum (ENF) against NESO's 1-second grid frequency log. It must say "no confident match" when unsure, and the README shows measured accuracy.

The owner is new to DSP, so the project is also a guided course: each concept (sampling, FFT, windowing, bandpass, peak interpolation, z-score, cross-correlation) gets explained where it's first used.

## Non-goals (for the MVP)
- Deepfake demos (dropped: the ~25 s clips are too short to match, and absent hum proves nothing).
- Location beyond grid level; fusion layer; web app; video flicker; US logger. All are future work in the README.

## Decisions
| Decision | Choice | Reason |
|---|---|---|
| Name | `enfmatch` (repo, Python package, and command: `enfmatch clip.mp4 --grid uk`) | Plain and descriptive; `enf` is already taken on PyPI |
| Purpose | Portfolio / learning | Honest charts and README over polish |
| Core code | Write our own; Heaton's `enf-matching` used as a reference and a benchmark | Learning is the goal; the existing tool double-checks our answers |
| Repo | Public on GitHub, MIT license | Portfolio. Media clips are gitignored; README links to sources |
| Media | Owner downloads clips into `data/samples/` | Owner's call |
| Ground truth | Owner is US-based, so UK known-time clips come from archives with reliable timestamps (e.g. parliamentlive.tv) | Can't record UK hum locally |
| Python | 3.12 via `uv` (system Python is 3.9) | Current numpy/scipy; reproducible lockfile |
| Storage | One NumPy `.npy` file per grid per month (`data/reference/<grid>/YYYY-MM.npy`), float32 Hz, NaN = missing, element 0 = 00:00:00 UTC on the 1st | Changed from SQLite 2026-11-27 (decision D12): the data has no gaps, so array position is time; 0.5 ms to load a month vs 548 ms for SQLite rows; no new dependency |

## Demo (replaces the brief's real-vs-fake demo)
One real known-time clip (Downing Street rehearsal, 22 Dec 2020, if the hum is there; otherwise a Parliament clip), shown three ways:
1. Matched at its true time.
2. A false claimed date rejected.
3. A spliced version caught (segments match different times).

## Evidence
- Synthetic suite with **realistic** degradation: clock drift (sample-rate error of ±50 ppm), phone-style high-pass that removes 50 Hz, AAC/Opus compression, harmonic distortion, noise. Accuracy vs clip length (30 s–20 min) and noise, searching one day and one month.
- Confidence threshold set from measured false-positive rates on that suite.
- At least 3 real UK clips with known times, graded.

## Stopping point (D43, decided 2026-12-04)
The Great Britain project is done after: (1) D40 part 2, (2) the real clips graded again, plus the real demo if a clip supports it, (3) an honest README write-up with measured accuracy, including the failures, (4) an issue reporting the 5-6 s bias to Heaton's enf-matching. Nothing else gets added. The US logger (Phase 3) is a separate decision, made afterwards.

## Timeline
The owner estimates about 1 day of focused work. Realistic split: the code is roughly 1 day; the evidence (running the synthetic suite, finding and grading real clips, demo video, README) and learning the DSP will take longer. Plan in sessions, not a deadline.

## Open risks
- ~~NESO timestamp time zone~~: answered in step 1, UTC (decision D7).
- Studio audio in the Downing Street clip may have filtered out the hum.
- Platform re-encoding (YouTube/X) may weaken the hum in downloaded clips.
