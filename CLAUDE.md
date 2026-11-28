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

## Commands
- Environment: Python 3.12 via `uv` (system Python is 3.9). `uv run ...`
- Check everything: (not set up yet; add here once tests exist)

## Conventions
- Timestamps are UTC everywhere internally.
- Reference data and media clips are never committed (`data/reference/`, `data/samples/` are gitignored); download scripts are.
- No AI attribution in commits, PRs or docs.
- The tool says "no confident match" rather than guess; thresholds come from measured false-positive rates.
