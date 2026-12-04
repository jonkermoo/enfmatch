# Decisions

Every real choice in the project, with the options weighed, what was picked, why, what it costs, and what would make us change it. This kind of record is called an **ADR** (Architecture Decision Record): the point is that six months from now you can see *why*, not just *what*.

Status: **decided** (settled), **provisional** (good enough for now, revisit at the named step), **open** (needs your call).

Planning decisions from before step 1 (own extraction vs Heaton's, MIT, dropping the deepfake demos, the name) are in the journal's 2026-11-27 Planning entry and the spec.

---

## Open: need your call

Nothing open.

---

## Decided 2026-12-04

### D44. How the command dates a clip: the whole clip, checked by its pieces (decided in D40 part 2, 2026-12-04; provisional until the real clips are graded again)
**The problem (D40, D42):** real recordings carry grid hum only in stretches. A whole 20-minute clip with a non-grid stretch starting inside it was confidently wrong 6-8 % of the time in part 1's sweep: the jump where the tone starts dominates the shape score and fits a jump somewhere else in the month. 5-minute pieces avoid that, but under bursts they are rarely confident (17 %), while the whole cleaned clip often is (80 %). So neither alone works.
**Options weighed:**
- **A. Whole clip only** (D42 B as it stands). Simple; keeps the 6-8 % confident wrong answers on clips with a non-grid stretch.
- **B. Pieces only:** two or more agreeing 5-minute pieces, ignore the whole clip. Safe against the tone edge, but loses most clips with bursts (pieces rarely confident) and every clip under 10 minutes.
- **C. The whole clip when its pieces don't contradict it, the pieces when they do** (the journal's suggestion; chosen). Exactly:
  1. Place the whole clip, and each whole 5-minute piece on its own over the whole window (as the edit check already did).
  2. The whole clip's time is a candidate if it is confident and **no confident piece lands more than 30 s from it**.
  3. Each group of **two or more confident pieces agreeing on one start** (within 2 s) is a candidate.
  4. Exactly one candidate (two within 2 s count as one): that is the date. None, or two different ones: "no confident match".
**Why these numbers:** 2 s is the agreement tolerance the checks already used (D35, D36). 30 s for "contradicts" because cleaned clips sometimes land 2-3 s off (part 1, unexplained) and a piece a few seconds off is the right place, not evidence against it; the edit check, not the dating, is where a few seconds' difference matters. Two pieces because one lone confident piece is wrong about 1 % of the time (D27), while two landing on the same start by luck, among 2.6 million starts in a month, is far rarer.
**Rule chosen before the fresh run (D46) measured it**, so the run is a test of it, not a tuning.
**Measured (D46's fresh run, 660 new 20-minute clips, cleaned, guard off; % of clips; absent: % of 1,980 searches of months the clip isn't in):**
| | Whole clip alone (D42 B) | The rule (D44) |
|---|---|---|
| Right (within 1 s) and confident | 45.3 | **51.1** |
| Right place, 2-3 s off, confident | 2.3 | 2.3 |
| Confident and elsewhere (over 30 s off) | 0.6 | **0.2** |
| Absent months passing | 1.5 | 1.4 |

At clear hum (+10 to +30 dB): clips with a non-grid tone go from right 3 % to 57 %, partial tone from 3 % to 60 %, bursts 67 % to 70 %, and the tone clips' confident wrong answers from 3.3 % to 0. Step 4's damage stays at 100 %. The rule never lost a right whole-clip answer (0 of 660 blocked by a lone piece). Pieces never dated a clip in a month it isn't in (0 of 1,980): every absent pass was a whole clip that no piece contradicted, at the rate part 1 measured for cleaned 20-minute clips (1.3 %). The one confident wrong answer left: a "bursts + tone" clip at 0 dB, dated whole, with no confident piece to object.
**Cost:** one more month search per piece (a 20-minute clip: 5 searches instead of 1; about 2 s more). A single confident piece far away now blocks an otherwise good whole-clip answer: if that piece is a lucky fit, a right answer is lost. Clips under 10 minutes can only be dated whole.
**Would change if:** the re-graded real clips show the rule blocking answers that are right (then perhaps require the contradicting piece to be backed by a second), or confident wrong answers getting through.

### D45. A stricter edit check: each time needs two pieces (decided in D40 part 2, 2026-12-04; provisional)
**Why:** D36 called a clip "edited" whenever two confident pieces implied different starts. One confident piece is wrong about 1 % of the time, so a clip with four pieces could be called edited for no reason, and the cleaned Chester stream was: one piece confidently placed elsewhere.
**Decided:** "edited" needs **two different starts, each backed by at least two agreeing pieces**. One group of two or more, with no other confident piece, is "consistent". Anything else, including a group plus a lone piece that disagrees, is "cannot tell", and the command says how many pieces disagree alone.
**Rejected:** a higher confidence bar for pieces in the edit check (would also lose real splices, and isn't measured); counting the whole clip as a vote (a spliced clip's whole-clip match means nothing).
**Cost:** an edit is only caught when at least 10 minutes of the clip sit on each side of it, so a clip needs to be 20 minutes or more, and an insert or cut that leaves one piece on one side goes unseen (a test records this). D36's synthetic splice (10 + 10 minutes) is still caught.
**Measured (D46's fresh run, the same 660 unedited 20-minute clips):** called "edited" 0.8 % as first built (D36, 5 clips), 0 % with this rule; 0 % of the 1,980 searches in absent months either way. With the guard on: 0.5 % as built, 0 %. Detection of real splices wasn't swept; the 10 + 10 minute splice of the demo and the tests is still caught.
**Would change if:** real splices shorter than 10 minutes a side matter (then a shorter piece length, which step 4 says is rarely confident).

### D46. The over-half-wild guard (D42 C): decided by two fresh runs (decided 2026-12-04: on for stretches of 5 minutes or less)
**What it is:** after the cleanup, if more than half a stretch's readings were dropped as wild, it is never confident: when most of the 31 s window is wild, the median the cleanup trusts is wild too. Built in `check.locate(..., guard=)`, switch `check.GUARD`, command `--guard/--no-guard`.
**The run (`scripts/agreement_sweep.py`, `scripts/agreement_report.py`):** 1,320 new synthetic clips (new seeds, salt "D46|"; 10 main conditions plus "partial tone", 6 band SNRs, 5 and 20 minutes, 10 each), cleaned as the command does, each placed whole and piece by piece in its own month and three absent months.
**Rule fixed before the run:** on only if, pooled, wrong-but-confident (more than 30 s off) falls for 5-minute placements and for 20-minute clips dated by D44, and right-and-confident falls by no more than 0.5 points for either.
**Result (pooled over every condition and band SNR, %):**
| | Guard off | Guard on |
|---|---|---|
| 5-minute clips (660): right and confident | 35.5 | 35.5 |
| confident and elsewhere | 0.5 | **0.2** |
| absent months passing | 1.4 | **0.7** |
| Pieces of 20-minute clips (2,640): right and confident | 38.8 | 38.8 |
| confident and elsewhere | 0.7 | **0.2** |
| absent months passing | 0.9 | **0.3** |
| 20-minute clips dated by D44 (660): right and confident | 51.1 | 51.1 |
| confident and elsewhere | 0.2 | 0.2 |
| absent months passing | 1.4 | 1.4 |

Not one right answer lost anywhere. Part 1's held-out estimate for 5-minute pieces (0.9 % to 0.3 % elsewhere) is confirmed on new clips. But for 20-minute clips it changes nothing: the rule already removed the wrong answers the guard catches (a wild piece that lands elsewhere also contradicts the whole clip).
**First run, by its rule fixed in advance: off** (`check.GUARD = False`; `--guard` turns it on per run). Criterion 1 asked for a fall in 20-minute wrong answers too, and there was none to take.
**Then open for the owner (recommended: on; the owner chose a second test instead, below):** the criterion was stricter than the purpose. The aim was "fewer wrong-but-confident answers, no right ones lost", and on 5-minute clips (dated whole, with no pieces to check them) the guard halves wrong answers and false passes for free. Turning it on means relaxing a rule after seeing the result, which is exactly what fixing it in advance was meant to prevent; that's why it's your call, not mine.
**Owner's call (2026-12-04): "Test 5-min rule fresh".** Don't relax the first rule; treat "the guard helps 5-minute clips and pieces" as a new claim and test it on a second fresh run, with its rule written and committed first.

**Part b: the second test, rule fixed and committed before the run.**
- **The claim:** with the guard on, 5-minute stretches (5-minute clips, and 5-minute pieces of longer clips) give fewer wrong-but-confident answers, and no fewer right ones. The guard can only veto (it never makes an answer confident), so with the guard on, wrong-but-confident can only fall or stay, and so can right-and-confident. The test is how much of each it removes.
- **Run:** `scripts/agreement_sweep.py --per-cell 20 --salt "D46b|" --lengths 120,300,1200 --out out/guard-b`. Seeds no run has used: part 1 used salt "" (reps 0-49), the first D46 run "D46|". 10 main conditions plus "partial tone", 6 band SNRs (+30 to -10 dB), clips of 2, 5 and 20 minutes, 20 per cell: 3,960 clips, giving 6,600 5-minute placements (1,320 5-minute clips plus 5,280 pieces) and 1,320 2-minute clips. Cleaned as the command does. The run size is fixed: no stopping early, no extending. A placement that fails (too few readings) is counted, reported and left out.
- **Metrics (own-month search, pooled over every condition and band SNR, guard off against on, in percentage points of placements):** wrong-but-confident = confident and more than 30 s from the truth; right-and-confident = confident and within 1 s.
- **Pass needs all three:**
  1. 5-minute placements: wrong-but-confident falls by **at least 0.20 points** (the first run saw 0.52; this asks for well under half of that, so a real effect passes and noise of a few clips doesn't).
  2. 5-minute placements: right-and-confident falls by **at most 0.10 points** (at most about 7 right answers of 6,600).
  3. 2-minute clips: right-and-confident falls by **at most 0.10 points** (they are the other short stretches the guard would cover; no gain is required of them).
  Applied by `uv run scripts/agreement_report.py out/guard-b/results.csv --guard-test`, which prints PASS or FAIL from exactly these numbers (`B_MIN_FALL_WRONG`, `B_MAX_FALL_RIGHT`).
- **If it passes:** the guard is switched on for stretches of **5 minutes or less** (curves of at most 301 seconds: whole clips of 2-5 minutes, and every 5-minute piece). Longer whole clips keep it off: the first run showed no effect there, and the pieces already police them.
- **If it fails:** the guard stays off, and the 5-minute result goes in the write-up as a lead, not a finding.
- Reported, not decisive: absent-month passes, and 5-minute clips and pieces separately.

**Part b result (3,960 clips, 42,240 placements, 4,450 s on a busy machine, none failed; `out/guard-b/`):**
| Own month, pooled (%) | Guard off | Guard on | Change | Rule |
|---|---|---|---|---|
| 5-minute placements (6,600): wrong-but-confident | 0.67 | 0.12 | -0.55 pts | needs a fall of 0.20 or more: **met** |
| 5-minute placements: right-and-confident | 37.14 | 37.14 | 0 | may fall 0.10 at most: **met** |
| 2-minute clips (1,320): right-and-confident | 14.32 | 14.32 | 0 | may fall 0.10 at most: **met** |

**PASS.** Not decisive, for the record: 5-minute clips wrong 0.53 to 0.15 %, pieces 0.70 to 0.11 %; 5-minute placements passing in absent months 0.97 to 0.37 % (19,800 searches). With the guard on exactly as switched on (stretches of 5 minutes or less), 20-minute clips dated by D44 are unchanged: right 50.9 %, wrong 0.4 %, absent passing 1.3 %, no unedited clip called edited.

**Decided (2026-12-04, by the rule fixed before part b): the guard is on for stretches of 5 minutes or less** (`check.GUARD = True`, `check.GUARD_MAX_S = 301`; `--no-guard` turns it off per run). Whole clips longer than 5 minutes keep no guard; their pieces are guarded.
**Cost:** a stretch of 5 minutes or less with over half its readings wild can never be dated, even when it would have been right. In both runs that never happened (0 right answers lost in 9,900 placements), because such stretches are almost never right.
**Would change if:** the real clips show a short stretch that is over half wild but fits the grid closely at the claimed time (then the guard is costing real answers).

**Also measured, either way:** 5-minute clips' absent passing is 1.4 % without the guard on these new clips (part 1 held out: 0.9 %); 20-minute clips' 1.4-1.5 %. Both a little over the 1 % target. D28 says re-decide "confident" with a bigger measurement before the README: these are part of that measurement.

### D43. Where the Great Britain project stops (decided by the owner, 2026-12-04)
**Why now:** the project is past its 1-day estimate, and the first real clips showed grid dating is much weaker on YouTube audio than on synthetic clips. Without a finish line, "one more improvement" can go on forever (**sunk-cost** continuation: carrying on because of what's already spent, not because of what the next step is worth).
**Options weighed:** (A) keep improving with no fixed end; (B) stop now and write up what exists; (C) a fixed list of four finishing steps, then stop and decide the next project on its merits (chosen).
**Decided: C.** The Great Britain project is finished when these four are done, in order:
1. **D40 part 2:** dating by agreeing pieces, the stricter edit check, `--tolerance`, the cleanup on with D42 B's thresholds, the D42 C guard decided by a fresh run.
2. **Grade the real clips again** with `scripts/grade_clips.py`, and run the real demo if any clip supports it.
3. **An honest write-up** (step 7, README): framed as "how well does grid-hum dating work on real YouTube audio?", with the measured numbers, including where it fails. A negative result written up clearly still counts.
4. **Report the 5-6 s timing bias to Heaton's enf-matching** as an issue: his causal filter makes GB answers early (D14-D16). We measured it, so it's worth reporting back.
**Not in scope after this:** short-clip work (a shorter reading window), more clip sources, Parliament clips (still optional, only if they arrive before step 2), the demo video (optional).
**What comes after:** a separate decision, made fresh: stop here, or start the US grid logger (Phase 3, the novel part: open US frequency data has been closed since 2018). Judged on its own value, not on what this project cost.
**Would change if:** part 2 shows the real clips can't be dated at all. Then step 2 is just "record that result", and the write-up leads with it.

### D42. Should the command use the cleanup, and with which thresholds? (decided by the owner, 2026-12-04: B, then C if a fresh run confirms it)
**What part 1 of D40 measured (2026-12-03, details in D40 and the journal's Results):** with the cleanup, readings are fewer and smoother, so a lucky fit in a month the clip isn't in scores higher. The thresholds that keep false matches at 1 % are therefore higher for cleaned readings (5 minutes: 0.256 against 0.175 uncleaned; today's table, D27, has 0.193). With its own thresholds, the cleanup keeps false matches near 1 % and turns 20-minute clips with bursts from almost never dated (1 %) to mostly dated (80 %, clear hum).
**Options:**
- **A. Leave the command as it is** (no cleanup, D27's thresholds). Safe as measured (0.4-1.0 % confident and elsewhere), but clips with bursts of wild readings, like all four real ones, are almost never dated.
- **B. Cleanup on in the command, with the thresholds measured for cleaned readings** (recommended): 2 min 0.370, 5 min 0.256, 10 min 0.194, 20 min 0.173 (30 s and 1 min stay "never"). Costs a second table to keep, keyed by clip length (the sweep measured by length, and cleaned clips' reading counts vary). Measured: absent searches passing 0.9 % (5 min) and 1.3 % (20 min); confident and elsewhere 0.9 % and 1.1 %; step 4's damage about the same (within one clip in 30 at clear hum).
- **C. B plus a guard: more than half the readings wild means "no confident match".** When most of a window is wild, the median the cleanup trusts is wild too. Measured on 5-minute cleaned pieces: confident and elsewhere 0.9 % to 0.3 %, absent passing 0.9 % to 0.4 %, right and confident unchanged. But I thought of it after looking at these very wrong answers, so it is tuned on this sweep: it needs a fresh run (new seeds, about 10 minutes) before it can be trusted.

**Decided (owner, 2026-12-04): B in part 2, then C only if a fresh run (new seeds) confirms the guard.** This was the recommendation. Either way, part 2 must not let a whole clip be confident on its own when its pieces disagree: whole clips with a non-grid stretch that starts or ends inside them were confidently wrong 4-8 % of the time (see D40).
**Would change if:** the fresh run shows the guard costs right answers or doesn't help (then B alone); or the real clips, graded again, show false matches passing.
**Done (part 2, 2026-12-04):** the command cleans by default (`--no-cleanup` to compare) and uses the cleaned table, keyed by the curve's length in seconds (`match.CONF_CLEAN_SLOTS`). The guard (C) failed the first fresh run's rule, then passed a second, pre-registered test on 5-minute stretches: on for stretches of 5 minutes or less (D46).
**Plan:** part 2 turns the cleanup on in the command with the cleaned-reading thresholds above, keyed by clip length. The guard is built behind a switch, off, and a fresh run with new seeds decides it: on if it cuts wrong-but-confident pieces without costing right answers, otherwise it stays off and B stands alone.

---

## Decided 2026-12-03

### D41. How the synthetic suite imitates real recordings: bursts and non-grid tone (provisional; the next real clips test it)
**Why:** step 4's damage (D25) was all steady: the same noise from start to end. The first real clips (D40) showed two things it never produced. This adds both to `enfmatch.degrade` and the sweep, as three new conditions: "bursts", "non-grid tone", and "bursts + tone" (both, as in the real clips), and a fourth run apart, "partial tone", where the tone starts or ends inside the clip (20-80 % of it). Both happen in the room, so they are added to the audio before the noise, microphone and codec, and the readings are then extracted as usual: the damage reaches the readings the way real damage does, through the 16 s windows.
| Damage | Model | Why this one |
|---|---|---|
| Bursts (`add_bursts`) | Noise phrases of 0.3-3 s, swelling and fading at a syllable rate (3-5 per second), each 10-30 dB above the hum in its 1 Hz band, covering 5-30 % of the time (drawn per clip) | Speech-like. Only the part of a sound inside the hum's narrow band matters to a reading, so its level is set there, like the steady noise's. Measured: 5-30 % cover gives 10-50 % wild readings, 135 mHz off typically, up to about 400 (the real clips: 11-48 %) |
| Non-grid tone (`add_tone`, `tone_pieces`) | In some 5-minute pieces, a tone 6-12 dB louder than the hum, centred anywhere in 49.9-50.1 Hz, with its own slow wander (about 10 mHz), harmonics in the hum's proportions. The hum stays underneath. A 5-minute clip is taken over whole half the time; a longer clip loses 1 to n-1 of its n pieces | Chester's case: a strong steady tone near 50 Hz that isn't the grid, in some pieces only. A wandering tone is the harder case: a flat one fits nothing, a wandering one can fit some stretch of a month by luck, like a recording from another day. Harmonics so the picker (D26) can't escape to 100 Hz |
**Options weighed for the tone:** perfectly steady (too easy: no shape to match), a second grid curve from another month (the hardest case, but it *is* a grid recording, so "wrong" would really be "right about the wrong day"), or a steady tone with a slow wander of its own (chosen: between the two, and what a drifting machine or generator would do).
**Rejected:** recorded speech or music (needs media we'd have to download and couldn't commit); tuning the burst level on the four real clips (D40's rule: don't tune on the clips you then grade).
**A flaw found and patched:** in the main conditions a tone stretch always covers whole 5-minute pieces, so a 5-minute test clip is all tone or all grid. Real stretches won't line up with the pieces we cut. Looking at the confident wrong answers showed the danger is exactly the clip with a tone edge inside it, so "partial tone" was added and run separately (it was not used to set any threshold).
**Cost:** these are guesses at what real rooms do, set to match four clips' wild-reading counts; the numbers only mean something relative to this model, like D25's. The tone's centre range and wander are not measured from real audio (Chester's tone is unexplained).
**Would change if:** the next real clips' wild-reading share or non-grid pieces look unlike these (e.g. tones far outside 49.9-50.1 Hz, or wild readings that come in long runs).

### D40. Real recordings carry grid hum only in stretches: how should the program date them? (decided by the owner, 2026-12-03: option C)
**What the first four real clips showed (2026-12-03, details in the journal's Results):**
- **The grid hum is there, but only in stretches.** In three of the four YouTube clips, some 5-minute pieces fit NESO's log closely (r 0.84-0.98) at the same offset, and others don't fit anywhere nearby. Chester has the strongest hum (23.7 dB) yet only one of its four pieces follows the grid; the rest is something else near 50 Hz (a guess: low organ notes; the organ's bottom G is about 49 Hz). Matching the whole clip at once mixes the two, and the score sinks.
- **Many readings are wild.** 11-48 % of the 1-second readings jump far from their neighbours (speech or music swamping the hum for a moment). Step 4's synthetic damage was steady noise, so it never produced this.
- **As built, the program dated none of the four clips as a whole**, and gave no confident wrong answer either. Cautious, as designed, but not useful on these recordings yet.
- **YouTube's recorded start is 12-21 s later than the real start** in every clip that matched (D39 assumed to the second). So the 2 s claim tolerance (D35) is far too tight for YouTube claims.
- **Bristol has no usable hum** (8.3 dB, half the readings wild). Nothing will date it, and nothing should.

**An experiment, not yet in the code:** dropping readings more than 20 mHz from the median of the 31 s around them (a **median filter**: the middle value of a window ignores a few wild ones, unlike the average). Settings chosen on Lincolnshire, then applied unchanged to the others.
- Lincolnshire: the whole clip then matched, right day, 23 s before the claim, confidence 1.24.
- Bristol: still no confident match (good: it didn't make noise look like a match).
- Chester: made a *wrong* 5-minute match look confident, so the edit check called an unedited live stream "edited". A false alarm.
- Dunstable: one piece confident at the right time; the whole clip not.

**Options:**
- **A. Leave the program as it is.** Report the real-clip results honestly; the README says the tool needs steady hum. Costs nothing; dates almost no real recording we've tried.
- **B. Add the cleanup (median filter) only.** Small change; rescues Lincolnshire. But the 1 % false-match threshold was measured without it, and Chester shows it can produce confident wrong pieces. Would need the thresholds re-measured anyway.
- **C. Date by stretches, with the cleanup, re-measured on realistic damage** (recommended). Three parts:
  1. Add two kinds of damage to the step 4 synthetic sweep: bursts of wild readings, and stretches where a steady non-grid tone replaces the hum. Re-measure the confidence thresholds with them, with and without the cleanup.
  2. Let the command date a clip from its best-fitting pieces: find candidate times from each piece, then count how many pieces agree on the same start. Two or more independent pieces agreeing is far stronger evidence than one; the sweep sets how strong.
  3. Make the edit check stricter: "edited" needs each of the two times backed by more than one lone piece (Chester's false alarm had one).
  Cost: probably two sessions, plus a sweep of about 25 minutes. Risk: the sweep may show the agreement rule can't keep false matches near 1 % at 5-minute pieces, which would push toward longer pieces and fewer datable clips.
- **D. Like C, but skip the new synthetic damage** and tune on the four real clips. Faster, but four clips can't measure a 1 % false-match rate, and tuning on the clips you then grade flatters the result.

**Decided: C** (recommended, and your call). It goes after the cause we saw (hum in stretches), and keeps the tool's main promise (no confident wrong answers) measured rather than hoped for.
**Small changes, whichever option:**
- A claim tolerance option (`--tolerance`, default 2 s) and 60 s for grading YouTube clips, since their recorded start is only good to about half a minute.
- The command shows "nan s" as the duration of .webm files: a display bug, to fix.

**Would change if:** the Gloucester clip or the Parliament clips match as whole clips without help (then stretches matter less than they seem); or the sweep in C shows the agreement rule can't stay near 1 % (then A, with the README saying so).
**Plan:** session 1, the new synthetic damage and re-measured thresholds (with and without the cleanup); session 2, dating by agreeing pieces, the stricter edit check and `--tolerance`; then grade the real clips again with `scripts/grade_clips.py`.
**Part 1 done (2026-12-03):** the two kinds of damage are in the sweep (D41), the cleanup is in the library (`extract.clean`, `extract_best_harmonic(..., cleanup=True)`, off by default, settings unchanged: 31 s, 20 mHz), and the sweep ran with and without it: 3,600 clips in 10 conditions plus 1,560 held-out clips of the new damage (`scripts/realistic_report.py`; tables in the journal's Results). What it says:
- **5-minute pieces can stay near 1 % false matches, with thresholds measured for them.** Pooled over every condition and band SNR: searches of a month the clip isn't in passed 1.0 % (uncleaned) and 0.9 % (cleaned) on held-out clips; answers confident and more than 30 s off were 0.4 % and 0.9 %. A 5-minute piece taken over whole by the tone (no grid hum at all) was confident 1.0 % (uncleaned) and 0 % (cleaned): like a search of the wrong month, as it should be. One cell is over: uncleaned pieces with a tone edge inside them passed 2.6 % of absent searches (0.6 % cleaned).
- **But 5-minute pieces are rarely confident under bursts:** 17 % with the cleanup (0 % without) at clear hum, against 60-100 % for step 4's damage. A 20-minute clip with bursts, cleaned, is right and confident 80 % of the time. So dating by pieces works where the hum is steady but drowned in stretches (tone), and the whole cleaned clip works where it is interrupted by bursts. Part 2 has to handle both.
- **Whole clips with a non-grid stretch are not safe on their own.** A 20-minute clip with a tone edge inside was confidently wrong (elsewhere) 6-8 % of the time at clear hum; the jump where the tone starts dominates the shape score and fits a jump somewhere else. Pieces that agree (part 2) are the remedy.
- **The cleanup costs nothing on step 4's damage** at clear hum, helps at 0 dB (20-minute clips right 70 % to 100 % for noise only), and can't see the tone: a smooth tone isn't wild, so it isn't dropped.
- **It needs its own thresholds** (D42, open). With D27's table, cleaned 20-minute clips with bursts were confident and 2-3 s off 4 % of the time; harmless for dating, but the table wasn't measured for them.
**Part 2 done (2026-12-04):** dating by agreeing pieces (D44), the stricter edit check (D45), `--tolerance` (default 2 s), the cleanup on in the command (D42 B), the guard on for stretches of 5 minutes or less (D46). The ".webm shows nan s" display bug is fixed. Next: grade the real clips again (D43 step 2), with `--tolerance 30` for their YouTube claims.

---

## Decided 2026-11-30

### D39. More real clips: UK live streams saved on YouTube, timed by YouTube's own start record (provisional; revisit when graded)
**Why:** you asked for any real clips that would show whether the program finds timestamps on real recordings. Parliament's download form (D30) emails each link, which is slow. YouTube keeps every finished live stream, and its page data records the second the stream went live (`liveBroadcastDetails.startTimestamp`, e.g. Lincolnshire County Council, 18 Sep 2026: `09:30:50+00:00`). So a saved UK live stream is a real recording with a known start.
**Five added to [step5-clips.csv](step5-clips.csv),** chosen for different rooms and audio set-ups, all in Great Britain (Northern Ireland is on a different grid) and all in months NESO has published (up to 2026-10):

| Clip | Room | Live start (UTC) |
|---|---|---|
| 2026-02-12-bristol | Bristol City Council budget meeting | 14:00:41 |
| 2026-08-14-chester | Chester Cathedral, choral evensong | 16:27:46 |
| 2026-09-18-lincs | Lincolnshire County Council chamber | 09:30:50 |
| 2026-09-24-gloucester | Gloucester City Council meeting | 17:25:11 |
| 2026-10-11-dunstable | Methodist church in Dunstable, Sunday service | 09:26:24 |

Each clip is minutes 10-30 of the saved stream (meetings often open on a holding slide). Its claimed start is the live start plus 10 minutes. The NESO windows have no masked seconds.
**What isn't known, and the grading will measure:** whether second 0 of the saved video is exactly the live start. For Lincolnshire, the video is 13,080 s long but the live start and end are 13,062 s apart, so up to 18 s may sit before or after. Stream delay (encoder buffering) may add a few seconds. A constant offset across the five clips would be YouTube's, not the matcher's; each stream may also differ.
**Rights:** these are the councils' and churches' own streams; we analyse them privately and never publish the audio, as with Parliament (D31). The figures we publish show only computed curves.
**Rejected:** clips without a recorded start (most uploads say only the date); Northern Ireland streams (Irish grid); anything after October 2026 (no NESO data yet).
**Cost:** a few seconds of uncertainty in the true start, against Parliament's to-the-second form. Good enough to answer "does it find real recordings", not to measure sub-second accuracy.

---

## Decided after step 6 (2026-11-30)

### D38. Check the hum's level, not just its shape? Measured; kept in the library, off in the command (decided by the owner, 2026-11-30: option C)
**The idea:** matching uses Pearson's r, which only compares how the curves rise and fall and ignores their average level. But the grid's level wanders (about ±0.05 Hz over hours), so a clip reading 49.96 Hz on average can't be from a stretch where the grid averaged 50.03 Hz. A **level gate** keeps only the candidate times where the clip's average is within ±tol of the grid's over the same seconds. It's cheap: the averages come from the same running sums as r (`match.score_and_level`, `match.gate`, `match(..., level_tol=)`).
**Measured:** step 4's 2,520 clips again (same clips, same seeds), with gates of ±2, 5, 10 and 20 mHz (`uv run scripts/degradation_sweep.py --per-cell 10 --out out/level`, then `uv run scripts/level_report.py`; 23 min). Thresholds re-measured for each gate from the absent searches (1 % false matches); held out on odd-numbered clips: 0.5-2.7 %.
| Share of all clips | 30 s | 1 min | 2 min | 5 min | 10 min | 20 min |
|---|---|---|---|---|---|---|
| Right, shape only (today) | 0 | 1.9 | 40.2 | 51.7 | 55.0 | 56.0 |
| Right, ±5 mHz gate | 0 | 11.2 | 46.7 | 52.4 | 55.2 | 56.4 |
| Right and confident, shape only | 0 | 0 | 31.2 | 49.0 | 50.5 | 51.7 |
| Right and confident, ±5 mHz | 0 | 1.2 | 35.0 | 49.3 | 51.2 | 51.7 |
| Right and confident, ±10 mHz | 0 | 0.5 | 36.9 | 49.3 | 51.2 | 52.1 |
| **Wrong but confident, ±2 mHz** | 1.2 | 0.7 | 0.7 | **6.4** | **7.9** | **8.6** |

(A third of the clips are at -5 or -10 dB, where nothing works, and the phone chain also fails at 0 and 10 dB, so about 56 % is the ceiling here. The changes are what matter.)
**What it means:**
- **1-minute clips with a clear hum:** right 2-12 % of the time before, 23-40 % with ±5 mHz. But a minute still almost never clears the confidence bar, so the command would still say "no confident match".
- **2-minute clips:** confident and right goes from 31 % to 35-37 %. A real but small gain.
- **5 minutes and up:** no change. The shape alone was already enough.
- **30 seconds: nothing helps.** A 16 s reading window leaves about 15 readings, and neighbours overlap, so a 30 s clip holds only two or three independent readings. Too little information, whatever the score.
- **A gate narrower than the recorder's clock error is dangerous.** The ±50 ppm clock-drift clips read 2.5 mHz off, so ±2 mHz shut out their true time, and the best remaining wrong time was then confident 6-9 % of the time. A wrong answer with confidence is the one failure the tool must not have.
- **Faint hum reads closer to 50.000 Hz than it is.** At 0 dB the level is typically 1.5-3 mHz off, sometimes 15-50 mHz; at -5 dB and below, readings are mostly noise spread across the band, and their average drifts to its middle. Gating such clips only removes more chances, but they fail anyway.

**Options:**
- **A. Don't use it.** Keep shape-only matching. Lose the small gain at 1-2 minutes.
- **B. Use ±10 mHz by default,** with the thresholds re-measured above and a `--no-level` switch. Gains: 2-minute clips confident a bit more often (+6 points). Cost: a new assumption, that the recorder's clock is within about ±200 ppm (10 mHz at 50 Hz). Phones and sound cards are usually within ±50 ppm, but if one isn't, the gate can produce the confident wrong answers seen at ±2 mHz. Step 4 only tested ±50 ppm, so the risk beyond that is unmeasured.
- **C. Keep the code and the measurement, but leave it off** (recommended). The command stays shape-only; the gate stays in the library for later, e.g. a shortlist for short clips ("the true time is among these candidates") or claim checks on a narrow window, where its pruning matters more.

**Decided: C** (recommended, and your call). The gain is small where it shows at all, and it buys that gain with an assumption that, when wrong, breaks the tool's main promise (no confident wrong answers). The real lever for short clips is probably more independent readings (a shorter reading window), not a better score. That is the next thing to measure, if short clips matter to you.
**Would change if:** a sweep with clock errors up to ±200-300 ppm shows ±10 mHz stays safe (then B), or the shortlist idea needs it.


---

## Decided in step 6 (2026-11-28)

### D34. The `enfmatch` command: one file, a named search window, plain-text answers (provisional; revisit in step 7 with the README)
**What it is:** `enfmatch clip.m4a --month 2026-06` (or `--date 2026-06-17`, a UK day; or `--claim "2026-06-10 14:40"`, which searches the claim's month). It prints: the audio's format, which harmonic it used and how strong the hum is (median peak SNR next to step 4's yardstick), the best match in UTC and UK time with its score and confidence, then the answer: a time, or "no confident match". Then the claim check (D35) and the edit check (D36). `--json` prints the same as JSON for scripts. Code: `src/enfmatch/cli.py`; the checks themselves are in `src/enfmatch/check.py` so the demo uses exactly the same code.
**A window must be named.** D27's threshold was measured for one month: about 1 % of searches of a month the clip isn't in look confident. Searching all 16 ingested months at once gives about 16 chances of a lucky fit (statisticians call this the multiple comparisons problem), so the 1 % would become roughly 15 %. Until that is measured, the command refuses to search without a window.
**Claims are UK clock time** (what a person or a web page says), or UTC with a trailing `Z`. `--date` is a UK day; `--month` is a UTC calendar month, like the stored files.
**Rejected:** searching every ingested month by default (uncalibrated, see above); a separate subcommand per question (`enfmatch locate`, `enfmatch verify`; more to learn for three answers that come from one search).
**Cost:** you must know roughly when a clip was made, to the month. Fine for checking claims, the tool's main use; not for dating a clip from nothing.
**Would change if:** a multi-month threshold is measured (rerun step 4's absent searches over a year).

### D35. Checking a claimed time: supported, contradicted or inconclusive (provisional; revisit when the real clips are graded)
**The rule:** search the window. If the best match isn't confident (D27), the claim is **inconclusive**, whatever the clip scores at the claimed time. If it is confident and within **2 s** of the claim, **supported**; if confident and further away, **contradicted**, with the difference reported (e.g. "+7 d 0 h 0 min 0 s").
**Why weak hum never contradicts:** a clip with no hum fits nowhere, including at the true time. Calling that "contradicted" would turn absence of evidence into evidence. The tool says "can't say" instead (the spec's "no confident match"). Guard-tested: a clip of pure noise is inconclusive.
**Why 2 s:** step 4 counts "right" as within 1 s; a second more allows for how a file was cut (Parliament's downloads may start a second or two off, D32). A human claim like "about 2:40pm" is coarser, so the report always shows the actual difference too.
**Also reported:** the score at the claimed time, which shows *how badly* the clip fits there (-0.43 in the synthetic demo, against 0.995 at the true time).
**Rejected:** judging the claim by its own score alone ("r at the claim below 0.5: contradicted"): a noisy clip scores low everywhere, so that would contradict true claims about noisy clips.
**Cost:** a claim outside the search window can't be contradicted by a match that isn't searched. Searching the claim's month covers "wrong day" and "wrong week"; a wrong year needs that year's month searched too.

### D36. Catching edits: place each 5-minute segment on its own (provisional; revisit on the real clips)
**How it works:** cut the clip's ENF curve into whole 5-minute segments (a 20-minute clip gives 4; a shorter tail is left out). Search the whole window for each one separately. In an unedited clip, segment k is found exactly k x 5 minutes after the clip's start, so every segment implies the same start time. Audio from two times joined together (a splice), or a stretch cut out, makes the segments after the join imply a different start. Confident segments are grouped by implied start (within 2 s): two or more groups is **edited**, one group of two or more is **consistent**, fewer than two confident segments is **cannot tell**.
**Why 5 minutes:** step 4 found 5-minute clips at a decent hum strength right every time and confident 92-95 % of the time; 2-minute clips mostly weren't confident. Shorter segments would locate an edit more precisely but miss more often.
**Why search each segment over the whole window** rather than only near the whole clip's match: a segment from somewhere else must be free to be found somewhere else. Searching near the main match would hide exactly what we're looking for.
**Measured on synthetic audio (step 6 demo):** two 20-minute recordings, the first 10 minutes of one joined to the last 10 of the other: segments 0-1 imply 14:40:00 UK, segments 2-3 imply 12:05:00 UK, exactly the two true starts. The whole spliced clip gets "no confident match", which is honest: it doesn't come from any one time.
**Guard tests:** a join, a cut-out stretch, and an unedited clip (`tests/test_check.py`).
**Cost and limits:**
- A clip under 10 minutes can't be checked (needs 2 confident segments).
- An edit shorter than about 5 minutes, or one that lands mid-segment, may go unseen: the segment straddling it fits neither time and simply isn't confident.
- False alarms: each confident segment has a small chance (about 1 % per month searched, D27) of being confidently wrong, which would read as "edited". With 4 segments, up to a few per cent of clean clips. Not yet measured on real audio.
- Cuts of whole seconds are found; cuts under 2 s pass as consistent.
**Would change if:** the real clips show false "edited" verdicts, or the step 4 suite is rerun with splices to measure detection and false-alarm rates (a step 7 candidate).

### D37. The demo: synthetic now, real when the clips arrive (decided)
**`scripts/demo.py --synthetic`** builds two 20-minute recordings from NESO's real June 2026 log at the two clips' times (17 June 2026, 14:40 and 12:05 UK), adds noise at 15 dB band SNR (step 4: reliable from 10 dB, so fair rather than flattering) and saves them as AAC `.m4a`. It runs the three demo cases, then runs the installed `enfmatch` command on the files, including an audio splice (allowed: the audio is ours). **`scripts/demo.py`** (no flag) runs the same three cases on the real Parliament clips once they're in `data/samples/`, joining their ENF curves rather than their audio (D31).
**Figures:** synthetic ones are committed as `docs/figures/step6-synthetic-*.png` (our audio and NESO's open data only). Real ones are written to `out/step6/real/`; they show only computed curves and scores, which D31 allows publishing, so they can be committed once we've looked at them.
**Why both:** the synthetic run proves the program works end to end today; the real run is the evidence the spec asks for. They are labelled so a reader can't mistake one for the other.

---

## Decided in step 5 (2026-11-28)

### D32. Reading real files and grading them against a claimed time (provisional; revisit when the clips are graded)
**Reading:** ffmpeg decodes any file (the container is the file format, e.g. .mp4; the codec is how the sound inside is compressed, e.g. AAC), averages the channels to mono and resamples to **4000 Hz**, piped straight into numpy (`enfmatch.audio.load_audio`). 4000 Hz keeps ffmpeg's anti-aliasing filter (which removes sound above half the sample rate, the Nyquist limit) far from 50-150 Hz, and a 20-minute clip stays 38 MB instead of 460 MB at 48 kHz. Extraction resamples to 1000 Hz itself.
**Rejected:** a Python audio library (soundfile, librosa): a new dependency that still can't open video, while ffmpeg is already required for step 4's codec tests. Decoding at the file's own rate: 12x the memory for nothing.
**Measured:** a known hum written as stereo 44.1 kHz WAV, AAC in .m4a and AAC in an .mp4 video comes back on the exact second (`tests/test_audio.py`).
**Averaging channels** could cancel hum if the two channels carried it in opposite phase. Unlikely for broadcast audio; if a clip's hum is weak, compare the channels separately.
**Grading:** the claimed start is the time asked for in the download form, in UK time, converted to UTC (`reference.uk_to_utc`; refuses the repeated and skipped hours at the clock changes). The error is found minus claimed, in seconds. As in step 4, "right" means within +-1 s. The server may cut files a few seconds from the asked time; the same offset on every clip would show that, and would then be reported as the download's offset, not the matcher's error. Each clip is searched in its UTC day and its calendar month (D27's confidence was measured for a month).
**Cost:** the claimed time is only as good as Parliament's cutting, which we can't check independently.

### D33. Searching across months: join the month files (decided)
A clip near midnight at a month's end straddles two `.npy` files. `reference.load_span(start, end)` loads every month the span touches and joins them end to end; since every month is on the same UTC second grid (D12), position still equals time. `match.search(clip, ref_dir, start, end)` returns the match with its UTC time.
**A missing month is an error**, not a gap filled with NaN: a silent gap would look like "no match there" instead of "no data there". The grader only extends a search past a month's end when the next month is ingested.
**Rejected:** one big array of all months (simple, but 10.7 MB per month loaded even for a one-day search, and every new month means rebuilding it).
**Cost:** D27's thresholds are for one month; spans much longer than a month need a higher threshold (more places for luck).

### D30. Step 5's real clips: four Parliament recordings; the Downing Street video is not one of them (decided by the owner, 2026-11-28: option A)
**What a graded clip needs:** UK audio, at least 5 minutes (step 4: under 2 minutes is never confident, 5+ minutes is reliable), a start time known to a few seconds in UTC, and a month NESO publishes (2014-01 to 2026-10).
**The spec's demo candidate fails two of those.** The leaked Downing Street rehearsal (22 Dec 2020) is about 40 seconds as published, and no source gives the time of day it was filmed, only the date. Under D27 a 40 s clip can never be "confident", and with no known time it can't be graded either.
**Parliament archives fit.** parliamentlive.tv keeps every sitting since Dec 2007. Its download form takes a start and end time and emails a link to an audio-only file. The site stores times in UTC (checked: the 17 Jun 2026 Commons sitting ends at `18:34:21Z`, shown as 7.34pm BST), so the true start is the time asked for, give or take however the server cuts the file. That cut is measured, not assumed: if all four clips land off by the same few seconds, that's the download, not the matcher.
**Options:**
- **A. Four Parliament clips, all in months we already have** (recommended). Four different rooms and audio chains: a 2020 hybrid committee (witnesses on video calls), the Commons chamber, the Lords chamber, a Commons committee room. One 2020 GMT clip and three BST ones, so a one-hour time-zone mistake would show up. No new NESO downloads. A fifth clip covers the 38 s NESO freeze on 22 Dec 2020 at 14:30:05, to test masked seconds on real audio.
- **B. Parliament plus a non-Parliament source** (e.g. a UK livestream recording, whose start time the platform records). More varied audio, but its start time is less certain (stream delay of several seconds) and it needs a download tool we don't have yet.
- **C. Keep trying Downing Street as the demo.** It can't be graded and can't be confident; it would only show "no confident match".

**Recommendation:** A. Try the Downing Street video only as a curiosity if you already have it (search 22 Dec 2020 only, expect "no confident match"). The demo (step 6) moves to whichever Parliament clip has the clearest hum, as the spec already allows ("otherwise a Parliament clip").
**Risk:** Parliament's broadcast audio is professional (good microphones, digital mixing) and may carry little hum. If none of the four has usable hum, that's a real result to report, and B becomes the fallback.

### D31. Parliament's licence: never alter their audio, never publish it; the splice demo joins ENF curves instead (decided by the owner, 2026-11-28: option A)
**What the licence says.** The download form summarises it; the full [Downloading and Sharing Terms and Conditions](https://www.parliament.uk/site-information/copyright-parliament/pru-licence-agreements/downloading--sharing-terms--conditions/) are stricter:
- 1.1: the material may be used **only to make a fair and accurate report of parliamentary proceedings**. Dating a recording by its hum is not that.
- 2.1: you may not "edit, alter, add to, distort, or digitally manipulate the material in any way", except to select excerpts; and not reproduce it out of context.
- 1.5: no corporate, commercial or professional use without written consent.

Parliament's other licences (on the same site) are for broadcasters and publishers and need an organisation name; they don't fit a personal project.

**What that means here.** Downloading a sitting to analyse it privately isn't a report of proceedings either, so the licence doesn't clearly cover it. What would cover it is copyright law, not the licence: UK law allows copies made for computational analysis in non-commercial research by someone with lawful access, and a contract can't override that (Copyright, Designs and Patents Act 1988, s29A); in the US, fair use. Both stop at analysis: neither lets us publish the audio, altered or not. Not legal advice.

**So, whatever the demo:** the audio stays in the gitignored `data/samples/`, is never edited, and is never published (no Parliament sound or picture in the README or demo video). We publish only what the tool computes (ENF curves, scores, charts) and a link to the sitting on parliamentlive.tv. Your instinct to not alter the audio fits the licence's wording, and nothing in the plan needs to.

**The splice demo without altering any audio. Options:**
- **A. Join the ENF curves, not the audio** (recommended). Extract the hum curve from two unaltered clips recorded at different times, join the curves, and show the tool finding two segments that match two different times. Honest limit: a real audio splice also has one 16 s window straddling the cut, giving a few garbled readings. The synthetic suite can show that part on audio we own.
- **B. Splice our own synthetic audio** (hum built from NESO data plus noise; NESO's Open Data Licence allows adapting its data). Fully ours, but not real audio, so it adds little beyond step 4.
- **C. A Creative Commons UK recording with hum,** spliced (CC BY allows adaptation). Real and permitted, but such recordings rarely state their time to the minute, so we couldn't say which month to search. Hard to find; uncertain.
- **D. Ask Parliament's Recording Unit (pru@parliament.uk) for written permission** to analyse and splice for a non-commercial portfolio project. Might get a clear yes; slow and uncertain. Only you can send it.
- **E. Drop the splice demo.** The spec lists it, so this changes the spec.

**Recommendation:** A for step 6, with B's synthetic test for the cut itself. Add D only if you'd like a published Parliament excerpt in the demo video; the plan doesn't need one.

---

## Decided in step 4 (2026-11-28)

### D28. How strict should "confident" be? (decided by the owner, 2026-11-28: 1 % for now, re-decide before the README)
D27 sets the threshold so about **1 in 100** searches of a month the clip isn't in still says "confident". That's the right order for a learning tool, but a dating claim shown in a README or demo invites a stricter bar.
**Options:**
- **1 % per month searched (now).** Accepts 49-52 % of 5-20 minute clips across the whole test suite (92-95 % of the ones it gets right).
- **0.1 %.** Safer, accepts fewer. Can't be set honestly yet: it needs the top 0.1 % of false matches, and 1,260 absent searches per clip length put only one or two searches up there.
- **Per use:** 1 % for exploring, 0.1 % for anything presented as evidence.

**Recommendation:** keep 1 % (provisional). Before step 7's README, re-run the sweep's absent searches against all 15 other months per clip (about 38,000 searches, ~20 minutes), then pick between 1 % and 0.1 % from the measured cost in accepted clips.
**Decision (owner, 2026-11-28):** as recommended. 1 % stays until the bigger absent run is done, before step 7's README.
**Would change if:** that run shows 0.1 % costs few accepted clips (then take it), or step 5's real clips show false matches passing.

### D25. The damage model for synthetic clips (provisional; step 5's real clips test it)
Applied in the order a real recording meets them, at 16 kHz (phone-call rate; both codecs accept it):
| Stage | Model | Why this one |
|---|---|---|
| Hum | 50 Hz + 100 Hz (30 %) + 150 Hz (10 %) following NESO (D17) | Mains hum carries harmonics; the 150 Hz one gives the picker (D26) something to find |
| Clock drift | ±50 ppm (the spec's figure), random sign | A cheap clock off by 50 ppm makes 50 Hz read 2.5 mHz low and stretches 20 min by 0.06 s |
| Noise | White, set by **SNR in a 1 Hz band around 50 Hz**: +30 to -10 dB | A whole-recording SNR would mostly measure noise far from 50 Hz, which the bandpass removes anyway, and would change with sample rate. The 1 Hz band is what extraction sees |
| Distortion | `tanh` soft clip, driven hard (99.9th percentile to 3x) | An overloaded preamp; it bends the wave and adds odd harmonics |
| High-pass | Butterworth order 4 at 150 Hz, causal (forwards only, as a phone runs it) | 50 Hz loses ~38 dB, 100 Hz ~14 dB. Its delay is milliseconds, far below 1 s |
| Saving | Scale to 90 % of full scale, round to 16-bit | Every real file is quantised |
| Codec | AAC 64 kbps (.m4a) or Opus 24 kbps voip (.ogg), ffmpeg round trip | Typical phone and web audio. The containers record the codec's start-up padding and the decoder trims it: measured 0 samples of delay (raw ADTS AAC would add ~64 ms) |
| "Phone (all)" | drift + distortion + high-pass + Opus together | The realistic worst case |

**Rejected:** speech or music as the noise (more realistic in spectrum, but the band SNR already captures what extraction sees, and the band is 1 Hz wide); real phone recordings (that's step 5).
**AAC encoder setting:** ffmpeg's own AAC encoder (ffmpeg 9.1) stalled for minutes even on 5 s of noise at 16 kHz with its default bit-allocation search ("twoloop"). The sweep uses `-aac_coder fast`; every ffmpeg call also has a 120 s time limit so a stall fails loudly. Real phones use other AAC encoders, so this is a stand-in.
**Cost:** white noise is a simplification, and the absolute SNR numbers only mean something relative to this model. ffmpeg isn't in CI, so the codec tests skip there.
**Would change if:** step 5's real clips fail at band SNRs where this model says they should work.

### D26. Pick the harmonic with the clearest hum (decided)
A phone's high-pass followed by a lossy codec erases 50 Hz: the high-pass shrinks the hum to a few 16-bit steps and the codec drops what's left (a quiet steady tone is exactly what it's designed to drop). Measured: at 10 dB band SNR, high-pass alone or Opus alone left the answer exact, but together all three harmonics failed. At 20 dB the 100 Hz harmonic survived (peak SNR 20.4 dB vs 9.4 dB at 50 Hz) and found the right second.
**How:** `extract_best_harmonic` extracts at 50, 100 and 150 Hz and keeps the one with the highest median **peak SNR**: how far each reading's peak stands above the typical bin of its band, in dB. Pure noise scores about 8 dB, so a real hum is easy to tell apart. All three report the fundamental, so the matcher doesn't care which was used.
**Measured choice:** the phone chain picked 100 Hz (58 %) or 150 Hz (40 %); every other condition 50 Hz about 75 % of the time. Most of the rest are hopeless clips (≤ -5 dB) where all three are noise.
**Rejected for now:** combining harmonics (weighting each by its SNR). Better in the literature, but more to explain and test; worth trying if step 5's clips have hum split across harmonics.
**Cost:** three extractions instead of one (about 0.1 s extra on a 20-minute clip). A steady machine tone near 100 or 150 Hz could win the vote and give a wrong curve.

### D27. Confidence: the Fisher-z margin, with a threshold by clip length (provisional; see D28)
**What was measured:** for every clip, a search of three months it is *not* in ("absent", 7,560 searches). Any answer there is a false match, so they show how good a false match can look. A good confidence measure lets right answers through and keeps absent ones out.
**Four candidates, each with its threshold set so 1 % of absent searches pass:**
| Measure | Right and confident (all 2,520 clips) | Wrong but confident |
|---|---|---|
| Best r | 0.8 % | 0.91 % |
| Margin, r best - r best wrong | 16.5 % | 1.47 % |
| Peak height (standard deviations above all offsets) | 0.0 % | 1.03 % |
| **Fisher-z margin x sqrt(readings)** | **29.1 %** | **0.36 %** |

(At most 34 % of clips were right at all; the rest were too short or too noisy.)
**Fisher z:** `atanh(r)` stretches the scale near 1, where our scores live, so a 0.99 vs 0.98 gap counts for more than 0.50 vs 0.49. That's why it beats the raw margin.
**Why a table, not sqrt(readings):** one shared threshold on the sqrt-scaled measure let 4 % of absent 20-minute clips through and 0.1 % of short ones. Neighbouring readings aren't independent (their 16 s windows overlap, and the grid wanders slowly), so more readings add less evidence than sqrt(n) assumes. No power of n evened it out: the false-match margin falls from 30 s to 5 minutes, then stays flat. So the threshold is the measured 99th percentile of the absent Fisher-z margin at each length, interpolated on a log scale: 0.246 at 2 min, 0.193 at 5, 0.196 at 10, 0.189 at 20 (`enfmatch.match.CONF_N`, `CONF_Z`). `Match.confidence` is the margin divided by that threshold; 1 or more is confident.
**Minimum length:** under 105 valid readings (about 2 minutes) nothing is confident. At 30-60 s no right answer passed, but 1-2 % of wrong ones did.
**Held-out check:** thresholds set on half the clips let 0.6-2.1 % of the other half's absent searches through (about 1 %, within sampling noise), and the thresholds moved by about ±0.03 between halves.
**Cost:** valid for searching one month. A day is 30x fewer chances, so it's conservative there; a year would need a higher threshold. Tied to D25's damage model.
**Would change if:** step 5's real clips show false matches passing, or D28 tightens the target.

### D10 update (step 4): the 80 % rule can't be calibrated from false matches, and doesn't need to be
The plan was to calibrate D10's 80 % from false-positive rates. Measured: in the worst month (Dec 2020, 20-minute clips) 0.93 % of offsets touch a masked second and only 0.20 % fall below 80 % valid; in most months under 0.5 % touch one at all. Too few to move any false-match rate. **Kept at 80 %**; revisit only if a month with large gaps turns up.

### D29. Step 4 charts are committed in `docs/figures/` (decided)
`out/` is gitignored and regenerated, but the README (step 7) needs the charts, so `scripts/step4_report.py` writes them to `docs/figures/` (two PNGs, ~310 KB). The raw results (`out/step4/results.csv`, 2.7 MB) stay out of git: `scripts/degradation_sweep.py` regenerates them in ~13 minutes, with fixed seeds.

---

## Decided after step 3 (2026-11-28)

### D23. Continuous integration: a small GitHub Actions check (decided by the owner, 2026-11-28; built at the start of step 4)
**What CI is:** continuous integration means a server runs your checks automatically every time code reaches the shared repo, so a broken change is flagged within minutes. Without it, the checks only happen when someone remembers to run them. "CD" (continuous delivery or deployment) is the next stage: automatically packaging or releasing the software after the checks pass. enfmatch has nothing to deploy, so this is CI only.
**Why now:** D11 deferred CI "until the first real test". That trigger fired in step 3, which added 44 tests.
**Options:**
- **GitHub Actions running the check command on every push** (free for public repos). Picked.
- **Keep running checks by hand before each commit.** Free, but it relies on remembering. A portfolio repo with a green badge also reads better.

**How:** one workflow file (`.github/workflows/check.yml`) that installs uv and Python 3.12, then runs `uv run ruff check && uv run ruff format --check && uv run pytest` on each push and pull request. Third-party actions are pinned to a full commit SHA, not a tag, because a retagged action is a known supply-chain attack. The NESO-based tests skip there, since reference data is never committed (D21), so CI runs only the synthetic tests. That's a known gap: CI can't see a regression that shows only on real data.
**Cost:** one YAML file, about 1 minute of GitHub's machines per push.
**When:** the first change of step 4, committed on its own (one build step per session).
**Would change if:** CI runs get slow enough to matter (then cache the uv environment), or real-data tests need to run too (that would need a cached NESO download in CI).

### D24. Sabotage-check the tests that guard a known failure (decided by the owner, 2026-11-28)
**What it is:** break the code on purpose, in exactly the way a test is meant to catch, and confirm the test fails. The formal name is **mutation testing** (each deliberate break is a "mutant"; a test that fails on it has "killed" it). A test that still passes on broken code only looks like protection. Step 3's review did this twice: a Heaton-style causal filter (answers 5-6 s early) and start-of-window labels (8 s off). The ±1 s known-answer test failed both, which is the evidence it guards what D16 says.
**Options:**
- **By hand, for the tests that guard a named bug** (a delay, an offset, a sign, a unit), recorded in the journal entry with what was broken and what the test reported. Picked.
- **A mutation-testing tool** (e.g. `mutmut`) that edits every line automatically and re-runs the suite. Thorough, but it makes hundreds of mutants, our suite takes ~25 s, and most mutants (changing a log message, say) say nothing useful. Not now.
- **Don't**, and trust a test that passes. That's how a test with a wrong tolerance or a mis-aimed assert survives.

**Rule:** when a test is written to catch a specific failure, the session that writes it breaks the code that way once, checks the test fails, records it, then restores the code. Sabotage lives in a scratch script or a throwaway edit, never in a commit.
**Cost:** a few minutes per guarded test.
**Would change if:** the suite gets fast enough, and the code big enough, that a tool's coverage beats picking breaks by hand.

---

## Decided in step 3 (2026-11-28)

### D18. Add scipy (decided)
Needed for zero-phase filtering (D16), filter design, resampling and FFT correlation. Vetted on PyPI before adding: exactly `scipy`, the real project (source github.com/scipy/scipy), BSD-3 licence, 1.18.1 released 2026-08-21 (over three months old, so past any "let new releases settle" window), and it supports our numpy 2.5.5 (needs numpy >= 2.0, < 2.8). Installed as a prebuilt wheel.
**Rejected:** writing our own filter and resampler in numpy. That's possible, but filter design is where subtle numerical bugs live, and scipy is what every DSP tutorial uses.
**Cost:** 70 MB installed. No new transitive dependencies (it needs only numpy).

### D19. Extraction settings (provisional; step 4 tunes them on degraded clips)
| Setting | Choice | Why | Heaton's |
|---|---|---|---|
| Working rate | 1000 Hz, via `resample_poly` | Fewer samples, same hum. Its built-in low-pass stops sound above 500 Hz folding into the band (aliasing), and it corrects its own delay | none (uses the file's rate) |
| Band | 49.5-50.5 Hz (x harmonic) | GB's statutory limits. His 49.8-50.2 would clip real excursions: Oct 2018 reached 49.598 | 49.8-50.2 |
| Filter | Butterworth order 4, zero-phase (`sosfiltfilt`, D16) | Applied twice, so it acts like order 8 with no delay. SOS form stays stable for a narrow band | order 10, causal |
| Window | 16 s Hann, odd length (16,001 samples) | Same length as his, so the comparison is fair. Odd length puts the centre on one exact sample, so a reading belongs to a whole second | 16 s |
| Labels | Reading k = window centred on clip second k | Explicit, no convention to trust (step 2's lesson) | scipy's convention (also centres) |
| Edges | First and last 8 s are NaN, not dropped | No part-empty windows. Keeping the slot as NaN means index = clip second, so the matcher lines up by position | padded with zeros, kept |
| FFT padding | 4x (bins 0.016 Hz apart) | Fewer bins for interpolation to cross. Costs FFT time only | 1x |
| Peak refinement | Parabola through the log magnitudes | Closer to a Hann peak's true shape than raw magnitudes | raw magnitudes |
| Band-edge peak | NaN | If the strongest bin is the band's edge, the hum isn't in the band; no reading beats a wrong one | kept |

**Measured (synthetic, clean):** 0.4 mHz RMS error against what an ideal 16 s window would read, no lag (0.00-0.05 s). Details in the journal's Results.
**Would change if:** step 4's noisy or compressed clips favour a different window (8-20 s is the usual range) or using several harmonics together.
**Step 4:** the harmonic is now picked per clip (D26). The window wasn't tuned: no damage condition pointed at it, and 16 s keeps the Heaton comparison fair. Still provisional.

### D20. Matching: NaN-aware Pearson for every offset at once (decided)
**How:** Pearson's r at one offset needs six sums over the overlap: the count of seconds valid in both, each curve's sum, each curve's sum of squares, and the sum of products. Computing each sum for *every* offset is a cross-correlation, and the FFT does a cross-correlation in N log N steps instead of N x n (the convolution theorem: sliding-and-multiplying becomes plain multiplication after an FFT). Missing seconds are handled by setting them to 0 and correlating a separate valid/invalid (1/0) mask, so they drop out of every sum.
**Rules:**
- An offset is scored only if at least 80 % of the clip's valid readings land on valid reference seconds (D10; the clip's own masked edges don't count against it).
- A window whose variation is effectively zero (an unmasked freeze) scores NaN, not a divide-by-zero.
- "Best wrong" is the best offset more than 60 s from the *best* one (in use we don't know the truth). Reports use the gap between them, `margin`.
- Both curves have their mean subtracted first, so the sums stay small and the FFT's rounding error stays far below the variations being measured (checked: matches a plain loop to 1e-9).

**Measured:** a whole month (2.68 M offsets) in 0.3 s for a 10-minute clip. Heaton's loop took 3-8 s for one day.
**Rejected:** a plain loop (minutes per month); `np.lib.stride_tricks` windows (fast to write, but 2.7 M x 1,200 values is 26 GB).
**Would change if:** we need sub-second answers (then interpolate the score peak, once D17 is settled).

### D21. Known-answer tests: synthetic curve always, NESO when present (decided)
Reference data is never committed (CLAUDE.md convention), so a test that needs NESO can't run on a fresh clone or in CI. Two layers:
- **Always runs:** a made-up grid-like curve (a random wander pulled back to 50 Hz, rounded to 0.001 Hz like NESO) drives the hum, the extraction and the match. Must land within +-1 s.
- **Runs when Dec 2020 is ingested, skips otherwise (pytest says so with `-ra`):** clips built from real NESO data, searched against the whole month.

**Cost:** a fresh clone tests only the synthetic layer. The made-up curve is smoother than the real grid (wrong offsets score higher on it), so it's a stricter test of the matcher's margin but not a model of real accuracy.
**Rejected:** committing a small NESO excerpt as a fixture. NESO's licence would likely allow it, but it breaks the project's "no reference data in git" rule for little gain.

### D22. Measuring lag: compare with the truth as a window would see it (decided)
Found while writing the no-lag test. To measure a lag, you shift the true curve by d seconds and see which d fits best. Shifting by a fraction of a second means interpolating between NESO's 1-second values, and linear interpolation also smooths. The extracted curve is smooth (each reading averages 16 s), so a smoothed truth fits it slightly better, whichever way it's shifted. The estimate came out at +-0.40-0.45 s with a random sign on 12 out of 12 clips, though nothing was late.
**Fix:** smooth the truth with the same 16 s window before shifting it (`enfmatch.synth.windowed_truth`). Then the lag comes out at 0.00-0.05 s on all 12.
**Consequence:** step 2's measured lag for Heaton (5.30-5.65 s) used the biased estimate, so it carries up to +-0.45 s of this error. The re-measured values are in the journal's Results. The conclusion (a ~5 s causal-filter delay) doesn't change.

---

## Decided in step 2 (2026-11-28)

### D13. One-second spikes: mask them as NaN (decided 2026-11-28)
Found while investigating D10: single readings 20-60 mHz away from both neighbours that snap straight back. The whole grid can't jump and return in one second (it's tied to the spinning mass of every generator), so these are probably measurement glitches. Usually 5-30 a month, but Dec 2020 has 528 and Jun 2024 has 98, in bursts (e.g. 15 Dec 2020 18:05). Related: two short holds in Mar 2020 end in a single reading of exactly 50.000 Hz, which looks like a logger default value.
**Options:** mask them as NaN like frozen stretches (consistent with D10); smooth them with a median filter (replaces each value with the middle of its neighbours, which removes lone spikes but also blunts real fast changes); leave them, since one bad second in a 10-minute window barely moves a correlation score.
**Decision (owner, 2026-11-28):** mask them as NaN, the same way as frozen stretches, so scoring skips them (D10). It reuses the D10 handling and leaves good data untouched, unlike a median filter.
**Detection rule (to settle in step 3, with a test):** a reading far from both neighbours (provisionally 20 mHz or more), in the same direction, while those two neighbours agree with each other. The 50.000 Hz reading that ends a short hold gets masked along with the hold.
**Cost:** the rule could occasionally mask a real sharp move; real fast events fall over 4-5 seconds, so a one-second rule should rarely hit them. Step 3 reports how many seconds a month it masks.
**Would change if:** the rule masks far more than the ~5-30 a month seen so far (outside Dec 2020), which would mean it's catching real movement.
**Rule settled in step 3:** a spike is a reading 20 mHz or more from both neighbours, in the same direction, while the neighbours agree to within 10 mHz. Measured on 16 months (2015-2026, 2014 not ingested), outside frozen stretches:

| Neighbours must agree to | 5 mHz | **10 mHz (chosen)** | 20 mHz | any |
|---|---|---|---|---|
| Typical month (median of 16) | 7 | **9** | 10 | 10.5 |
| Dec 2020 | 379 | **508** | 528 | 528 |
| Jun 2024 | 68 | **88** | 97 | 98 |

10 mHz is where the counts level off: loosening to 20 mHz adds a few, so the rule isn't sensitive to it. A 15 mHz jump threshold would double the counts (e.g. Jun 2024: 88 to 510), which looks like catching real movement, so 20 mHz stays. Outside Dec 2020 and Jun 2024 it masks 1-24 s a month, in line with D13's estimate.
**50.000 Hz after a hold:** masked with its own rule: a hold of 8 s or more ended by one reading of exactly 50.000 Hz that jumps 20 mHz or more. It fires twice in 16 months, both in Mar 2020: 6 Mar 15:46:54 (13 s hold plus the 50.000: 14 s masked, the case D10 noted as slipping under 15 s) and 31 Mar 08:46:57 (17 s hold, already frozen, so only the 50.000 reading is new). The spike rule alone misses the first because its neighbours differ by 16 mHz.

### D16. How our extraction avoids the filter delay (decided 2026-11-28: zero-phase filtering)
**The problem (measured in step 2):** Heaton's bandpass filter is *causal*: it only looks at the past. A causal filter delays what passes through it, and a very narrow one (his is 0.4 Hz wide) delays it a lot: 5.1 s at 50 Hz, rising to 6.8 s near the band edges. Matching against NESO, his answers were 5-6 s early on all 15 synthetic GB clips (3 s early through the wider 100 Hz filter). The delay changes with frequency, so it bends the curve as well as shifting it.
**Options:**
- **Zero-phase filtering** (scipy `sosfiltfilt`): run the filter forwards, then backwards over the result. The two delays cancel exactly, at every frequency. Cost: needs the whole clip in memory (fine for files), twice the filtering time, and the edges need care.
- **No time-domain bandpass at all:** the STFT already separates frequencies, so just read the bins near 50 Hz. Cost: strong low-frequency noise (rumble, speech) can leak into neighbouring bins; the filter's job was to remove it first.
- **Subtract a known delay:** compute the filter's group delay and shift the answer back. Cost: the delay depends on frequency, so a single correction is only right near 50.000 Hz; it's a patch on a bent curve.

**Decision (owner, 2026-11-28):** zero-phase filtering, with a known-answer test asserting a synthetic clip lands within ±1 s. That test would have caught Heaton's 5 s bias on its first run.
**Would change if:** step 4's degraded clips show the filter isn't needed (then drop it, which is simpler).

### D14. Heaton's enf-matching: run and read only, outside the repo (decided)
[robert/enf-matching](https://github.com/robert/enf-matching) has no license. Without one, copyright law gives us no right to copy or adapt it, only to read it and run our own copy. So it's cloned at `../third_party/enf-matching` (outside this repo, never committed), and our code touches it only by running it: `scripts/heaton_driver.py` (ours, MIT) imports his `main.py` from his folder, in his own environment, and calls its functions. Nothing of his is pasted, translated or paraphrased into `src/`.
**Options rejected:** vendoring his file (not allowed without a license); asking him to add one (worth doing if we ever needed his code, but we only need his answers); skipping the benchmark (we'd lose an independent second opinion, which is how the delay problem in D16 was found).
**Cost:** two-environment plumbing (a subprocess call between Python 3.12 and 3.10). His example data (ENF-WHU) is MIT-licensed, but it's downloaded into his folder, not ours.
**Would change if:** he adds a permissive license (then we could cite or adapt specific functions with attribution).

### D15. Heaton's environment: Python 3.10 with his exact 2022 pins (decided)
**Options:**
- **Older Python + exact pins:** reproduce his setup as it was. Picked.
- **Python 3.12 + newer versions:** his pins (numpy 1.23, scipy 1.9, matplotlib 3.5) have no 3.12 builds, so we'd have to change versions. numpy 2 changed some behaviour, and then a difference in results could be the library's fault, not his method's.

**Why:** a benchmark should measure his method as published. Python 3.10 is the newest version his pins have prebuilt wheels for on this Mac (arm64). All 16 packages installed as wheels, with `--only-binary :all:`, so no package ran install-time code.
**Where:** `../third_party/venvs/enf-matching-py310` (a `uv venv`), separate from ours and from his clone.
**Vetting:** the names are exactly those in his `requirements.txt`, all long-established PyPI projects (numpy, scipy, matplotlib, requests and their usual dependencies), at exact versions.
**Cost:** these 2022 versions have known security fixes missing (requests 2.28.1, urllib3 1.26.12, Pillow 9.2.0, certifi 2022.9.14). Acceptable here because the environment is isolated and only runs his maths on files we made or checked. We never call his `gb_reference_data`, the only code that uses the network, and Pillow is only used to draw plots, not to open images. Don't reuse this environment for anything else.
**Would change if:** the 3.10 wheels disappear, or we need his code alongside ours in one process.

### D17. Synthetic clips: a NESO value is the frequency at that instant (provisional)
To build a hum that "follows NESO", each second's value is treated as the frequency at exactly that second, joined by straight lines in between (linear interpolation). NESO doesn't say whether a value is an instant reading or an average over the second (or the second before). If it's an average, the truth sits up to 0.5 s from where we put it. That's below NESO's 1 s step and can't explain the 5 s bias, but it limits any sub-second accuracy claim.
**Would change if:** NESO documents it, or step 5's real clips show a consistent half-second offset.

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
- CI (GitHub Actions, free for public repos): with the first real test. **That trigger fired in step 3; see D23 (decided: added at the start of step 4).**
- A type checker (mypy 2.4.1 if any): types can't see unit or offset bugs (everything is "float array"), and pandas typing is noisy. Revisit at the end of step 3.
  **Revisited at the end of step 3: still deferred.** Every bug step 3 hit was a number or a time (a guessed threshold, a lag estimate that rewarded smoothing, a clip placed in a spike burst); none was a type error. Revisit if the CLI grows real argument and file handling.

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
**Not added:** `requests` (the downloader uses Python's built-in `urllib`, enough for a few plain GET requests), `scipy` (not needed until filtering in step 3; added then, D18).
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

### D8. Scripts in `scripts/`, not in the package yet (decided; parsing moved in step 3)
The download, inspection and plot code lives in `scripts/` as standalone files, not inside `src/enfmatch/`. They're one-off exploration tools, and putting them in the package now would mean designing an API before knowing what the matcher needs. When the CLI needs to fetch data itself (`enfmatch fetch 2020-12`), the downloader moves into the package.
**Cost:** a little duplication: `inspect_neso.py` and `plot_day.py` both parse timestamps the same way. Acceptable for two scripts; a third copy would be the signal to move it into the package.
**Update (step 2):** `heaton_gb_check.py` made the third copy (and a second copy of the D10 frozen-run detector). By this decision's own trigger, NESO parsing and the D10 mask move into `src/enfmatch/` in step 3, with tests.
**Done (step 3):** `enfmatch.reference` holds the one parser, the masks and ingest; all three scripts use it. The downloader stays in `scripts/` until the CLI needs to fetch.

### D9. Plots as static PNGs with matplotlib (decided)
Options: matplotlib (static images), plotly (interactive HTML in the browser). Picked **matplotlib**: PNGs drop straight into the README and journal, and it's the library every DSP tutorial uses, so its spectrogram and FFT plots will be familiar later. Plotly is nicer for zooming around a month of data; worth adding only if exploring by eye becomes a real task.
