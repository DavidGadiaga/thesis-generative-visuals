# Thesis roadmap: plan for EVERYTHING, cut only if needed (written 3 Nov 2026)

Assumption to CHECK: March 2027 graduation -> final thesis submission around mid-February 2027
(look up the PoliMi upload deadline for the March session). That leaves ~15 weeks incl. holidays.

## Tracks
- CORE      Condition C: C-single (v1) -> C-multi (team of specialist agents) -> C3 (neural world model)
- PART I    real emotion estimator on EMOPIA (replaces the simulated noise) -> E2 evaluation
- PIPELINE  TouchDesigner recording: MIDI playback + frame capture. ONE pipeline, THREE uses:
            video-level metrics, human-study stimuli, training data for the neural world model
- STUDY     human evaluation (the only test of "intentional / interesting")
- WRITING   continuous: write each chapter as soon as its part is frozen

## Week by week
| Week | Dates | CORE | PART I / PIPELINE / STUDY | Writing |
|---|---|---|---|---|
| 1 | 3-9 Nov | conditionC_design.md + literature (agents, multi-agent music systems, self-evaluating creative systems); C-single skeleton: B's perception + goal manager + planner + hand-built world model + critic + replanning; past-only beat predictor | new metrics: emotion readability (decoded quadrant), diversity (Vendi), transitions on beats, control effort | - |
| 2 | 10-16 Nov | C-single complete + memory; evaluation E3 on EMOPIA (simulated Part I); ablations (no memory / no critic / no world model) | - | - |
| 3 | 17-23 Nov | C-single tuning (tuning seeds -> holdout, same discipline as B); FREEZE C v1. MEETING | start: EMOPIA classifier baseline (EMOPIA_cls or own MIDI model), official song split | A + B chapters (frozen) |
| 4 | 24-30 Nov | C-multi design + implementation: colour / form / motion agents + coordinator | sliding-window inference: accuracy vs window length | - |
| 5 | 1-7 Dec | C-multi evaluation + ablations (no coordination, ...); FREEZE | Part I source -> E2: A, B, C-single, C-multi with the REAL estimator | evaluation-method chapter |
| 6 | 8-14 Dec | - | PIPELINE: MIDI playback + TD capture, offline render of EMOPIA playlists; video-level metrics. MEETING | - |
| 7 | 15-21 Dec | neural world model: dataset = random control sequences -> TD frames -> visual descriptors | STUDY protocol: stimuli, questions, number of people, consent (check with professor) | - |
| 8-9 | 22 Dec-4 Jan | holiday buffer, light work | - | background + related work |
| 10 | 5-11 Jan | C3: train + validate world model, plug into C, evaluate | - | C chapters |
| 11 | 12-18 Jan | - | render final stimuli (A, B, C-single, C-multi, C3); pilot study (3-5 people). MEETING | - |
| 12-13 | 19 Jan-1 Feb | artistic polish (time-boxed) | run study (~20-30 people) + analysis | results |
| 14-15 | 2-15 Feb | final checks / reruns | - | full draft, figures, professor review, submission |
| buffer | 16-28 Feb | - | - | - |

## Decision gates
- G1, 23 Nov: C-single frozen and not worse than B on the guard rails? If not, fix before C-multi.
- G2, 14 Dec: C-multi frozen -> study protocol can name the conditions.
- G3, 5 Jan: neural world model go / no-go, based on the weeks left.
- G4, 18 Jan: stimuli frozen (no more controller changes after this).

## Cut list (in this order, only if behind)
1. C3 neural world model -> future work (keep the recorded dataset if it exists).
2. Smaller study: fewer conditions (B vs best C), online, shorter.
3. Fewer C-multi ablations (keep the main C-single vs C-multi comparison).
4. Video-level metrics beyond the basic ones.
NEVER cut: C-single + its evaluation, writing. (E2 with the real estimator: after Part I, see Re-plan.)

## Fixed rules (from the work so far)
- Every new condition: same input, same B perception, same mapping, same smoother, same metrics.
- Tuning seeds != holdout seeds; decisions written down BEFORE the holdout.
- C may use only past/present music (no future MIDI).
- The critic's score is never the only evaluation: guard rails + independent metrics + ablations + study.

## Status (5 Nov)
- Week 1 (3-9 Nov) finished on Thu 5 Nov = about 4 days ahead of plan: design doc + literature,
  C-1 beat prediction, C-2 C-null (= B), C-3 beat timing (built AND evaluated: was not in the plan),
  C-4 pieces 1-4 (decoder, world model, critic, planner + agent loop) built and checked (F44-F49),
  new metrics readability, diversity (Vendi), transitions on beats. Still open from week 1:
  control effort as a metric (offset path per minute exists in the preview).
- The lead is small: week 2 (full evaluation, memory, ablations) and week 3 (tuning + holdout) are
  the heavier, riskier part; a problem found in the full evaluation could use it up.
- 5 Nov (evening): full C-4 evaluation (E3) already run and analysed (F51) + readability loss
  diagnosed (F52) -> the week-2 evaluation item is done; one fix (BUILD intensity budget) to apply,
  choose on training songs, confirm on held-out songs. Lead grows: the week-2 evaluation and
  its ablations are done before week 2 starts.
- 5 Nov (late): C-4.1 (two layers, symmetric BUILD / RELEASE, RESOLVE) confirmed on held-out songs
  (E3b, F54): all guard rails non-inferior, diversity +61%. C-4 closed; week-2 evaluation and
  ablations done before week 2 starts. Left from week 2: C-5 memory + its "no memory" ablation.
  Lead: about one week, IF memory takes no longer than planned (it is the uncertain part).
- 6 Nov: C-5 memory (RETURN + IDENTITY) built, evaluated on training and confirmed on held-out songs
  (E4, F56). Week 2 complete on Fri 6 Nov (planned: 16 Nov) -> lead about 10 days. G1 criterion
  (C-single not worse than B on the guard rails) already met.
- 6 Nov (evening): sensitivity of C v1 done (F57): claims robust in 39 / 43 settings, working range
  documented. C v1 FROZEN (= C_MEMORY) on 6 Nov; G1 (23 Nov) met more than two weeks early.

## Re-plan (6 Nov): Part II first, as the professor asked
- Part I (multimodal affect estimation: face + body + piano + physiology) is a separate research
  problem and comes AFTER Part II; starting an EMOPIA MIDI classifier now was a wrong turn of the
  roadmap (parked in partI_design.md).
- New order: C-single v1 FROZEN (done) -> C-MULTI (colour / form / motion specialists) -> C-NEURAL
  (learned prediction of the rendered visual consequences) -> Part II evaluation (TD recording
  pipeline, video-level metrics, human / artistic study) -> Part I multimodal estimator -> end-to-end
  integration (E2 = A, B, C with the real estimator moves there).
- Gates shift accordingly: C-multi frozen ~ end of November (was G2 = 14 Dec), C-neural go / no-go
  early December, stimuli for the study frozen before the holidays if possible.
- Next: C-multi design (conditionC_design.md Sec. 11-14) -> pieces.


## Status (10 Nov)
- C-multi v1 built (6-9 Nov), evaluated (E5, F58 pre-registration, training then held-out once) and
  FROZEN on 10 Nov (F59): H7-H10 supported; costs: weaker identity than C v1, intensity follows the
  music less. Target was "C-multi frozen ~ end of November": about 3 weeks ahead.
- Next: C-multi v1.1 (MOTION music priority) on training songs only, a follow-up, not held-out
  confirmed; then the TouchDesigner recording pipeline (needed by C-neural AND the Part II
  evaluation), then C-neural (go / no-go early December). Study design + ethics in parallel.
- 11 Nov: C-multi v1.1 done (F60): music coupling restored, readability close to the margin, identity
  not shown kept. Closed as a follow-up. Next: TouchDesigner recording pipeline.
- 11 Nov: F61: v1.1 keeps identity within 0.01 on 1,200 new training playlists. v1.1 follow-up
  closed. Next: TouchDesigner recording pipeline.
- 28 Nov: artistic analysis brought forward, before C-neural: (1) blind visibility test of C's moves
  (F62, live, no recording), (2) live comparisons on training clips with the artistic criteria,
  (3) findings in the notes and an Italian document, (4) videos at the end (they use the recording
  pipeline). Plan: artistic_analysis.md.

