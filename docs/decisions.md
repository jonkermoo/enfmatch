# Decisions

Every real choice in the project, with the options weighed, what was picked, why, what it costs, and what would make us change it. This kind of record is called an **ADR** (Architecture Decision Record): the point is that six months from now you can see *why*, not just *what*.

Status: **decided** (settled), **provisional** (good enough for now, revisit at the named step), **open** (needs your call).

Planning decisions from before step 1 (own extraction vs Heaton's, MIT, dropping the deepfake demos, the name) are in the journal's 2026-11-27 Planning entry and the spec.

---

## Open: need your call

### D13. One-second spikes in the reference (open, before step 3)
Found while investigating D10: single readings 20-60 mHz away from both neighbours that snap straight back. The whole grid can't jump and return in one second (it's tied to the spinning mass of every generator), so these are probably measurement glitches. Usually 5-30 a month, but Dec 2020 has 528 and Jun 2024 has 98, in bursts (e.g. 15 Dec 2020 18:05). Related: two short holds in Mar 2020 end in a single reading of exactly 50.000 Hz, which looks like a logger default value.
**Options:** mask them as NaN like frozen stretches (consistent with D10); smooth them with a median filter (replaces each value with the middle of its neighbours, which removes lone spikes but also blunts real fast changes); leave them, since one bad second in a 10-minute window barely moves a correlation score.
**Not yet investigated:** how often they'd change a match. To decide with numbers at the start of step 3.

---

## Decided 2026-11-27 (side sessions)

### D10. Frozen stretches: mask them, score on valid seconds (decided)
**What they are:** recording faults, now proven rather than assumed. Elexon (the electricity market's settlement body) runs its own GB frequency meter. Outside the freezes it agrees with NESO to a few mHz; inside the 13 Jun 2023 freeze it shows the grid moving 200 mHz while NESO's file stays flat. Every long freeze ends with a one-second "catch-up" jump (34-149 mHz), unlike real fast events, which fall over 4-5 seconds. All 11 freezes of 30 s or more happened on weekdays and 10 of 11 in office hours, which points to activity on NESO's recording system. 7 of the 11 are in Nov-Dec 2020. NESO doesn't document them.
**Threshold:** 15 s for 0.001 Hz data, 20 s for 2018's coarser data (was 30 s). Natural runs get about 3x rarer with each extra second up to ~12 s; from ~13-15 s the counts stop falling, which is where the second population (faults) takes over. Masking a rare natural 15 s run costs seconds; letting a fault through puts a fake shape in the reference.
**Handling:** set frozen seconds to NaN (a "not a number" marker for missing values). Score each match position on the seconds that are valid in both curves, if at least 80 % of the window is valid. The 80 % is provisional, calibrated in step 4 from false-positive rates.
**Options rejected:**
- Skip every position touching a freeze: one 927 s freeze would make ~25 minutes of start times unsearchable for a 10-minute clip.
- Fill from Elexon: no Elexon data for 2020 (the demo month), and 15 s readings are too coarse.
- Interpolate: invents data.
- Ignore: a fake flat line can match.

**Bonus:** scoring on valid seconds also avoids a divide-by-zero, since a fully flat window has zero variation.
**Would change if:** step 4 shows masked windows cause false positives (then raise the 80 %), or evidence shows 15-20 s runs are natural.
**Known gap:** a 13 s hold ending in a fake 50.000 Hz reading slips under 15 s; see D13.
**Wins:** an assumption became evidence; the threshold was too loose by half. **Loss:** the 2020 freezes can't be cross-checked directly (no Elexon data that year), so they rest on the same signature as the checked 2022-2023 ones. Another source (Kruse et al.'s frequency database) treats constant stretches of 1 minute or more as corrupt; from a search excerpt only, not read in full.

### D11. Tests and lint: pytest + ruff now (decided)
**Why tests at all:** DSP bugs rarely crash; they give a plausible number, which here is a confident wrong date. Likely ones in step 3: time-stamping a window at its start instead of its centre (a constant offset), Hz vs mHz or samples vs seconds, the sign of the correlation lag, FFT frequency resolution, time zone regressions. Tests that fit:
- Synthetic known-answer tests: fake hum cut from a known point; the match must land within ±1 s.
- Property tests: shift the clip by k seconds and the answer moves by k.
- Real-clip regression tests (step 5).

**Linter vs formatter vs tests:** a linter (`ruff check`) reads code without running it and flags likely mistakes. A formatter (`ruff format`) rewrites layout only. Tests check answers. Only tests catch wrong answers.
**When:** now, not "start of step 3" as first written. The D10 masking code is real logic and gets the first real test. **That original timing was a mistake on my part.**
**Tools (vetted on PyPI):** pytest 9.2.0, ruff 0.17.6 (replaces flake8, black and isort). Deferred:
- `hypothesis` (property-based tests): when step 3-4 needs it.
- CI (GitHub Actions, free for public repos): with the first real test.
- A type checker (mypy 2.4.1 if any): types can't see unit or offset bugs (everything is "float array"), and pandas typing is noisy. Revisit at the end of step 3.

**Check command:** `uv run ruff check && uv run ruff format --check && uv run pytest`. The three scripts were reformatted once (layout only) and re-run with identical results.
**Small mistake:** the first config comment assumed ruff's old default rules; ruff 0.17 enables far more by default. Caught with `--show-settings`.

### D12. Reference storage: one `.npy` per month, float32, NaN = missing (decided; changes the spec)
**Layout:** `data/reference/<grid>/YYYY-MM.npy`. Element 0 is 00:00:00 UTC on the 1st; element n is n seconds later. The start time comes from the file name.
**Measured on Dec 2020** (warm cache):

| Option | Size | Load a month |
|---|---|---|
| CSV as published | 74.7 MB | 509 ms |
| **`.npy` float32 (chosen)** | **10.7 MB** | **0.5 ms** (1 hour via memory-mapping: 0.1 ms) |
| `.npz` compressed | 2.2 MB | 6 ms |
| Parquet (needs pyarrow, ~130 MB dependency) | 3-11 MB | 5-12 ms |
| SQLite, row per second (the spec's choice) | 51.2 MB | 548 ms |

**Why:** the data has no gaps, so an array position *is* a time, and a time column is redundant. SQLite was 5x bigger and ~1,000x slower to bulk-load, which is what matching does, and gives no extra ability. No new dependency.
**Dtype:**
- float32 (32-bit decimal number) is accurate to 2 µHz, 500x finer than NESO's 0.001 Hz steps. Every value round-trips exactly, checked on the whole month.
- Integer millihertz would be smaller and also lossless, but integers can't hold NaN, so missing seconds would need a fake value like 0 that something eventually treats as real.

**Cost and guard:** this relies on no gaps. Ingest must place each value at its UTC second, fill holes with NaN, and fail loudly if the row count isn't days × 86,400. It must never just append rows.
**Would change if:** a future grid logs at irregular times, or disk space gets tight (switch to `.npz`).
**Loss:** my first question to you was too dense (a table plus jargon). Leading with "position = time" worked.

---

## Decided in step 1 (2026-11-27)

### D1. Project tooling: `uv` (decided)
Options: system `pip` + `venv`, Poetry, `uv`. Picked **uv**: one tool for Python versions, virtual environments and a lockfile (`uv.lock`, which pins exact versions so the project installs the same everywhere). It's the current standard for new Python projects and much faster than Poetry. System Python here is 3.9, too old for current numpy; `uv` installs 3.12 per project without touching the system.
Layout: `uv init --package`, which puts code in `src/enfmatch/`. The "src layout" stops tests from accidentally importing your working folder instead of the installed package. It's the standard for anything that will become an installable CLI.

### D2. Data library: pandas, not polars (decided, cheap to revisit)
- **pandas:** the default for tabular data in Python, with the most tutorials and Stack Overflow answers, and it works directly with matplotlib.
- **polars:** newer, much faster, stricter API. Its speed matters at hundreds of millions of rows; a month here is 2.7 M rows and loads in about a second.

Picked **pandas** because the learning material matters more than speed at this size. The heavy maths (FFT, correlation) will run in numpy either way, so this choice only affects loading and cleaning.
**Would change if:** we load years of data at once and loading becomes the slow part.

### D3. Dependencies: numpy, pandas, matplotlib only (decided)
Each was checked on PyPI before adding: right name, real project, permissive license (BSD-style), recent release. That check matters because AI tools sometimes suggest package names that don't exist, and attackers register those names with malware ("slopsquatting").
**Not added:** `requests` (the downloader uses Python's built-in `urllib`, enough for a few plain GET requests), `scipy` (not needed until filtering in step 3).
**Known gap:** numpy 2.5.5 was 12 days old when installed. Some teams wait a week or two before taking new releases, in case one turns out compromised. We don't have that rule; fine for now, worth adding once the project has CI.

### D4. Download via NESO's API, not the web page (decided)
Options: scrape the HTML page for links; hard-code the file URLs; ask the data portal's API. NESO's portal runs **CKAN**, a common open-data platform with a JSON API (`package_show`) that lists every file and its URL.
Picked **the API**: web page layouts change without notice and break scrapers; hard-coded URLs miss new months. The API is the supported way in.
Detail worth knowing: the script matches on file names (`f-2019-12.zip`, `fnew-2020-12.zip`), not display names, because the display names switched from a hyphen to an en dash in later years. That would have silently matched nothing.

### D5. Unzipping safely (decided)
Some months come as zip files. The script reads the one CSV inside into memory instead of calling `extractall()`. A malicious zip can contain paths like `../../.ssh/config` that write outside the target folder (the "zip slip" attack). NESO is trustworthy, but the safe way costs nothing.

### D6. Which months to fetch first (decided)
Not just December 2020: also March and October 2020 (clock changes, needed for the time zone question), and October 2018, 2019 and 2025, one from each file-format era. Each October also contains a clock change, so six downloads answered both the time zone question and the "does the format change between years" question. That's how the 0.0025 Hz resolution in 2018 was found.

### D7. NESO timestamps are UTC (decided, with evidence)
Evidence and limits are in the journal's step 1 log entry. In code: files with an offset (`+0100`) are converted to UTC; files without one are read as UTC. The one thing not proven is that offset-free files aren't on some other fixed offset. The known-time clips in step 5 are the independent check.
**Update (D10 session):** 2015-2017 files carry `+0100`/`+0000` offsets like 2018-2019. 2014 files are different: day-first dates with no offset (`01/06/2014 01:00:00` is 1 June), and June starts at 01:00, which suggests UK local time. pandas guessing the format reads it as 6 January, so 2014 needs its own parser and a clock-change check before use. 2014-2017 values move in 0.001 Hz steps; only 2018 is coarser.

### D8. Scripts in `scripts/`, not in the package yet (provisional, revisit at step 3)
The download, inspection and plot code lives in `scripts/` as standalone files, not inside `src/enfmatch/`. They're one-off exploration tools, and putting them in the package now would mean designing an API before knowing what the matcher needs. When the CLI needs to fetch data itself (`enfmatch fetch 2020-12`), the downloader moves into the package.
**Cost:** a little duplication: `inspect_neso.py` and `plot_day.py` both parse timestamps the same way. Acceptable for two scripts; a third copy would be the signal to move it into the package.

### D9. Plots as static PNGs with matplotlib (decided)
Options: matplotlib (static images), plotly (interactive HTML in the browser). Picked **matplotlib**: PNGs drop straight into the README and journal, and it's the library every DSP tutorial uses, so its spectrogram and FFT plots will be familiar later. Plotly is nicer for zooming around a month of data; worth adding only if exploring by eye becomes a real task.
