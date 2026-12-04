# enfmatch

A CLI that estimates when an audio/video recording was made by matching its mains hum (ENF) against the grid's logged frequency. Great Britain first. Portfolio and learning project: the owner is new to DSP, so explain each signal-processing concept where it's first used.

## Read first
- `docs/journal.md`: where things stand and what's next. Start here every session.
- `docs/specs/mvp.md`: decided scope, demo plan, evidence required.
- `docs/brief.md`: the original brief (background; the spec overrides it where they differ).

## Journal (required)
Before ending any session that did work, update `docs/journal.md`:
- Rewrite **Where things stand** (phase, done, next, open questions) and tick the build order.
- Add a dated **Log** entry at the top: what was done, what was found, decisions and why. Include failures.
- Put measured numbers in **Results** and new concepts in **What I've learned** (plain words, one or two lines each).
Commit it with the work.

## How to teach (owner's rule)
Teach through the decisions, not through exercises: don't hand the owner code to write.
- Record every real choice (technology, method, approach) in `docs/decisions.md`: options weighed, what was picked, why, its cost, and what would change it. Mark each decided, provisional or open.
- Each journal log entry has **Wins** and **Losses and mistakes** sections. Record failures honestly, including your own.
- List decisions that need the owner's call at the top of **Where things stand**, with a recommendation.
- When the owner's choice (or the spec's) has a better alternative, say so with the reason, then follow their call.

## How we work
- One build step per session (keeps the history easy to follow). Side questions within a step can get their own sessions; the step's session merges their results into the docs.
- Third-party code without a license (e.g. Heaton's enf-matching) is cloned outside the repo, in `../third_party/`, and never copied in.

## Commands
- Environment: Python 3.12 via `uv` (system Python is 3.9). `uv run ...`
- Check everything: `uv run ruff check && uv run ruff format --check && uv run pytest` (fix layout with `uv run ruff format`).
- Reference data: `uv run scripts/download_neso.py 2020-12` (or `--list`), then `uv run scripts/ingest_neso.py data/reference/uk/f-2020-12.csv` (or `--all`) to write the masked `.npy`. Explore with `uv run scripts/inspect_neso.py data/reference/uk/f-2020-12.csv` and `uv run scripts/plot_day.py 2020-12-22`.
- Package (`src/enfmatch/`): `reference` (NESO parsing, D10/D13 masks, ingest), `extract` (ENF from audio, D16/D19; `extract_best_harmonic`, D26; `clean`, the 31 s / 20 mHz median cleanup, `cleanup=True`, off by default, D40), `match` (NaN-aware search, D20; `Match.confident`, D27; cleaned-reading thresholds keyed by clip length, `match(..., cleaned=True)`, D42 B), `synth` (known-answer hum, clock drift, fair lag estimate, D22), `degrade` (noise, distortion, high-pass, AAC/Opus via ffmpeg, D25; speech-like bursts and non-grid tone stretches, D41), `audio` (any audio/video file to mono samples via ffmpeg, D32), `check` (`Readings` (cleaned readings and which were wild), `date_clip`: the whole clip unless a confident piece lands elsewhere, or two agreeing pieces, D44; claim check D35 with a tolerance; stricter edit check D45; the over-half-wild guard, `GUARD`, on for stretches of 5 minutes or less, D42 C / D46), `cli` (the `enfmatch` command, D34). `reference.load_span` / `match.search` search across month boundaries (D33); `reference.uk_to_utc` converts UK wall-clock times. The NESO-based tests skip unless 2020-12 is ingested (D21); the codec tests skip without ffmpeg.
- Step 4 suite: `uv run scripts/degradation_sweep.py` (~13 min, all ingested months, needs ffmpeg; `--quick` for a 10 s trial) writes `out/step4/results.csv`; `uv run scripts/step4_report.py` prints the tables and redraws `docs/figures/step4-*.png` (committed, D29).
- Realistic damage (D40, D41): `uv run scripts/degradation_sweep.py --per-cell 10 --no-level --out out/realistic` (~35 min; every search raw and cleaned) and `uv run scripts/degradation_sweep.py --per-cell 30 --first-rep 10 --no-level --conditions "bursts,non-grid tone,bursts + tone" --lengths 300,1200 --out out/realistic-extra` (held-out clips) and `... --per-cell 40 --conditions "partial tone" --lengths 300,1200 --out out/realistic-part` (~4 min), then `uv run scripts/realistic_report.py --extra out/realistic-extra/results.csv --extra out/realistic-part/results.csv`. D42 (decided B) put the cleanup in the command. `step4_report.py` and `level_report.py` read only uncleaned rows of the step 4 conditions.
- D40 part 2's fresh run (D44-D46): `uv run scripts/agreement_sweep.py` (~23 min, new seeds; `--quick` to try) then `uv run scripts/agreement_report.py`: 5-minute placements and 20-minute clips dated by the rule, guard off and on, false "edited" verdicts. D46's second guard test: `uv run scripts/agreement_sweep.py --per-cell 20 --salt "D46b|" --lengths 120,300,1200 --out out/guard-b` (~75 min) then `uv run scripts/agreement_report.py out/guard-b/results.csv --guard-test`. Seed salts used so far: "" (step 4, part 1), "D46|", "D46b|": a new test needs a new salt.
- Hum level (D38, decided: kept, off in the command): `uv run scripts/degradation_sweep.py --per-cell 10 --out out/level` (~23 min) then `uv run scripts/level_report.py` compares shape-only matching with level gates (`match(..., level_tol=)`, off by default).
- Step 5: real clips are listed in `docs/step5-clips.csv` (Parliament, D30; YouTube live streams timed by their recorded live start, D39: `yt-dlp -f bestaudio --download-sections "*00:10:00-00:30:00"`) (UK local start/end as asked in parliamentlive.tv's download form); files go in `data/samples/<name>.<ext>`. `uv run scripts/grade_clips.py` grades them (error vs claimed time, confidence, peak SNR per harmonic) into `out/step5/`. Parliament audio is never altered or published (D31).
- The program: `uv run enfmatch clip.m4a --month 2026-06` (or `--date YYYY-MM-DD`, a UK day; or `--claim "YYYY-MM-DD HH:MM"`, UK time, which also searches its month; `--tolerance 30` for YouTube claims, default 2 s; `--no-cleanup`; `--guard/--no-guard`; `--json`). A search window is required (D34). Reference folder: `--ref-dir`, `$ENFMATCH_REF_DIR`, or `data/reference/uk` under the current folder.
- Step 6 demo: `uv run scripts/demo.py --synthetic` (runs now; ~30 s; redraws the committed `docs/figures/step6-synthetic-*.png`) or `uv run scripts/demo.py` on the real clips in `data/samples/` (joins ENF curves, never audio, D31); output in `out/step6/`.
- CI: `.github/workflows/check.yml` runs the check command on push (D23). Actions are pinned to commit SHAs; pushing workflow changes needs `gh auth refresh -s workflow` once.
- NESO timestamps: 2015-2019 files carry a `+0100`/`+0000` offset; 2020 onward have none and are UTC; 2014 is day-first with no offset (probably UK local, unverified). From 2026-08, midnights are written as the bare date (accepted only in plain-UTC files). Frozen stretches (same value for 15 s or more, 20 s in 2018) are recording faults: mask as NaN (D10). So are one-second spikes and a hold ended by a lone 50.000 Hz reading (D13).
- Heaton benchmark (D14, D15): his clone is `../third_party/enf-matching`, his Python 3.10 env `../third_party/venvs/enf-matching-py310`. `uv run scripts/heaton_gb_check.py` builds synthetic GB clips and runs his code via `scripts/heaton_driver.py`; output in `out/heaton-gb/`. His filter delays results ~5 s (D16).
- Decisions live in `docs/decisions.md` (D1, D2, ...). Reference storage target: `data/reference/<grid>/YYYY-MM.npy`, float32, NaN = missing (D12).

## Conventions
- Timestamps are UTC everywhere internally.
- Reference data and media clips are never committed (`data/reference/`, `data/samples/` are gitignored); download scripts are.
- No AI attribution in commits, PRs or docs.
- A test written to catch a specific failure (a delay, an offset, a sign, a unit) gets a sabotage check: break the code that way once, confirm the test fails, record it in the journal, restore (D24). Never commit the sabotage.
- The tool says "no confident match" rather than guess; thresholds come from measured false-positive rates.
