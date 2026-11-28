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

## Commands
- Environment: Python 3.12 via `uv` (system Python is 3.9). `uv run ...`
- Check everything: (not set up yet; add here once tests exist)
- Reference data: `uv run scripts/download_neso.py 2020-12` (or `--list`), then `uv run scripts/inspect_neso.py data/reference/uk/f-2020-12.csv` and `uv run scripts/plot_day.py 2020-12-22`.
- NESO timestamps: 2018 and 2019 files carry a `+0100`/`+0000` offset (2014-2017 not checked yet); 2020 onward have none and are UTC. Frozen stretches (same value for 30 s or more) are logger gaps, not data.

## Conventions
- Timestamps are UTC everywhere internally.
- Reference data and media clips are never committed (`data/reference/`, `data/samples/` are gitignored); download scripts are.
- No AI attribution in commits, PRs or docs.
- The tool says "no confident match" rather than guess; thresholds come from measured false-positive rates.
