# Project Brief: ENF-Based Timestamp Verification for Audio and Video

Technical definition: Electric Network Frequency (ENF) analysis for passive, reference-based temporal authentication of multimedia, with constraint-based candidate narrowing for short recordings.

Working name: Grid Hum Timestamp Tool.

Handoff document from an earlier session (saved 2026-11-27). Decisions made after this live in `docs/specs/`.

## 1. Goal

Build a tool that estimates when an audio or video recording was made by matching the faint power-grid hum inside it against a log of the grid's real frequency.

- Phase 1 (software only): Great Britain, using free public grid data.
- Phase 2: United States, using our own cheap hardware logger.
- Long term: fact-checking tool for viral clips (verify or reject claimed dates, flag edits).

### 1a. MVP (presentable, Great Britain only)

Do not move on from Great Britain until all of this is done.

Scope
- CLI: `enf match <media_file> --grid uk [--window START END]`
- Ingests NESO 1-second CSVs into SQLite
- Extracts ENF from audio (50/100/150 Hz, harmonic weighting)
- Ranked candidate times with scores, plus "no confident match" when the top two are too close
- Overlay plot: recording curve vs reference at the best match
- Short text report per run

Evidence it works
- Synthetic test suite: accuracy vs clip length (30 s, 1, 2, 5, 10, 20 min) and noise level, searching one day and one month. Publish the chart.
- At least 3 real UK clips with known recording times, graded.

The three demo cases (required before leaving GB)
1. Downing Street rehearsal video, 22 Dec 2020 (expected: match on that date, or documented reason it failed, e.g. hum filtered)
2. Keir Starmer deepfake audio, Oct 2023
3. Sadiq Khan deepfake audio, Nov 2023

For 2 and 3: report whether any hum consistent with the claimed time exists. Record every result honestly, including failures. A clean "our tool could not confirm this, here's why" is still a valid demo.

Deliverables
- README with method, accuracy chart, demo results, limitations
- 2 to 3 minute demo video: real clip matched, fake clip not matched

MVP success criteria (targets, not guarantees)
- Synthetic 10-minute clips: correct time (±2 s) in at least 90% of runs when searching one month
- Tool never reports a confident wrong answer on the synthetic suite above an agreed score threshold
- All three demos run and documented

### 1b. Long-term goal: "When and where," with fallbacks for weak clips

Grid hum alone cannot give precise location. Within one grid the signal is nearly identical everywhere. Precise location has to come from fusing ENF with other signals, where ENF supplies an exact time that makes the other signals far more powerful.

| Tier | Precision | Method |
|---|---|---|
| L1 | Grid (GB vs Ireland vs continental Europe; US Eastern vs Western vs Texas) | ENF match against multiple grid references |
| L2 | Region within a grid (rough) | Multiple reference loggers in different cities; compare small local frequency and timing differences. Experimental |
| L3 | City / area | Fusion layer, using the ENF-derived exact time |
| L4 | Precise spot | Sun/shadow geometry plus visual matching; outdoor video only |

Fusion layer: once ENF gives the exact time, other clues become location clues: sun position from shadows, historical weather at that hour, acoustic markers (sirens, crosswalk signals, train horns, BirdNET bird species), sunrise/sunset times.

Fallback chain for clips without enough hum: audio ENF (fundamental + harmonics) → video light flicker (rolling shutter, 100/120 Hz) → multi-clip stacking → context filters (posting time, metadata, claimed date, daylight, weather) → environmental markers.

Output: ranked (time, region) candidates with a confidence per layer and which layers contributed.

Scope rule: verifying public media and claims, not locating private individuals.

## 2. How it works

- Grid nominal 50 Hz (UK/Europe) or 60 Hz (US); real frequency wanders roughly ±0.02 Hz with supply/demand.
- All generators on one grid are synchronized, so the wobble is essentially identical across the grid; one reference log covers the region.
- Mains-powered devices or ones near wiring pick up the hum. Indoor lights flicker at 2x grid frequency, which rolling-shutter cameras capture as faint bands.
- Extract the wobble, slide it along the reference log; best fit = recording time.

Strong at: timestamping, verifying a claimed date, detecting splices, identifying the grid. Weak at: precise location.
Metadata doesn't make it obsolete: metadata is easy to fake and usually stripped. If metadata exists, compare and flag disagreement.

## 3. Prior work (do not rebuild from scratch)

- London Met Police forensic lab: UK grid hum logged since 2005, used in court.
- Robert Heaton, "How to date a recording using background electrical noise" + github.com/robert/enf-matching
- `pip install enf` (github.com/ropcat/enf): packaged fork of Heaton's code
- Hum Catcher (pypi.org/project/hum-catcher): CLI, needs ffmpeg
- Libhum (github.com/RaphaelJ/libhum): GPU ENF extraction and matching
- ENFormant (github.com/CargoCultScientist/ENFormant): Bellingcat community tool
- Binghamton / AFRL papers on ENF for deepfake detection (2022). 2026 arXiv "An Agentic ENF Framework for Forensic Video Authentication Against Generative AI": AI video can contain an ENF-like flicker line, so presence of hum proves nothing; only consistency with an independent reference counts.
- Consensus: recordings over ~10 minutes match reliably; short clips are an open problem.

First task: install one or two of these, run them on UK data, read their source.

## 4. Where we add something new

- Open US reference data (FNET/GridEye data not public since 2018). Cheap Raspberry Pi loggers. Consider emailing FNET about student access.
- Short clips: tool as a filter that ranks candidates, then cut with context clues.
- Higher-resolution reference (own logger 10+/s vs UK 1/s).
- Combined audio + video flicker.
- Stacking multiple clips of one event.
- Simple web app for fact-checkers.

## 5. Data sources

GB: NESO data portal, "System Frequency" (https://www.neso.energy/data-portal/system-frequency-data). 1-second, monthly CSVs back to at least 2014, NESO Open Data Licence. Verify immediately: timestamp time zone (UTC vs UK local / BST), coverage for Dec 2020, Oct 2023, Nov 2023, publication lag. GB only (Northern Ireland is on the Irish grid). If downloads are blocked, place CSVs in `data/reference/uk/`.

Other: KIT dataset, 1-second frequency from 12 synchronous areas (arXiv 2006.01771).

US (Phase 2): own logger. Eastern, Texas (ERCOT), Western, Quebec are separate grids.

## 6. Pipeline

Part A, reference ingestion: load CSVs / logger output → normalize to (timestamp_utc, frequency_hz) → SQLite, one table per grid, indexed on timestamp.

Part B, matcher:
1. ffmpeg: mono, downsample to ~1000 Hz.
2. Bandpass around fundamental and harmonics (UK 50/100/150; US 60/120/180). Phones often filter the fundamental; weight harmonics by SNR.
3. Sliding window (~10 s window, 1 s hop; try shorter), spectral peak with interpolation; divide harmonic results by harmonic number.
4. Clean: outlier removal, light smoothing, z-score (shape over absolute values, because of device clock error).
5. Match: normalized cross-correlation at every offset, FFT-based for speed.
6. Confidence: best vs second best; "no confident match" when close. Never force an answer.
7. Output: top candidates, scores, grid, confidence, overlay plot.

Extras: edit detection (per-segment matching), grid ID, video flicker mode, ffprobe metadata check.

## 7. Short-clip strategy

30 s at 1/s ≈ 30 readings, which resembles many moments in a year. Keep top N candidates, cut with filters (posting time, claimed date/metadata window, daylight, weather/season, video flicker as second score), and refine the signal. Rejecting a claimed time is easier than confirming one.

## 8. Accuracy expectations (to be measured)

| Situation | Expected |
|---|---|
| Strong hum, 10+ min, search one day | Correct, ±1–2 s |
| Strong hum, 5 min, search a month | Often correct, not reliable |
| Under 2 min, or weak hum | Usually ambiguous |
| Heavy noise suppression, outdoor battery recordings | Hum may be absent |

## 9. US logger hardware (Phase 2)

Pi Zero 2 W ($15), microSD ($8), USB sound card ($10), 9V **AC-output** wall adapter ($10), two resistors as voltage divider. ~$45, 1–2 W. Logs (timestamp, frequency) every second or 10x/s to SQLite, optional cloud upload. NTP sync required; log NTP status. Safety: only via the low-voltage AC adapter, never wire to mains.

## 10. Test plan

1. Synthetic: inject faint hum following real UK reference at a known time, add noise, recover the time. Vary length and noise.
2. Real clips with known time (livestreams with on-screen clocks, UK Parliament sessions).
3. Demos.
4. Unknown clips only after stage 2 performs well.

## 11. Demo cases (UK)

1. Downing Street press briefing rehearsal (leaked by ITV News, Dec 2021; recorded 22 Dec 2020). Risk: studio audio may filter hum.
2. Keir Starmer deepfake audio, Oct 2023 (~25 s clips, Labour conference). Full Fact found no evidence they were genuine.
3. Sadiq Khan deepfake audio, Nov 2023 (Armistice Day).

Wording rule: absent or mismatched hum is supporting evidence, not proof. Claim only "inconsistent with being recorded at the claimed time and place," and cite existing fact-checks.

## 12. Tech stack

Python 3, numpy, scipy, matplotlib, ffmpeg/ffprobe, SQLite. Later: GPU matching, FastAPI web app.

## 13. Suggested repo layout

```
enf-tool/
  README.md
  data/reference/uk/  data/reference/us/  data/samples/ (gitignored)
  enf/ ingest.py extract.py match.py filters.py edits.py flicker.py report.py
  logger/logger.py
  tests/test_synthetic.py
  notebooks/
```

## 14. Build order

Phase 1 (GB MVP): 1) download a month of UK data, plot a day; 2) run an existing tool end to end; 3) own extraction + matching; 4) synthetic tests + charts; 5) real known-time clips; 6) three demos; 7) README + demo video.
Phase 2: 8) ranked candidates + context filters; 9) video flicker, harmonic fusion, stacking; 10) edit detection.
Phase 3: 11) US logger (laptop, then Pi); 12) TX/West loggers, L2 experiment; 13) publish open US data.
Phase 4: 14) fusion layer; 15) web app.

## 15. Ground rules

- Say "no confident match" rather than guess.
- Be honest about failure rates and what hum cannot prove.
- Verify media and timestamps, not track individuals.
- Credit prior work (Met Police lab, Heaton, Libhum, Hum Catcher, Bellingcat community, research papers).
