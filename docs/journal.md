# enfmatch journal

The project's running record: where things stand, what happened, what we found, and what I learned. Updated at the end of every working session. Every choice and its reasoning is in [decisions.md](decisions.md).

## Where things stand
_Rewritten each session. Last updated 2026-12-04 (D46 decided: the guard is on for 5-minute stretches)._

> **Nothing needs your call.** D46 is decided: a second fresh run, with its rule committed first, passed, so the over-half-wild guard is on for stretches of 5 minutes or less. The work is committed locally, **not pushed**: push when you're happy (`git push`).
>
> **Your hands, optional:** the fifth clip, Gloucester, stalled at 4 minutes. From the project folder:
> ```
> yt-dlp --no-continue -f bestaudio --download-sections "*00:10:00-00:30:00" -o "data/samples/2026-09-24-gloucester.%(ext)s" "https://www.youtube.com/watch?v=6bZ-vxiMjZ8"
> ```
> The Parliament clips (D30) are still optional.
>
> D28: "confident" stays at 1 % false matches per month searched; re-decide with a bigger measurement before the README (step 7). The fresh runs measured 1.3-1.4 % for 20-minute clips: a little over. 5-minute placements, with the guard: 0.4 %.

- **Phase:** Great Britain MVP, finishing (D43). D40 part 2, the first of the four finishing steps, is done. Next is grading the real clips again.
- **Done:**
  - Brief, spec, public repo, MIT license. `uv` project (Python 3.12; numpy, pandas, matplotlib, scipy; dev: pytest, ruff). CI runs the check command on every push (D23).
  - Step 1: NESO data, UTC (D7), frozen stretches (D10), tests and lint (D11), one `.npy` per month (D12).
  - Step 2: Heaton's enf-matching benchmarked; his causal filter makes GB answers 5-6 s early (D14-D16).
  - Step 3: our own pipeline in `src/enfmatch/` (`reference`, `extract`, `match`, `synth`): 0 s error on Heaton's 15 clips, his are -5 to -6 s (D18-D22).
  - Step 4: realistic damage (`degrade`, D25), harmonic picking (D26), a measured confidence rule (D27), a 2,520-clip sweep with charts in `docs/figures/`.
  - Step 5, tools: clips chosen (D30), licence limits (D31), reading any audio/video file (`enfmatch.audio`, D32), searching across months (D33), UK time to UTC, `scripts/grade_clips.py`.
  - Step 6, built: the `enfmatch` command (D34), claim checking (D35), edit checking by 5-minute segments (D36), and `scripts/demo.py` (D37).
  - After step 6: checking the hum's level as well as its shape (D38): kept in the library, off in the command.
  - Step 5, first real clips (2026-12-03): none dated as a whole; pieces fit at 12-21 s before YouTube's start. D40 decided: C.
  - D40 part 1 (2026-12-03): bursts and non-grid tone in the synthetic suite (D41), the median cleanup, thresholds re-measured; D42 decided B.
  - **D40 part 2 (2026-12-04):** the command now cleans readings and uses the cleaned thresholds (D42 B); dates a clip by the whole clip unless a confident piece lands elsewhere, or by two agreeing pieces (D44); calls a clip "edited" only when each time has two pieces behind it (D45); takes `--tolerance` for claims. On 1,320 fresh synthetic clips, 20-minute clips are right and confident 51 % (whole clip alone: 45 %), confidently wrong 0.2 % (0.6 %), and no unedited clip was called edited (0.8 % before). The guard (D46) failed its first run's rule; a second pre-registered test on 5-minute stretches passed (wrong-but-confident 0.67 % to 0.12 %, no right answers lost), so it's on for stretches of 5 minutes or less. 128 tests.
- **Stopping point (D43):** three steps left, then the project is done.
- **Next:** grade the real clips again (D43 step 2, with the guard on as the command now runs) through the command's path, with `--tolerance 30` for YouTube claims. `scripts/grade_clips.py` still uses the old whole-clip search on uncleaned readings, so update it first to use `check.Readings` (cleaned) and `check.date_clip`, as `scripts/demo.py` now does. Then the real demo if a clip supports it, the README write-up (step 7), and the Heaton issue.
- **Open questions:**
  - Absent searches pass about 1.3-1.4 % for 20-minute clips in both fresh runs (target 1 %); 5-minute placements, with the guard, 0.4 %. Part of D28's re-decision before the README.
  - Why do cleaned 20-minute clips sometimes land 2-3 s off (2.3 % in the fresh run, every kind of damage)? Harmless for dating; still unexplained.
  - Why do only some stretches of real audio follow the grid? Chester's strong non-grid tone near 50 Hz is unexplained. D41's tone model is a guess too.
  - Does Parliament's broadcast audio carry usable hum at all? If none does, the real demo can't run and that is the result.
  - Edits shorter than 10 minutes a side are no longer called (D45). Splice detection rates weren't swept.
  - What a NESO value means: an instant or an average (D17). Matters only for sub-second claims.
  - 2014 files: day-first, no offset, probably UK local; unverified, so not ingested.

## Build order (from the spec)
1. [x] Reference data: download, check time zone, plot a day
2. [x] Run an existing tool (Heaton's enf-matching) end to end as a benchmark
3. [x] Our own extraction + matching
4. [x] Synthetic tests with realistic degradation; accuracy charts
5. [ ] Real UK clips with known times, graded (four YouTube clips tested 2026-12-03: hum in stretches; D40 C parts 1 and 2 done; grade again next)
6. [ ] Demo: one real clip matched, a wrong date rejected, a splice caught (built and run on synthetic recordings; the real run waits on D40)
7. [ ] README write-up + issue to Heaton's repo (demo video optional, D43)

## Log
Newest first. Each entry: goal, what happened, wins, losses and mistakes, and which decisions were made (full reasoning in [decisions.md](decisions.md)).

### 2026-12-04: The guard, tested again on 5-minute stretches (D46 part b)
**Goal:** your call on D46: "Test 5-min rule fresh". The guard failed the first run's rule (it didn't help 20-minute clips) but looked useful on 5-minute clips and pieces. Rather than relax the first rule after seeing the result, treat that as a new claim and test it on a new run, with the rule written and committed first.

**What was done**
1. Wrote the pass/fail rule into D46 and committed it (`efcb18b`) before running anything: metric, minimum gain, largest cost allowed, run size and seeds. Pass needed wrong-but-confident on 5-minute placements to fall by at least 0.20 points, with right-and-confident falling by at most 0.10 points on 5-minute placements and on 2-minute clips. `scripts/agreement_report.py --guard-test` applies it mechanically.
2. Ran it: 3,960 clips with a seed salt no run had used ("D46b|"), 2, 5 and 20 minutes, every condition and band SNR, 20 per cell. 4,450 s (the machine was busy with other work, about 1.5 times the estimate). None failed.
3. Applied the rule: **PASS.** Switched the guard on for stretches of 5 minutes or less, as the rule said (`GUARD = True`, `GUARD_MAX_S = 301`). Longer whole clips keep no guard; their pieces are guarded. 2 new tests and 2 rewritten for 5-minute stretches (128 in all).

**What was found**
- 5-minute placements: wrong-but-confident 0.67 % to 0.12 %; right-and-confident 37.14 % both ways. 2-minute clips: right-and-confident 14.32 % both ways. The first run's numbers (0.67 % to 0.15 %) repeated almost exactly on new clips.
- Across both runs the guard vetoed no right answer at all, in 9,900 5-minute placements and 1,320 2-minute clips.
- False passes of 5-minute placements in months the clip isn't from fell from 0.97 % to 0.37 %.
- 20-minute clips dated by D44 are unchanged with the guard on only for 5-minute stretches (right 50.9 %, wrong 0.4 %).

**Wins**
- The claim was tested properly: rule committed first, new seeds, a run twice the size of the first, and the result applied exactly as written.
- The effect replicated closely, so the first run's 5-minute numbers weren't luck.

**Losses and mistakes**
- The second run was needed only because my first rule was badly aimed (it judged 20-minute clips, which the guard couldn't help). One well-aimed rule would have saved over an hour of compute.
- The run took 74 minutes against my estimate of about 50: the machine was shared with other work, and I didn't check the load before starting.
- 2-minute clips were tested for cost only, not for gain; the guard covers them because the rule said "5 minutes or less".

**Sabotage checks (D24):** guard off by default failed 1 test; no length limit (20-minute clips guarded) failed 1; the limit one second short (5-minute clips unguarded) failed 1. All restored, checked byte for byte.

**Choices made:** D46 decided (your call to test fresh; the pre-registered rule decided it).

### 2026-12-04: Dating by agreeing pieces (D40 part 2)
**Goal:** D43's first finishing step. The real clips carried grid hum only in stretches, so: date a clip from its whole curve *and* its 5-minute pieces, make the edit check stop crying wolf, add a claim tolerance for YouTube's late start times, turn the cleanup on in the command with its own thresholds (D42 B), and build the over-half-wild guard behind a switch, decided by a fresh run (D42 C).

**What was built**
1. **Cleaned thresholds (`match`, D42 B):** a second table for cleaned readings (2 min 0.370, 5 min 0.256, 10 min 0.194, 20 min 0.173; under 2 minutes never), keyed by the curve's length in seconds, because how many readings survive the cleanup varies. `match(..., cleaned=True)`.
2. **`check.Readings`:** the curve as matched plus which seconds the cleanup dropped, so a stretch knows its own share of wild readings.
3. **The dating rule (`check.date_clip`, `check.decide`, D44):** the whole clip's answer counts if it's confident and no confident piece lands more than 30 s away; a group of two or more pieces agreeing within 2 s counts on its own. Exactly one candidate: that's the date. Otherwise "no confident match". The rule is a plain function so the sweep measures the command's own code.
4. **Stricter edit check (D45):** "edited" needs two starts, each backed by two pieces. A lone disagreeing piece gives "cannot tell" and is reported as such.
5. **`--tolerance SECONDS`** for claims (default 2), `--no-cleanup`, `--guard/--no-guard`; JSON gains `cleanup`, `wild_share`, `dated` and each match's threshold. The ".webm shows nan s" display bug is fixed ("about N s" from the readings).
6. **The guard (D42 C):** `check.locate(..., guard=)`, switch `check.GUARD`, off.
7. **The fresh run:** `scripts/agreement_sweep.py` builds clips exactly as `degradation_sweep.py` does (its clip-building is now a shared `make_clip`; old runs reproduce unchanged) but with new seeds, cleans them, and places each whole and piece by piece in its own month and three others; `scripts/agreement_report.py` applies the rule with the guard off and on. 1,320 clips, 18,480 placements, 23 minutes, no failures. I wrote the guard's decision rule into the script and D46 before running it.
8. `scripts/demo.py` now uses the command's path (cleaned readings, the rule). The synthetic demo is unchanged in outcome; its committed figures were redrawn (the confidence shown went from 9.2 to 10.1 under the cleaned table).
9. **Tests:** 24 new (126 in all), mostly in `tests/test_dating.py`; the fake June month moved to `tests/conftest.py` so both test files share it.

**What was found** (tables in Results)
- **The rule works as intended on new clips.** 20-minute clips right and confident 45 % to 51 %, confidently wrong 0.6 % to 0.2 %. Clips with a non-grid tone (the danger part 1 found) go from right 3 % to 57-60 % at clear hum, and their confident wrong answers from 3.3 % to 0. Nothing that was right got blocked (0 of 660).
- **Two agreeing pieces never happened by luck:** in 1,980 searches of months the clip isn't in, pieces dated nothing. Every false pass was a whole clip with no confident piece to object.
- **The stricter edit check removed every false "edited"** on unedited clips (0.8 % to 0 %).
- **The guard helps short clips and changes nothing for long ones** (D46). By my rule fixed in advance it stays off; I recommend switching it on, and that's your call.
- **False passes run a little over 1 %:** 1.4 % for both 5- and 20-minute clips (guard off). Part 1's held-out 5-minute figure was 0.9 %. Within what a few hundred searches can tell apart, but not comfortably under the target. D28's re-decision should use these numbers.

**Wins**
- The tone-edge danger (confidently wrong 6-8 % in part 1) is gone in the fresh run, measured on clips nobody had looked at.
- The rule and the guard's decision criterion were fixed before the run, and the report runs the command's own `decide`, so the numbers describe the shipped code.
- Every sabotage check failed a test (below).
- The demo and the command work end to end on audio files through the new path.

**Losses and mistakes**
- **I keyed the cleaned table by the wrong count at first:** I used D27's valid-reading counts (285 for 5 minutes) as if they were the curve's length (301). The quick trial run showed a 5-minute clip has 301 slots; fixed before the full run, so no result used the wrong keys.
- **My guard criterion was stricter than its purpose.** Asking for a fall on 20-minute clips too, where the rule had already removed the wrong answers, means a guard that helps 5-minute clips for free still fails it. A better-written rule would have judged each length the guard can actually affect. I've left the decision to you instead of changing the rule after the fact.
- The stricter edit check now misses edits that leave only one piece on a side (any clip under 20 minutes, or a cut near either end). A test records this cost.
- `demo.py` broke on the new `check_claim` signature; only the demo run caught it. The scripts aren't covered by the test suite.
- `scripts/grade_clips.py` still uses the old path and needs updating before the re-grade (next session).
- The 2-3 s offsets of cleaned 20-minute clips (2.3 %) are still unexplained.

**Sabotage checks (D24):** cleaned readings using D27's table failed 1 test; the cleaned table keyed by valid readings instead of length failed 1; the whole clip never contradicted failed 1; contradiction at 2 s instead of 30 failed 1; one lone piece allowed to date a clip failed 1; the guard's comparison flipped failed 1; the guard always on failed 1; the edit check back to D36's rule failed 1; the claim tolerance ignored failed 1; the command not cleaning by default failed 1. (Runs stopped at the first failure.) All restored; files compared byte for byte with copies.

**Choices made:** D44 (dating rule, provisional), D45 (stricter edit check, provisional), D46 (guard: off by the rule fixed in advance; open for you, recommended on). D40 and D42 records updated.

### 2026-12-04: The stopping point (D43)
**Goal:** decide whether the project is still worth doing next to other portfolio projects, and where it ends.
**What was weighed:** the idea isn't new (ENF dating is an established forensic method) and the real-clip result may be "it rarely works on YouTube audio". What makes it worth finishing: the measured 5-6 s bias in Heaton's tool, confidence thresholds set from measured false-match rates, sabotage-checked tests, and an honest account of real data. Those only count once written up.
**Decided (owner):** D43. Four finishing steps (D40 part 2, re-grade, write-up, Heaton issue), then stop. The US logger is a separate decision afterwards.
**Losses and mistakes:** the project ran past its 1-day estimate without a fixed end. It should have had a stopping point from the start.

### 2026-12-04: D42 decided
**Goal:** the owner's call on whether the command uses the cleanup.
**Decided:** B, then C if confirmed (D42). The command cleans readings and uses thresholds measured for cleaned readings; the over-half-wild guard waits for a fresh run on new seeds, because it was devised after seeing the results it was tested on.

### 2026-12-03: Realistic damage and the cleanup, measured (D40 part 1)
**Goal:** D40 option C, part 1. The real clips had two kinds of damage step 4 never tested: bursts of wild readings, and stretches where a tone near 50 Hz that isn't the grid drowns the hum. Add both to the synthetic suite, add the cleanup (D40's median filter) as a library option, re-run the sweep with and without it, re-measure the confidence thresholds, and say whether 5-minute pieces can stay near 1 % false matches.

**What was built**
1. **Bursts (`degrade.add_bursts`, D41):** speech-like noise phrases of 0.3-3 s, 10-30 dB above the hum in its 1 Hz band, covering 5-30 % of the time. That gives 10-50 % wild readings (median 24 %), typically 135 mHz off: the real clips had 11-48 %.
2. **Non-grid tone (`degrade.add_tone`, `tone_pieces`, `tone_part`, D41):** in some 5-minute pieces, a tone 6-12 dB above the hum, centred in 49.9-50.1 Hz, wandering about 10 mHz on its own, with harmonics so the picker can't escape it. Added to the audio before noise and codec, so the damage reaches the readings the way real damage does.
3. **The cleanup (`extract.clean`, `extract_best_harmonic(..., cleanup=True)`, off by default):** drop readings more than 20 mHz from the median of the 31 s around them. Settings as fixed on 2026-12-03, not tuned.
4. **The sweep:** every clip is now searched twice, as extracted and cleaned, against the same months. Main run: 10 conditions x 6 band SNRs x 6 lengths x 10 = 3,600 clips, 36,000 searches, 36 minutes. Held out: 1,080 more clips of the three new conditions at 5 and 20 minutes, and 480 clips of "partial tone" (a tone edge inside the clip). `scripts/realistic_report.py` prints everything below. Searching now uses all 20 ingested months (step 4 had 16), so the old conditions' numbers differ slightly from step 4's.
5. **Tests:** 15 new (101 in all): the cleanup drops wild readings and keeps good ones, its window is centred, it skips gaps and is off by default; bursts make 10-50 % wild readings tens of mHz off; the cleanup rescues a burst clip; the tone takes over its stretch and nothing else, at every harmonic; tone pieces are chosen as described.

**What was found** (tables in Results)
- **5-minute pieces can stay near 1 % false matches, with thresholds measured for them.** Pooled over all conditions: on held-out clips, 1.0 % (uncleaned) and 0.9 % (cleaned) of searches in a month the clip isn't in passed; confident answers more than 30 s off were 0.4 % and 0.9 %. A piece drowned entirely by the tone (no grid hum to find) was confident 1.0 % / 0 % of the time, as a wrong-month search should be. One cell is over: uncleaned pieces with a tone edge inside passed 2.6 % of absent searches (cleaned: 0.6 %).
- **The cleanup needs its own thresholds.** Fewer, smoother readings make lucky fits score higher: 5 minutes needs 0.256 cleaned against 0.175 uncleaned (D27 has 0.193). With them, step 4's damage is dated about as often (within one clip in 30), and 20-minute clips with bursts go from right and confident 1 % to 80 % (clear hum). D42, your call.
- **Pieces under bursts are rarely confident:** 0 % uncleaned, 17 % cleaned at clear hum. Bursts break every piece a little, so a piece has too few good readings; the whole cleaned clip has enough. Tone stretches are the opposite: pieces without the tone are dated (60 % of 5-minute tone clips, about the half not drowned), whole clips almost never (5 %).
- **Whole clips with a tone edge inside are dangerous:** confidently wrong (elsewhere in the month) 7.5 % uncleaned, 5.8 % cleaned at clear hum. The step where the readings jump from grid to tone dominates the shape score and fits some other jump in the month. That's the strongest argument for part 2: a whole-clip answer must be backed by agreeing pieces.
- **The cleanup can't see the tone:** a smooth tone isn't wild, so it drops none of it (0 % dropped, though 40 % of readings are off the grid).
- **Re-measured thresholds don't need the new damage to rise:** thresholds from step 4's damage only, and from all ten conditions, agree within sampling noise (0.208 vs 0.175 at 5 minutes uncleaned; 0.256 vs 0.256 cleaned). The new damage makes right answers rarer, not wrong ones look better, except the tone edge above.

**Wins**
- A clear answer to D40's open risk: 5-minute pieces can be held near 1 %. Part 2 can go ahead as planned.
- The cleanup is measured, not assumed: a big gain on bursts, no loss elsewhere, and the price (higher thresholds) known before it reaches the command.
- Looking at the confident wrong answers one by one found the real danger (a tone edge inside a clip), which the averages hid, and that most "wrong" 20-minute answers were the right place 2-3 s off.
- Every sabotage check failed the tests as it should (below).

**Losses and mistakes**
- **The first full run crashed after about 25 minutes and saved nothing.** A clip fell in a 3.1-hour hole in NESO's September 2026 log (a month ingested after step 4), and one failed clip stopped the whole run. Fixed: clips are redrawn until 80 % of their seconds are logged, and a clip that still fails becomes a row saying why.
- **I ran the sabotage checks while the sweep was starting,** on the same source files. Its workers might have loaded sabotaged code, so I stopped it and restarted (a few minutes lost). Sabotage only when nothing else is running from the folder.
- **My tone model was too kind at first:** tone stretches lined up with the 5-minute pieces, so no test piece was half tone. Real stretches won't line up. Caught by reading the wrong answers; patched with "partial tone", run apart and not used to set thresholds.
- **The guard in D42 C was thought of after seeing these results,** so its measured gain is flattering until a fresh run confirms it.
- The two new models are guesses matched to one statistic of four real clips (the share of wild readings); the tone's range and wander are not measured from real audio.
- 35 searches failed: cleaned 30 s and 1 minute clips left with under 2 readings. Harmless (those lengths are never confident), but recorded.
- Cleaned 20-minute burst clips sometimes land 2-3 s off (4 % at clear hum), confidently. Not explained.

**Sabotage checks (D24):** the cleanup using the mean instead of the median failed 2 tests; a trailing window (lagging 15 s) failed 3; the cleanup on by default failed 3; the burst level's sign flipped (bursts quieter than the hum) failed 3; the tone's level sign flipped failed 2; the tone placed at the clip's start instead of its stretch failed 1; the tone without harmonics failed 2; the partial tone covering the whole clip failed its test. All restored.

**Choices made:** D41 (the new damage model, provisional). D42 opened: whether the command uses the cleanup, and with which thresholds (your call; recommended B, then C after a fresh run). D40's record updated.

### 2026-12-03: The first real recordings (step 5, part 2)
**Goal:** you downloaded four of the five YouTube live streams (D39); Gloucester stalled. Test each with the command, and find out why it fails where it does.

**What happened**
- **As built, the command dated none of the four as a whole.** Every answer was "no confident match"; Lincolnshire's claim came back inconclusive, not contradicted. No confident wrong answer.
- **Why (Lincolnshire first):** the 50 Hz hum has the grid's level and spread (50.101 vs 50.093 Hz; 63 vs 62 mHz), but 18 % of its readings are wild: far from their neighbours, probably speech swamping the hum for a moment. Dropping readings more than 20 mHz from the median of the surrounding 31 s took the fit near the claim from r 0.51 to 0.93, and a search of all of September then found 18 Sep 10:40:27 UK, confident (1.24), 23 s before the claimed start.
- **The same cleanup, unchanged, on the other three:** Bristol has almost no hum (8.3 dB) and stayed "no confident match". Chester and Dunstable stayed undated as whole clips.
- **Piece by piece** (each 5 minutes, near the claim): Lincolnshire 3 of 4 pieces fit at 19-21 s early; Dunstable 2 of 4 at 17-21 s; Chester 1 of 4 at 12 s, but that one fits almost perfectly (r 0.98). The pieces that don't fit, don't fit at any nearby offset, so these are not skips in the recording: the hum just isn't from the grid there. Chester's strong 23.7 dB tone near 50 Hz is mostly something else (a guess: low organ notes).
- **YouTube's recorded live start is 12-21 s later than the real start** in all three that matched. The clips also came out 1,210 s long, not 1,200, so yt-dlp may start its cut a little early. Either way, D39's "to the second" was wrong: it's good to about half a minute.

**Wins**
- The first real recordings line up with NESO's log: the method works on real audio, in stretches.
- The tool kept its main promise as built: no confident wrong answer on a whole clip.
- The cleanup didn't conjure a match on Bristol, the clip with no hum.

**Losses and mistakes**
- The program as built dated none of the clips. Step 4's synthetic damage (steady noise) missed the two things real audio has: bursts of wild readings, and stretches where the 50 Hz sound isn't grid hum. So step 4 overrated real-world accuracy.
- The cleanup made one 5-minute piece of Chester confidently wrong, and the edit check then called the unedited stream "edited". A false alarm.
- I chose the cleanup's settings (31 s, 20 mHz) after looking at Lincolnshire. That flatters Lincolnshire; the other three were tested with them unchanged.
- D39 assumed YouTube's start was good to the second. It's off by 12-21 s.
- The first two downloads landed in `~/Developer/data/samples/`, because the terminal was in the parent folder; I moved them. One of my scripts searched into March 2026, which isn't ingested, and crashed; fixed by using `reference.pad_end`, as the command does.
- The grading was done with throwaway scripts, not `scripts/grade_clips.py`; the formal run waits on D40.
- The command prints "nan s" for a .webm file's duration (display only).

**Choices made:** D40 opened, then decided by you: C (date by stretches, re-measured on realistic synthetic damage).

### 2026-12-01: One 5-minute test through the command (while the real clips wait)
**Goal:** you asked for one test on a 5-minute clip. No real clips are downloaded yet, so I built one: 5 minutes of hum following NESO's log from 24 Sep 2026 21:13:37 UK, noise added, saved once as AAC (64 kbit/s), the same recipe as the step 6 demo. Then I ran the installed `enfmatch` command on the file, giving it only the month (and, in two runs, a claim). The throwaway build script is not committed.

**What was found** (table in Results)
- At 10 dB band SNR it found the exact second (r 0.990, confidence 3.83) in about 2 s. A true claim was supported (0 s off); a claim 3 days early was contradicted by exactly +3 d.
- At 5 dB it was 1 s off and still confident (2.12). At 0 dB it said "no confident match": its best guess was a wrong day, but at confidence 0.19 that guess wasn't given as an answer.

**Wins**
- The whole command works end to end on a 5-minute file, and it holds back when the hum is too weak instead of naming a wrong date.

**Losses and mistakes**
- Still synthetic: clean grid hum we put in ourselves. It says nothing about whether real rooms carry hum, or how far YouTube's start time is off.
- The edit check can't run on 5 minutes (it needs at least 10).

**Choices made:** none.

### 2026-11-30: Easier real clips: UK live streams on YouTube (D39)
**Goal:** you said any real clip would do, since the point is to see whether the program finds timestamps on real recordings, and asked me to find them. The Parliament form emails every link, so I looked for recordings whose start time is recorded somewhere we can read.

**What was found**
- **YouTube records when a live stream started, to the second.** A finished live stream's page data holds `liveBroadcastDetails.startTimestamp`. The page itself shows only the date. That makes any saved UK live stream a recording with a known start.
- **Five chosen** (D39): Bristol City Council (Feb 2026), Chester Cathedral evensong (Aug), Lincolnshire County Council (Sep), Gloucester City Council (Sep), and a Methodist church service in Dunstable (Oct). Four kinds of room, all in Great Britain, all in months NESO has published. Council chambers and churches run PA systems and stream gear on mains power, so there's a fair chance of hum; that's still the open question.
- **NESO changed its file format in August 2026:** each midnight is written as the bare date (`2026-08-02` instead of `2026-08-02 00:00:00`), 31 rows a month. The reader refused the files, as designed, rather than guess. Now a bare date is accepted only in a file whose other rows are plain UTC times, and means 00:00:00. Fetched and ingested 2026-02, -08, -09 and -10. September 2026 has 11,158 frozen seconds (0.44 %, the most of any month so far), none in the clip windows.

**Wins**
- No email forms: five commands download all five clips.
- The reader's strictness caught a silent format change instead of misplacing a midnight.

**Losses and mistakes**
- Nothing is downloaded or graded yet: you download the clips (I don't download media).
- The start is less certain than Parliament's: the saved video may begin a few seconds before or after the recorded live start (Lincolnshire's video is 18 s longer than its live start-to-end). The grading will show it.
- The first search script found nothing: YouTube's search pages changed layout, so I read the video IDs a different way.

**Sabotage check (D24):** making bare dates mean 12:00:00 instead of 00:00:00 failed the new test (a duplicate second). Restored.

**Choices made:** D39 (YouTube live streams as a second source, provisional).

### 2026-11-28: Can the hum's level rescue short clips? (side question after step 6, D38)
**Goal:** you asked what we can do about clips under 2 minutes (no answer, not even an approximate one) and about searching only one month at a time. Of my ideas you picked "use the hum's level, not just its shape" to try first.

**What was done**
1. `match.score_and_level` returns, for every candidate time, the shape score (Pearson's r, as before) and the **level gap**: the clip's average frequency minus the grid's over the same seconds. Computed from the same running sums, so it costs almost nothing. `match.gate` drops candidates whose gap is too big; `match(..., level_tol=)` uses it. Off by default.
2. The step 4 sweep now records the level gap at the true time and the result under gates of ±2, 5, 10 and 20 mHz, for the same clips (`--out out/level`). `scripts/level_report.py` compares them and re-measures the confidence threshold for each gate. Full run: 2,520 clips, 23 minutes.
3. A guard test: a clip reading 8 mHz high shows a gap of +0.008 Hz at its true place; a 5 mHz gate rules that place out, 10 mHz keeps it.

**What was found** (table in D38 and Results)
- **It helps a little, only for 1-2 minute clips.** 1-minute clips with a clear hum: right 2-12 % of the time before, 23-40 % with ±5 mHz, but still almost never confident. 2-minute clips: confident and right 31 % → 35-37 %. 5 minutes and up: no change.
- **30-second clips: nothing.** A 30 s clip holds only two or three independent readings (the 16 s windows overlap). No score can find one time among 2.6 million from that.
- **A gate tighter than the recorder's clock error makes confident wrong answers.** ±2 mHz shut out the true time of clips whose clock ran 50 ppm off (2.5 mHz), and the best remaining wrong time was then confident 6-9 % of the time. That's the one failure the tool must not have.
- **Faint hum reads too close to 50.000 Hz.** When noise dominates, the readings land anywhere in the band, and their average sits near its middle.

**Wins**
- A clear, measured answer in one run: the same 2,520 clips, so the only difference is the gate.
- Found the danger (confident wrong answers from a too-tight gate) in a test, before it reached the command.

**Losses and mistakes**
- **My idea was oversold.** I called it "the most promising" and said it "could make 1-minute clips usable". Measured: they still aren't confident, and 30 s clips gain nothing. The information in a short clip is the limit, not the score.
- The first quick-run report crashed on missing table cells (the quick run covers only some lengths). Fixed.

**Sabotage checks (D24):** flipping the gap's sign (grid minus clip) and averaging the whole reference instead of only the seconds under the clip: the guard test failed both times. Restored.

**Choices made:** D38, option C, decided by you on 2026-11-30: the level gate stays in the library and the sweep, off in the `enfmatch` command.

### 2026-11-28: The program, and the demo on synthetic recordings (build step 6)
**Goal:** the spec's demo: one real clip matched at its true time, a false claimed date rejected, a splice caught. That needs a program to run, and until now there wasn't one: `enfmatch` printed "Hello from enfmatch!". So this step built the program, then the demo on top of it. Done in the same session as step 5 at your call, while the clips wait to be downloaded.

**What was built**
1. **The `enfmatch` command (`src/enfmatch/cli.py`, D34).** `enfmatch clip.m4a --month 2026-06`, `--date 2026-06-17` or `--claim "2026-06-10 14:40"`. It reads the file, picks the clearest harmonic, searches the window and answers in plain words, or as JSON with `--json`. It refuses to search without a window, because D27's "confident" was measured for one month and searching all 16 months at once would multiply the lucky fits.
2. **Claim check (`check.check_claim`, D35).** Supported (confident match within 2 s), contradicted (confident match elsewhere; says how far), or inconclusive (no confident match). Weak hum never contradicts a claim.
3. **Edit check (`check.check_edits`, D36).** Cuts the curve into 5-minute segments and places each one on its own. In an unedited clip they all imply the same start; after a splice or a cut, the later segments imply a different one.
4. **The demo (`scripts/demo.py`, D37).** `--synthetic` builds two 20-minute recordings from NESO's real June 2026 log at the clips' times (17 Jun 2026, 14:40 and 12:05 UK), with noise and AAC compression, and runs the three cases, then the installed command on the files. Without the flag it runs the same on the real Parliament clips, joining their ENF curves, never their audio (D31).
5. **11 new tests (83 in all)** on a fake grid month: right claim supported; a claim 3 days early contradicted by exactly +3 days; a no-hum clip inconclusive; unedited clip consistent; two stretches joined, and a stretch cut out, both caught at the right segments; under 10 minutes "cannot tell"; the command end to end on a WAV in summer time (UK 14:40 = 13:40 UTC), text and JSON; no window is a usage error.

**What happened (synthetic demo, 15 dB band SNR, AAC; Results has the numbers)**
- **Matched:** 17 Jun 2026 14:40:00 UK, 0 s off, r 0.995, confidence 9.2 (1.0 is the bar).
- **False claim rejected:** "10 Jun 14:40" is CONTRADICTED; the clip fits +7 d 0 h 0 min 0 s later. Its score at the claimed time is -0.43.
- **Splice caught:** minutes 0-10 of the 14:40 recording joined to minutes 10-20 of the 12:05 one: EDITED; segments 0-1 imply 14:40:00, segments 2-3 imply 12:05:00, both exact. Same result splicing the audio files themselves. The whole spliced clip gets "no confident match", which is honest: it isn't from any one time.

**Wins**
- The program now exists and answers the spec's three questions in plain words, from one search.
- The three checks share one code path (`enfmatch.check`) between the command, the demo and the tests, so what the demo shows is what the command does.
- All three guards failed when sabotaged (below).

**Losses and mistakes**
- **The first claim chart was unreadable:** a month of per-second scores is a solid grey block. Now one point per hour (the best score in it).
- **Then its dashed "found" line hid the very peak it marked;** the hour's best was 0.995 but the line was drawn on top of it. I checked the numbers before blaming the data. Now the claimed and found scores are dots.
- **The first splice chart levelled each curve against the whole clip,** so neither half lined up with its NESO stretch even though the match was exact. Now each panel is levelled on the segments that fit it.
- **The first synthetic files were AAC-encoded twice** (once in the damage model, once when saving). Harmless, but not what the docstring said. Now encoded once.
- **Not yet shown on real audio.** Everything in this entry is synthetic; the real demo may well fail on weak hum.

**Sabotage checks (D24):**
- **Error sign flipped** (claimed minus found): the 3-days-off claim test and the command's JSON test failed (-604,800 s instead of +604,800).
- **No-hum clips judged anyway** (the "not confident: inconclusive" rule removed): the no-hum test failed; the noise clip was called contradicted.
- **Segment position not subtracted** (implied start = where the segment was found): 4 tests failed, including the unedited clip, which was then called edited.

All three restored, then rerun green.

**Choices made:** D34 (the command), D35 (claim verdicts), D36 (edit check), D37 (synthetic and real demo).

### 2026-11-28: Where we are before the first real test (a pause between steps 5 and 6)
You asked for a summary of step 5 before moving on, and to keep it here. In plain words:
- **What exists:** a pipeline that turns any audio or video file into a hum curve, finds where that curve fits in a month of NESO's grid log, and says how sure it is (steps 1-4), plus the tools to grade real clips against a known start time (step 5).
- **What's proven:** on synthetic hum built from NESO's real log, with realistic damage (noise, compression, phone filtering, clock drift), 5+ minute clips land on the right second when the hum is strong enough, and the "confident" label is right about 99 % of the time it's given (step 4).
- **What isn't:** none of it has met a real recording yet. Every test so far was on hum we built. The five Parliament clips are the first test of the program on real audio, and it may fail: broadcast audio is cleaned up professionally and may carry little hum.
- **What will tell us:** each clip's median peak SNR against step 4's yardstick (under 10 dB: never right; 18 dB and over: always right on synthetic clips), and whether each clip lands on its asked-for start.
- **Why build step 6 before the clips arrive:** the demo needs the same downloads, and the program it demonstrates didn't exist yet. Building it now means the first real test runs the finished program, not just the grading script.

### 2026-11-28: Real clips, part 1: choosing them and building the tools (build step 5)
**Goal:** grade at least 3 real UK recordings with known times. First find clips you can download and whose time is known; build what grading needs while you download them.

**What was found**
- **The spec's demo clip can't be used.** The leaked Downing Street rehearsal (22 Dec 2020) is about 40 seconds as published and no source gives the time of day, only the date. Step 4 says nothing under 2 minutes is confident, and with no known time it can't be graded (D30).
- **parliamentlive.tv works as a source.** Every sitting since Dec 2007, an index with wall-clock times, and a download form that cuts a section and emails an audio-only link. Its page stores times in UTC (`MeetingEndTime 2026-06-17T18:34:21Z` for a sitting shown as ending 7.34pm BST).
- **But its form shows times in the viewer's time zone.** The page converts UTC to the browser's local time (`new Date(...).toTimeString()`), so from New York a 14:00 UK start shows as 09:00. Easy to get a clip 5 hours off without noticing.
- **The licence is stricter than the form's summary (D31).** Use is allowed only "to make a fair and accurate report of parliamentary proceedings", with no editing at all. Analysing privately stands on copyright law's research exceptions rather than the licence; publishing the audio is out either way. So the audio is never altered or published, and the splice demo will join hum curves from two unaltered clips instead.
- **Five clips chosen,** all 20 minutes, all in already-ingested months (no new NESO downloads), four rooms: a 2020 hybrid committee, the Commons chamber, the Lords chamber and a Commons committee. One GMT date and two BST dates, so a one-hour time-zone slip would show. The fifth covers NESO's own 38 s freeze on 22 Dec 2020, to test masked seconds on real audio. Checked: the other four windows have no masked seconds. List: [step5-clips.csv](step5-clips.csv).

**What was built**
1. **Reading any file (`enfmatch.audio`, D32):** ffmpeg decodes, mixes to mono and resamples to 4000 Hz straight into numpy; `probe` reports codec, rate, channels and duration.
2. **Searching across months (`reference.load_span`, `match.search`, D33):** joins month files so a clip over midnight at a month's end is found; a missing month is an error.
3. **UK time to UTC (`reference.uk_to_utc`):** GMT in winter, BST in summer, refuses the repeated and skipped hours at the clock changes.
4. **`scripts/grade_clips.py`:** for each clip in the list: every harmonic's median peak SNR, the error against the claimed time searching its day and its month, score, confidence, and a plot of the clip over NESO at the claimed time.
5. **14 new tests (72 in all).** A known hum survives WAV (stereo, 44.1 kHz), AAC in .m4a and AAC inside an .mp4 video, landing on the exact second. Months join with position still equal to time. Clips 10, 150 and 290 s before a month's midnight are found exactly, as is a real NESO clip over the Nov/Dec 2020 boundary. Time zones convert by season.
6. **Trial run of the grader** on a fake "real" clip: a hum following NESO from 14:40 BST on 17 Jun 2026, saved as AAC. Error 0 s, confidence 8.0. With the claimed start moved 3 s later it reported -3 s, as it should.

**Wins**
- Found the time-zone trap in the download form by reading its code, before anyone downloaded a clip 5 hours off.
- Step 4's results translate directly into a yardstick for real clips (Results): median peak SNR under 10 dB never right, 18 dB and over always.
- No new reference downloads needed: all clips are in months we have.

**Losses and mistakes**
- **I first summarised Parliament's terms from the form's short version** and recommended splicing "in analysis only". You questioned it; the full licence turned out stricter (reporting only, no editing). D31 was rewritten before you decided.
- **The grader's first trial failed:** padding the month search by the clip's length reached into July 2026, which isn't ingested. Now it pads only into ingested months.
- **One sabotage check was partial (D24):** dropping the last second of the first month at the join failed the position test and two of the three month-boundary clips, but the clip with only 10 s past midnight still passed (8 of those 10 readings are the NaN edge), and so did the real Nov/Dec clip (a 1 s slip in half the clip didn't move the best offset). The position test is the precise guard.
- The audio timing test checks whole seconds only. A decoder delay of tens of milliseconds (e.g. raw AAC without its padding note) would pass it; step 4's codec test covers that case for AAC.

**Sabotage checks (D24):** the decoder dropping the first 2 s made all three file formats land 2 s off. Treating UK times as UTC failed the time-zone test. The month-join off-by-one: see above.

**Choices made:** D30 and D31 (decided by the owner), D32 (reading and grading, provisional), D33 (joining months).

### 2026-11-28: Synthetic tests with realistic damage (build step 4)
**Goal:** find out how the step 3 pipeline holds up on the kind of audio it will really get, draw accuracy charts, and set the "no confident match" threshold from measured false-match rates (the spec's evidence list). Done in the same session as step 3, at your call; `CLAUDE.md` says one step per session, so this entry is kept separate.

**What was built**
1. **CI (D23):** `.github/workflows/check.yml` runs the check command on every push, actions pinned to commit SHAs (`checkout` v7.0.1; `setup-uv` v10.3.3, not the 8-day-old v10.4.0). Committed, **not pushed**: see Losses.
2. **Damage (`enfmatch.degrade`, D25):** clock drift (in `synth_hum`), noise set by its SNR in a 1 Hz band around 50 Hz, soft-clip distortion, a phone's 150 Hz high-pass, 16-bit saving, and AAC or Opus through ffmpeg.
3. **Harmonic picking (D26):** `extract_best_harmonic` reads 50, 100 and 150 Hz and keeps the one whose peaks stand highest above the noise. Each reading now carries its peak SNR.
4. **Confidence (D27):** `Match.confidence` (1 = threshold) and `Match.confident`, from the Fisher-z margin and a threshold table by clip length. Nothing under ~2 minutes is confident.
5. **The sweep:** `scripts/degradation_sweep.py` builds 2,520 clips: 7 conditions x 6 band SNRs (+30 to -10 dB) x 6 lengths (30 s to 20 min) x 10. Each comes from a random start in one of the 16 ingested months, masked seconds and all. Each clip is searched in its own day, its own month, and 3 months it isn't in. That's 12,600 searches in 13 minutes on 14 processes. `scripts/step4_report.py` turns the results into tables, the threshold check and two charts.
6. **Tests:** 14 new (58 in all). The noise level is calibrated; the drift sign is right; the high-pass and distortion do what they claim; the codecs keep timing; the picker picks; damaged clips land within ±1 s; and confidence accepts a clean 5-minute clip, rejects an absent one and never accepts a 1-minute one.

**What happened**
- **One kind of damage alone barely matters; noise decides.** Drift, distortion, high-pass, AAC and Opus each leave 5-20 minute clips 100 % right at 10 dB band SNR and above, the same as noise alone. Below -5 dB nothing works.
- **Damage together is far worse than one at a time.** The high-pass shrinks the 50 Hz hum to a few 16-bit steps, then the codec drops it as inaudible. The full phone chain needs 20 dB where the others need 10. Without the harmonic picker it failed outright: at 20 dB the 50 Hz reading scored 9.4 dB of peak SNR (noise level) and the 100 Hz one 20.4 dB, which found the right second.
- **Clip length matters below 5 minutes.** At 10 dB: 2-minute clips 40-90 % right, 5 minutes and up 100 %. 30 s clips were never right: a 16 s window leaves them 15 readings, and some stretch of a month fits 15 readings by luck.
- **"Wrong" at 0 dB is mostly "a few seconds off".** 20-minute clips at 0 dB were exact only 50-60 % of the time, but found the right place (±30 s) 95 % of the time. The noisy score peak is broad, so ±1 s mixes "lost" with "imprecise".
- **Confidence: the measure was chosen by data, and Fisher z won.** With each candidate's threshold set so 1 % of absent searches pass, it accepted 29 % of all clips, against 16.5 % for the raw margin and almost none for "best r" or "peak height". (34 % were right at all.) A single threshold over-trusted long clips, because overlapping windows make readings less independent than they look, so the threshold is a measured table by length. Held out: 0.6-2.1 % of absent searches pass, around the 1 % target.
- **The 80 % rule (D10) can't be calibrated this way:** even in Dec 2020 only 0.2 % of 20-minute windows fall below 80 % valid. Kept.

**Wins**
- The suite found the realistic failure (high-pass + codec) and the fix (pick the harmonic) in the same afternoon, with a test that holds it.
- Confidence is now a measured rule, not a guess: the step 3 log's own mistake (made-up margin thresholds) didn't repeat.
- Every new guard test got a sabotage check (D24); see "Sabotage checks" below.
- The held-out check turned "1.03 % by construction" into an honest 0.6-2.1 %.

**Losses and mistakes**
- **The CI push was refused:** the `gh` login lacked the `workflow` permission. You granted it (the 2FA code had to be found in the GitHub Mobile app, not a notification).
- **Then the first CI run failed in 0 s: my YAML was invalid.** A step name contained `here: reference`, and in YAML a colon plus space in an unquoted value starts a new key. I never parsed the file before pushing. Fixed by quoting the name; checked with a YAML parser this time.
- **ffmpeg's AAC encoder hung for 5+ minutes** on a 5 s test clip, then again on noise. I lost about 10 minutes before suspecting the encoder rather than my code. Stopping it, my first `pkill` left two processes running; I force-stopped them by process number. I deliberately didn't use a broader pattern, because another project's ffmpeg was running on the same machine. Fix: `-aac_coder fast` and a 120 s time limit on every call.
- **I seeded clips with Python's `hash()`,** which Python randomises per process: results would have differed on every run. Caught on the 16-clip trial run, before the full sweep.
- **I first measured the threshold's false-match rate on the same data that set it** (1.03 % is then true by definition). Added the held-out split.
- **One sabotage check was hollow:** writing Opus to `.opus` instead of `.ogg` didn't break anything, because both are Ogg files that carry the padding note. So the codec timing test only proves the AAC case.
- 10 clips per cell makes every number a multiple of 10 % and noisy (e.g. high-pass, 2 minutes: 90 % at 20 dB but 70 % at 30 dB). Fine for the shape, not for fine comparisons.
- The first confidence chart overlapped two filled histograms into a muddy third colour, and the lengths' blues were too close. Redrawn as outlines with a wider ramp.

**Sabotage checks (D24):** the harmonic picker forced to 50 Hz failed both picker tests. Dropping the `/2` from the noise level (a 3 dB error) failed the calibration test. Raw ADTS AAC (no padding note) failed the timing test. Flipping the clock-drift sign failed both drift tests. A zero confidence threshold failed the absent test, and removing the 2-minute minimum failed the 1-minute test.

**Choices made:** D25 (damage model, provisional), D26 (harmonic picking), D27 (confidence, provisional), D29 (charts committed), D10's 80 % kept; D19 noted. After the entry: D28 decided by the owner (1 % for now, re-decide before the README).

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

### The guard's second test (D46 part b, 2026-12-04, `uv run scripts/agreement_report.py out/guard-b/results.csv --guard-test`)
3,960 new clips (seed salt "D46b|"; 10 main conditions plus partial tone x 6 band SNRs x 2, 5, 20 minutes x 20), cleaned, 42,240 placements, 4,450 s on 14 processes (machine shared), none failed. Rule fixed in D46 before the run.
| Own month, pooled (%) | Guard off | Guard on |
|---|---|---|
| 5-minute placements (6,600): wrong-but-confident | 0.67 | 0.12 |
| right-and-confident | 37.14 | 37.14 |
| 5-minute clips (1,320): wrong / right | 0.53 / 35.83 | 0.15 / 35.83 |
| Pieces of 20-minute clips (5,280): wrong / right | 0.70 / 37.46 | 0.11 / 37.46 |
| 2-minute clips (1,320): right-and-confident | 14.32 | 14.32 |
| 5-minute placements passing in absent months (19,800) | 0.97 | 0.37 |
| 20-minute clips dated by D44, guard on 5-min stretches only: right / wrong / absent passing | 50.9 / 0.4 / 1.3 | 50.9 / 0.4 / 1.3 |

Unedited 20-minute clips called "edited": D36's rule 0.3 % (own month), 0.2 % (absent); D45's 0 %. 20-minute clips right but 2-30 s off: 1.2 %.

### Dating by agreeing pieces and the guard (D40 part 2, D44-D46, 2026-12-04, `uv run scripts/agreement_report.py`)
1,320 new synthetic clips (seed salt "D46|"; 10 main conditions plus partial tone x 6 band SNRs x 5 and 20 minutes x 10), cleaned, placed whole and as 5-minute pieces in their own month and 3 absent months: 18,480 placements, 1,377 s on 14 processes, none failed. Thresholds: the cleaned table (D42 B).

All conditions and SNRs pooled (%), guard off / on:
| | Right ±1 s and confident | Right place 2-30 s off | Confident and elsewhere | Absent passing |
|---|---|---|---|---|
| 5-minute clips (660) | 35.5 / 35.5 | 0.2 / 0.2 | 0.5 / 0.2 | 1.4 / 0.7 |
| Pieces of 20-minute clips (2,640) | 38.8 / 38.8 | 0.6 / 0.6 | 0.7 / 0.2 | 0.9 / 0.3 |
| 20-minute clips, whole alone (660) | 45.3 / 45.3 | 2.3 / 2.0 | 0.6 / 0.6 | 1.5 / 1.5 |
| 20-minute clips, the rule (D44) | 51.1 / 51.1 | 2.3 / 2.0 | 0.2 / 0.2 | 1.4 / 1.4 |

How the rule dated the 20-minute clips (own month, guard off): whole clip 47.7 %, pieces 5.8 %, none 46.5 %. Right whole-clip answers blocked by a lone piece: 0 of 660. Absent passes (28 of 1,980): all whole clips; pieces: 0.

20-minute clips at clear hum (+10 to +30 dB), by condition (%), whole alone / the rule:
| Condition | Right and confident | Confident and elsewhere |
|---|---|---|
| Step 4's 7 conditions | 100 / 100 | 0 / 0 |
| Bursts | 66.7 / 70.0 | 0 / 0 |
| Non-grid tone | 3.3 / 56.7 | 3.3 / 0 |
| Partial tone | 3.3 / 60.0 | 3.3 / 0 |
| Bursts + tone | 0 / 6.7 | 0 / 0 |

Pieces of 20-minute clips at clear hum, right and confident (%): step 4's conditions 96.7-100, phone 77.5, partial tone 42.5, non-grid tone 47.5, bursts 25.8, bursts + tone 7.5; confident and elsewhere 0 except partial tone 0.8. The guard changed none of these.

Edit check on the unedited 20-minute clips, called "edited": as built (D36) 0.8 % of own-month searches (0.5 % with the guard), stricter (D45) 0 %; absent months 0 % either way.

### Realistic damage and the cleanup (D40 part 1, D41, 2026-12-03, `uv run scripts/realistic_report.py`)
3,600 clips (10 conditions x 6 band SNRs x 6 lengths x 10), each searched as extracted ("raw") and cleaned (readings over 20 mHz from their 31 s median dropped), over its month, its day and 3 absent months; plus 1,080 held-out clips of the new damage and 480 of "partial tone" (5 and 20 minutes). 20 ingested months. Main run 2,131 s, held-out runs 586 s and 252 s, 14 processes.

Wild readings (clear hum, band SNR +10 to +30 dB; 10th / 50th / 90th percentile): bursts 6 / 24 / 46 %; bursts + tone 0 / 17 / 37 %; step 4's conditions 0 / 0 / under 1 % (phone chain up to 17 %). Real clips: 11-48 %. The tone isn't "wild" (0 % dropped) though 40 % of its readings are off the grid.

Thresholds (99th percentile of the absent Fisher-z margin; set on all 10 conditions; even and odd clips agree within ±0.03):
| Clip length | 30 s | 1 min | 2 min | 5 min | 10 min | 20 min |
|---|---|---|---|---|---|---|
| D27 (today, step 4) | never | never | 0.246 | 0.193 | 0.196 | 0.189 |
| Raw, re-measured | 0.598 | 0.290 | 0.243 | 0.175 | 0.164 | 0.149 |
| Cleaned | 0.684 | 0.437 | 0.370 | 0.256 | 0.194 | 0.173 |

Right (±1 s) and confident with these thresholds, clear hum (% of clips), raw / cleaned:
| Condition | 5-minute pieces | 20-minute whole clips |
|---|---|---|
| Step 4's 6 single damages | 93-100 / 93-100 | 100 / 100 |
| Phone (all) | 67 / 83 | 67 / 97 |
| Bursts | 0 / 17 | 1 / 80 |
| Non-grid tone | 60 / 60 | 5 / 5 |
| Bursts + tone | 0 / 7 | 0 / 2 |
| Partial tone (held out) | 1 / 1 | 7 / 7 |

Confident and elsewhere (more than 30 s off), clear hum (%), raw / cleaned: step 4's 7 conditions 0 / 0 everywhere; bursts 0.8 / 0.8 (5 min), 0 / 0 (20 min); non-grid tone 0 / 0, 3.3 / 1.7; bursts + tone 1.7 / 0.8, 0 / 0.8; **partial tone 0.8 / 0, 7.5 / 5.8**.

All conditions and band SNRs pooled (%; 1,380 clips per column):
| | 5 min raw | 5 min cleaned | 20 min raw | 20 min cleaned |
|---|---|---|---|---|
| Absent passing, held out (even sets, odd tested) | 1.0 | 0.9 | 0.6 | 0.4 |
| Absent passing, all runs | 1.2 | 0.9 | 1.3 | 1.3 |
| Right and confident | 20.7 | 23.3 | 17.5 | 29.2 |
| Confident, right place 2-30 s off | 0.2 | 0.1 | 0.4 | 1.2 |
| Confident and elsewhere | 0.4 | 0.9 | 1.0 | 1.1 |
| Same, with D42 C's guard (over half wild: not confident) | 0.4 | 0.3 | 1.0 | 1.0 |

A 5-minute piece drowned whole by the tone (400 clips): confident 1.0 % raw, 0 % cleaned (every one wrong). Held-out absent searches per new condition with the re-measured thresholds: 0-3.3 % at 5 minutes and 0-3.7 % at 20 minutes (cells of 90-540 searches; highest: non-grid tone at 20 minutes in the held-out run, 3.7 % raw, 2.0 % cleaned); partial tone at 5 minutes 2.6 % raw, 0.6 % cleaned. Accuracy at 0 dB (right ±1 s, 20 minutes, raw / cleaned): noise only 70 / 100 %, AAC 80 / 90 %, Opus 30 / 90 %.

### Hum level as well as shape (D38, 2026-11-28, `uv run scripts/level_report.py`)
Same 2,520 clips as step 4, month search; gate = the clip's average frequency within ±tol of the grid's over the same seconds. Thresholds re-measured per gate (1 % of absent searches; held out 0.5-2.7 %).
| Share of all clips (%) | 30 s | 1 min | 2 min | 5 min | 10 min | 20 min |
|---|---|---|---|---|---|---|
| Right, shape only | 0 | 1.9 | 40.2 | 51.7 | 55.0 | 56.0 |
| Right, ±5 mHz | 0 | 11.2 | 46.7 | 52.4 | 55.2 | 56.4 |
| Right and confident, shape only | 0 | 0 | 31.2 | 49.0 | 50.5 | 51.7 |
| Right and confident, ±5 mHz | 0 | 1.2 | 35.0 | 49.3 | 51.2 | 51.7 |
| Right and confident, ±10 mHz | 0 | 0.5 | 36.9 | 49.3 | 51.2 | 52.1 |
| Wrong but confident, ±2 mHz | 1.2 | 0.7 | 0.7 | 6.4 | 7.9 | 8.6 |

1-minute clips at +20 to +30 dB: right 2-12 % shape only, 23-40 % with ±5 mHz. Offsets a gate keeps: ±2 mHz 2.0 %, ±5 mHz 4.9 %, ±10 mHz 9.7 %, ±20 mHz 19.3 % of a month. Level gap at the true time (median / 99th percentile): +10 dB and up, 0.02-0.07 / 0.7-2.7 mHz (2.5 mHz with ±50 ppm drift); 0 dB, 1.1-2.9 / 15-49 mHz; -5 dB and below, 24-64 / 160-300 mHz.

### First real recordings (YouTube live streams, 2026-12-03)
Each clip is 20 minutes (1,210 s as downloaded), searched over its whole month. "Pieces" are 5-minute pieces matched within ±2 minutes of where the claim puts them, after the cleanup (readings more than 20 mHz from their 31 s median dropped).
| Clip | Hum (median peak SNR, harmonic) | Wild readings | Whole clip, as built | Whole clip, cleaned | Pieces that fit (r) | Offset from claim |
|---|---|---|---|---|---|---|
| Lincolnshire (Sep) | 19.1 dB, 50 Hz | 18 % | no confident match (best 10 Sep, r 0.56) | **18 Sep, confident 1.24**, r 0.93 | 3 of 4 (0.71-0.84) | 19-23 s early |
| Chester (Aug) | 23.7 dB, 50 Hz | 11 % | no confident match (best 12 Aug, r 0.66) | no confident match; **false "edited"** | 1 of 4 (0.98) | 12 s early |
| Dunstable (Oct) | 11.5 dB, 50 Hz | 26 % | no confident match (r 0.22) | no confident match | 2 of 4 (0.90-0.95) | 17-21 s early |
| Bristol (Feb) | 8.3 dB, 100 Hz | 48 % | no confident match (r 0.34) | no confident match | 0 of 4 | n/a |

Pieces that don't fit score r 0.15-0.70 at scattered offsets. Synthetic clips at these hum levels scored r 0.97-0.99 as whole clips.

### One 5-minute clip through the command (2026-12-01)
Built from NESO's September 2026 log, starting 24 Sep 2026 21:13:37 UK; noise, then one AAC encode (64 kbit/s). Searched with `enfmatch clip.m4a --month 2026-09`.
| Band SNR | Peak SNR read | Answer | r | Confidence |
|---|---|---|---|---|
| 10 dB | 21.4 dB | 21:13:37, 0 s off | 0.990 | 3.83 |
| 5 dB | 16.7 dB | 21:13:38, 1 s off | 0.970 | 2.12 |
| 0 dB | 11.9 dB | no confident match (best guess 5 Sep, wrong) | 0.623 | 0.19 |

At 10 dB: a claim of 24 Sep 21:13:37 was supported (0 s); a claim of 21 Sep 21:13:37 was contradicted (fits +3 d 0 h 0 min 0 s later; r at the claim -0.63). The edit check said "cannot tell" (one segment).

### Step 6 demo on synthetic recordings (2026-11-28, `uv run scripts/demo.py --synthetic`)
Two 20-minute recordings built from NESO's June 2026 log, starting 17 Jun 2026 14:40:00 and 12:05:00 UK; noise at 15 dB band SNR, saved as AAC (64 kbit/s). Both read 26.0 dB median peak SNR (band SNR + 11 dB, as step 4 predicted). Search: all of June 2026. Figures: `docs/figures/step6-synthetic-{match,claim,splice}.png`.
| Case | Verdict | Detail |
|---|---|---|
| Match the 14:40 recording | confident, 0 s off | r 0.995, confidence 9.2 |
| Claim "10 Jun 2026 14:40 UK" | contradicted | found +7 d 0 h 0 min 0 s later; r at the claim -0.43 |
| Claim "17 Jun 2026 14:40 UK" (true) | supported | 0 s; edits: 4 of 4 segments confident, consistent |
| Hum curves joined (14:40 min 0-10 + 12:05 min 10-20) | edited | segments 0-1 imply 14:40:00, segments 2-3 imply 12:05:00 |
| Audio spliced the same way (our audio), via the command | edited | same two starts; whole clip: no confident match (best r 0.883, confidence 0.01) |

Run time: about 30 s for the whole demo, including building the files.

### Step 4: accuracy under damage (2,520 synthetic clips, 2026-11-28)
`uv run scripts/degradation_sweep.py --per-cell 10` then `uv run scripts/step4_report.py`. Clips from random starts in 16 NESO months, 10 per cell, searching the clip's whole month. Band SNR = hum vs noise in a 1 Hz band around 50 Hz. Chart: [step4-accuracy.png](figures/step4-accuracy.png).

Right within ±1 s (% of clips), noise only / full phone chain:
| Band SNR | 30 s | 1 min | 2 min | 5 min | 10 min | 20 min |
|---|---|---|---|---|---|---|
| +30 dB | 0 / 0 | 0 / 0 | 100 / 90 | 100 / 100 | 100 / 100 | 100 / 100 |
| +20 dB | 0 / 0 | 10 / 0 | 90 / 70 | 100 / 100 | 100 / 100 | 100 / 100 |
| +10 dB | 0 / 0 | 0 / 0 | 60 / 10 | 100 / 10 | 100 / 0 | 100 / 10 |
| 0 dB | 0 / 0 | 0 / 0 | 0 / 0 | 40 / 0 | 20 / 0 | 50 / 0 |
| -5, -10 dB | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |

Single damage conditions (drift, distortion, high-pass, AAC, Opus) track "noise only": 100 % at +10 dB for 5 minutes and up, 0-80 % at 0 dB. Within ±30 s at 0 dB (all but the phone chain): 2 / 37 / 65 / 95 % for 2 / 5 / 10 / 20 minutes. Searching one day instead of a month: about the same from 2 minutes up; 1-minute clips 0-70 % instead of 0-20 %.
Harmonic picked: phone chain 100 Hz 58 %, 150 Hz 40 %, 50 Hz 2 %; other conditions 50 Hz 72-77 %.

### Step 4: confidence (D27)
Absent = searching a month the clip isn't in (7,560 searches). Threshold set so 1 % of absent searches pass at each length. Chart: [step4-confidence.png](figures/step4-confidence.png).
| Clip length | 30 s | 1 min | 2 min | 5 min | 10 min | 20 min |
|---|---|---|---|---|---|---|
| Fisher-z threshold | never | never | 0.246 | 0.193 | 0.196 | 0.189 |
| Right and confident (% of all clips) | 0 | 0 | 31.2 | 49.0 | 50.5 | 51.7 |
| Right, not confident | 0 | 1.9 | 9.0 | 2.6 | 4.5 | 4.3 |
| Wrong but confident | 0 | 0 | 0 | 0.24 | 0.24 | 0.48 |

Held out (thresholds from half the clips, tested on the other half): 0.6-2.1 % of absent searches pass. Of the 4 confident-but-wrong clips of 5 minutes or more, 2 were the right place 2 s off (0 dB, 20 min). Sweep run time: 801 s for 2,520 clips on 14 processes.

### Step 4's yardstick for real clips (computed 2026-11-28 from `out/step4/results.csv`)
Clips of 5-20 minutes, month search, all damage conditions, grouped by the clip's median peak SNR (the number `grade_clips.py` reports). Pure noise scores about 8.4 dB.
| Median peak SNR | 10 dB or less | 10-12 dB | 12-14 dB | 18-20 dB | 20-25 dB | over 25 dB |
|---|---|---|---|---|---|---|
| Right to +-1 s | 0 % (450 clips) | 34 % (116) | 47 % (94) | 100 % (10) | 100 % (200) | 100 % (390) |

In the noise-only model, median peak SNR is about the band SNR plus 11 dB (band 10 dB -> 21.4 dB peak; 0 dB -> 12.1 dB). The phone chain reads lower (band 20 dB -> 20.0 dB peak).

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
- **Sunk cost:** continuing a project because of what's already spent rather than what the next step is worth. The cure is a finish line set in advance (D43).
_Concepts in my own words, added as they come up._

- **A model can be kind by accident:** my tone stretches lined up with the 5-minute pieces I then tested, so no test piece was half tone; real stretches won't line up. Reading the wrong answers one by one, not just the averages, is what showed it.
- **Cleaning changes what "lucky" looks like:** dropping wild readings leaves fewer, smoother ones, and a smooth curve fits some stretch of a month better by luck. So any cleanup needs its thresholds measured after it, not borrowed from before.
- **A median filter only removes what is rare and sudden:** a wild reading among good neighbours goes; a steady wrong tone, smooth and in the majority, stays. It's a cure for bursts, not for a non-grid tone.
- **A step can dominate a correlation:** when a curve jumps (grid to tone), Pearson's r mostly measures how well the jump lines up, and any jump of the right size fits. Splitting into pieces keeps each piece on one side of the jump.
- **Held-out data:** numbers tested on clips not used to set them; any rule thought of after looking at results needs a fresh run before it counts.
- **Median filter:** replace each reading's neighbourhood by its middle value. Unlike an average, a few wild readings barely move it, so a reading far from its local median is probably wild and can be dropped.
- **Non-stationary signal:** one whose character changes over time. Real hum comes and goes (or is drowned by other sound near 50 Hz), so a test that treats the whole clip as one thing can fail where its parts succeed.
- **Independent confirmation:** two separate pieces of a clip landing on the same start time is much stronger evidence than one piece alone, as long as the pieces don't overlap.
- **Don't tune on your test:** settings chosen after looking at a clip will look good on that clip. Fair tests use them unchanged on clips they weren't tuned on.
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
- **Band SNR:** signal-to-noise ratio measured only where you listen. Noise spread over 8,000 Hz puts very little of itself in the 1 Hz around 50 Hz, so a recording can sound noisy and still have a clear hum.
- **Clock drift (ppm):** parts per million. A clock 50 ppm fast samples slightly too often, so on playback every frequency reads 50 ppm low (2.5 mHz at 50 Hz). Shape-matching barely notices.
- **High-pass filter:** lets high frequencies through and cuts low ones. Phones use one to remove wind and handling rumble, which also removes most of 50 Hz.
- **Container vs codec:** a file format like .mp4 or .m4a is a box (the container); inside is a stream compressed by a codec like AAC. ffmpeg opens the box and decodes the stream, which is why one tool reads every format.
- **Nyquist limit:** a sample rate can only represent frequencies up to half of itself. 4000 Hz covers up to 2000 Hz, far above the 50-150 Hz we need, so decoding at that rate loses nothing we use.
- **GMT and BST:** UK clocks are on UTC in winter and UTC+1 (British Summer Time) from late March to late October. A UK time without saying which is a one-hour trap; at the autumn change one hour happens twice and is ambiguous.
- **Peak SNR vs band SNR:** band SNR (step 4's dial) compares the hum with the noise in a 1 Hz band, which we can only know for synthetic clips. Peak SNR (what the extractor measures on any clip) compares each reading's peak with the band's typical bin. Step 4 links the two, so a real clip's peak SNR says how hopeful it is.
- **Lossy codec (AAC, Opus):** compresses audio by dropping what a listener wouldn't notice. A quiet steady tone under louder sound is exactly that, so a codec can erase hum.
- **Harmonics:** a repeating wave that isn't a pure sine also contains 2x, 3x, ... its frequency. Mains hum at 50 Hz shows up at 100 and 150 Hz too, moving exactly 2x and 3x as much, so any of them carries the same curve.
- **Codec priming (padding):** encoders add silence at the start. Containers like .m4a and .ogg record how much so the decoder can trim it; without that every clip comes back tens of milliseconds late.
- **Null distribution (absent searches):** to know how good a false match can look, search where the answer certainly isn't, many times. The threshold is then a measured "how often does luck look this good", not a guess.
- **Fisher z-transform:** `atanh(r)` stretches correlations near 1, so equal steps in z mean roughly equal evidence. A 0.99 vs 0.98 gap becomes bigger than 0.50 vs 0.49.
- **Effective sample size:** overlapping 16 s windows make neighbouring readings nearly copies of each other, so 1,200 readings carry far less evidence than 1,200 independent ones.
- **Held-out check:** set a threshold on one half of the data and measure it on the other. Measured on the data that set it, it always looks perfect.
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
- **Absence of evidence isn't evidence of absence:** a clip with no hum fits nowhere, including at its true time. So "no confident match" can never count against a claim; the tool says "inconclusive" instead of "contradicted".
- **Multiple comparisons:** every extra place you search is another chance for a wrong stretch to fit by luck. A 1 % false-match rate per month becomes about 15 % over 16 months (1 - 0.99^16). That's why the command makes you name a month or a day.
- **Implied start (consistency by segments):** if segment k of an unedited clip starts k x 5 minutes in, then "where it was found" minus "how far into the clip it is" gives the same start for every segment. A splice shows up as segments that disagree on that start.
- **Level gate:** a second check alongside the shape score: keep only candidate times where the clip's average frequency matches the grid's. Shape says how the curves move, level says where they sit. It rules out about 95 % of a month at ±5 mHz.
- **Independent readings:** readings from overlapping windows share most of their audio, so they aren't separate evidence. A 30 s clip read with 16 s windows has about 15 readings but only two or three independent ones. More readings of the same thing don't add information.
- **A filter can cause the error it was meant to prevent:** if a gate is tighter than the real measurement error, it throws out the right answer, and then the best wrong answer can look convincing. Set tolerances from the worst real error, not the typical one.
- **Corroboration (agreeing pieces):** one confident piece can be a lucky fit (about 1 in 100), but two pieces of a clip landing on the same start among millions of possible starts by luck is far rarer. Two independent witnesses agreeing is much stronger than one confident witness.
- **Veto vs vote:** the dating rule lets one confident piece far from the whole clip's answer *veto* it, but needs two pieces to *vote* for an answer of their own. Blocking costs only a missed answer; asserting costs a wrong one, so asserting needs more evidence.
- **Pre-registration:** write down the decision rule (what result means "turn it on") before running the test. Otherwise it's easy to read whatever comes out as support. The guard (D46) was judged this way.
- **Tolerance follows the source:** a claim's tolerance should match how precise the claim is. YouTube's recorded start is only good to about 20 s, so checking it to 2 s would contradict true claims.
