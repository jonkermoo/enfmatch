# Decisions

Every real choice in the project, with the options weighed, what was picked, why, what it costs, and what would make us change it. This kind of record is called an **ADR** (Architecture Decision Record): the point is that six months from now you can see *why*, not just *what*.

Status: **decided** (settled), **provisional** (good enough for now, revisit at the named step), **open** (needs your call).

Planning decisions from before step 1 (own extraction vs Heaton's, MIT, dropping the deepfake demos, the name) are in the journal's 2026-11-27 Planning entry and the spec.

---

## Open: need your call

### D10. How to treat frozen stretches in the reference data (open, before step 3)
**The problem:** NESO sometimes repeats one value for minutes (Dec 2020: five stretches, up to 927 s). These are logger gaps filled with the last reading, not real grid behaviour. If the matcher treats them as data, a flat stretch can line up with any flat-ish clip.
**Options:**
1. Mark them missing (NaN) and skip any match position that overlaps them. Simple and honest; costs a few minutes of searchable time per month.
2. Fill them by interpolating (drawing a straight line across). Keeps every position searchable, but invents data, and a straight line is still a fake curve to match against.
3. Ignore them. Free, and wrong.

**Recommendation: 1.** Invented data in the reference is the one place a forensic tool must not cheat. The cost is small: the five December stretches total 37 minutes out of 744 hours.
**Also open inside this:** the threshold. I used 30 s because real runs almost never exceed 6 s (99.9 % of runs) and the longest normal one seen was 18 s (in 2018's coarser data). 30 s leaves margin. A 20-29 s gap would slip through; we can measure that once more months are downloaded.

### D11. Tests and lint before matching code (open, recommend before step 3)
Step 1 has no tests: the scripts were checked by running them and reading the output, which is fine for one-off exploration. Step 3 (extraction and matching) is real logic where a silent bug produces a confident wrong date. **Recommendation:** add `pytest` and `ruff` (linter + formatter) at the start of step 3, and a single "check everything" command in CLAUDE.md. Not doing it now because there's nothing worth testing yet.

### D12. Where reference data lives long-term (provisional, revisit at step 3)
The spec says SQLite. Right now each month stays as the CSV NESO publishes (75-90 MB each). Options when matching needs fast loading:
- **SQLite** (spec): one file, SQL queries by time range. Row-per-second storage is bulky (about 2.7 M rows a month) and slow to load into numpy.
- **Parquet** (a compressed column file format): a month shrinks to a few MB and loads into pandas in well under a second. Needs `pyarrow`, a large dependency.
- **NumPy `.npy` per month**: a start time plus an array of frequencies (one per second). Smallest code, fastest load, no new dependency. Works because the data has no gaps: second *n* of the month is element *n*.

**Leaning:** `.npy`, because the "no gaps, one reading per second" finding makes a timestamp column redundant. This would change the spec, so it's your call at step 3.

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

### D8. Scripts in `scripts/`, not in the package yet (provisional, revisit at step 3)
The download, inspection and plot code lives in `scripts/` as standalone files, not inside `src/enfmatch/`. They're one-off exploration tools, and putting them in the package now would mean designing an API before knowing what the matcher needs. When the CLI needs to fetch data itself (`enfmatch fetch 2020-12`), the downloader moves into the package.
**Cost:** a little duplication: `inspect_neso.py` and `plot_day.py` both parse timestamps the same way. Acceptable for two scripts; a third copy would be the signal to move it into the package.

### D9. Plots as static PNGs with matplotlib (decided)
Options: matplotlib (static images), plotly (interactive HTML in the browser). Picked **matplotlib**: PNGs drop straight into the README and journal, and it's the library every DSP tutorial uses, so its spectrogram and FFT plots will be familiar later. Plotly is nicer for zooming around a month of data; worth adding only if exploring by eye becomes a real task.
