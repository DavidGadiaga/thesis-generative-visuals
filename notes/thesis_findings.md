# Thesis findings: problems found, how we solved them

Purpose: raw material for the thesis (Methods / Results / Discussion). One block per finding:
Assumption -> Evidence -> Cause -> Decision -> Result -> where it goes in the thesis.
Status: SOLVED / OPEN / DECIDED. Details and numbers: the log files named in "Source".
Versions: baselines/v1_pre_feedback_2026-10-27/ = code + results before the professor's feedback.

---

## A. Visual system (renderer, TouchDesigner)

### F1 - Palette midpoint produced colours that belong to neither side (Oct, calibration prototype) - SOLVED
- Assumption: blending a cold image and a warm image gives a smooth cold -> warm path.
- Evidence: palette 0.5 showed magenta darks and pale green highlights.
- Cause: the Cross TOP averages pixels: deep blue + red = magenta, cyan + orange = pale green.
- Decision: three anchor palettes (cold / mid / warm); the artist defines the middle explicitly.
- Result: one continuous colour journey, no off-path colours.
- Lesson: intermediate values must be designed, because a controller crosses them continuously.
- Thesis: renderer design / control interface. Source: calibration_log.md (palette).

### F2 - The six controls are coupled, not independent sliders - DECIDED
- Evidence: high speed looked denser (only with feedback on: trails); higher density looked faster
  (fixed with a speed compensation, density_comp); in the particle patch high speed expanded the cloud
  (fixed lifespan -> faster particles travel further).
- Decision: compensate where possible; accept natural interactions; keep feedback FIXED and identical
  in A, B and C (trails change perceived speed; no affect evidence for feedback).
- Thesis: argument that the controller acts in a coupled control space (motivation for stateful /
  planning control); fairness rule for A/B/C. Source: calibration_log.md, particle_integration_log.md,
  conditionA_literature.md (frozen directions).

### F3 - Feedback also changed brightness (Design 2) - SOLVED
- Evidence: feedback 0 = dim; feedback 1 = blown-out white mass.
- Cause: trails are ADDED to the new frame, total brightness ~ 1 / (1 - opacity) (1.7x to 6.7x).
- Decision: brightness compensation on the fresh frame (level_comp), so feedback changes only trail length.
- Lesson: one control = one perceptual dimension; remove side effects before evaluating controllers.
- Source: design2_integration_log.md (Step 4).

### F4 - Density candidates looked like feedback (Design 2) - SOLVED
- Evidence: population (number of points) at high values looked like high feedback (both "full, smooth").
  Other candidates (noise period, orb size, line thickness) did not read as density.
- Decision: option C: density = population; feedback made distinct with drifting echoes (fb_drift).
- Result: high density = solid compact body; high feedback = hazy, expanding echo shells.
- Source: design2_integration_log.md (Step 6).

### F5 - Palette hue rotation went through green / magenta; and the shader under test was not the one running - SOLVED
- Evidence: the calm preset showed a green rainbow.
- Cause 1: any hue ROTATION from orange to blue must pass through green or magenta (checked offline on a
  screenshot with a numpy re-implementation). -> Shader v6: build the full cold / warm colour and
  cross-fade in RGB.
- Cause 2 (methodological): the DAT still contained shader v1 (file never reloaded), so judgements of
  v2-v5 were made on v1.
- Lesson: always verify what is actually running before judging a result.
- Source: design2_integration_log.md (Step 5).

### F6 - Palette meaning: valence follows LIGHTNESS, warm hue leaks into arousal - DECIDED
- Assumption (initial): valence -> hue (cold blue <-> warm orange).
- Evidence (literature, originals): Ibanez 2013 (valence shown with warm colours was also read as
  arousal -> moved valence to darkness); Wilms & Oberfeld 2018 (valence rises with brightness; saturation
  and red raise arousal); Palmer et al. 2013.
- Decision: shader v8.1: cold side darker, warm side lighter (gamma lift, no white blowout), saturation
  not boosted, hue kept as artist choice (v8 with half hue lost too much colour).
- Thesis: Condition A mapping (LIT principle, ARTIST colours). Source: conditionA_literature.md.

### F7 - The visual system has its own inertia, asymmetric - OPEN (for B/C motivation)
- Evidence: deformation pull model: calm -> intense ~21 s to fully open, intense -> calm ~0.8 s; the mood
  change still reads within ~1 s (jump test).
- Thesis: the visual STATE matters (it takes seconds to follow the controls) -> argument for controllers
  that consider the current visual state (B, C). Source: design2_integration_log.md (Jump test 1).

### F8 - Frame rate and reproducibility - DECIDED
- Evidence: ~30 fps; TouchDesigner was on the integrated GPU (fixed: NVIDIA, high performance);
  motion is a fixed step PER FRAME, so an fps dip slows the visuals (a change not caused by the controller).
- Decision: cookRate 30 (steady), reset the simulation at each run, mouse/keyboard disabled in experiments.
- Thesis: experimental setup / threats to validity. Source: particle_integration_log.md, design2_integration_log.md.

---

## B. Literature checks (claims that turned out wrong)

### F9 - Revival: valence/arousal does NOT drive the visuals - SOLVED
- Evidence: whole PDF checked: VA feeds the musical agent only; visuals come from audio features and a human VJ.
- Decision: corrected in review, spreadsheet, agents paper; rule: every claim checked in the ORIGINAL.
- Source: conditionA_literature.md.

### F10 - MESA-MIG's colour/motion rules are not supported by the source it cites - SOLVED
- Evidence: Zhao et al. 2020 (full PDF) contains no colour / warmth / motion statement.
- Decision: MESA-MIG cited as a system that USES these rules, not as evidence for them.

### F11 - "No stateful emotion -> visual controller exists" was wrong; external report had citation errors - SOLVED
- Evidence: IMX25 (Huang, Weber & Rothe 2025) uses a 25 s history window. External 65-page report:
  "Tran et al. 2017" is Nguyen et al. 2017; WorldSonus generates audio (irrelevant); In A State window
  details partly wrong.
- Decision: gap restated: no live system found that INTERPRETS recent history (trend, persistence,
  spike vs real change) together with the current visual state.
- Thesis: related work, positioning. Source: conditionB_design.md (Round 3).

### F12 - External deep-research report on evaluation contained unsupported claims - SOLVED
- Evidence: "Transient Attenuation Ratio" presented as standard (no evidence found); Schutz & Lipscomb 2007
  cited as an AV-sync threshold (it is about perceived tone duration); TV sourced to image denoising
  (Chambolle); annotator lag "1-3 s" (verified 1-6 s); proposed sweep omitted CONFIRM.
- Decision: adopt the convergent parts (TV, step-response terms, CCC, Pareto/knee), reject the rest.
- Thesis: methodology note: AI-generated literature reports need source verification.
  Source: evaluation_literature.md Sec. 9.

### F13 - AVEC 2016 annotation delays were averages over modalities - SOLVED
- Evidence: Table 5: audio delay 2.8 s (arousal) / 3.6 s (valence); the 1.2 / 1.8 s in conditionB_design.md
  were means over 8 modalities (physiological ones ~0 s).
- Source: evaluation_literature.md Sec. 2.1.

---

## C. Condition A

### F14 - "Neutral music" is not zero - DECIDED
- Evidence: loudness 0 = silence, not neutral; onset 0 = "no attacks" (an extreme of a one-sided signal).
- Decision: emotion-only tests use loudness 0.5; turbulence base 0.40 so typical playing averages ~0.5;
  real RMS will be calibrated in dB with a fixed soundcheck (no adaptive normalisation = hidden memory).
- Source: conditionA_literature.md (frozen formulas).

### F15 - Estimator noise made the palette flicker - SOLVED (partly: rest is B's job)
- Evidence: biggest one-frame palette jump in calm 0.189.
- Decision: shared time-based smoother after every controller (A, B, C identical), per-control tau,
  deliberately light. Result: 0.012; calm range 0.53-0.74 -> 0.57-0.71 (softened, not removed).
- Source: conditionA_literature.md (Shared smoothing v1).

### F16 - Music half of A works on screen - SOLVED (simulated input)
- Evidence: 'music' scenario: loudness owns density (+0.38 vs speed +0.19 in the crescendo); 0.3 s onset
  pulses survive the ~1 s visual inertia (visual check).
- Status: A v1 frozen for simulated input; to re-validate on real piano audio.

---

## D. Condition B (design)

### F17 - B v0 first iterations - SOLVED
- Evidence / fixes: noise estimate inflated by spikes -> learn noise only while calm; confirmation based on
  the mean level let spikes through -> confirm on the CURRENT deviation; TRACK ended in the middle of
  ramps -> ramp rule + exit hysteresis.
- Source: conditionB_design.md.

### F18 - A fixed coherence weight is just smoothing - DECIDED (definition of B)
- Evidence: Chen et al. 2008 and Narasimhan et al. 2022 trade "fit to input" against "coherence with the
  previous visual" with a FIXED weight; for continuous controls that equals smoothing.
- Decision: B = evidence-controlled trade-off (coherence high when evidence for a change is weak, low when
  a change is confirmed). Control condition A_strong (A + stronger smoothing, delay-matched).
- Source: conditionB_design.md ("key insight").

### F19 - B had 4 hidden numbers and 2 hidden couplings - SOLVED
- Evidence: noise floor 0.05, exit factor 0.5, 2 s settle window, noise learning tied to the trend window;
  noise_rate is per FRAME (frame-rate dependent).
- Decision: BConfig with all 12 parameters; verified identical behaviour (32,418 frames, max diff 0.0).
- Source: controller_log.md 2026-10-27 (d).

---

## E. Evaluation (after the professor's feedback, 26 Oct)

### F20 - Closest systems are evaluated only subjectively - DECIDED
- Evidence: Graf et al. 2021, PerformaVis, Ibanez 2013, Eigenfeldt 2015, In A State: questionnaires or
  nothing; no objective sync or latency metric.
- Decision: four-level framework with metrics borrowed (ADAPT) from control engineering, change detection,
  input filtering (1€), affective computing (CCC), video generation (VBench, AV-Align).
- Source: evaluation_literature.md Sec. 1, 3, 10.

### F21 - "Jitter" means two different things - SOLVED
- Evidence: NIME/McPherson et al. 2016: jitter = variation of latency; 1€ filter (Casiez et al. 2012):
  jitter = fluctuation of the value.
- Decision: ours renamed "output fluctuation"; "timing jitter" only for onset -> visual latency.

### F22 - The old delay depended on the noise - SOLVED
- Evidence: same controller, noisy vs noise-free 90% delay: A palette 1.03 vs 0.90 s, B 2.11 vs 2.37 s.
- Cause: first crossing of a noisy signal happens early or late by chance.
- Decision: noise-free step response (control engineering): t_d (50%), t_r (10-90%), t_s (5% band),
  overshoot; measured against the IDEAL target, not the controller's own final value (a controller that
  stops half way must not look "complete"); nan if a level is never reached or never settles.
- Source: evaluation_literature.md Sec. 8; controller_log.md 2026-10-27 (e).

### F23 - KEY RESULT: B waits, then moves as fast as A; smoothing is slow all the way - RESULT
- Evidence (noise-free step, palette / speed): rise time A 0.87 / 0.43 s, B 0.87 / 0.43 s (identical),
  A_strong 1.77 / 1.33 s; delay time A 0.27 / 0.13 s, B 1.73 / 1.60 s, A_strong 0.53 / 0.40 s.
- Meaning: B adds dead time (the confirmation) but not sluggishness: "late but decisive".
  Splitting the old single delay into t_d and t_r revealed this.
- Thesis: Results (A vs B vs A_strong), central argument that B is not smoothing.

### F24 - A_strong was not really delay-matched - SOLVED (27 Oct: bisection, two versions)
- Evidence: noise-free delay B 2.37 / 1.90 s vs A_strong 1.83 / 1.37 s; t_d 1.73 vs 0.53 s.
- Cause: coarse grid, matched on the noisy delay, 3 seeds that were also test seeds, early stop.
- Decision: the two curves have different SHAPES (B: wait, then fast; smoothing: start at once, slow),
  so "same delay" depends on the point compared. Two control conditions, matched by bisection on the
  noise-free step: A_strong@50 (same t_d; factors x6.3 valence / x11.5 arousal) and A_strong@90
  (same time to 90%; x2.6 / x4.1). Matching uses no noise seeds (no tuning/test overlap).

### F25 - The spike measure had a noise floor - SOLVED
- Evidence: the same formula on a window WITHOUT a spike gave A 0.08 / 0.17.
- Decision: paired runs (same seed with / without the spike, new scenario spike_none): the noise cancels
  exactly; normalisation computed from the ideal mapping instead of hard-coded numbers.
- Result: A 0.918 / 0.993, A_strong 0.713 / 0.811 (identical in every seed), B 0.073 / 0.225.

### F26 - B's real failure mode: FALSE entries into TRACK on noise - OPEN (metric in place; fix via sensitivity analysis)
- Assumption: B attenuates short spikes.
- Evidence: B's spike leakage is all-or-nothing: 0 in most seeds, ~85% in seeds 0 and 6. Traced: B was
  ALREADY in TRACK when the spike arrived. On spike_none (input never changes) B is in TRACK 10-15% of the
  time with ~2 false entries per minute.
- Cause: (1) noise estimate stays 0 (needs 4 s of uninterrupted calm, which noise keeps interrupting) ->
  threshold stays at the 0.20 minimum (2 sd of the noise) -> more false evidence -> no calm (a loop);
  (2) the ramp shortcut can fire on noise; (3) leaving TRACK needs a flat trend for 1 s, rare with noisy
  slopes -> B gets stuck in TRACK and follows noise and spikes.
- Metric added (27 Oct, compare_conditions.py, table CHANGE DETECTION): B false entries 1.8 / min
  (valence), 2.3 / min (arousal); time in TRACK 10% / 15% (spike_none, 10 seeds).
- Decision: do NOT retune by hand; add false-alarm metrics (false entries / min, time in TRACK) and let the
  sensitivity analysis show which parameters control the false-alarm vs delay trade-off.
- Thesis sentence: "The initial stateful design exhibited false state transitions under noisy stationary
  input; a parameter sensitivity analysis was used to quantify the trade-off between false-alarm
  suppression and change-detection latency."

### F27 - Averages hide all-or-nothing behaviour - SOLVED (27 Oct: SPIKES table with mean / median / max)
- Evidence: B mean spike leakage 0.225, but per seed mostly 0 with rare ~0.85.
- Decision: report median, min / max (or boxplots) next to the mean.
- Result: B palette mean 0.073 / median 0.000 / max 0.731; speed 0.225 / 0.083 / 0.849.
  A and A_strong: mean = median = max (same response in every seed).

### F28 - B vs delay-matched smoothing: B wins on completion, spikes (typical) and tracking; loses on worst-case spikes - RESULT (27 Oct, Evaluation v1)
- Data: baselines/v2_evaluation_v1_2026-10-27/results.txt (10 seeds; palette / speed).
- vs A_strong@50 (same 50% time): equally calm on speed (fluct 0.014 vs 0.013; exTV 0.66 vs 0.55),
  calmer on palette (0.010 vs 0.016); but smoothing needs 5-7 s to complete a change (t_s 7.5 / 6.9 s vs
  B 2.6 / 2.0 s), always lets ~1/3 of a spike through (0.33 / 0.35; B median 0.00 / 0.08) and tracks
  build-ups worse (CCC 0.952 / 0.947 vs 0.976 / 0.959).
- vs A_strong@90 (same 90% time): B about 2x calmer (fluct 0.010 / 0.014 vs 0.019 / 0.016), 2.5x less
  excess TV (0.61 / 0.66 vs 1.72 / 1.48), much lower typical spike leakage (0.62 / 0.70 for smoothing);
  tracking: A_strong@90 slightly BETTER, especially on speed (CCC 0.980 / 0.978 vs B 0.976 / 0.959).
- Check (explicit): time to 50% / 90%, noise-free. @50: B 1.733 / 1.600 = A_strong 1.733 / 1.600 at 50%,
  but at 90% A_strong needs 5.73 / 5.30 s vs B 2.37 / 1.90 s. @90: equal at 90% (2.367 / 1.900), A_strong
  already at 50% after 0.70 / 0.57 s.
- Weakness: B's WORST case on spikes (0.73 / 0.85) is worse than A_strong@50's (0.33 / 0.35), because
  of false TRACK entries (F26).
- Thesis wording (not "B beats smoothing"): "B produces a qualitatively different responsiveness-
  stability trade-off from stronger smoothing. At matched 50% response time, B achieves comparable overall
  stability to very strong smoothing while retaining much faster transitions and better tracking of
  sustained changes. B has better TYPICAL transient rejection but worse WORST-CASE reliability."
- Meaning: smoothing can match B's calm only by becoming sluggish (finishing changes ~3x later) and it
  still leaks every spike partly. B's remaining problem is false change detection -> priority for the
  sensitivity analysis. Each condition is one POINT on a trade-off curve: the curves come next.
- Thesis: Results (A vs B vs control conditions); Discussion (B's failure mode).

### F29 - Sensitivity, first sweeps: confirm = pure dead time; the ramp shortcut causes most false alarms - RESULT (2 Nov)
- Method: one-at-a-time sweeps (sensitivity_analysis.py), tuning seeds 100-104, other parameters default.
- confirm 0.5 / 1 / 1.5 / 2 / 3 s: t_d grows exactly with confirm (+0.5 s -> +0.5 s): it adds dead
  time, nothing else. Spikes (1 s long) leak at confirm <= 1 s (0.47 / 0.59 at 1 s), 0 from 1.5 s.
  False alarms drop 5.4 / 5.6 -> 2.0 / 3.0 per min from 0.5 to 1 s, then stay at 2.0 / 2.4 even at 3 s:
  waiting longer does NOT remove the remaining false entries.
- ramp_fit 0 / 0.5 / 1 / 1.5 / 2.5 (the shortcut that skips the wait for smooth ramps): false alarms
  0.2 / 0.2 at 0-0.5, 2.0 / 2.4 at the default 1.5; but build-up tracking gets worse without it
  (CCC 0.967 / 0.965 -> 0.957 / 0.944); at 2.5 spikes start to leak (speed 0.67).
- Meaning: the remaining false alarms enter through the RAMP SHORTCUT (it bypasses the confirmation),
  confirming cause (2) of F26. The shortcut is also what makes B follow build-ups well -> a real
  trade-off: false alarms vs early detection of sustained trends. confirm sets the delay-vs-spike
  trade-off; ramp_fit sets the false-alarm-vs-build-up trade-off.

### F30 - One-at-a-time screening of all 12 B parameters: which knobs matter - RESULT (2 Nov)
- Data: runs/sensitivity_oat_20261102_0031.csv (51 settings, tuning seeds 100-104).
  Default reference: t_d 1.73 / 1.60 s, spikes 0 / 0, CCC 0.967 / 0.965, false 2.0 / 2.4 per min, TRACK 15%.
- MAIN knobs:
  confirm        -> delay (dead time) vs spikes; no effect on false alarms above 1 s.
  ramp_fit       -> false alarms (0.2 / min at 0-0.5) vs build-up tracking (CCC -0.01 / -0.02).
  min_threshold  -> false alarms (0 at 0.3) vs sensitivity: at 0.1-0.15 TRACK 33-50% and spikes leak;
                    at 0.4 speed tracking drops (CCC 0.885). Hidden cost found: see F31.
  trend_window   -> 6 s: false 1.0 / 1.6, TRACK 9%, tracking unchanged (cheapest improvement seen);
                    2-3 s worse.
  noise_k        -> 3-4: fewer false alarms (1.2 / 1.4 -> 1.0 / 0.8) but speed CCC drops at 4 (0.917).
- SECONDARY (how long B stays in TRACK): exit_factor (0.75: TRACK 9% without spike leaks; 0.25: 24%),
  quiet_exit (non-monotonic; 2-3 s keeps B in TRACK 35% of the time).
- DANGER ZONE: noise_floor must stay small: at 0.15 the ramp shortcut fires on the jump itself,
  t_d falls to 0.83 / 0.67 s and spikes pass (0.69 / 0.76): B degenerates towards A.
- INSENSITIVE in the tested range: level_window, noise_rate, settle_window, calm_before_learning
  (calm_before_learning does NOT reduce false alarms: cause (1) of F26 is weak; causes (2) ramp
  shortcut and the threshold level dominate). -> keep at defaults; thesis: "insensitive in range".
- Caveat: 5 seeds -> false/min moves in steps of 0.2 and rare spike failures are noisy; use more
  tuning seeds (e.g. 20) for the interaction sweeps.

### F31 - The sweep exposed gaps in Evaluation v1 (metric artifacts) - SOLVED (2 Nov: Evaluation v1.1)
- Evidence: min_threshold 0.3 made "fluct pal" RISE (0.014 -> 0.025) although B was perfectly still:
  per-window std = 0.000, but the held level was off the ideal by up to 0.088 palette (~0.2 valence),
  different in the two stable windows of `sudden`. fluct pools both windows, so it mixed
  "moving" with "holding a wrong level".
- Cause in B: the first state is the first (noisy) reading; with a high threshold nothing ever corrects
  it -> B freezes at a wrong level ("hold bias").
- Gaps: (1) fluct must be computed PER stable window (pure fluctuation); (2) a HOLD ERROR metric is
  missing: mean |sent - ideal| in stable phases (level accuracy / steady-state error); (3) no scenario
  contains SMALL real changes (all our changes are large), so a high threshold looks free. Without
  these, tuning would push the thresholds up for the wrong reason (optimising to the test's blind spot).
- Possible B fix to test later: initialise the state with the mean of the first ~1 s, not one reading.
- Fix (Evaluation v1.1, compare_conditions.py): fluct now computed PER calm window; new metric
  bias = |window mean - ideal| (holding a wrong level); new scenario small_steps (real steps of
  0.25 valence / 0.3 arousal, held 10 s) with "followed" = share of steps reached to >= 50% within 5 s,
  and CCC over the run.
- Check (tuning seeds 100-104), min_threshold 0.2 / 0.3 / 0.4: fluct pal 0.008 / 0.000 / 0.000 (still),
  bias pal 0.011 / 0.028 / 0.029 (wrong level x2.5), small changes followed 87% / 67% / 47% (palette),
  93% / 73% / 47% (speed). The hidden cost of a high threshold is now measured.

### F32 - Evaluation v1.1 on the B draft: calmer than measured before, but small changes cost something - RESULT (2 Nov)
- Test seeds 0-9 (draft B, not a tuning run). fluct per window: A 0.028 / 0.024, B 0.006 / 0.008,
  A_strong@50 0.014 / 0.011, A_strong@90 0.017 / 0.015 (B even calmer than the pooled metric said).
- bias: A 0.008 / 0.005, B 0.010 / 0.009: B holds a slightly less accurate level when calm.
- small_steps: A and both A_strong follow every step (1.00); B follows 0.90 / 0.93; CCC over the run
  A 0.920 / 0.921, A_strong@90 0.934 / 0.944, A_strong@50 0.897 / 0.916, B 0.856 / 0.874.
- Meaning: B's caution (threshold) has a real price on moderate changes; this is now part of the
  trade-off the sensitivity analysis must balance (false alarms vs following small real changes).

### F33 - S3 plots: two "free" improvements and three real trade-offs - RESULT (2 Nov)
- Script: plot_sensitivity.py -> runs/figures/sensitivity_oat_20261102_0045_{grid_main, grid_other,
  tradeoff}.png (same y-range per metric in both grids, so flat = parameter barely matters).
- Trade-off figure (false alarms/min vs small real changes followed):
  trend_window 6-8 and noise_k 3 move UP-LEFT from the default = fewer false alarms WITHOUT losing small
  changes (one-at-a-time; noise_k 3 costs a little build-up CCC on speed 0.965 -> 0.958).
  confirm, ramp_fit, min_threshold move ALONG a curve = genuine trade-offs (false alarms vs following).
- Other parameters: flat on the common scale except noise_floor (danger above 0.1), quiet_exit and
  exit_factor (time stuck in TRACK and spike leakage) -> secondary.
- Caveat: one-at-a-time, 5 tuning seeds; "free" improvements must be confirmed in the interaction
  sweep (S5) with more seeds.

### F34 - Interaction sweep (S5/S6): Pareto front, guard rails, candidates for B v1 - RESULT (2 Nov)
- Data: runs/sensitivity_grid_20261102_0122.csv: trend_window {4,6,8} x noise_k {2.5,3} x
  min_threshold {0.15,0.2,0.25} x ramp_fit {0.5,1,1.5} = 54 settings, 20 tuning seeds (100-119),
  confirm 1.5 and the rest at default. Figure: runs/figures/sensitivity_grid_20261102_0122_pareto.png.
- Current default (4 / 2.5 / 0.2 / 1.5) is NOT on the front: false 1.73 / min, small followed 0.96,
  worst-case spike 0.74, TRACK 12.6%.
- Unconstrained front knee: 6-8 / 2.5 / 0.25 / 1.5 (false 0.30, small 0.91-0.92) but worst-case spike
  0.61-0.68 (B's known weakness, F28, remains).
- Interaction: noise_k 3 alone hurts small changes on average (0.78 vs 0.85) - the OAT "free
  improvement" (F33) does not hold in general - but combined with trend_window 6 it removes spike
  failures entirely (worst case 0.00 over 20 seeds).
- Guard rails, motivated by earlier findings (not by this grid): worst-case spike leakage <= 0.33
  (= delay-matched smoothing A_strong@50, F28) and build-up CCC >= 0.95 (tracking, F32).
  16 settings pass the spike rail; with both rails the front is 6/3/0.2/1.5 (false 0.62, small 0.93,
  spikes 0 / worst 0, CCC 0.955, TRACK 4.4%) and 4/3/0.25/1.5 (0.60, 0.87).
- Candidates: ROBUST 6/3/0.2/1.5; KNEE-with-spike-rail 6/3/0.25/1.5 (false 0.30, small 0.86,
  CCC 0.948); KNEE-unconstrained 6/2.5/0.25/1.5; MINIMAL 6/2.5/0.2/1.5 (false 0.95, small 0.97,
  worst spike 0.73). Decision: see F35.

### F35 - B v1 on the untouched test seeds 0-9: fewer false alarms, but the tuning was optimistic - RESULT (2 Nov)
- Candidate tested here = BConfig(trend_window=6.0, noise_k=3.0) ("robust", chosen from F34;
  later renamed B_ROBUST_ALT, secondary - see F36). Tested ONCE on
  test seeds 0-9 with compare_conditions.py. Snapshot: baselines/v3_B_v1_2026-11-02/ (code + results).
- Better than the draft (palette / speed): false alarms 1.8 / 2.3 -> 0.6 / 0.7 per min; time in TRACK
  10% / 15% -> 3.4% / 4.9%; typical spike leakage speed 0.225 -> 0.074 (median 0 / 0); spike failures
  2 of 20 spike events (draft: 6 events with partial or full leakage); exTV 0.61 / 0.66 -> 0.56 / 0.57;
  fluct speed 0.008 -> 0.005. Response unchanged (t_d 1.73 / 1.60 s; confirm untouched).
- Worse than the draft: build-up tracking on speed CCC 0.959 -> 0.937 (per seed 0.914-0.975);
  small_steps CCC 0.856 / 0.874 -> 0.775 / 0.849 (steps followed unchanged 0.90 / 0.93);
  hold bias 0.010 / 0.009 -> 0.014 / 0.012.
- The two guard rails held on the tuning seeds but NOT on the test seeds: worst-case spike 0.72 / 0.74
  (> 0.33 of delay-matched smoothing; seeds 9 and 6) and build-up CCC speed 0.937 (< 0.95).
- Meaning: (1) B v1 shifts the trade-off (much fewer false alarms and stuck-in-TRACK time) rather than
  improving everything; (2) worst cases are rare events: 20 tuning seeds were not enough to estimate
  them; the tuning-set numbers were optimistic (classic tuning/test gap, honest to report);
  (3) the worst-case spike failure is STRUCTURAL (B already in TRACK when the spike arrives) and is not
  removed by parameter tuning alone -> candidate for a design change (B v2), not more tuning.
- Protocol: test seeds 0-9 are now USED (once, for B v1). Any later B change is tuned on seeds 100+
  and tested on a FRESH set (e.g. seeds 1000-1019).

### F36 - FINAL MODEL SELECTION for B, written BEFORE the fresh holdout (2026-11-02 00:37 UTC) - DECIDED
- Decision: B v1 = MINIMAL CHANGE: BConfig(trend_window=6.0); everything else as the draft
  (noise_k 2.5, min_threshold 0.20, ramp_fit 1.5, confirm 1.5, ...).
- Reason: it targets the false-state problem (F26) with ONE interpretable change; the robust candidate's
  extra change (noise_k 3) paid a tracking cost that generalised (build-up CCC speed 0.937 on seeds 0-9)
  while its claimed benefit (no spike failures) did not (worst spike 0.72 / 0.74 on seeds 0-9).
- Robust (trend_window 6 + noise_k 3) is kept ONLY as a secondary, robustness-oriented alternative
  (B_ROBUST_ALT). It will NOT replace B v1, whatever the holdout shows.
- Seed history (to report): tuning 100-119 -> robust chosen -> test 0-9 (F35) -> seeds 0-9 influenced
  this decision, so they are reclassified as DEVELOPMENT/VALIDATION evidence -> final holdout = fresh
  seeds 1000-1049 (50 seeds, never used), run once for draft, B v1, robust alt, A, A_strong@50/@90.
- Known limitation stated in advance: spike failures while B is already in TRACK are structural;
  B v1 is not expected to remove them (tuning: worst palette spike still 0.73).
- After the holdout: NO further B parameter changes; whatever happens is reported.

### F37 - FINAL holdout (seeds 1000-1049, run once): B v1 does what it was chosen for - RESULT (2 Nov)
- Data: baselines/v4_B_v1_final_holdout_2026-11-02/results_holdout_1000-1049.txt (code snapshot alongside).
- Intended effect confirmed (draft -> B v1, valence / arousal): false TRACK entries 1.80 / 1.62 ->
  1.18 / 0.84 per min (-34% / -48%); time in TRACK 10.6% / 10.7% -> 6.8% / 4.5%.
- Preserved: response (t_d 1.73 / 1.60 s, t_r unchanged), build-up tracking (CCC 0.973 / 0.964 ->
  0.974 / 0.961), stability (fluct 0.009 / 0.006 -> 0.009 / 0.004; exTV 0.54 / 0.59 -> 0.57 / 0.56),
  typical spikes (median 0 / 0; mean palette 0.121 -> 0.123, speed 0.157 -> 0.111).
- Costs (small): small valence steps followed 0.907 -> 0.880 and small-steps CCC palette 0.843 -> 0.810
  (speed: followed 0.967 -> 0.987, CCC 0.896 -> 0.890); hold bias unchanged (0.014 -> 0.015).
- Worst-case spike unchanged (max 0.77 / 0.95), exactly as stated in advance in F36 (structural).
- Robust alternative behaved as expected and does NOT replace B v1 (pre-registered): fewer false
  alarms (0.86 / 0.60) and lower mean spikes (0.077 / 0.090) but follows fewer small valence changes
  (0.827, CCC 0.767) and tracks speed build-ups worse (0.954).
- B v1 vs delay-matched smoothing on the holdout: vs A_strong@50 (same t_d): calmer (fluct 0.009 / 0.004
  vs 0.015 / 0.011), finishes changes ~3x sooner (t_s 2.6 / 2.0 vs 7.5 / 6.9 s), much lower typical
  spike leakage (median 0 vs 0.33 / 0.35), better build-up tracking (CCC 0.974 / 0.961 vs 0.953 / 0.952);
  but worse worst-case spikes (0.77 / 0.95 vs 0.33 / 0.35), slightly less accurate held level (bias
  0.015 vs 0.008) and follows small changes less (0.88 / 0.99 vs 1.00). vs A_strong@90 (same t90): about
  2-3x calmer and much better spike rejection, slightly worse tracking (0.974 / 0.961 vs 0.980 / 0.981).
- Thesis sentence: "On a fresh holdout set, the minimal modification (trend window 4 -> 6 s) reduced
  false state transitions by 34-48% and time spent in spurious tracking by 36-58%, while response time,
  build-up tracking and typical transient rejection were preserved; worst-case transient failures while
  already tracking remain a structural limitation."
- B v1 is FROZEN. Next for rigour: per-seed paired statistics / confidence intervals for these differences.

### F38 - Paired statistics on the holdout: what we can claim about B - RESULT (2 Nov)
- Method: stats_holdout.py; 50 holdout seeds as paired observations (same seed = same noise),
  per-seed differences, 10,000-resample bootstrap 95% CIs (percentile), metric set fixed in advance,
  spike failure = leakage > 0.33 (threshold fixed before the holdout). Output and per-seed CSV in
  baselines/v4_B_v1_final_holdout_2026-11-02/.
- B v1 vs B draft - SUPPORTED (CI excludes 0): false alarms -34% valence [-0.98, -0.28 per min],
  -48% arousal [-1.08, -0.48]; time in TRACK -36% [-0.062, -0.016] and -58% [-0.085, -0.041];
  fluctuation speed -26%. Supported cost: small-steps CCC palette -0.033 [-0.056, -0.012] (-4%).
  NOT different (CI includes 0): build-up CCC, hold bias, small changes followed, fluctuation palette,
  spike leakage and spike failure rate (8/50 -> 8/50 palette, 9/50 -> 7/50 speed).
  -> B v1 reduces false state transitions and spurious tracking; small measurable loss on small valence
  steps; spikes unchanged (as stated in advance).
- B v1 vs A_strong@50 (same delay time) - B better: fluctuation -41% / -60%, build-up CCC +0.021 / +0.009,
  mean spike leakage -63% / -68% (median 0 vs always ~1/3), and changes completed ~3x sooner (t_s,
  deterministic). B worse: hold bias +94% / +50%, small valence changes followed 0.88 vs 1.00
  [-0.173, -0.067], small-steps CCC -11% / -3%; spike failures 8/50 and 7/50 seeds where smoothing
  never exceeds ~0.35.
- Caveat for the thesis: 16 metrics x 2 comparisons; the main effects (false alarms, TRACK time,
  B vs smoothing on fluctuation / tracking / typical spikes) are far from 0; the smallest supported
  effect (small-steps CCC palette, B v1 vs draft) is close to the boundary.
- CONDITION B IS FINISHED: design, sensitivity analysis, holdout, statistics. No B v2 unless the
  professor asks; the structural limitation (spike while already in TRACK) is reported as such.

### F39 - EMOPIA 2.2 as it really is (explore_emopia.py) - RESULT (2 Nov)
- Assumption: EMOPIA gives ~1,087 labelled clips with timing, usable for real emotion transitions.
- Evidence: 1,078 labels but 1,071 MIDI (7 removed in 2.2). For 52 clips (4.9%) timestamps.json and
  label.csv disagree on the quadrant (48 x Q4 vs Q3, 4 x Q4 vs Q1: mostly a VALENCE disagreement);
  no raw tagging file exists for them. One annotator per clip (A 30, B 136, C 545, D 360 clips);
  60 songs mix annotators. Clip length 36.7 s mean (15-107). 72 songs change quadrant; 126
  consecutive quadrant changes, only 26 back-to-back (arousal-only 17, valence-only 8, both 1),
  the rest with a gap (median 21 s) whose MIDI is not in the dataset. The tempo column is ~constant
  (120.6-124.1 BPM): it is the transcription's default MIDI tempo, not the music.
- Decision: label.csv is the label (file names, paper, baselines); timestamps.json only for timing;
  the 52 conflicting clips are flagged and kept out of transition sets (1,019 usable). Transitions
  in three tiers: natural back-to-back (26), same-song splice across a gap (100), cross-song
  constructed (as many as needed); results reported per tier. Tempo, if needed, from onsets.
- Thesis: "perceived emotion, one annotator per clip, clip-level quadrant"; label noise is
  concentrated on valence, consistent with valence being the harder dimension for the baselines.

### F40 - EMOPIA source: encoding and music features - DECISION (2 Nov)
- sources/emopia.py, EmopiaSource(playlist): drop-in for ScenarioSource; plays clips in a row.
- True emotion = quadrant centre (+-0.5, +-0.5): OUR encoding (EMOPIA gives only the quadrant);
  level is a parameter, to be checked at 0.3 / 0.7.
- "Part I" input = true emotion at 2 Hz + Gaussian noise sd 0.1, seeded: same as the synthetic
  scenarios so results are comparable; a real classifier replaces it later.
- Onset: note attacks, notes within 30 ms grouped as one attack (chord asynchrony ~30 ms in
  piano playing, Goebl 2001); pulse 1 -> 0 in 0.3 s as in the scenarios.
- Loudness: mean velocity of the notes in the last 1 s, scaled p5 -> 0, p95 -> 1 = 33 -> 101,
  computed on the 230,345 notes of the TRAINING songs (runs/emopia_norm.json).
- Split: EMOPIA's own song-level split (scripts/prepare_split.ipynb) re-implemented with numpy and
  checked identical to the notebook: 323 train / 32 val / 32 test songs.
- Clip length = labelled length (timestamps); MIDI release tails (~4 s) dropped.
- First look (show_emopia.py, natural pair Q4 -> Q1): the LABEL jumps at the boundary, the MUSIC
  (loudness, attack rate) changes more gradually -> an instant step may not be the only fair
  "ideal" target for real music; to discuss when adapting the evaluation.

### F41 - Evaluation E1: A, B v1, A_strong@50 on EMOPIA (simulated Part I) - RESULT (2 Nov)
- Run: evaluate_emopia.py, 1,019 steady clips (~10 h of real piano) + 246 transitions; output in
  runs/emopia_eval_20261102_1935_output.txt, per run in runs/emopia_eval_20261102_1935.csv.
- STEADY (label constant): B v1 is the calmest (palette fluct 0.006 vs A 0.029, -79%; vs A_strong
  0.014, -57%) and follows the REAL MUSIC best (CCC speed 0.80 vs A 0.65 vs A_strong 0.39; density
  0.91 vs 0.89 vs 0.43). Why: A passes Part I's noise into speed, which hides the music; A_strong
  removes the noise by slowing the whole control, so it also slows the music (x11.5 on speed/density).
  B removes the noise in the EMOTION path only, the music term passes untouched.
  -> NEW evidence the synthetic scenarios could not give (they had no music): smoothing cannot
  separate emotion noise from music; B can.
- Costs (same as synthetic, F38): B holds a slightly wrong level (palette bias 0.016 vs 0.005,
  ~3.5% of a quadrant change) and still has false HOLD->TRACK entries: 1.30 (V) / 1.35 (A) per min,
  TRACK 8.5-8.7% of the time = about one false "change" per 45 s per dimension.
- TRANSITIONS: every condition follows every change (follow5 = 1.0). B waits by design: t50 1.7 s
  (V) / 1.6 s (A) vs A 0.27 / 0.13 s; IAE10 worse than A, better than A_strong in all 6 cells.
  A_strong's arousal t50 grows from natural 1.62 s to cross-song 2.28 s: across songs the MUSIC also
  jumps and A_strong lags it too (same story as STEADY).
- The three transition sets give the same picture for A and B -> constructed (cross-song)
  transitions do not distort the comparison.
- Limits: emotion input still simulated (labels + Gaussian noise), so the emotion-path numbers mostly
  confirm the synthetic ones; the instant label step is the target (F40); one seed per run;
  A_strong@50 is the strongest smoothing (x6.3 / x11.5) - A_strong@90 (x2.6 / x4.1) would hurt the
  music less and should be added before claiming the music result in general.

### F42 - E1 completed: lighter smoothing (A_strong@90) and the +-0.5 encoding check - RESULT (2 Nov)
- Runs: evaluate_emopia.py at level 0.5 / 0.3 / 0.7 (runs/emopia_eval_L*_20261102_194*.csv),
  4 conditions, parallel (21 workers, ~1 min each).
- Reproducibility: the new level-0.5 run and the first run (F41) agree on all 33,315 shared
  values (A, B v1, A_strong@50), exactly.
- B v1 vs A_strong@90 (x2.6 / x4.1, matched to B's time to 90%): B calmer (palette fluct 0.006 vs
  0.019, CI [-0.014, -0.013]) and follows the music better (CCC speed 0.80 vs 0.57, density 0.91 vs
  0.68); A_strong@90 reacts faster to real changes (t50 0.7 s vs 1.7 s; IAE10 lower in all 6
  transition cells) and has less hold bias.
- Overall picture (Pareto-like): smoothing trades jitter against reaction AND music together.
  Light smoothing (@90) is faster than B but 3x more jittery and less musical; heavy smoothing (@50)
  is as slow as B, still 2x more jittery, and loses the music (CCC ~0.4); being as calm as B would
  need even heavier smoothing. B reaches a point smoothing cannot: calm AND musical, at the cost of
  ~1.5 s delay on real emotion changes, a small hold bias and ~1.3 false changes/min.
- Encoding check: 36/36 paired verdicts (B vs A, @50, @90 x 12 metrics) are identical at levels
  0.3, 0.5 and 0.7. Steady metrics do not change with the level; t50 does not change; IAE10 grows
  with the step size for every condition, ranking unchanged. -> the +-0.5 choice does not drive
  any conclusion (answers "why these numbers" for the encoding).
- E1 (simulated Part I on EMOPIA) is FINISHED. Remaining limit: emotion input is still simulated.

### F43 - What B leaves to a planner: no saturation, but a frozen emotion layer - EVIDENCE (3 Nov)
- Check before designing C (102 EMOPIA clips, every 10th clean clip, level 0.5, from 5 s, seed 0):
  A and B v1 NEVER saturate (0.00% of frames with any control <= 0.05 or >= 0.95; only density is
  >= 0.85 in 3-4% of frames). Within a clip, B's emotion-driven controls are frozen: median range
  palette 0.001, deformation 0.020 (A: 0.146 / 0.152, i.e. noise); only the music-driven controls
  move (density 0.23, turbulence 0.29, speed 0.12).
- Consequence for C: "headroom / saturation avoidance" has nothing to fix with the current mapping
  (keep it as a constraint, not a headline goal). The real gap is DEVELOPMENT during a stable
  emotion: with B the colour and shape character do not change for a whole clip (~37 s; minutes in a
  real performance). This is where goals, memory and a critic have decisions to make.
- CORRECTION (5 Nov): the 0.001 palette range above was an artefact of noise seed 0 for EVERY clip
  (identical noise -> no false alarm after 5 s). With one seed per clip (as in all evaluations):
  median palette range 0.038, the palette moves in 61% of clips, caused by B's false alarms (TRACK
  7.4% of the time). Correct wording: with B, the emotion-driven controls change during stable
  emotion only through ERRORS (false alarms), never through deliberate development. "Range" cannot
  separate the two -> development is measured by C's own offsets (deliberate) and by diversity
  (Vendi score), which the critic never computes. Saturation result (0%) unchanged.

### F44 - C-1: online beat prediction from past attacks only - RESULT (3 Nov)
- controllers/agentic/beat.py. AttackDetector recovers attack times from the onset envelope
  (t_attack = t - (1 - onset) * 0.3; the envelope only rises at an attack), so C works with any
  source without changing PerformanceFrame. BeatTracker = CAUSAL adaptation of Dixon &
  Cambouropoulos (ECAI 2000, offline): IOIs of all attack pairs in the last window, clusters 25 ms
  wide (+ merge pass), score = size + bonus of clusters at 2x/3x/4x and 1/2,1/3,1/4 (weights 3/2/1,
  ENGINEERING), period 0.3-1.0 s; phase = beat grid with most attacks within +-70 ms, refined by a
  least-squares line through the matched attacks; confidence = share of grid points with an attack.
- Synthetic 60-180 BPM: next beat within 70 ms of a beat or half-beat 92-100%. Known limit: it can
  lock on half / double the beat (metrical level) - harmless for C (both grids fall on notes).
- EMOPIA (checks/check_beat.py, 102 clips, 6,196 predictions, window 6 s): attack detection 100%
  within one frame; next beat hits a real attack 71.9% vs chance 49.5% (random moment in the same
  interval); confidence is meaningful: 0.8-1.0 -> 85.5% vs 57.3%; 0-0.4 -> 28.7% vs 18.2%.
  Tempo median 125 BPM (5-95%: 80-186). Chance is high because piano is dense (~5 attacks/s).

### F45 - C-2: C-null reproduces B exactly - RESULT (4 Nov)
- controllers/agentic/agent.py: CreativeAgentController reuses B's _Dimension perception (same code,
  same B v1 numbers; B itself untouched), A's mapping, and adds offsets on top. With every ability
  off (C_NULL) the biggest difference from B v1 in any control, any frame, is exactly 0.0, and HOLD /
  TRACK modes are identical (checks/check_c_null.py: 8 scenarios x 3 seeds + 21 EMOPIA clips + 10
  transitions = 55 runs). -> Any later difference C vs B comes from the agent layer only.
- Every ability is a switch in AgentConfig (beat_timing, planning, ...) -> each ablation = one switch.

### F46 - C-3: beat timing of accepted changes - RESULT (4-5 Nov)
- Ability: when B starts a change (HOLD -> TRACK), C keeps the old value until the next predicted
  beat if the beat is trusted (confidence >= 0.6) and comes within 0.6 s; otherwise at once.
- First attempt (tracker window 6 s, confidence over the whole window): transition starts on a note
  NOT above chance. Diagnosis (training songs, confident predictions, hit rate on a real attack):
  before the boundary 77-86%; 0-1 s after 44-54%; 1-3 s after 57-81%; 3-6 s after 75-85%. The
  predictor gets lost exactly when the music changes, and B starts its changes ~1.5 s after the
  boundary. Real property (emotion changes come with musical changes), worsened by spliced clips.
- Fix, chosen on TRAINING songs only: window 3 s + confidence from the last 2 s (drops as soon as
  the old grid stops fitting the newest notes). Starts on a note (dev): 6s/whole 63% -> 3s/whole
  66%, 6s/last2s 66%, 3s/last2s 71% (chosen), 4s/last2s 70%.
- Result (checks/check_beat_timing.py, reference run, 246 transitions + 204 steady clips, same music
  and noise for B and C): change starts on a note B 55.0% / 52.1% (V / A, chance 47-52%) ->
  C-beat 65.6% / 64.9%; paired +10.7% [+2.3, +19.1] and +12.6% [+5.4, +19.8]. Val/test songs only
  (never used for choosing): 45.5% -> 55.8% (chance ~50%). Cost: start delayed by mean 197 / 168 ms
  (max 600 / 533 ms), t50 +0.19 s (palette) / +0.16 s (speed), IAE10 +0.008 / +0.005. Calm, music
  following and false-alarm rates identical to B. False-alarm starts are timed too (67% vs 52%).
- Interpretation: real but modest gain (from chance level to about two thirds), for ~0.2 s.
  Limit: "on a note" is a weak criterion with dense piano; stricter version later = salient attacks
  (louder / longer / lower, as Dixon & Cambouropoulos). Kept in C v1, with its own ablation.
- Reproducibility note: load_clips now sorts file names case-insensitively (Windows and Linux had
  different orders -> different seeds per pair). Results are now identical on every OS; the Windows
  numbers above are unchanged by the fix.

### F47 - C-4 decoder: emotion read back from the visuals, and the emotion-neutral space - RESULT (5 Nov)
- controllers/agentic/decoder.py. A's mapping is MEASURED (probed) from ReactiveController, not
  retyped: rows palette, deformation, speed, density, turbulence; valence column (0.45, -0.30, 0, 0, 0),
  arousal column (0, 0.15, 0.30, 0.15, 0.10); music: loudness (0, 0, 0.30, 0.60, 0) per unit of
  (loudness - 0.5), onset (0, 0, 0, 0, 0.35). Decoder = least-squares inverse (pinv); round trip on
  10,000 random points: error 7.8e-16 (exact).
- 5 controls, 2 emotion numbers -> 3-dimensional space of control changes with EXACTLY zero decoded
  change (null space of M^T). Directions SOLVED for chosen control sets (not guessed), named after:
  motion_trade = speed +0.5, density -1 (faster but sparser); texture_motion = turbulence +1,
  speed -0.333 (rougher but slower); colour_form = palette +0.667, deformation +1, density -1. They
  span all 3 neutral dimensions. Pure directions (for BUILD / RELEASE) = the columns of M.
- Limit to state: "neutral" = neutral FOR OUR MAPPING (operational definition); perceptual
  neutrality is for the human study and C-neural.
- Emotion rule (adopted after review, with two corrections): keep B's signs AND stay within a radius of B's
  emotion; neutral moves radius 0.05, BUILD / RELEASE 0.20 (ENGINEERING, sensitivity later).
- Readability baseline of the OUTPUT (after the smoother, 51 clips, from 5 s): A distance to the
  true emotion median 0.099 (95%: 0.223), same quadrant 99.9%, readable at r = 0.25 97.1%;
  B v1 0.068 (0.189), 100.0%, 98.3%. Not 0 even for B: B's hold bias + smoother lag of the fast
  music (mostly turbulence vs onset pulses). Same for every condition -> fair guard-rail baseline.
  Thesis wording: readability is a CONSTRAINT C must preserve, not evidence that C is better.

### F48 - C-4 world model and critic - RESULT (5 Nov)
- plan.py: a plan = offsets from begin to end along a smoothstep S-curve (zero speed at both ends,
  top speed 1.5x average), then held. world_model.py: hand-built from what is known exactly: A's
  mapping(shown emotion, music = last second's average) + plan offsets -> the shared smoother
  (same glide times), 5 s ahead in 0.1 s steps; emotion and music assumed persistent.
- checks/check_world_model.py: vs the real loop the world model is exact with 1/30 s steps
  (1.1e-16) and off by 0.0013 with 0.1 s steps. A neutral move can still shift the decoded emotion
  WHILE it moves when its controls glide at different speeds (colour_form: up to 0.0084, back to
  exact at the end; motion_trade: 0) -> the critic checks the whole path, not only the end.
  Prediction error on real music (B v1, 78 predictions): palette / deformation 0.001-0.004 after
  1-5 s; speed 0.024-0.031, density 0.046-0.062, turbulence 0.050-0.058 (the unpredicted notes)
  -> limits 0.05 / 0.95 (margin = that wobble). Baseline of the "plan prediction error" metric.
- critic.py judges PREDICTIONS, never intentions, by comparing three predictions from the same
  moment: baseline (offsets 0 = B's look), hold (offsets kept), plan. Hard rules: own move vs hold
  <= 0.05 (neutral goals) / 0.20 (BUILD, RELEASE); total vs baseline <= 0.20 (no step-by-step drift);
  signs kept; limits 0.05-0.95 beyond the baseline; offset speed <= 0.10/s; TRANSITION exempt from
  emotion and speed rules. Soft score = 1.0 goal + 0.3 beat + 0.5 balance - 0.2 effort - 0.5
  reversal (ENGINEERING weights). checks/check_critic.py: every rule passes / rejects as intended
  (incl. a 2nd BUILD +0.15 on top of the first rejected: total 0.30 > 0.20); balance and beat change
  the ranking as intended.

### F49 - C-4 integrated: what running everything together taught, first numbers - RESULT (5 Nov)
- planner.py: goal manager rules (TRANSITION, HOLD 4 s, BUILD / RELEASE when the 4-s loudness slope
  is beyond +-0.045/s = 80th percentile of |slope| on TRAINING songs, else DEVELOP / CONTRAST
  alternating); candidates per goal (DEVELOP: 3 neutral directions x 2 signs x 0.06 / 0.12;
  CONTRAST: undo or mirror the last move; BUILD: arousal +0.08 / +0.15; RELEASE: remove 50% / 100%);
  moves 4 s, start now or on the next trusted beat; offsets never beyond +-0.20; dwell 3 s.
- Three design changes found only when everything ran (each worth one sentence in the thesis):
  (a) "changing" = only the START of a change: with "B is in TRACK", the agent froze for 17 s on
      the first test clip (a long false alarm);
  (b) commitment: the first version compared plans across goals every second and dropped a
      CONTRAST after 1 s; now an intention (move + 3 s dwell) is kept unless it becomes unsafe or
      the music asks (BUILD / RELEASE) for a plan better by >= 0.15;
  (c) TRANSITION keeps the emotion-neutral part of the offsets (o - M D o) and removes only the
      part the decoder sees: 84 transitions in 51 clips, mostly B's false alarms, were wiping the
      development each time; neutral offsets do not change the decoded emotion anyway.
- First numbers (checks/check_plan.py, reference run, identical to the test copy; 51 steady
  clips, median, 5 s to end - 0.5 s): diversity
  (Vendi, 5 controls every 0.5 s, sigma 0.05) B 9.18 -> C-plan 15.93 (+74%); readable 99.4% ->
  99.0%; music correlation of the fast parts (speed / density) 0.644 / 0.652 -> 0.644 / 0.653;
  palette jitter 0.0010 -> 0.0010; C offsets mean size 0.069, path 1.22 per minute; 10.6 plans
  adopted per minute (DEVELOP 102, TRANSITION 84, CONTRAST 79, BUILD 42, RELEASE 39; switches:
  music asks 40, unsafe 5; no valid plan 9). Preview only: full evaluation with CIs next.

### F50 - Evaluation E3 (C-4) - PRE-REGISTRATION, written before the full run (5 Nov)
- Script: evaluate_c.py. Same input as E1: simulated Part I (2 Hz, sd 0.1), all 1,019 clean steady
  clips (seeds 2000+) and the 246 transitions (seeds 3000+); every condition sees the same input.
- Conditions: B v1, C-beat (C-3), C-plan (C-4), and two ablations of C-plan: C-no-critic (random
  choice among the same candidates, no safety rules; seeded) and C-naive-wm (world model assumes the
  visuals jump to the target, no glide).
- H1 (primary) development: diversity (Vendi, sigma 0.05, 5 controls every 0.5 s) C-plan > C-beat.
- H2 guard rails, NON-INFERIORITY C-plan vs B v1 (lower end of the 95% CI of C - B above -margin):
  readable (steady) 1.0 pp; music r speed / density 0.02 each; palette jitter +0.001 (upper end);
  readable after a transition (4-10 s after the boundary) 2.0 pp.
- H3 critic matters: C-no-critic worse than C-plan on the guard rails.
- H4 world model matters: C-naive-wm has a larger world-model error than C-plan.
- Reported, not tested: t50 / IAE10 (beat-timing cost, F46), control effort (total variation per
  minute), plans / switches / unsafe / no-valid per minute, plan starts on a note vs chance.
- Adjustments made after the --quick check (21 clips + 20 transitions) and BEFORE the full run:
  (1) readable-after window moved from 2-10 s to 4-10 s: from 2 s it mixed in the known delay of
  beat timing (C-beat alone lost 1.4 pp there; from 4 s every condition has finished its change:
  B 99.1%, C-beat 99.2%, C-plan 99.1%). (2) H4 kept but flagged in advance as probably small: the
  hand-built world model is linear and its glides settle within ~1 s, so its dynamics rarely change a
  decision (C-naive-wm behaved identically to C-plan on the quick run). (3) Quick-run hint, to be
  confirmed: random choice (C-no-critic) gave similar diversity and readability, because the planner
  already proposes only bounded, emotion-neutral candidates ("safe by construction").

### F51 - Evaluation E3 (C-4) - RESULT (5 Nov)
- Run: python evaluate_c.py (reference run, 319 s), runs/c4_eval_20261105_1908.csv. 1,019 steady
  clips + 246 transitions, 5 conditions, paired bootstrap (10,000 resamples). Margins as in F50.
- Steady clips, means (B v1 / C-beat / C-plan / C-no-critic / C-naive-wm):
  diversity (Vendi) 9.92 / 9.86 / 17.69 / 18.65 / 17.69; readable 98.59% / 98.60% / 96.11% /
  96.98% / 96.10%; music r (fast parts) speed ~0.636 and density ~0.656 in every condition;
  palette jitter ~0.0009 in every condition; control effort 50.3-50.8 per minute.
  C-plan offsets: mean size 0.070, path 1.16 per minute.
- Agent (C-plan / C-no-critic): 10.8 / 10.6 plans adopted per minute; switches 1.16 / 0.36 per
  minute; unsafe 0.14 and "no valid plan" 0.28 per minute (C-plan); plans starting on a note
  71.7% / 61.6% (chance 49.9% / 51.1%). World-model error 0.027 / 0.030 / 0.033 at +1 / 3 / 5 s.
- Transitions: t50 palette B 1.73 s, every C variant ~1.9 s (beat-timing cost, as in F46);
  readable 4-10 s after the boundary ~98.7% in every condition.
- H1 SUPPORTED: Vendi C-plan - C-beat +7.83 [+7.57, +8.10] (+79%).
- H2 PARTLY: non-inferior for music r speed (-0.0009) and density (-0.0007), palette jitter, and
  readable after a transition (-0.0001). NOT shown for readable (steady): -2.49 pp
  [-2.92, -2.07], the whole CI beyond the 1 pp margin -> C-plan buys its diversity partly with
  readability. To be reported as such; the cause is diagnosed below (F52) before any change.
- H3 NOT SUPPORTED (opposite direction on two measures): C-no-critic - C-plan Vendi +0.95
  [+0.74, +1.16], readable +0.87 pp [+0.44, +1.31], jitter +0.0001. Random choice among the
  planner's candidates is not worse on the guard rails. This confirms the quick-run hint (F50 (3)):
  the candidates are bounded and mostly emotion-neutral, so they are "safe by construction"; the
  critic's measurable contribution in C-4 is timing (starts on a note +10 pp) and acting on
  safety re-checks (switches). Thesis consequence: the critic's value has to be shown where
  proposals are NOT safe by construction (C-multi specialists proposing freely, C-neural with a
  learned world model) - an option to plan for in E4/E5.
- H4 NULL, as flagged in advance (F50 (2)): C-naive-wm identical to C-plan on every measure; the
  hand-built world model's glides settle within ~1 s and never change a decision. To be reported
  as a limitation of the hand-built model, and the motivation for C-neural.
- Where the readability loss is (from the CSV, C-plan - B per clip): every quadrant loses
  (Q1 -1.8, Q2 -2.6, Q3 -3.3, Q4 -2.5 pp), but the loss is concentrated: the worst 10% of clips
  carry 76% of it (single clips lose 40-65 pp), most clips lose nothing. Not a small uniform
  shift -> something that persists for long stretches in some clips.

### F52 - Why C-plan loses readability: diagnosis on TRAINING songs only (5 Nov)
- Done on the test copy (same code and seeds as the reference run), no change to the reference code.
- Worst clips (diagnostic only): every frame lost is lost on the RADIUS (never on a sign), while an
  arousal offset of +0.10-0.15 (decoded) is held. The plan in force at that moment is mostly
  DEVELOP / CONTRAST: a BUILD's arousal stays in the offsets after the BUILD has finished, because
  only a RELEASE (music falling) removes it -> intensity "gets stuck" for long stretches.
- Why +0.15 is too much: B's own decoded emotion is already away from the true one (distance on
  827 training clips: median 0.073, p90 0.150, p95 0.181, p99 0.276). The readability radius is
  0.25, so B leaves only ~0.10 (p90) of room; the critic allowed 0.20 (radius_intensity) and its
  goal score always prefers the larger BUILD step (+0.15). The budget was set relative to B's
  look, not to the readability radius.
- Counterfactuals, 827 training clips (readable vs B, pp / Vendi; B 98.69% / 9.78):
    C-plan as built                                  -2.55 / 17.28   (matches E3's -2.49)
    no BUILD / RELEASE (trend threshold off)         +0.01 / 18.55
    + "resolve": intensity removed once the music stops rising (new goal RESOLVE = remove only
      the emotion-visible part of the offsets, keep the development)        -1.33 / 16.26
    smaller intensity budget 0.10 (= 0.25 - p90 of B's error; BUILD steps 0.05 / 0.10,
      desired arousal 0.10, radius_intensity 0.10)                          -0.55 / 16.71
    resolve + budget 0.10                                                    -0.30 / 15.67
- Conclusions: (1) the whole loss comes from BUILD / RELEASE; neutral development costs no
  readability at all and gives MORE diversity without them. (2) It is a budget problem, not a
  perception or decoder problem: the intensity budget has to be derived from the readability radius
  minus B's own error. (3) Any fix is chosen on training songs; its confirmation must be reported on
  val + test songs only (held-out), with the pre-registered margins of F50. E3 (F51) stays reported
  as run.

### F53 - C-4.1 (two layers) and Evaluation E3b - PRE-REGISTRATION, written before the held-out run (5 Nov)
- Fix chosen on training songs (F52): option "budget 0.10 + resolve", conceptualised as TWO LAYERS:
  NEUTRAL CREATIVE layer (DEVELOP / CONTRAST, composition, emotion-neutral, may stay) + TEMPORARY
  INTENSITY layer (BUILD, a transient music-conditioned modulation that must disappear with its
  musical cause). The decoder separates the layers exactly (neutral = o - M D o, intensity = M D o),
  so no extra bookkeeping. New goal RESOLVE: music neither rising nor falling and an intensity layer
  left (decoded size > 0.02) -> only the intensity layer goes back to 0 in 4 s (on the beat if
  trusted). Intensity budget 0.10 = readability radius 0.25 - p90 of B's own error (0.15, training
  songs): BUILD steps 0.05 / 0.10, radius_intensity 0.10, desired_arousal 0.10. Config C_LAYERS;
  C_PLAN unchanged (E3 reproducible: check_c_null and check_plan identical after the change).
- Training songs (827 clips, test copy): readable vs B -0.30 pp, Vendi 15.7 (C-plan: -2.55 pp,
  17.3). The clean implementation gives the same numbers as the prototype used in F52.
- E3b, script evaluate_c_heldout.py: HELD-OUT songs only = EMOPIA's official val + test songs
  (64 songs): 192 steady clips + 40 transitions (34 same-song, 3 natural, 3 cross-song; few, so
  readable-after will have a wide CI). Same seeds as E3 -> B v1 / C-beat / C-plan must reproduce
  E3's rows (checked by the script, --e3). Run ONCE.
- Conditions: B v1, C-beat, C-plan (C-4 as in E3), C-layers (C-4.1).
- H2b (primary) non-inferiority C-layers vs B v1, same margins as E3: readable (steady) 1.0 pp;
  music r speed / density 0.02; palette jitter +0.001; readable after a transition 2.0 pp.
- H1b diversity (Vendi) C-layers > C-beat.
- Reported, not tested: C-layers - C-plan (readable, Vendi, intensity time), BUILD and RESOLVE
  plans per minute, starts on a note, t50 / IAE10.
- Expected cost, said in advance: less diversity than C-plan (training: -1.6 Vendi), because the
  intensity layer no longer accumulates and RESOLVE moves replace some DEVELOP / CONTRAST moves.
- Whatever the outcome, it is reported as run; no further change is chosen on held-out songs.
- AMENDMENT to F53, made before any held-out run (5 Nov, evening): RELEASE made SYMMETRIC to BUILD.
  Reason (conceptual): in the version above RELEASE still removed 50% / 100% of ALL offsets, so it
  also reduced the neutral creative layer - inconsistent with the two-layer idea. Now, with
  `layered` on: BUILD = intensity layer + 0.05 / 0.10 (music rising), RELEASE = intensity layer
  - 0.05 / 0.10 (music falling: temporarily calmer, along the same pure arousal direction), RESOLVE
  = intensity layer back to 0 whatever its sign (energy trend ended). DEVELOP / CONTRAST = "what
  composition am I building?"; BUILD / RELEASE = "what is the music's energy doing now?"; RESOLVE =
  "that trend ended". The neutral layer is never touched by BUILD, RELEASE or RESOLVE. C-plan
  (E3) unchanged: its RELEASE still removes a share of all offsets.
- Training songs (827 clips, test copy, same seeds; E3's rows reproduced, max difference 8e-14):
    C-plan (E3)                       readable vs B -2.55 pp   Vendi 17.28   intensity time 28%
    layers, old RELEASE (above)       -0.30 pp                 15.67         16%
    layers, SYMMETRIC RELEASE (C-4.1) -0.60 pp [-0.72, -0.49]  15.15         23% (up 16%, down 13%)
  The symmetric version costs 0.3 pp readability and 0.5 Vendi more: falling music now creates a
  calm push instead of removing offsets, so an intensity layer is present more often. Still
  non-inferior on training (whole CI above -1 pp). Accepted for conceptual consistency, and because
  the intensity is now balanced (mean decoded arousal offset +0.003 instead of +0.016).
- New REPORTED metric, added before the held-out run: energy_r = correlation between the signed
  intensity layer and the loudness slope (4 s window) 4 s earlier = does BUILD / RELEASE follow the
  music's energy? Exploratory on 200 training clips (lags 0 / 2 / 4 / 6 s): ~0 at 0-2 s, highest at
  4 s (+0.14), i.e. the intensity layer follows the energy trend only weakly and with ~4 s delay
  (4 s trend window + 4 s move). Limitation to report; a target for later (faster moves, a
  predicted trend, C-neural). Not tested in E3b.
- E3b otherwise as pre-registered above (conditions, H2b, H1b, margins, run once).

### F54 - Evaluation E3b (C-4.1 on HELD-OUT songs) - RESULT (5 Nov)
- Reference run, once: python evaluate_c_heldout.py --e3 ... (57 s), runs/c4b_heldout_20261105_2046.csv.
  192 steady clips + 40 transitions from EMOPIA's val + test songs (64 songs), never used to choose
  anything. Consistency with E3: 2,424 values of B v1 / C-beat / C-plan compared, difference 0.0.
  The test copy reproduces every printed number (C-layers included).
- Steady means (B v1 / C-beat / C-plan / C-layers): Vendi 10.52 / 10.45 / 19.46 / 16.79;
  readable 98.18% / 98.20% / 95.96% / 97.66%; music r speed ~0.637 and density ~0.659 in every
  condition; palette jitter 0.0010 in every condition; effort 49.5-49.6 per minute; intensity layer
  present 26% (C-plan) -> 21% (C-layers) of the time.
- Agent (C-plan / C-layers): 10.8 / 10.7 plans per minute; BUILD 1.22 / 1.19, RELEASE 1.35 / 1.14,
  RESOLVE 0 / 0.96 per minute; switches 1.26 / 1.02; no valid plan 0.22 / 0.16 per minute; plans
  starting on a note 68.5% / 69.3% (chance 48.7% / 48.8%); energy coupling r 0.133 / 0.175.
- Transitions: t50 palette B 1.73 s, every C 1.77 s; readable 4-10 s after ~98.1% everywhere.
- H2b SUPPORTED (all guard rails non-inferior): readable -0.53 pp [-0.75, -0.35] (margin 1 pp);
  music r speed -0.0000 [-0.0019, +0.0021], density -0.0005 [-0.0011, +0.0001] (margin 0.02);
  jitter -0.0000 (margin 0.001); readable after a transition -0.04 pp [-0.15, +0.04] (margin 2 pp).
- H1b SUPPORTED: Vendi C-layers - C-beat +6.34 [+5.84, +6.86] (+61%).
- What the fix changed (C-layers - C-plan): readable +1.70 pp [+0.87, +2.62]; Vendi -2.67
  [-3.15, -2.18] -> C-layers keeps 70% of C-plan's diversity gain over C-beat; intensity time -5.0 pp;
  energy coupling +0.048 [+0.003, +0.097].
- E3's problem is present on these songs too (C-plan - B readable -2.22 pp [-3.21, -1.35]), and the
  fix removes most of it on songs it was not chosen on. Training (test copy) and held-out agree:
  -0.60 pp / Vendi 15.15 vs -0.53 pp / 16.79.
- Conclusion: C-4.1 is the planning agent to build on (C v1 candidate before memory). Claims it
  supports: develops the visuals (+61% diversity), keeps readability within the 1 pp margin, music
  following and calm unchanged, its changes start on notes (69% vs 49% chance). Limitations to
  report: the intensity layer follows the music's energy only weakly and late (r ~0.18 at 4 s lag);
  the critic's safety value is not shown in C-4 (E3 H3: candidates safe by construction); the
  hand-built world model's ablation is null (E3 H4).
- Training split on the reference machine (runs/c4b_train_20261105_2056.csv; E3 rows reproduced
  exactly, 10,425 values): C-layers readable -0.60 pp [-0.72, -0.49], Vendi +5.43 over C-beat
  (15.15 vs 9.72), intensity time 23%, energy coupling 0.087 (C-plan) -> 0.163 (C-layers),
  +0.081 [+0.058, +0.105]. Use these as the TRAINING row of the thesis table (held-out row above).
  The symmetric RELEASE is supported by the data, not only by the concept: energy coupling about
  doubles on training songs and rises on held-out songs (0.133 -> 0.175).
- Reproducibility note: the test copy (Linux) matches the reference run (Windows) on every row
  except ONE training clip of C-layers (Q3_-vAz_HTFEXs_0): two mirror-image DEVELOP moves get
  EXACTLY the same score (e.g. speed +0.06 / density -0.12 vs its opposite) and the tie is broken by
  last-bit floating-point differences between the two machines; the clip then evolves differently.
  Means change in the 4th decimal; no conclusion changes. The reference machine is the source of
  truth. To fix in C-5 (which is re-evaluated anyway): explicit tie-break (scores rounded to 1e-9,
  then the first candidate in the fixed candidate order wins), so ties no longer depend on the machine.

### F55 - C-5 episodic memory (RETURN + IDENTITY) and Evaluation E4 - PRE-REGISTRATION (6 Nov)
- What C-4 lacked: only working memory (last move, idle time per direction). On 120 training
  playlists A1 -> B -> A2, C-layers' composition in A2 is FARTHER from A1 than B's is (same emotion
  0.072, different emotions 0.060): the agent's composition carries no emotional identity.
- Design (code: controllers/agentic/memory.py; planner RETURN; critic identity term):
  SECTION = stretch with one quadrant as B accepts it (|v|, |a| >= 0.10; near 0 = unknown); < 10 s =
  false alarm, not stored. MOTIF = the neutral-layer composition on screen the longest in a section
  (1 Hz samples after the first 4 s; same look = within 0.02). The intensity layer is never stored.
  RETURN (recall): a quadrant with a stored motif comes back -> after the 4-s settle the first move
  brings the neutral layer to the motif (intensity untouched, at most 0.09 per s, once per section,
  skipped if already within 0.03). IDENTITY (contrast): critic bonus for DEVELOP / CONTRAST plans
  whose composition is far from the other emotions' motifs (weight 0.5, full at distance 0.15).
  Tie-break: a candidate must beat the best by > 1e-9 (machine-independent ties, F54); only in the
  new config C_MEMORY, so C-plan / C-layers stay exactly reproducible.
- Options compared on the training prototype (same emotion / different emotions / Vendi):
  C-layers 0.073 / 0.056 / 49.9; RETURN only 0.054 / 0.056 / 49.7; RETURN + IDENTITY 0.065 / 0.096 /
  57.1. Adopted: RETURN + IDENTITY (C-5 v1), frozen as the experiment.
- Kept in reserve, NOT built: "motif confidence" (do not RETURN to a weak motif, e.g. one on screen for
  a small share of its section) = first robustness improvement if E4 shows bad recalls; the motif's
  share is reported as a diagnostic. Not built either: several motifs per emotion, memory decay,
  weighting, reflection (needs a world model that can be wrong: C-neural).
- Checks (test copy): with ONE emotion, C-memory takes exactly the same decisions as C-layers (34/34
  training clips + the diary clip) -> on steady clips its guard rails are those confirmed in E3b.
  Existing checks unchanged (check_critic only prints the new identity part, 0.00).
- E4 (evaluate_c_memory.py): 120 constructed playlists A1 -> B -> A2 per split (3 clean clips from 3
  different songs, 10 per ordered quadrant pair, seeds 4000+) + EMOPIA's natural runs where a quadrant
  returns (19 training, 4 held-out; reported only). Conditions: B v1, C-layers, C-memory, ablations
  C-return-only, C-identity-only, C-reset (every new emotion back to a blank composition).
  Metrics: sections = true-quadrant stretches, from 6 s after their start; recall = mean distance of
  the composition (section mean of the neutral layer) between sections of the SAME emotion; distinct
  = the same between DIFFERENT emotions; identity = distinct - recall; the same on the 5 controls sent;
  guard rails as in E3 (readable in the section windows, readable 4-10 s after each change, music r,
  jitter); Vendi; RETURNs; motif share.
- H5 (primary): identity C-memory > C-layers on held-out A-B-A (lower end of the 95% CI > 0).
- H6: non-inferiority C-memory vs B v1 on held-out A-B-A: readable 1 pp, readable after 2 pp, music r
  speed / density 0.02, jitter +0.001.
- Reported: recall / distinct separately, visual-level versions, Vendi, ablations, RETURNs, motif share,
  natural runs.
- Training results (test copy, full set; the reference-machine training run comes first):
  A-B-A 120 (recall / distinct / identity / Vendi / readable):
    B v1 0 / 0 / 0 / 28.6 / 98.73%;  C-layers 0.072 / 0.060 / -0.012 / 49.9 / 98.24%;
    C-memory 0.065 / 0.106 / +0.040 / 57.1 / 98.40%;  return-only 0.054 / 0.065 / +0.011;
    identity-only 0.156 / 0.109 / -0.046;  reset 0.072 / 0.070 / -0.002.
  H5 +0.053 [+0.042, +0.064]; same emotion closer than different ones in 78% of the playlists
  (C-layers 36%); H6 all non-inferior (readable -0.33 pp [-0.51, -0.18]). Natural runs (19): identity
  C-layers -0.013 -> C-memory +0.045 (79% vs 26% of the runs). Visual level: distinct +0.005 [+0.003,
  +0.008] on top of B's emotion mapping (0.66): the agent's identity is compositional and secondary.
  Ablations: neither mechanism alone works (RETURN only +0.011, IDENTITY only -0.046: without recall it
  pushes every section away from everything); together +0.040. Motif share median 53% (min 26%).
  A 12-playlist quick run gave H5 -0.002 [-0.044, +0.045]: too few playlists; only the full sets count.
- Held-out: 120 A-B-A from val + test songs + 4 natural runs. Run ONCE, after the training run.

### F56 - Evaluation E4 (C-5 memory) on HELD-OUT songs - RESULT (6 Nov)
- Reference run, once: python evaluate_c_memory.py --split heldout (210 s),
  runs/c5_heldout_20261106_1537.csv. 120 A1 -> B -> A2 playlists from val + test songs + 4 natural
  runs. Training split first (runs/c5_train_20261106_1522.csv): identical to the test copy, every digit.
- A-B-A means (recall / distinct / identity / Vendi / readable):
    B v1 0 / 0 / 0 / 29.1 / 98.17%;  C-layers 0.073 / 0.066 / -0.007 / 51.0 / 97.71%;
    C-memory 0.068 / 0.121 / +0.053 / 58.5 / 97.89%;  return-only 0.053 / 0.070 / +0.017;
    identity-only 0.155 / 0.122 / -0.034;  reset 0.074 / 0.077 / +0.003.
  Same emotion closer than different emotions: C-memory 79% of the playlists, C-layers 40%.
  RETURNs 0.97 per playlist; motif share 55% (diagnostic).
- H5 SUPPORTED: identity C-memory - C-layers +0.060 [+0.047, +0.074] (training +0.053).
- H6 SUPPORTED (all non-inferior vs B v1): readable -0.28 pp [-0.40, -0.17]; readable after
  -0.06 pp [-0.11, -0.01]; music r speed -0.0013 [-0.0052, +0.0021], density -0.0008 [-0.0021,
  +0.0004]; jitter +0.0000.
- Reported (C-memory - C-layers): recall -0.006 [-0.016, +0.004] (not significant); distinct +0.055
  [+0.046, +0.064]; visual level recall -0.009 [-0.019, +0.000], distinct +0.009 [+0.005, +0.012]
  (small next to B's emotion mapping, 0.65); Vendi +7.5 [+6.3, +8.7]; readable +0.17 pp.
- How the effect is made (same on training and held-out): the identity comes mainly from CONTRAST
  (distinct +0.055), while recall stays at C-layers' level. RETURN's role in the combination is to
  prevent the collapse of recall that IDENTITY alone causes (identity-only recall 0.155 vs 0.068):
  RETURN alone recalls best (0.053) but gives little contrast; IDENTITY alone gives contrast but
  destroys recall; together the same emotion looks more alike than different ones. Thesis wording:
  "memory gives each emotion its own compositional identity; recall keeps that identity stable when
  the emotion returns". A stronger recall (the same emotion looking MORE alike than in C-layers) is
  NOT shown - report as such.
- Natural runs (4, held-out; reported only): identity C-layers -0.003 -> C-memory +0.026, same
  emotion closer in 2 of 4 (C-layers 1 of 4); long songs with many sections: 5.3 RETURNs per run,
  motif share 46%. Too few to conclude.
- Status: C-5 v1 (C_MEMORY) confirmed on held-out songs. Together with E3b (steady clips, where
  C-memory == C-layers by construction) every guard rail of C v1 is non-inferior to B v1 -> the G1
  criterion ("C-single not worse than B on the guard rails") is met.
- Held-out songs have now been used for two confirmations (E3b, E4), never for a choice. From here:
  no further choices on held-out results; any later change is chosen on training songs.
- Wording for the thesis (precise): "C-memory changed compositional identity from -0.007 (C-layers)
  to +0.053, an improvement of +0.060 [95% CI +0.047, +0.074]" - the +0.060 is the DIFFERENCE to
  C-layers, not C-memory's identity itself (same on training: -0.012 -> +0.040, improvement +0.053).
  Secondary, intuitive: the desired relation (same emotion closer than different ones) holds in 79%
  of held-out performances with memory vs 40% without. Not claimed: that memory makes a returning
  emotion significantly more similar than C-layers (recall difference -0.006, CI includes 0).
  Mechanism: IDENTITY makes different emotions more different; RETURN prevents that separation from
  also pushing repeated emotions apart (identity-only recall 0.155). Structure gained without
  costing readability (-0.28 pp vs B).

### F57 - Sensitivity of C v1 to its engineering numbers - PLAN, written before any result (6 Nov)
- Script: sensitivity_c.py. One number at a time around C v1 (= C_MEMORY), training songs only:
  414 steady clips (every 2nd training clip, E3 seeds) + the 120 training A-B-A playlists of E4.
- 21 numbers x {low, high} = 42 variants + the default: development (amplitudes x0.5 / x1.5, move
  time 2 / 6 s, dwell 1.5 / 6 s, settle 2 / 6 s, commit margin 0.05 / 0.30, max offset 0.15 / 0.25);
  critic (w beat, w balance, w effort, w reversal: 0 = term off / double; radius neutral 0.025 / 0.10);
  intensity (trend threshold 0.03 / 0.06, budget 0.05 / 0.15); memory (w identity 0.25 / 1.0,
  identity ref 0.10 / 0.20, min section 6 / 15 s, motif eps 0.01 / 0.04, return min 0.015 / 0.06);
  timing (beat wait max 0.4 / 0.8 s, beat min confidence 0.5 / 0.7, replan every 0.5 / 2 s).
- Claims checked per variant (paired bootstrap 95% CI): steady readable not worse than B by > 1 pp;
  steady Vendi > C-beat; A-B-A identity > 0; A-B-A readable not worse than B by > 1 pp; music r
  speed / density not worse than B by > 0.02.
- Decision rule, fixed now: this is a ROBUSTNESS REPORT, not tuning. C v1's numbers stay as they are
  (every claim holds at the default: E3b, E4). Variants where a claim fails are reported as the
  limits of the working range ("the conclusion needs X below / above ..."), not used to pick values.
  Held-out songs are not used.

### F57 - Sensitivity of C v1 - RESULT (6 Nov)
- Reference run: python sensitivity_c.py (1,839 s), runs/sensitivity_c_20261106_1708.csv. 414 steady
  training clips + 120 training A-B-A playlists; 21 numbers x {low, high} + default. Quick run first
  (12 playlists: too few, not used). Rows sorted before the bootstrap (fixed CIs on every machine).
- Default C v1 on this subsample: steady readable -0.69 pp [-0.89] vs B; steady Vendi +5.5 [+5.2]
  vs C-beat; A-B-A identity +0.040 [+0.031]; A-B-A readable -0.33 pp [-0.50]; music r worst
  -0.0010 [-0.0024]. All 6 claims hold.
- All 6 claims hold in 39 of 43 settings. Never failing anywhere: diversity > C-beat (lowest
  +3.9, w balance off), identity > 0 (lowest +0.017, move time 2 s), music r (worst lower end
  -0.010, move time 2 s), A-B-A readable (except budget 0.15).
- The 4 failures are all on STEADY READABILITY and all come from MORE or LONGER intensity:
    intensity budget 0.15        -2.25 pp [-2.68] (and A-B-A readable -1.21 pp): far beyond
    trend threshold 0.03         -0.82 pp [-1.02]  (BUILD / RELEASE more often)       marginal
    dwell 6 s                    -0.79 pp [-1.05]  (a BUILD layer waits longer for RESOLVE) marginal
    settle 2 s                   -0.83 pp [-1.06]  (moves start while B is still settling) marginal
  -> the working range of C v1: intensity budget <= 0.10 (= the derived value, F52/F53), trend
  threshold >= 0.045, dwell <= ~3 s, settle >= ~4 s. Readability is the binding guard rail: at the
  default C v1 uses about 60-70% of the 1-pp margin on steady clips (this subsample -0.69 pp, full
  training -0.60, held-out -0.53), so anything that shows intensity more often or longer reaches it.
- The trade-off knob is the intensity budget: 0.05 -> readable -0.13 pp (almost B), Vendi +5.0,
  identity unchanged; 0.15 -> -2.25 pp. Good thesis figure (budget vs readability vs diversity).
- Memory numbers barely matter (identity 0.030-0.042 across w identity 0.25-1.0, identity ref
  0.10-0.20, min section 6-15 s, motif eps 0.01-0.04, return min 0.015-0.06): the result does not
  hinge on them. Development numbers move diversity as expected (smaller amplitudes / shorter moves /
  less dwell -> more Vendi), never breaking a claim.
- Inactive safety numbers: radius neutral (0.025 / 0.10), max offset 0.15, w reversal x2 change
  nothing: the planner's candidates are safe by construction (same lesson as E3 H3). To report.
- Decision (rule fixed in the plan above): C v1 unchanged. FROZEN as C_MEMORY.
- Freeze record (md5 of the file contents, line endings ignored, 6 Nov): agent.py 249873ba86c9,
  beat.py 0760071df3cd, critic.py 6532bedb4ead, decoder.py fbb4c8a4cf10, memory.py d3cc5bdba213,
  plan.py a6b6c95a0749, planner.py bd62178e73dc, world_model.py c2e9537e0c0a, stateful.py (B)
  e95687fddc9a, reactive.py (A) 1f92a66d25dd. Any later change to C gets a new name (C v1.x / C-multi).

### F58 - C-multi v1 (team of specialists) and Evaluation E5 - PRE-REGISTRATION, written before the held-out run (9 Nov)
- Question (RQ-C2): does a team of specialist agents, coordinating through a shared state, produce
  more varied yet coherent development than one central planner (C v1)?
- What is tested: C-multi v1 as built (conditionC_design.md, controllers/agentic/team.py). COLOUR
  (palette), FORM (deformation, turbulence), MOTION (speed, density + the intensity layer). A lead
  proposes a move in its own controls; if the move shifts the decoded emotion it REQUESTS the smallest
  complement (one partner first, a pair only if no single partner can cancel it); a partner ACCEPTS or
  DECLINES from its own state (busy with its own move / would leave its range / would undo its own last
  move). The conductor awards one proposal per tick (bid = idle time + urgency), DEFERS the others and
  broadcasts TRANSITION; it never designs a plan. The critic judges the whole team's plan on the shared
  emotion budget. Perception, beat, budget, hard rules, memory, world model and critic = C v1 (frozen
  files unchanged; C_MULTI copies every C_MEMORY number).
- Ablation C-multi-noneg: no complements; each specialist moves alone inside a private emotion budget
  (0.10 / 3); on a returning emotion each agent RETURNs its own share.
- E5 (evaluate_c_multi.py): same inputs and seeds as E3b / E4. Steady = every clean clip of the split
  (seeds 2000+); A-B-A = the 120 playlists A1 -> B -> A2 of the split (seeds 4000+). Conditions: steady
  B v1, C-beat, C v1, C-multi, C-multi-noneg; A-B-A B v1, C v1, C-multi, C-multi-noneg. Metrics = the
  E3 / E4 code, unchanged; the script only adds the team's message counts. Paired bootstrap (10,000
  resamples, seed 0), rows sorted before the bootstrap (same CIs on every machine).
- H7 (primary): steady Vendi C-multi > C v1 (lower end of the 95% CI > 0).
- H8: non-inferiority C-multi vs B v1. Steady: readable 1 pp, music r speed / density 0.02, palette
  jitter +0.001. A-B-A: readable 1 pp, readable 4-10 s after a change 2 pp.
- H9: steady Vendi C-multi > C-multi-noneg (the negotiation, not the split into three agents, is what
  helps).
- H10: A-B-A identity of C-multi > 0 (the same emotion stays closer to itself than to the others
  inside the team).
- Reported, not tested: C-multi - C v1 on identity, recall, distinct, A-B-A Vendi, steady readable,
  offset size / path, effort, energy coupling, starts on a note; the negotiation per minute (requests,
  accepts, declines by reason, no agreement, awards, defers); share of creative moves with a complement
  and with two partners; share led by each agent.
- Caveat fixed in advance: complements cancel each other's emotional side effects, so inside the SAME
  budget the team can make larger joint moves; part of a Vendi gain may be a size gain. Offset size,
  offset path and effort are reported next to Vendi and stated with it. No hypothesis on identity
  C-multi vs C v1 (larger moves may spread the sections of one emotion, i.e. raise recall).
- Smoke test (test copy, --quick = every 10th input: 83 steady clips + 12 A-B-A, training): the script
  runs; numbers not used (12 playlists are too few, F55).
- Procedure: full training run on the reference machine first (python evaluate_c_multi.py --split
  train); then held-out (val + test songs) ONCE (--split heldout). C-multi v1 is not changed between
  the two; a change after the training run gets a new name (C-multi v1.1) and this entry is amended
  BEFORE the held-out run.
- Training results (reference machine, runs/c6_train_20261110_1340.csv, 643 s, 21 workers; quick
  runs identical on the reference machine and the test copy after the evaluate_c.py sync fix of 10 Nov):
  steady 827 clips (Vendi / readable / offset size / offset path / energy r / on a note):
    B v1 9.78 / 98.69%; C v1 15.15 / 98.09% / 0.067 / 0.97 / 0.163 / 72.4%;
    C-multi 25.47 / 98.21% / 0.139 / 2.74 / 0.115 / 73.7%; noneg 17.10 / 98.47% / 0.065 / 1.20 / 0.101.
  A-B-A 120 (identity / recall / distinct / Vendi / readable): C v1 +0.040 / 0.065 / 0.106 / 57.1 /
    98.40%; C-multi +0.039 / 0.105 / 0.144 / 87.5 / 98.19%; noneg +0.027 / 0.056 / 0.083 / 57.0.
  H7 SUPPORTED +10.32 [+9.89, +10.76] (+68%). H8 all NON-INFERIOR: steady readable -0.48 pp [-0.61]
  (C v1 -0.60), music r speed -0.0012 [-0.0022], density -0.0015 [-0.0018], jitter +0.0001
  [hi +0.0001]; A-B-A readable -0.55 pp [-0.82], readable after -0.04 pp [-0.09]. H9 SUPPORTED +8.37
  [+7.97, +8.77]. H10 SUPPORTED +0.039 [+0.026, +0.052].
- Reported: C-multi - C v1: steady readable +0.12 pp [+0.04, +0.20]; offset size x2.1, path x2.8,
  effort +0.90 / min (+1.8%) -> the caveat holds: the variety comes with larger joint moves, at no
  readability cost. The ablation at C v1's size (0.065) gains only +1.9 Vendi over C v1. Identity
  unchanged (-0.001 [-0.017, +0.014]) because recall and distinct both grow by +0.040 / +0.039:
  same emotion closer than different ones in 68% of the playlists (C v1 78%, noneg 64%).
  Energy coupling LOWER: -0.065 [-0.086, -0.044] (0.163 -> 0.115); BUILD / RELEASE / RESOLVE per
  minute 1.27 / 1.11 / 1.05 (C v1) -> 0.81 / 0.56 / 0.46; intensity layer present 23% -> 19% of the
  time. Cause (code): MOTION owns the intensity layer AND is a teammate; it can start BUILD / RELEASE
  only when it is not moving (its own move or a complement it accepted) and not resting after its own
  move, while C v1 may interrupt a running move when the music asks. Starts on a note +1.35 pp
  [+0.07, +2.65].
  Negotiation (per minute): 80.9 requests, 21.4 accepts (26%), declines 51.5 busy / 6.4 undo / 1.5
  range, 13.2 awards, 9.0 defers; 72% of creative moves use a complement (10% two partners); leads
  COLOUR 40% / FORM 31% / MOTION 28%. Without negotiation: 20.3 awards per minute, smaller moves.
- Decision after the training run, written BEFORE the held-out run (10 Nov): C-multi v1 unchanged;
  held-out E5 run once, H7-H10 reported exactly as registered, with the energy-coupling weakness
  reported next to them. The fix (C-multi v1.1, "music priority" for MOTION: when the music asks
  strongly for BUILD / RELEASE, MOTION may interrupt its OWN creative move or skip its rest; what
  happens when MOTION is in someone else's complement is to be designed, a joint move is not simply
  cut) comes AFTER, on training songs only, labelled a follow-up engineering improvement. It is NOT
  confirmed on the same held-out songs: once E5 v1's held-out results are seen, those songs are no
  longer untouched for v1.1, and no untouched songs remain in the official split (val + test are the
  held-out set of E3b, E4 and E5). C-multi v1 is the held-out-confirmed team model.
- Rule for every held-out run so far (to state in the thesis): the val + test songs are reused across
  successive experiments (E3b, E4, E5), each version is run on them once, and no design choice is
  ever made from a held-out result; every choice comes from training songs.

### F59 - Evaluation E5 (C-multi v1) on HELD-OUT songs - RESULT (10 Nov)
- Reference run, once: python evaluate_c_multi.py --split heldout (185 s, 21 workers),
  runs/c6_heldout_20261110_1353.csv. 192 steady clips + 120 A-B-A playlists from val + test songs.
  C-multi v1 exactly as registered in F58 (no change after the training run).
- Steady (Vendi / readable / offset size / offset path / energy r / on a note):
    B v1 10.52 / 98.18%; C-beat 10.45 / 98.20%; C v1 16.79 / 97.66% / 0.072 / 0.99 / 0.175 / 69.3%;
    C-multi 28.37 / 97.86% / 0.143 / 2.77 / 0.139 / 72.5%; noneg 18.72 / 97.98% / 0.065 / 1.19 / 0.098.
  A-B-A (identity / recall / distinct / Vendi / readable): C v1 +0.053 / 0.068 / 0.121 / 58.5 / 97.89%;
    C-multi +0.032 / 0.114 / 0.145 / 91.4 / 97.85%; noneg +0.044 / 0.052 / 0.095 / 59.4 / 98.02%.
- H7 SUPPORTED: Vendi C-multi - C v1 +11.58 [+10.65, +12.51] (+69%; training +10.32).
- H8 SUPPORTED, all NON-INFERIOR to B v1: steady readable -0.32 pp [-0.50, -0.16] (C v1 -0.53 pp
  [-0.75, -0.35]); music r speed -0.0006 [-0.0025, +0.0016], density -0.0013 [-0.0019, -0.0006];
  palette jitter +0.0001 [+0.0001, +0.0001]; A-B-A readable -0.32 pp [-0.50, -0.16], readable 4-10 s
  after a change -0.03 pp [-0.09, +0.02]. (Steady and A-B-A readable print the same CI by coincidence:
  checked, mean -0.00321 vs -0.00318, standard error 0.00086 vs 0.00087.)
- H9 SUPPORTED: Vendi C-multi - C-multi-noneg +9.64 [+8.73, +10.55] (training +8.37). The ablation
  alone, at C v1's offset size, gains +1.93 [+1.48, +2.38] over C v1.
- H10 SUPPORTED: A-B-A identity of C-multi +0.032 [+0.018, +0.046].
- Reported (C-multi - C v1), the costs to state with the result:
  * Identity LOWER than the single agent: -0.021 [-0.039, -0.004] (training -0.001, not significant).
    Recall +0.046 [+0.036, +0.057] (sections of the same emotion farther apart), distinct +0.025
    [+0.012, +0.038]; same emotion closer than different ones in 58% of the playlists (C v1 79%,
    noneg 72%); distinct / recall 1.78 -> 1.28. The team's larger joint moves spread the sections of
    one emotion more than they separate different emotions: the structure is kept (H10) but weaker.
    Training already pointed the same way (recall +0.040 [+0.029, +0.051], 68% vs 78%), only less.
  * Energy coupling lower: -0.042 [-0.083, -0.004] (0.175 -> 0.139; training -0.065). BUILD /
    RELEASE / RESOLVE per minute 1.19 / 1.14 / 0.96 -> 0.78 / 0.58 / 0.40 (BUILD -0.41 [-0.57,
    -0.27]); intensity layer present 21% -> 16% of the time. Same cause as on training (F58).
  * Larger moves: offset size +0.072 (x2.0), path +1.78 / min (x2.8), effort +0.91 / min (+1.8%);
    steady readable +0.21 pp [-0.01, +0.46] (no readability cost). Starts on a note +3.2 pp [+0.8,
    +5.8]. A-B-A Vendi +32.9 [+30.4, +35.6].
  * Negotiation (per minute): 77.8 requests, 21.0 accepts (27%), declines 47.8 busy / 7.8 undo / 1.2
    range, 13.4 awards, 8.9 defers; 71% of creative moves with a complement (9% two partners); leads
    COLOUR 39% / FORM 32% / MOTION 29%. Training and held-out agree on every rate.
- Conclusion for RQ-C2: a team of specialists coordinating through complements produces much more
  varied development than the single planner (+69%) with every guard rail intact, and the
  negotiation, not the split into agents, is what produces it. The price of specialisation: the
  composition's emotional identity is weaker than C v1's (still positive) and the intensity layer
  follows the music's energy less, because the agent that owns intensity is also busy as a teammate.
  More credible as a trade-off than as an improvement on every axis.
- Freeze record (md5, line endings ignored, 10 Nov): team.py dd8bbfab91b2, evaluate_c_multi.py
  6f4c804cb3c4, evaluate_c.py b22410a1c931 (after the 10 Nov sync fix); C v1 files as in F57.
  C-multi v1 = C_MULTI is the held-out-confirmed team model. Any change is C-multi v1.1, developed and
  evaluated on training songs only and labelled a follow-up (F58 decision): its motivation may cite the
  training numbers (energy coupling, recall), never this held-out result.

### F60 - C-multi v1.1 (shared intensity layer): diagnosis, design, pre-specified TRAINING-ONLY test (10 Nov)
- Status (F58 decision): a follow-up engineering improvement, developed and evaluated on TRAINING songs
  only; C-multi v1 stays the held-out-confirmed team model (F59); no held-out run for v1.1.
- Diagnosis (104 training clips = every 8th; both see the same 702 request ticks / 446 episodes of
  the music asking for BUILD / RELEASE, outside transitions and settle). Episodes answered: C v1 32.7%
  (54 of its 147 starts by the "music asks, clearly better" switch), C-multi v1 19.1%. v1's request
  ticks: MOTION busy with its own creative move 30.9%, partner in a complement 24.2%, resting after its
  move 12.4%, started 12.1%, already doing it 11.3%, partners declined 4.7%, critic 4.4%. Cause: ONE
  plan slot for two jobs (teammate + intensity specialist).
- Options considered: (1) intensity as its own layer; (2) MOTION interrupts its own move / skips its
  rest (as C v1), waits as a partner; (3) also freezes joint moves it is a partner in. Chosen: (1) as
  ONE shared intensity state, not a second planner per agent: it fixes the cause, interrupts nothing
  the team agreed, and extends C-4.1's two layers to the team (negotiated creative layer + temporary
  intensity layer). (2) covers ~43% of the busy ticks; (3) breaks teammates' moves.
- Design (team.py, intensity_layer=True, C_MULTI_V11): MOTION manages one intensity plan with C v1's
  rules: goal from the music (BUILD / RELEASE; RESOLVE when the trend is flat and the layer shows >
  resolve_min); C v1's pure-arousal moves (PURE_AROUSAL over all controls, build_steps); a running or
  resting intensity move is kept unless the music asks for the other direction and the new plan beats
  it by commit_margin. Agents keep DEVELOP / CONTRAST / RETURN only. The layers ADD; the critic judges
  the sum (same hard rules, one budget); ranges are checked on the sum (creative candidates with the
  layer's end, intensity candidates with the creative plans' ends). TRANSITION keeps the composition
  and brings the layer to 0. Decided after the diagnosis, on training only.
- Checks (test copy): with intensity_layer=False the new code gives C-multi v1 and the ablation
  bit-identical (offsets, decisions, messages on 14 training inputs; check_multi, check_c_null,
  check_plan, check_memory outputs unchanged). check_multi_v11 (11 training inputs): creative layer
  |D x| <= 1.6e-16; intensity layer pure arousal (1e-17); neutral part of the screen = creative layer
  (6e-17); |offsets| <= 0.196 (max 0.20; 0.202 before the range check included the layer's end);
  55 intensity moves, no agent plan changed by them, 71% while agents were mid-move; every TRANSITION
  brings the layer to 0 with the composition still. Response on the 104 diagnosis clips: 39.9% of the
  episodes answered (C v1 32.7%, v1 19.1%).
- Test (evaluate_c_multi_v11.py), training songs only (827 steady clips + 120 A-B-A, E5's seeds):
  B v1, C v1, C-multi v1, C-multi v1.1; E3 / E4 / E5 metrics + "answered" (share of request episodes
  in which a matching move starts). Written before any v1.1 evaluation run:
  Q1 (primary) steady energy coupling v1.1 > v1 (lower end of the 95% CI > 0).
  Q2 steady answered v1.1 > v1.
  Q3 variety kept: steady Vendi v1.1 - v1 > -1.0 (about 10% of v1's gain over C v1).
  Q4 guard rails: non-inferiority v1.1 vs B v1 with E5's margins (H8).
  Q5 identity kept: A-B-A identity v1.1 - v1 > -0.01 and identity of v1.1 > 0.
  Reported: v1.1 - C v1 on readable and energy coupling; intensity time; BUILD / RELEASE / RESOLVE per
  minute; offset size; negotiation rates v1.1 vs v1.
- Smoke test (--quick, 83 steady + 12 A-B-A, test copy): runs; numbers not used (too few playlists).
  Visible already: v1.1 answers MORE requests than C v1 and shows the intensity layer more of the
  time, so the readability margins (Q4) are the guard rail to watch in the full run.

### F60 - C-multi v1.1 on TRAINING songs - RESULT (11 Nov)
- Reference run: python evaluate_c_multi_v11.py (362 s, 21 workers), runs/c6b_train_20261111_1819.csv;
  827 steady clips + 120 A-B-A playlists. Before it, on the reference machine: check_multi_v11 as on
  the test copy (creative |D x| 1.3e-16, 55 intensity moves changing no plan, every TRANSITION ok), E5
  quick run unchanged (v1 untouched), v1.1 quick run identical to the test copy.
- Steady (Vendi / readable / energy r / answered / intensity layer present):
    B v1 9.78 / 98.69%; C v1 15.15 / 98.09% / 0.163 / 41.3% / 23%;
    C-multi v1 25.47 / 98.21% / 0.115 / 23.0% / 19%; C-multi v1.1 27.24 / 97.87% / 0.174 / 54.8% / 33%.
  BUILD / RELEASE / RESOLVE per minute: C v1 1.27 / 1.11 / 1.05; v1 0.81 / 0.56 / 0.46; v1.1 1.59 /
  1.26 / 1.14. A-B-A identity: C v1 +0.040, v1 +0.039, v1.1 +0.031; answered 26.8% / 16.0% / 44.2%.
- Q1 SUPPORTED: energy coupling v1.1 - v1 +0.065 [+0.043, +0.088] (back to C v1's level: v1.1 - C v1
  +0.012 [-0.002, +0.025]).
- Q2 SUPPORTED: answered v1.1 - v1 +0.318 [+0.295, +0.342] (more than C v1: 54.8% vs 41.3%).
- Q3 SUPPORTED: Vendi v1.1 - v1 +1.77 [+1.32, +2.22] (variety slightly higher, not lower).
- Q4 SUPPORTED, but close to the margin: steady readable -0.82 pp [-0.96, -0.68] vs B (v1 -0.48, C v1
  -0.60); A-B-A readable -0.75 pp [-0.99, -0.53]; readable after a change -0.15 pp [-0.23]; music r and
  jitter as v1. v1.1 - v1 readable -0.34 pp [-0.46, -0.22]; v1.1 - C v1 -0.22 pp [-0.33, -0.11].
- Q5 NOT SUPPORTED as pre-specified: identity v1.1 - v1 -0.008 [-0.027, +0.011] (the lower end passes
  the -0.01 margin); identity of v1.1 itself stays positive, +0.031 [+0.018, +0.044].
- Reported: intensity layer present +13.4 pp of the time (19% -> 33%, C v1 23%); offset size +0.011;
  starts on a note -0.7 pp (n.s.). The negotiation changes: requests 80.9 -> 53.8 per minute, declines
  "busy" 51.5 -> 24.0, complement share 72% -> 62%, MOTION leads 28% -> 38% of the creative moves
  (it is no longer occupied by BUILD / RELEASE), awards per minute unchanged (13.2 / 13.3).
- Reading: separating the intensity layer removes the cause found in the diagnosis: the team answers the
  music again (more often than C v1) and its energy coupling returns to C v1's level, with variety kept.
  The price is that nothing slows the intensity layer down any more: it is on screen a third of the
  time, more than in C v1, so readability uses most of the 1-pp margin (steady lower end -0.96 pp,
  A-B-A -0.99 pp); identity is not shown to be kept (point -0.008, CI too wide for the -0.01 margin).
  Same trade-off as F57: intensity is the knob that costs readability.
- Why identity may drop (not tested): identity is measured on the CREATIVE layer only (neutral part of
  the offsets = the creative layer, check_multi_v11), so the intensity on screen cannot lower it
  directly. What changed in the creative layer: MOTION leads 38% of the creative moves (was 28%),
  fewer moves carry a complement (62% vs 72%), and creative candidates are judged together with a more
  active intensity layer (shared limits). Recall rises 0.105 -> 0.112 and distinct falls 0.144 -> 0.143.
  Thesis wording: the small reduction in compositional identity cannot be attributed directly to the
  added intensity layer, because identity is computed from the creative layer and the memory
  decomposition remained exact. The change also altered the creative team's behaviour (MOTION led more
  often, complement use decreased, creative proposals were judged alongside a more active intensity
  layer); these are plausible explanations for the higher recall distance, but their individual
  contributions were not isolated. NOT to write: "more intensity made RETURN less precise".
- Thesis sentence: separating the music-driven intensity from the specialists' creative occupancy
  restored the team's response to the music: requests answered +0.318 [+0.295, +0.342], energy
  coupling +0.065 [+0.043, +0.088] (back to the single agent's level), variety kept (+1.77 Vendi) and
  every guard rail non-inferior, A-B-A readability narrowly (lower end -0.99 pp, margin 1 pp).
  Identity stayed positive (+0.031 [+0.018, +0.044]) but its non-inferiority to C-multi v1 was not
  shown (-0.008 [-0.027, +0.011], margin -0.01). Training songs only; C-multi v1 stays the confirmed
  model.
- Power of Q5 (an error in F60's design, kept as registered): per-playlist SD of the identity
  difference ~0.10, so with 120 playlists the 95% CI half-width is ~0.019, wider than the 0.01 margin;
  Q5 could pass only if v1.1 IMPROVED identity by ~+0.009. Q5's failure says the data cannot show
  non-inferiority, not that identity dropped (the difference itself includes 0).
- Diagnosis of the creative-layer change (20 training A-B-A playlists, every 6th; critic verdicts on
  creative candidates): rejected by the shared emotion budget ('total shift') 18.9% (v1) -> 36.2%
  (v1.1); limits 9.5% -> 9.9%. In 99-100% of those rejections 'everyone continues' already uses the
  whole budget (median 0.100 / 0.103): the intensity layer has filled it, and the creative move adds
  very little (median 2e-3 / 1.4e-4). Candidates judged with the budget full: COLOUR 33% -> 47%, FORM
  21% -> 51%, MOTION alone 0% -> 57% (in v1 MOTION never proposed while doing intensity); about 70% of
  those are blocked. So the intensity layer steers the composition through the HARD shared-budget rule
  (creative moves frozen while it is full), not through the critic's score: the score compares the
  candidate with 'everyone continues', which carries the same intensity. MOTION leading more and fewer
  complements follow from MOTION being free. Which of the two changes lowers identity is not isolated.
- Status: C-multi v1.1 = a documented follow-up on training songs (not held-out confirmed, F58).
  C-multi v1 remains the confirmed team model. No further tuning planned (a smaller intensity budget,
  the F57 knob, would be the obvious next lever and would need its own training-only test).
- Files (md5, line endings ignored, reference machine): team.py a297b5860136 (v1.1 code; v1 behaviour
  unchanged), checks/check_multi_v11.py f7a37dc0ed46, evaluate_c_multi_v11.py 65d7e494988b.

### F61 - Does C-multi v1.1 really lower identity? Larger TRAINING-ONLY test - PRE-REGISTRATION (11 Nov)
- Why: F60's Q5 could not show non-inferiority, but 120 playlists were too few (CI half-width ~0.019 >
  margin 0.01); the difference itself (-0.008 [-0.027, +0.011]) includes 0. The F60 diagnosis found
  two measured changes in the creative layer (creative moves blocked by the full shared budget 19% ->
  36%; MOTION leading more). Before any mechanism is tested, establish whether there is a drop at all.
  No change to either controller (C-multi v1 and v1.1 as frozen in F59 / F60).
- Script: evaluate_identity_v11.py. Playlists: 1,200 NEW A1 -> B -> A2 playlists from clean TRAINING
  clips (aba_playlists("train", per_pair=100, seed=1); the 120 of E4 / E5 / F60 left out if drawn
  again); simulated Part I seeds 6000+. Conditions: C-multi v1, C-multi v1.1.
- Dependence (playlists reuse songs, ~11 playlists per training song): 95% CI from a song-sharing
  robust variance (any two playlists sharing a song may be correlated, their cross products kept, as
  in cluster-robust variances for dyadic data; normal CI). Naive playlist bootstrap printed for
  comparison only. Method note: a song-level "pigeonhole" bootstrap (Owen 2007) was planned first; on
  the quick run (120 playlists) it gave a CI 2.7x the naive one, the known over-correction when each
  observation belongs to three clusters (product weights inflate the playlist-level noise ~8x); it was
  replaced BEFORE the full run. On the quick run the robust SE is 0.97x the naive SE.
- Decision rule for identity v1.1 - v1 (robust 95% CI), fixed now:
  REAL DROP      upper end < 0                  -> test the mechanisms ONE AT A TIME on training:
                                                   Arm A (a neutral creative move may proceed when the
                                                   intensity layer has filled the budget, if it adds
                                                   almost nothing to it), then Arm B (MOTION's creative
                                                   leadership closer to v1's).
  NO PROBLEM     whole CI inside [-0.01, +0.01] -> stop.
  INCONCLUSIVE   otherwise                      -> stop; report as not established.
  Reported: recall and distinct differences (same method); share of playlists in which the same
  emotion is closer than different ones. Expected precision: SE ~0.003 if the song dependence stays as
  small as on the quick run (CI about +-0.006).
- Quick run (test copy, every 10th playlist): runs end to end; numbers not used.
- CI method VALIDATED before the full run (checks/check_ci_coverage.py, test copy, 1,000 simulated
  data sets per row): on the exact song structure of the 1,200 playlists (310 songs, 11.6 playlists
  per song, 4.0% of playlist pairs share a song), fake differences with known mean (0 or -0.008), total
  SD 0.096, song share of the variance 0 / 0.05 / 0.10 / 0.20 / 0.40. Coverage of the 95% CI:
    naive        95.5 / 84.4 / 75.8 / 63.1 / 55.6%  (right only if songs do not matter)
    song-robust  94.1 / 92.6 / 93.9 / 91.9 / 93.3%  (close to nominal at every dependence, ~1-3 pp
                 liberal; the max(., 0) guard was never needed: 0 negative forms in 10,000 data sets)
    pigeonhole  100.0 / 100.0 / 99.9 / 99.4 / 98.0% (far too wide: half-width 0.014 when songs do not
                 matter, vs 0.005)
  Robust half-width 0.005 / 0.007 / 0.009 / 0.011 / 0.014: the ratio robust / naive SE (printed by the
  script) tells the song share (about 1.0 / 1.3 / 1.6 / 2.0 / 2.7). Power for a true -0.008 (REAL DROP):
  82% / 58% / 47% / 31% / 18%; for a true 0, NO PROBLEM 91% / 55% / 26% / 2% / 0% (else inconclusive);
  a false REAL DROP 2-4%. So the verdict is informative only if the song dependence is small; with
  strong dependence F61 will most likely end INCONCLUSIVE (and stop), as registered.
  Method FROZEN: song-sharing robust CI, as in evaluate_identity_v11.py.

### F61 - Larger TRAINING-ONLY identity test, C-multi v1 vs v1.1 - RESULT (11 Nov)
- Reference run: python evaluate_identity_v11.py (664 s, 21 workers), runs/c6c_identity_train_20261111_1943.csv;
  1,200 new training A-B-A playlists, 310 songs (11.6 playlists each). Before it: quick run identical to
  the test copy; check_ci_coverage reproduced the validation table exactly.
- Means: identity v1 +0.0430 / v1.1 +0.0402; recall 0.1057 / 0.1075; distinct 0.1487 / 0.1478; same
  emotion closer than different ones in 66.2% / 65.4% of the playlists.
- v1.1 - v1 (song-sharing robust 95% CI | naive): identity -0.0028 [-0.0070, +0.0014] | [-0.0084,
  +0.0029]; recall +0.0018 [-0.0024, +0.0060]; distinct -0.0010 [-0.0045, +0.0026].
- PRE-SPECIFIED verdict: the whole identity CI lies inside [-0.01, +0.01] -> NO PROBLEM -> stop. Arms A
  and B are not built. The verdict does not depend on the CI method: the naive CI is also inside
  +-0.01.
- Dependence check: robust / naive SE 0.73 for identity (recall 1.09, distinct 0.85). Under no song
  dependence the simulation gives this ratio in [0.66, 1.24] (95%; P(<= 0.73) = 5.7%); with a song
  share of 0.05 it is never below 1.02. So the song dependence of the identity difference is small, and
  0.73 is sampling noise of the robust estimator, not a narrowing it earned.
- Conclusion: C-multi v1.1 keeps compositional identity: the difference to v1 is at most -0.007 (95%
  CI), within the practical margin of 0.01. F60's Q5 stays "not supported" as registered (120 playlists
  could not show it); F61 resolves it on 1,200 new training playlists. The creative-layer changes found
  in F60 (shared-budget blocking, MOTION leading more) are real but do not translate into an identity
  loss larger than 0.007. Summary of the v1.1 follow-up (training only): music response and energy
  coupling restored (Q1, Q2), variety kept (Q3), guard rails non-inferior with readability close to
  the margin (Q4), identity kept within 0.01 (F61). C-multi v1 stays the held-out-confirmed model.

### F62 - Do C's moves reach the screen? Blind live visibility test on Design 2 - PRE-REGISTRATION (28 Nov)
- Why: every result so far (variety, readability, identity, music response) is measured on control
  values. C's moves are small by design (DEVELOP largest control change 0.06 / 0.12; BUILD / RELEASE
  decoded arousal 0.05 / 0.10, i.e. a largest control change of only 0.015 / 0.03; offsets <= 0.20),
  while TouchDesigner maps the controls non-linearly and with inertia (F7). Whether these moves are
  visible is unknown. First step of the artistic analysis (artistic_analysis.md).
- Script: check_visibility.py (live over OSC, no recording). Moves taken from the code, not retyped:
  NEUTRAL directions x DEVELOP sizes (6); PURE_AROUSAL x build_steps of C-4.1 (2); one team move,
  COLOUR palette +0.06 with FORM's complement (deformation +0.09, turbulence -0.135) from
  team.complements (1); each control alone at 0.06 (5, diagnosis only). Each move twice, on two
  different starting looks with opposite signs. Starting looks: A's look for the four quadrant centres
  (+-0.5, +-0.5), loudness 0.5, feedback 0.5. 7 catch trials (no change, 20%). 35 trials, seed 62,
  4 blocks (one per starting look; block order and trial order random).
- Trial: settle at the starting look (max(8 s, 2.5 x follow time); at a block start max(20 s, 4 x)),
  then 20 s watched: the move starts at a random time 4-8 s in, takes 4 s with C's smoothstep, the
  rest is held (>= 8 s). Sent at 30 fps through the shared Smoother. About 21 min plus answers.
- Blind: the terminal shows only the trial number; answer s / f (forse) / n and, if s or f, what
  changed (colour, form, speed, density, turbulence, other). The truth is only in the CSV. One observer
  who knows the system but not the trial order. This is a best case (attention on the image, told that
  something may change): a move invisible here is invisible in a performance; a move visible here still
  has to prove itself on music (stage 2).
- Decision rule, fixed now: score s = 1, f = 0.5, n = 0; per move, mean over its trials:
  >= 0.75 VISIBLE, <= 0.25 NOT VISIBLE, otherwise UNCERTAIN. Session valid if the catch mean <= 0.25.
  Conclusions per group: DEVELOP size (neutral 0.06), CONTRAST size (neutral 0.12), intensity
  (BUILD / RELEASE), team. Identification (the answer names a control carrying >= 40% of the move)
  reported, not used for the verdict.
- Consequences, fixed now:
  group VISIBLE -> the mechanism has a visual counterpart; go to stage 2.
  group NOT VISIBLE or UNCERTAIN -> the single-control rows show which control is too weak at the
  operating range. First remedy on the TouchDesigner side (stronger response of that control around
  the operating range): it leaves every control-space result valid, because the decoder M is A's
  mapping, not the image. Then repeat only the affected moves (new seed). Changing C's amplitudes is
  the second choice: it would require repeating the training-song checks.
  session NOT valid -> repeat with a new seed before any conclusion.
- Expectations (written before looking, from the mappings in design2_integration_log.md):
  intensity 0.05 / 0.10 (largest change: speed 0.015 / 0.03) NOT VISIBLE - the main risk: BUILD /
  RELEASE in C v1 and both C-multi versions may not reach the screen.
  deformation alone 0.06: the pull per frame changes by 24-32%; VISIBLE where the shape follows
  quickly (Q4, Q1), late or UNCERTAIN at Q2 (follow time 9.4 s).
  density alone 0.06: 54,000 instances out of 482,500 / 617,500 (9-11%): probably NOT VISIBLE.
  palette alone 0.06 (instant): UNCERTAIN. speed, turbulence alone 0.06: UNCERTAIN (speed is
  normalised by turbulence; turbulence 0.06 = harmonic gain +0.048).
  neutral: colour_form the most likely VISIBLE; motion_trade 0.06 (speed 0.03, density 0.06) probably
  NOT VISIBLE; every 0.12 move more likely visible than its 0.06 version.
  team move (turbulence 0.135, deformation 0.09, palette 0.06): VISIBLE.
- Dry runs (test copy, --dry --auto): plan reproducible; every move on two different looks with
  opposite signs; 35 trials; OSC values checked against the planned look on a local listener.
- STATUS 28 Nov: ON HOLD before any live run. Design 2 changes its form by itself with all controls
  fixed (also with the rotation stopped), so a viewer cannot attribute a change to a move. The source
  of this autonomous evolution is being identified first (artistic_analysis.md, Findings).
- AMENDMENT 28 Nov (before any live run): the autonomous evolution comes from the noise field sliding
  in time (noise2 tz = absTime * 0.08) plus the rotation; both are now driven by a new control drift
  (0 = composition still, 0.5 = original). The test runs with drift = 0, so a change on screen can
  only come from the move. Everything else in the design, rule and expectations unchanged; the frame
  rate is fixed first (settle times use the follow time in frames).

### F62 - Do C's moves reach the screen? Blind live visibility test on Design 2 - RESULT (29 Nov)
- Run: design2_thesis.toe, Realtime on, cookRate 30, drift 0 during the test; 4 blocks run separately
  (runs/visibility_20261129_*_b1..b4.csv), 35 trials, one observer, seed 62. Summary:
  python -m checks.check_visibility --summary "runs/visibility_*.csv". Note: block 2 trial 2 (a catch
  trial, answered n) was answered after a ~3 h break; excluding it changes nothing.
- Session VALID: false alarms 0 / 7 (every catch trial answered n).
- Per move (mean score over 2 trials; s = 1, f = 0.5, n = 0):
  DEVELOP size (neutral 0.06): colour_form 0.25, motion_trade 0.25, texture_motion 0.00 -> all NOT VISIBLE.
  CONTRAST size (neutral 0.12): texture_motion 1.00 VISIBLE, colour_form 0.75 VISIBLE, motion_trade 0.00
  NOT VISIBLE.
  Intensity (BUILD / RELEASE, decoded arousal 0.05 / 0.10): 0.00 / 0.00 -> NOT VISIBLE.
  Team move (palette +0.06 with FORM's complement): 0.75 VISIBLE.
  Single controls at 0.06: palette 0.00, density 0.00, turbulence 0.00 NOT VISIBLE; deformation 0.50 and
  speed 0.50 UNCERTAIN (all four answers "forse").
  Group means: neutral 0.38, intensity 0.00, team 0.75, single 0.20. Identification 6 / 12; the
  deformation changes were named "speed" (the opening body reads as motion).
- Reading by control (from all moves): turbulence invisible at 0.06, visible at 0.12-0.135;
  deformation borderline at 0.06, visible at 0.09-0.12; speed borderline at 0.06, invisible at 0.03;
  density invisible even at 0.12; palette invisible at 0.06 and never named in the visible moves that
  contained it (0.04-0.08). Visible moves always contained turbulence and / or deformation >= 0.09.
- Against the expectations written before: intensity NOT VISIBLE (as expected); team VISIBLE (as
  expected); density NOT VISIBLE (as expected); motion_trade 0.06 NOT VISIBLE (as expected);
  colour_form the most likely visible neutral direction: only at 0.12; deformation 0.06 expected
  visible at Q4 / Q1: only "forse"; palette expected uncertain: NOT VISIBLE.
- Conclusion (scope: one observer, two trials per move, a best case with attention on the image and
  the composition held still): a single DEVELOP move and the whole intensity layer (BUILD / RELEASE)
  do not reach the screen on Design 2; CONTRAST-size moves and the team move do, when they carry
  turbulence or deformation. Density and palette are the weakest channels at these sizes. Not
  established here: whether C's development is visible over a whole section, where several moves add
  up (offsets up to 0.20); that is the question of the comparisons on music.
- Pre-registered consequence: DEVELOP size and intensity NOT VISIBLE -> first remedy on the
  TouchDesigner side (stronger response of the weak controls around the operating range), keeping
  every control-space result valid; then repeat the affected moves with a new seed. Changing C's
  amplitudes stays the second choice.

### F63 - Visibility after strengthening palette, turbulence and speed in TouchDesigner - PRE-REGISTRATION (30 Nov)
- Why: F62's pre-registered consequence (first remedy on the TouchDesigner side, then repeat). Changes
  since F62, all in design2_thesis.toe, no controller changed: palette shader v9 (smoothstep curve on
  hue and lightness, same extremes); turbulence gain curve (smoothstep 0.1-0.9, same 0 / 0.5 / 1);
  speed amplitude curve (same) and speed normalisation by the actual gain. Density deliberately NOT
  strengthened (it reads as brightness, which carries valence via palette): left for a C-side decision.
- Design: identical to F62 (check_visibility.py, same 14 moves, 7 catch trials, 35 trials, drift 0,
  Realtime on, cookRate 30, same scoring and verdict thresholds, same validity rule), new seed 63
  (new bases / signs / order / onsets); files runs/visibility_s63_*.csv. Same single observer.
- Known limitation, stated before: at drift 0 speed has almost no velocity cue (it reads as velocity
  only when the field moves), so F63 still underestimates speed; speed at drift > 0 is judged in stage 2.
- Expectations (before looking): palette 0.06 VISIBLE or UNCERTAIN (F62: 0.00); turbulence 0.06
  UNCERTAIN (0.00); speed 0.06 UNCERTAIN; density NOT VISIBLE; intensity NOT VISIBLE (largest change
  still about 0.03 of speed); colour_form 0.06 VISIBLE (palette + deformation), texture_motion 0.06
  UNCERTAIN, motion_trade 0.06 NOT VISIBLE (speed 0.03 + density); CONTRAST colour_form and
  texture_motion VISIBLE, motion_trade NOT VISIBLE; team VISIBLE.
- Reported: per move and per group, side by side with F62. Decision after F63: whatever is still not
  visible (expected: density, intensity, motion_trade) goes to the C-side decision (which controls and
  sizes C uses for small moves), to be tested on training songs only.

### F63 - Visibility after the TouchDesigner changes - RESULT (3 Dec)
- Run: runs/visibility_s63_20261203_*_b1..b4.csv, seed 63, drift 0, same observer, 35 trials.
  Session VALID: false alarms 0 / 7.
- Per move, F62 -> F63 (mean score; >= 0.75 visible, <= 0.25 not visible):
  DEVELOP 0.06: colour_form 0.25 -> 0.75 VISIBLE; texture_motion 0.00 -> 0.75 VISIBLE; motion_trade
  0.25 -> 0.50 UNCERTAIN.
  CONTRAST 0.12: colour_form 0.75 -> 0.75; texture_motion 1.00 -> 1.00; motion_trade 0.00 -> 0.75: all VISIBLE.
  Intensity 0.05 / 0.10: 0.00 / 0.00 -> 0.25 / 0.00: NOT VISIBLE.
  Team: 0.75 -> 1.00 VISIBLE.
  Single 0.06: turbulence 0.00 -> 0.75 VISIBLE; deformation 0.50 -> 0.75 VISIBLE; palette 0.00 -> 0.00,
  density 0.00 -> 0.00, speed 0.50 -> 0.00: NOT VISIBLE.
  Group means F62 -> F63: neutral 0.38 -> 0.75, intensity 0.00 -> 0.12, team 0.75 -> 1.00, single 0.20 ->
  0.30. Identification 6 / 12 -> 14 / 19.
- Against the expectations written before: intensity, density, team, colour_form 0.06, CONTRAST
  colour_form / texture_motion as expected; turbulence 0.06 and texture_motion 0.06 better than
  expected (VISIBLE instead of UNCERTAIN); motion_trade better than expected (0.06 UNCERTAIN, 0.12
  VISIBLE; named "speed"); palette 0.06 WORSE than expected (NOT VISIBLE with the 4 s smooth move,
  although the abrupt steps of the live check were visible); speed 0.06 NOT VISIBLE (the stated drift-0
  limitation).
- Caution: deformation was NOT changed in TouchDesigner, yet went 0.50 -> 0.75; with 2 trials per move
  and the same observer a second time, part of the improvement may be practice or chance. The changes
  that follow a TouchDesigner change consistently: turbulence (single 0 -> 0.75, texture_motion 0.06
  0 -> 0.75) and the team move.
- Conclusion: after the TouchDesigner changes, C's DEVELOP moves are visible in 2 of 3 directions and
  uncertain in the third; every CONTRAST move and the team move are visible. Still not visible: the
  intensity layer (BUILD / RELEASE), density alone, palette alone at 0.06 with a smooth move, and speed
  alone at drift 0.
- Pre-registered next step: C-side decision for what is still not visible (intensity layer, reliance on
  density and on small palette-only moves), tested on training songs only; speed judged at drift > 0
  in stage 2.


### F64 - A visible intensity direction (BUILD / RELEASE along PURE_AROUSAL + beta * texture_motion) - PRE-REGISTRATION, TRAINING ONLY (3 Dec)
- Why: F63's pre-registered next step. The intensity layer is not visible (F63: 0.25 / 0.00). BUILD
  moves k * PURE_AROUSAL = k * [palette 0, deformation .15, speed .30, density .15, turbulence .10]: at
  k = 0.10, speed +0.03 and turbulence +0.01, far below the sizes found visible in F63 (turbulence 0.06).
- Direction: w(beta) = PURE_AROUSAL + beta * N, N = texture_motion = [0, 0, -1/3, 0, 1], D N = 0. The
  decoded change of every BUILD / RELEASE stays exactly (0, +-k) for every beta (budget, critic and
  readability decoding see the same emotion); only the controls carrying it change: turbulence
  k (0.10 + beta), speed k (0.30 - beta / 3). Turbulence at k = 0.05 / 0.10: beta 0: .005 / .010;
  0.5: .030 / .060; 0.8: .045 / .090; 1.0: .055 / .110; 1.2: .065 / .130. Grid {0, 0.5, 0.8, 1.0, 1.2};
  1.2 is included so that the small step (k = 0.05) also reaches F63's visible turbulence size.
- Layer split: OBLIQUE, with the frozen decoder D: intensity(o) = [PURE_VALENCE, w(beta)] (D o),
  composition = o - intensity(o). Exact for every beta (D [PURE_VALENCE, w] = I); identical to the
  previous split at beta 0. An orthogonal projection on span[PURE_VALENCE, w] is NOT exact for
  beta > 0: with composition texture_motion 0.06 + BUILD 0.10 at beta 1 it leaves the composition
  almost without its turbulence (0.0013 instead of 0.06) and gives it a decoded emotion (-0.008, -0.053);
  the oblique split returns both parts exactly.
- Implementation: PlannerConfig.intensity_beta (default 0 = frozen). BUILD / RELEASE use w(beta);
  RESOLVE, TRANSITION, RETURN, memory and the critic's identity term use the same split. C v1 and
  C-multi v1.1 keep beta 0; C-multi v1 (its MOTION agent's own arousal move) is not touched.
  Regression at beta 0: every check gives the same output; 27 runs (C v1, C-multi, C-multi v1.1;
  6 steady clips + 3 A-B-A playlists) identical frame by frame, same decisions, same motifs.
  Structural check (checks/check_intensity_beta.py): exact split over 2,000 random cases for every beta;
  RESOLVE after a BUILD returns exactly the composition; on 3 training A-B-A playlists at beta 1.0 no
  temporary offset left at the end of a RESOLVE and no decoded emotion in the motifs (about 1e-17).
- C-multi v1.2. A quick check (every 10th training input) of the evaluation pipeline showed that in
  C-multi v1.1 the specialists' range rule bounds only composition + intensity layer. With a larger
  layer (beta > 0) the specialists filled the room left by a RELEASE; the composition went beyond
  max_offset (0.20) in about half of the quick runs (up to 0.32) and the layer could then not be removed
  (RESOLVE would leave the range). At beta 0 the same happened once (1 / 95 quick runs, 5 s), because
  the layer is small. v1.2 = v1.1 + the composition must fit the range by itself too (TeamConfig.
  composition_range). Frozen configurations unchanged (same regression as above); with the rule, no
  composition outside the range at any beta in the quick check. The effect of the rule alone is
  reported (v1.2 beta 0 - v1.1).
- Disclosure: the decision rules below were written in evaluate_intensity_beta.py before any run. The
  quick checks were run to test the pipeline; they found the issue above. No rule or threshold was
  changed after them. They are not the decision (1 / 10 of the inputs, wide intervals).
- Design: evaluate_intensity_beta.py, training songs only, E5's inputs and seeds (as F60): 827 steady
  clips + 120 A-B-A playlists. Conditions: B v1; C v1 at every beta; C-multi v1.1 (frozen, beta 0);
  C-multi v1.2 at every beta. Paired bootstrap 95% CI (10,000 resamples, seed 0). Per-run results
  runs/f64_train_<date>.csv. Extra metrics: sat (share of frames with a control of the target clipped
  at 0 or 1), max_rate (largest offset change per second), turb_temp_p95 (turbulence moved by the
  temporary layer), resolve_left (temporary offset left while a finished RESOLVE is in force), motif_dec
  (decoded emotion in a remembered motif), comp_over_s (seconds with the composition outside the range).
  The beta 0 rows of B v1, C v1 and the frozen C-multi v1.1 must reproduce the F60 run.
- ENGINEERING GUARD RAILS, for each beta > 0 and each controller X (C v1, C-multi v1.2):
  G1 non-inferiority X(beta) vs B v1 with E5's margins (H8): steady readable 0.01, music r speed /
     density 0.02, palette jitter +0.001; A-B-A readable 0.01, readable after a change 0.02.
  G2 response kept, X(beta) - X(0): steady energy coupling and answered, lower end > -0.05.
  G3 variety kept, X(beta) - X(0): steady Vendi, lower end > -1.0.
  G4 identity kept, X(beta) - X(0): A-B-A identity, lower end > -0.01; and identity of X(beta) > 0.
  G5 no new saturation, X(beta) - X(0): sat, steady and A-B-A, upper end < 0.01.
  G6 no faster change: max_rate over all runs <= max(0.15 /s, X(0)'s) (0.15 = from -max_offset to
     +max_offset in move_time with the smoothstep peak 1.5).
  G7 exact layers: resolve_left and motif_dec < 1e-9 in every run; comp_over_s summed over the runs
     not above X(0).
  A beta passes if G1-G7 hold for BOTH controllers.
- PERCEPTIBILITY: blind intensity-only test on Design 2, F62 / F63 protocol (drift 0, Realtime on,
  same scoring, same validity rule, catch trials about 20%), new seed; intensity moves at k = 0.05 and
  0.10 (BUILD or RELEASE, random sign) for every beta of the grid (beta 0 as reference), randomised
  order. A beta is VISIBLE if both step sizes reach a mean score >= 0.75 in a valid session. Exact
  trial list fixed in the test script before it is run. Run for every beta whatever the engineering
  result (reported).
- DECISION: the chosen beta is the smallest beta that passes G1-G7 AND is VISIBLE. If none, F64 fails:
  the intensity direction stays as frozen (beta 0) and the intensity layer is reported as not visible
  on Design 2. Held-out songs are not used.
- Expectations (written after the quick checks, so not blind): C v1 keeps variety and energy coupling;
  answered and identity are close to their margins. C-multi v1.2 at beta >= 0.8: identity and A-B-A
  saturation at risk (the larger layer takes turbulence room from the FORM agent). It is possible that
  no beta passes.

### F64 - A visible intensity direction - TRAINING RESULT (3 Dec)
- Run: runs/f64_train_20261203_1910.csv, 827 steady clips + 120 A-B-A playlists, 12 conditions.
  F60 reproduction (B v1, C v1 beta 0, frozen C-multi v1.1 on the same 2,841 runs): identical.
- Structural rails (G6, G7) hold everywhere: no RESOLVE leaves a temporary offset, no decoded emotion
  in any motif, no composition outside the range, largest offset rate 0.09-0.13 /s (limit 0.15).
- Turbulence moved by the temporary layer (95th percentile, beta - beta 0): C v1 +0.034 / +0.053 /
  +0.066 / +0.079 at beta 0.5 / 0.8 / 1.0 / 1.2; C-multi v1.2 +0.041 / +0.062 / +0.077 / +0.092.
- C v1: PASSES at beta 0.8 and 1.0. Fails at 0.5 on G4 only (identity - beta 0: -0.0051
  [-0.0103, +0.0003], margin -0.01) and at 1.2 on G2 only (answered -0.0390 [-0.0516, -0.0266],
  margin -0.05). At 0.8: Vendi +0.71 [+0.60, +0.81], energy coupling +0.010 [+0.002, +0.019], answered
  -0.034 [-0.047, -0.023] (same requests per minute, fewer switches to answer the music during another
  move: 0.94 -> 0.89 per min), identity -0.002 [-0.008, +0.003], every H8 margin vs B v1 kept.
- C-multi v1.2: FAILS at every beta. 0.5: G1 only (A-B-A readable vs B v1 -0.0079 [-0.0101, -0.0059],
  margin 0.01, missed by 0.0001). 0.8 / 1.0 / 1.2: G4 only (identity - beta 0: -0.0043 [-0.0167,
  +0.0080]; -0.0041 [-0.0164, +0.0085]; -0.0009 [-0.0136, +0.0125]): the team's identity is too
  variable to show non-inferiority at 0.01 (not shown to be worse). Everything else improves or holds
  at 0.8-1.2: Vendi +1.37 to +1.57, answered +0.020, steady readable +0.002, saturation lower.
- The range rule alone (v1.2 beta 0 - v1.1): no measurable cost (Vendi -0.004 [-0.010, +0.001],
  identity -0.0002 [-0.002, +0.002], readable, energy coupling and answered unchanged); it removes the
  frozen v1.1's compositions outside the range (A-B-A: 0.75 s per playlist on average -> 0).
- DECISION (pre-registered rule: a beta must pass G1-G7 for BOTH controllers): no beta passes, so F64
  FAILS. The intensity direction stays as frozen (beta 0) in every controller. Two of the deciding
  margins were missed by small amounts (0.0001 and 0.0003 at the lower end of the interval); this is
  reported as such, the rule is not changed afterwards.
- Pre-registered: the blind intensity-only test is still run for every beta (reported, not deciding).
- Open, NOT decided (would be a new, post-hoc step, to be declared as such): a per-controller choice
  (C v1 alone passes at beta 0.8); adopting the v1.2 range rule as a fix of C-multi v1.1.

### F64 - Blind intensity-only test - PLAN fixed before running (3 Dec)
- Script checks/check_visibility_intensity.py (same protocol and code as check_visibility.py: A's look
  for the four quadrants, 4 s smooth move, drift 0, Realtime on, same answers, scoring, verdicts and
  validity rule). Seed 64. Moves: BUILD / RELEASE along PURE_AROUSAL + beta * texture_motion, k = 0.05
  and 0.10, beta in {0, 0.5, 0.8, 1.0, 1.2}: 10 moves, each played once on each starting look (2 BUILD,
  2 RELEASE) = 40 trials + 10 catch trials = 50, in 4 blocks of 12-13 (about 35 min). Same single
  observer as F62 / F63. Files runs/visibility_intensity_s64_*.csv.
- Rule (as pre-registered above): a beta is VISIBLE if both steps reach a mean score >= 0.75 (4 trials
  each) in a valid session (false alarms <= 0.25). Reported for every beta; it does not change the
  F64 decision (no beta passed the engineering guard rails for both controllers).
- Expectations (before looking): beta 0 NOT VISIBLE (as F63); k = 0.10 visible from beta 0.8 (turbulence
  0.09, above F63's visible 0.06); k = 0.05 at most uncertain below beta 1.2 (turbulence 0.045 or less).

### F64 - Blind intensity-only test - RESULT (3 Dec)
- Run: runs/visibility_intensity_s64_20261203_192735_all.csv, 50 trials, seed 64, drift 0, same
  observer. Session VALID: false alarms 0 / 10.
- Mean score per step (4 trials each), k = 0.05 / 0.10: beta 0: 0.00 / 0.00; 0.5: 0.00 / 0.25;
  0.8: 0.00 / 0.38; 1.0: 0.12 / 0.88; 1.2: 0.00 / 0.50. No beta is VISIBLE (both steps >= 0.75): the
  small step (k = 0.05, turbulence up to 0.065) is not visible at any beta. The large step is VISIBLE
  only at beta 1.0, UNCERTAIN at 0.8 and 1.2 (not monotonic in beta: 4 trials per cell, and in this
  plan base and sign are not balanced within a cell, e.g. the RELEASE trials on Q4 were the weakest).
  When something was seen it was named turbulence (identification 9 / 12).
- Against the expectations written before: beta 0 not visible, as expected; k = 0.05 not visible, as
  expected; k = 0.10 visible from beta 0.8: NOT met (0.8 uncertain, 1.0 visible, 1.2 uncertain).
- F64 CONCLUSION: fails on both pre-registered criteria (no beta passes the guard rails for both
  controllers; no beta has both steps visible). The intensity direction stays as frozen (beta 0) and
  the intensity layer is reported as not visible on Design 2 at C's sizes. What the two tests show
  together: a BUILD becomes visible only from about turbulence 0.11 per step (beta 1.0, k = 0.10);
  at that beta the single agent keeps every guard rail on training songs, the team does not show
  identity non-inferiority. Any use of this (a single-agent beta, dropping the small step) would be a
  new post-hoc step, to be declared and confirmed separately. Not decided.

### F64 - CLOSED (3 Dec)
- Engineering: FAIL. Visual: FAIL. Decision: no beta adopted; the intensity layer stays as frozen
  (beta 0) in every controller; C-multi v1.1 stays as frozen (the v1.2 range rule is not adopted).
- Limitation recorded: BUILD / RELEASE are not reliably perceptible on Design 2. The layer is correct
  in control space and follows the music, but the sizes compatible with the controllers' guard rails
  are below what the eye sees. Order of magnitude needed: about turbulence 0.11 per step (beta 1.0,
  k = 0.10), compatible with the single agent's guard rails on training songs but not shown for the
  team (identity).
- Not pursued: a single-agent beta 1.0 without the small step (post-hoc; it would also give C-single a
  treatment of intensity the team cannot use, making the two less comparable). Kept as possible
  future work / exploratory note.

### F66 - Visibility of the weak moves on the FINAL visual engine - PRE-REGISTRATION (7 Dec)
- Why: F62, F63 and the F64 blind test ran on an engine set at cook rate 30 with Realtime on, i.e.
  half the per-frame motion of the original patch (found on 6 Dec; the engine is now closed: cook
  rate 60, Realtime off, rendered at nominal speed, speed top slowed to 3/4, colour-delay caches
  fixed; artistic_analysis.md). What was VISIBLE there is ASSUMED to stay visible on the final engine
  (twice the per-frame motion per second, the cache fix only adds image): stated as an assumption, not
  re-measured. What was NOT visible cannot be carried over: it is re-measured here.
- Moves (definitions of check_visibility.py, unchanged): intensity k = 0.05 and 0.10 (BUILD / RELEASE
  of the frozen C v1, beta 0), single density, single palette, single speed (0.06 each). Each move
  twice (two starting looks, opposite signs), 3 catch trials (25 %), 13 trials, random order, seed 66.
- Protocol as F62 / F63 (A's look for the four quadrants, 4 s smoothstep move starting between 4 and
  8 s, 20 s observed, drift 0, the shared Smoother), but RENDERED on the final engine: each trial is a
  20 s video (look settled before recording), named only by its number; the truth in
  runs/f66_plan.csv, not opened before the end. Script checks/check_visibility_render.py. Same single
  observer, same answers and scoring (s 1, f 0.5, n 0), same verdicts (mean >= 0.75 VISIBLE, <= 0.25
  NOT VISIBLE, otherwise UNCERTAIN), same validity rule (catch false alarms <= 0.25).
- Known limitation kept: at drift 0 speed has almost no velocity cue (no field slide, no rotation of
  the birth sphere); speed is judged in stage 2 at the engine drift.
- Expectations (before looking): intensity 0.05 NOT VISIBLE; intensity 0.10 NOT VISIBLE or UNCERTAIN;
  density NOT VISIBLE (instance count does not depend on the frame rate); palette UNCERTAIN (the cache
  fix gives back the colour fringes that carry the hue); speed UNCERTAIN (the flow per second is
  doubled, but no field or rotation cue at drift 0).
- Consequence: the verdicts replace the F62 / F63 / F64-blind ones for these moves when the thesis
  speaks of the final artwork. The F64 decision does not change (closed: for beta > 0 the engineering
  guard rails already failed); only the visibility of the frozen intensity layer is re-measured.

### F66 - Visibility of the weak moves on the final engine - RESULT (7 Dec)
- Run: runs/visibility_f66_20261207_014529.csv (13 rendered trials, seed 66, same observer).
  Session VALID: false alarms 0 / 3. (Render note: t10 was first computed at about 3 frames per
  second, TouchDesigner busy, and stopped after 392 s; it was rendered again in full, 2160 frames, as
  the others; renders are frame-exact whatever the computing speed.)
- Mean score per move: intensity 0.05: 0.00, intensity 0.10: 0.00, density 0.25, palette 0.00,
  speed 0.25: all NOT VISIBLE. Identification 1 / 2.
- Against the expectations written before: intensity 0.05 and 0.10 and density as expected; palette
  (expected uncertain) and speed (expected uncertain) worse than expected: NOT VISIBLE.
- Conclusion: on the final engine too, the frozen intensity layer (BUILD / RELEASE at C's sizes),
  density alone, palette alone at 0.06 with a smooth move and speed alone at drift 0 are not visible.
  The F64 limitation holds for the final artwork. The moves found visible in F63 are assumed to stay
  visible (not re-measured, see F66 pre-registration).

### F65 - Stage 2: do the controllers' differences reach the viewer on real music? - PRE-REGISTRATION (7 Dec)
- Question: beyond single moves (F62-F64, F66), when the controllers run on real music for whole clips,
  are their differences visible, and how do the versions compare artistically?
- Stimuli: rendered on the FINAL engine (cook rate 60, Realtime off, nominal speed, drift 1.0 for
  every condition, speed top at 3/4, cache fix; repeatability: two renders of the same rows are
  identical frame by frame). Controls computed with the evaluation code (stage2.make_stream: same
  frames, controller and shared Smoother as the evaluations; 30 fps values interpolated to 60 rows
  per second). Piano audio rendered from the MIDI (FluidR3 GM, one fixed gain). Training songs only,
  plan stage2.plan() with seed 65, no song used twice (list and truth in runs/stage2_plan.csv, written
  by render_stage2.py and not opened before the end).
- Stage 2a, 20 pairs (blocks 1-2): A vs B v1, B v1 vs C v1, C v1 vs C-multi v1, C-multi v1 vs C-multi
  v1.1, 4 steady clips each (one per quadrant, 25-45 s), plus 4 catch pairs (the same condition
  twice: the same render shown twice), random order, random order of the two versions in a pair.
  Stage 2b, 4 pairs (block 3): C v1 (memory) vs C-layers (no memory) on 4 A-B-A training playlists.
- Each pair is one video: first version, 2 s black, second version, same music; the pair may be
  replayed before answering. Questions: (1) "were they different?" s 1 / f 0.5 / n 0 (primary);
  if s or f: which follows the music better, which develops more with changes that look intended,
  which is more fluid, which is preferred as an artwork (1 / 2 / =); in 2b also: when the first
  emotion returns, in which does the last part resemble the first part more (1 / 2 / =).
- Rules: session VALID if catch false alarms <= 0.25 (mean score of the catch pairs). Per comparison,
  mean "different" score over its pairs: >= 0.75 VISIBLY DIFFERENT, <= 0.25 NO RELIABLE DIFFERENCE,
  otherwise UNCERTAIN. Preferences reported as counts only (single observer, 4 clips): no winner is
  declared. Same single observer as F62-F66 (the author), a limitation.
- Expectations (before any render is seen):
  A vs B v1: UNCERTAIN (A follows the noisy 2 Hz estimate with small changes, mostly of controls that
  are weak alone; B holds); if different, B judged more fluid.
  B v1 vs C v1: VISIBLY DIFFERENT (C's DEVELOP / CONTRAST moves, visible in F63, every few seconds);
  C v1 judged to develop more; preference open.
  C v1 vs C-multi v1: VISIBLY DIFFERENT (different and larger joint moves); C-multi judged to develop
  more; fluidity and preference open.
  C-multi v1 vs v1.1: UNCERTAIN or VISIBLY DIFFERENT: their intensity layers are invisible (F64, F66),
  but v1.1 changes the team's scheduling, so the creative moves differ too; no systematic preference.
  This comparison therefore does NOT test the visibility of the intensity layer.
  Catch: NO RELIABLE DIFFERENCE.
  2b memory: UNCERTAIN "different"; recall question: C v1 chosen in at least 3 of 4 pairs only if the
  RETURN survives the field's own evolution at drift 1.0, which may mask it.
- Fixed: no change to Design 2, the engine or the controllers during the test.

### F65 - Stage 2: do the controllers' differences reach the viewer on real music? - RESULT (9 Dec)
- Run: 24 rendered pairs (render_stage2.py, 7-8 Dec, 2 h 09 min; every pair checked: duration = 2 x
  clip + 2 s, audio present), blind test in 3 blocks (runs/stage2_20261208_163050_b1.csv,
  runs/stage2_20261209_135410_b2.csv, runs/stage2_20261209_141438_b3.csv), same single observer.
  Summary: python stage2_test.py --summary. The answer key (runs/stage2_plan.csv) was opened only
  after the three blocks.
- Session VALID: catch pairs (same render twice) mean "different" 0.12 (n, f, n, n; one "maybe" on
  A | A).
- Mean "different" per comparison (4 pairs each; >= 0.75 VISIBLY DIFFERENT, <= 0.25 NO RELIABLE
  DIFFERENCE, otherwise UNCERTAIN):
  C v1 vs C-multi v1: 0.88 VISIBLY DIFFERENT (s, s, s, f).
  A vs B v1: 0.50 UNCERTAIN.  C-multi v1 vs v1.1: 0.50 UNCERTAIN.
  B v1 vs C v1: 0.38 UNCERTAIN.  2b memory, C v1 vs C-layers: 0.38 UNCERTAIN.
- Preferences (counts only, pairs judged different; the four questions were almost always answered
  the same way within a pair, so they behave as one overall judgement, not four):
  C v1 vs C-multi v1: C v1 preferred for music, development and as an artwork in 4 / 4 pairs, more
  fluid in 3 / 4; C v1 was shown first in 2 pairs and second in 2, so order does not explain it.
  A vs B v1: A preferred on every question in the 3 pairs judged different (A first once, second
  twice).
  C-multi v1 vs v1.1: v1 preferred on every question in the 3 pairs judged different (v1 first twice,
  second once).
  B v1 vs C v1: B v1 2, C v1 1 (development: B v1 3); C v1 was shown FIRST in all three judged pairs,
  so this count is confounded with order.
  2b memory: C-layers preferred in the 2 pairs judged different, C v1 in none; C-layers was second in
  both (confounded with order). Recall ("in which does the last part resemble the first part more"):
  C-layers 2, equal 2, C v1 0.
- Order: over all preference answers, second version 41, first 23, equal 32: a recency tendency. The
  randomised order left two comparisons unbalanced among the judged pairs (B v1 vs C v1, memory); their
  preference counts are not interpretable.
- Note field: three entries are single digits ("1", "1", "2"), matching the last answer of the pair:
  typed at the note prompt by mistake, no content.
- Against the expectations written before:
  A vs B v1 UNCERTAIN: as expected; "if different, B more fluid": NOT met (A more fluid 3 / 3).
  B v1 vs C v1 VISIBLY DIFFERENT: NOT met (0.38). On whole clips at drift 1.0, C v1's development
  moves, visible one at a time in F63 at drift 0, do not reliably separate it from B v1.
  C v1 vs C-multi v1 VISIBLY DIFFERENT: as expected; "C-multi judged to develop more": NOT met, the
  opposite (C v1 4 / 4).
  C-multi v1 vs v1.1 UNCERTAIN or VISIBLY DIFFERENT: as expected (0.50); "no systematic preference":
  v1 3 / 3, a count on 3 pairs.
  Catch NO RELIABLE DIFFERENCE: as expected. Memory UNCERTAIN: as expected; recall: C v1 never chosen,
  so the RETURN is not perceived at drift 1.0 (the masking stated before).
- Conclusion (scope: one observer, the author, 4 clips per comparison, training songs, final engine):
  the only controller difference that reliably reaches the viewer on real music is C v1 vs C-multi v1,
  and there the team's larger joint moves (offset size 0.143 vs 0.072, path 2.77 vs 0.99 in E5) are
  judged worse, on every question, whatever the order. The higher control-space variety of C-multi
  (Vendi +69%, F59) does not translate into a preferred artwork for this observer. B v1 vs C v1, A vs
  B v1, the two team versions and memory are not reliably distinguishable on whole clips at drift 1.0.
  Not established: preferences of other viewers (single observer), and the role of drift 1.0 in
  masking C v1's development and the RETURN (drift was fixed for every condition and not varied).
- Pre-registered: no change to Design 2, the engine or the controllers follows from this test.
  Reported as it is; any follow-up (other observers, a lower drift, a smaller team amplitude) is a
  new step, to be declared as such.

### F67 - The four controllers side by side on music (engine v2) - PRE-REGISTRATION (9 Dec)
- Why: F65 showed the two versions one after the other. With 25-45 s clips this loads memory, and the
  observer chose the second version more often (41 vs 23 preference answers); only C v1 vs C-multi v1
  separated. To judge which controller works best as an artwork, the four versions are shown at the
  same time, in sync, on the same music. A new step, declared after F65; F65 stays as reported.
- Engine: v2 (artistic_analysis.md, 9 Dec), closed. Repeatability checked again on v2 before the
  renders (checks/check_repeat.py), because the turbulence lag keeps a state (it converges during the
  10 s settle).
- Stimuli: f67.py, seed 67. 8 steady TRAINING clips (2 per quadrant, 25-45 s), no song used in stage 2
  or in the look clips, no song twice: g01-g08 = Q2_sEQf5lcnj_o_3, Q4_sA9ac1rod84_0, Q4_VCSDjQxAJzc_1,
  Q3_qRceKZtwRWA_1, Q2_EtAbPc20mn8_0, Q3_qlbazHayULg_3, Q1_2Z9SjI131jA_2, Q1_wnB2cjd6zbE_0. Each clip
  rendered with A, B v1, C v1 and C-multi v1 (same input and seed for the four: 6801-6808), cropped to
  the square around the sphere, in a 2 x 2 grid (W top left, X top right, Y bottom left, Z bottom
  right; 1080 x 1080, thin grey lines), same piano, in sync. The place of each controller is random
  per clip; the key is runs/f67_plan.csv, not opened before the end of phase 1.
- Phase 1, blind (python f67.py --blind): every grid can be replayed at will; five rankings of the four
  quadrants, best to worst: (1) expresses the emotion of the music, (2) follows the music, (3) develops,
  with changes that look intended, (4) fluid, (5) preferred as an artwork (PRIMARY). Optional note.
- Phase 2, after phase 1 and the summary (python f67.py --reveal): the names are shown, the grids are
  watched again, notes as the artist. Reported separately; not part of the analysis.
- Analysis (python f67.py --summary): per criterion, mean rank per controller (1 = best), first places,
  Friedman test over the 8 clips (k = 4, df 3) and Kendall's W; mean rank per quadrant (position check).
  The ordering on the primary criterion is called CONSISTENT if Friedman p < 0.05; otherwise NOT
  ESTABLISHED. Pairs are described by mean ranks only (no post-hoc tests with 8 clips).
- Expectations (before any grid is seen): C v1 above C-multi v1 on "preferred" and on "develops"
  (from F65); A, B v1 and C v1 close to each other (mean ranks within 0.5 of each other) on every
  criterion; "expresses the emotion": no expected order (the four share A's emotion mapping). A
  CONSISTENT ordering on "preferred" is uncertain with 8 clips.
- Same single observer (the author), a limitation. Fixed: no change to Design 2, the engine or the
  controllers during F67.

### F67 - The four controllers side by side on music (engine v2) - RESULT, phase 1 (10 Dec)
- Run: blind answers runs/f67_20261209_205509_blind.csv (g01) and runs/f67_20261210_125611_blind.csv
  (g02-g08); two empty files from restarts (the video player did not open g02: a VLC instance left
  open; no answer lost). Key runs/f67_plan.csv opened after phase 1. Summary: python f67.py --summary.
- Mean rank (1 = best), first places, Friedman test (8 clips, 4 controllers, df 3):
  PRIMARY, preferred as an artwork: C v1 1.38 (first 5 / 8), B v1 2.75, A 2.88, C-multi v1 3.00;
    chi2 8.25, p 0.041, Kendall's W 0.34 -> CONSISTENT ordering.
  develops: C v1 1.25 (6 / 8), B v1 2.62, A 2.75, C-multi v1 3.38; p 0.009, W 0.48.
  fluid: C v1 1.38 (6 / 8), B v1 2.50, A 2.88, C-multi v1 3.25; p 0.024, W 0.39.
  expresses the emotion: C v1 1.62 (4 / 8), A 2.62, B v1 2.75, C-multi v1 3.00; p 0.154 (not
    established).
  follows the music: C v1 1.75 (4 / 8), B v1 2.62, A 2.75, C-multi v1 2.88; p 0.290 (not established).
- Position: the top row was ranked better. Among the three other controllers, mean rank top row
  2.4-2.6 vs bottom row 2.9-3.3 depending on the criterion. The random placement was not balanced for
  C v1: top row in 6 of 8 grids (X in 5). In the two grids with C v1 in the bottom row (g01 Z, g07 Y)
  it ranked 1 and 2 as preferred, 1 and 1 on development. Its margin over the others (about 1.4 ranks
  as preferred) is larger than the top-row tendency (about 0.6): position does not explain the
  ordering, but may inflate the size of C v1's advantage.
- Notes of the observer: g05 A and B v1 "practically the same"; g06 B v1 "looks like" C v1 "a little
  late"; g08 C v1 and B v1 alike; g07 only A looked different; g03 "particularly clear". 2 of 8 grids
  have the same ranking on all five criteria (F65: the four preference answers were nearly always the
  same within a pair).
- Against the expectations written before: C v1 above C-multi v1 as preferred and on development:
  met. A, B v1 and C v1 close (within 0.5): NOT met, C v1 clearly first; A and B v1 are within 0.13 of
  each other on every criterion except fluidity (0.38). Emotion: no order expected, C v1
  first but not established. A CONSISTENT ordering on the primary criterion (stated as uncertain):
  reached, p 0.041.
- Conclusion (scope: one observer, the author, 8 training clips, engine v2, the four versions seen at
  the same time): the single creative agent C v1 is preferred, judged to develop more and to be more
  fluid, consistently across clips; A, B v1 and C-multi v1 are not separated from each other. With
  F65 (engine v1, one version after the other: B v1 vs C v1 not reliably different, C v1 preferred
  over C-multi v1 4 / 4): side by side, C v1's development becomes a visible and preferred difference,
  and the team's larger moves again rank low. Not established: other viewers; how much of the change
  from F65 is due to the presentation and how much to engine v2 (both changed).
- F67, observer's own reading after phase 1 (stated before the reveal notes): C-multi v1 tends to be
  "cleaner", with fewer folds and less turbulence, and the observer was drawn to fuller, more complex
  developments. POST-HOC check (declared as such, not pre-registered), on the controls the four
  versions sent in the 8 F67 clips (from 5 s): mean turbulence C v1 0.647, B v1 0.593, A 0.590,
  C-multi v1 0.569 (density 0.429 / 0.438 / 0.434 / 0.385; deformation 0.507 / 0.505 / 0.499 / 0.554).
  C v1 has the highest turbulence in all 8 clips. Rank correlation between the turbulence order of the
  four versions and the observer's order, mean over the grids: preferred +0.47, develops +0.58, fluid
  +0.55, emotion +0.38, music +0.35; the most turbulent version (always C v1) was ranked first as
  preferred in 5 of 8 grids. So the observer's ordering follows the amount of folds: in F67 "C v1" and
  "most turbulent" cannot be separated. C v1's moves raise turbulence on average (+0.055 over B v1);
  the team spends its moves on deformation and palette and lowers density. Reading: the preference for
  C v1 may be, in part or in full, a preference for a fuller, more folded image (the observer's taste),
  rather than for its development as such. Not tested: a comparison at equal mean turbulence, and other
  viewers' taste.
- Observer, on the post-hoc check: the ordering given is exactly the ordering of the folds, a bias
  towards fuller and more complicated images. C-multi v1 is more ordered, follows the music well and
  often has less density; it was read as "empty" while it is cleaner. (Consistent with the counts:
  C-multi v1 was ranked first on "follows the music" in 2 of 8 grids, as often as A.)
- Phase 2 (reveal) NOT run: started once and stopped after g01 with no note
  (runs/f67_20261210_133516_reveal.csv); replaced by the observer's overall artistic synthesis with the
  names known (artistic_analysis.md, 10 Dec), reported separately as an artist's judgement.

### F68 - C-neural: choice of the model and its confirmation on the F67 renders - PRE-REGISTRATION (20 Dec)
- Written while the cross-validation (neural/cv.py) was running, before any of its results was read.
  Already seen at that point: the version-1 results on one split (cneural_log.md: TemporalCNN 0.62,
  Transformer 0.62, SSM 0.61, MLP 0.59, GRU 0.56, LSTM 0.54, linear window 0.48 mean R2; opening about
  0.08 for every model) and, from a check of the code, the fold-0 results of LightGBM (mean R2 0.64) and
  MiniRocket (0.52). No cross-validation summary, no per-fold result of the networks, no F67 data.
- Why: nine candidates and nine qualities leave many ways to name a winner after the fact; the rule that
  chooses the model C will use, and the test that confirms it on music never used, are fixed here.
- Candidates: linear window, LightGBM, MiniRocket, MLP, TemporalCNN, GRU, LSTM, Transformer, SSM, as in
  neural/cv.py and neural/classic.py (window 5 s; 5 folds of rows, stratified by kind; seeds 0-2 for the
  networks, seed 0 for LightGBM and MiniRocket). If a tuning step with the same budget for every candidate
  is run before step 4 closes, the rule is applied to the tuned results; the default results are reported too.
- Error (neural/analysis.py): for every row, quality and candidate, the mean squared error of the
  out-of-fold predictions divided by the variance of that quality over all rows; seeds averaged; then the
  mean over the nine qualities, one number per row.
- Choice rule:
  1. Best: the lowest mean error over the 115 rows.
  2. Non-inferior: a candidate whose per-row difference with the best (its error minus the best's) has
     the upper limit of the 95% bootstrap interval over rows (10,000 resamples, seed 0) below 0.02.
  3. Among the best and the non-inferior candidates, the fastest to run in C is chosen: the time to
     predict 1,000 windows, median of 20 repetitions, on the training PC, same script for every candidate
     (on CPU or GPU, whichever is faster for it). C queries the model for every candidate plan, so speed
     is part of its usefulness.
  Reported in any case: the full table, Wilcoxon p and share of rows better against the best, errors by
  kind of row.
- Final model: the average of the models of the chosen candidate already trained in the cross-validation
  (5 folds x its seeds), none of which has seen F67; no retraining. The linear window for the comparison
  on F67: the average of its 5 fold fits.
- Qualities C's critic may use: those for which the final model has R2 >= 0.30 both on the controller
  rows of the cross-validation (A, B v1, C v1, C-multi v1: the kind of data F67 contains; R2 over their
  instants) and on F67. The others are reported as not predictable from the last 5 s of controls and are
  not used to judge plans.
- F67 data: the 32 versions (8 clips x A, B v1, C v1, C-multi v1; plan in runs/f67_plan.csv, which may be
  read now that F67 is over) re-rendered one by one with the dataset pipeline (neural/render_night.py:
  same reset and settle, central square, 720 px, crf 18); controls regenerated with
  blind_tests.stage2.make_stream from the clip, seed and controller of the plan; qualities measured with
  neural/measure_dataset.py; instants with less than 5 s of history skipped, as in the dataset. Before
  any prediction is looked at: a few re-rendered frames compared by eye with the same moment in the F67
  grid, and every quality checked to lie within the range of the dataset.
- Unit on F67: the clip (8). The four versions of a clip share the music, so they are not independent.
  Error per version as in the cross-validation (same variance of the dataset as scale), averaged per clip.
- Criteria on F67:
  - PRIMARY: the final model has a lower error than the linear window: the 95% bootstrap interval over
    the 8 clips (10,000 resamples, seed 0) of (linear error - model error) lies above 0.
  - SECONDARY, transfer to new music: the final model's mean R2 on F67 is not lower than its mean R2 on
    the controller rows of the cross-validation by more than 0.10.
  - CONFIRMED if both hold; PARTLY CONFIRMED if only the primary holds; NOT CONFIRMED if the primary fails.
- If not confirmed: reported as it is. F67 is not used to choose another model or to retrain; a diagnosis
  may follow on training rows only.
- Expectations (before any cross-validation result): the best is a network with temporal structure
  (TemporalCNN, Transformer or SSM) or LightGBM, and at least one other of these is non-inferior to it;
  MiniRocket below them; opening below R2 0.30 for every candidate; on F67, R2 a few hundredths lower than
  on the controller rows of the cross-validation, more for jerk and evolution.
- Fixed during F68: engine v2, the nine measures, the dataset, the folds.
- Addendum (20 Dec, 21:20 UTC), written while neural/tune.py was running and before any tuned result
  of the competing candidates was read: default or tuned settings, per candidate.
  - Read at this point: the full default cross-validation (all nine candidates, per-row analysis:
    cneural_log.md) and the tuned MLP only (mean R2 0.580 against 0.590 with default settings, lower in
    every fold). Nothing of the tuned TemporalCNN, GRU, LSTM, Transformer, SSM or LightGBM.
  - Why: the tuned MLP is worse than the default one. The search trains on half the fit windows for at
    most 60 epochs and prunes slow starters, so it can favour settings that learn fast but overfit with
    full training; and it selects on about 14 stop rows. The tuned result is therefore not automatically
    the better one, and choosing between default and tuned by looking at the test rows would break the
    rule above.
  - Rule: for every tuned candidate, the settings used in the choice rule are those with the lower stop
    error after full training: mean squared error on the normalised qualities of the stop rows, mean
    over the 5 folds and the seeds. Networks: the saved fold models of both runs (cv and cv_tuned)
    predict the stop rows of their fold (neural.cv.fold_data, deterministic). LightGBM: both settings
    refitted with seed 0 on each fold (deterministic, about a minute) to read the stop error. A tie keeps
    the default settings. MiniRocket and the linear window have no tuning and enter as they are.
  - Known bias: the tuned settings were selected on these same stop rows, which favours them slightly.
    Accepted, because the only alternative would be the test rows.
  - Then the choice rule above is applied unchanged to the out-of-fold test predictions of the chosen
    settings. The default and the tuned results are both reported for every candidate.
- Clarification of step 3 (22 Dec), written after the per-row results of the chosen settings and before
  any timing was run.
  - Best and non-inferior: LightGBM (tuned settings), SSM (tuned), TemporalCNN (default), Transformer
    (default; upper limit 0.019).
  - "The time to predict 1,000 windows" is measured on the final model as C will run it: the average of
    all its fold models (networks: 5 folds x 3 seeds = 15 models; LightGBM: 5 fold models of 9 boosters,
    seed 0), including LightGBM's summary features and the return to original units. Same 1,000 real
    windows for every candidate, 3 warm-up calls, median of 20 repetitions; networks on CPU and GPU,
    LightGBM on CPU; each candidate keeps its faster device. One fold model is timed too and reported.
  - Times within 10% of each other count as a tie; a tie goes to the candidate with the lower per-row
    error.

### F68 - C-neural: choice of the model and its confirmation on the F67 renders - RESULT (22 Dec)
- Settings (addendum): tuned for GRU, LSTM, SSM, LightGBM; default for MLP, TemporalCNN, Transformer (stop
  error; the stop rows agree with the test rows on the direction for six candidates of seven).
- Choice rule: best LightGBM (tuned, per-row error 0.361); non-inferior SSM (tuned, 0.371, upper limit
  0.015), TemporalCNN (0.374, 0.017), Transformer (0.375, 0.019). Fastest final model on 1,000 windows:
  TemporalCNN 65.9 ms (GPU), Transformer 202.1, LightGBM 256.6 (CPU), SSM 602.4. Chosen: TemporalCNN with
  default settings; final model the average of its 15 fold models.
- F67 (32 versions re-rendered, eye check and range check passed before any prediction): PRIMARY holds
  (linear - model 0.053, 95% interval over the 8 clips [0.032, 0.080], better in 8 of 8 clips); SECONDARY
  holds (mean R2 0.601 on the controllers' rows of the cross-validation, 0.605 on F67). CONFIRMED.
- Critic qualities (R2 >= 0.30 on both): brightness, density, warmth, folds, depth, motion, evolution. Not
  usable: opening (0.12 / 0.15: the engine's own fast variation, not set by the controls; cneural_log.md)
  and jerk (0.26 / 0.15).
- Expectations written before the cross-validation, checked: the best is LightGBM and other candidates are
  non-inferior (as expected); MiniRocket below them (yes); opening below 0.30 for every candidate (yes); on
  F67 R2 a few hundredths lower than on the controllers' rows, more for jerk and evolution (no: equal on
  average; jerk lower, 0.15 against 0.26; evolution equal).
- Details, tables and the interpretation of the model: cneural_log.md (22 Dec).

### F69 - C-neural: C judges its plans on the predicted image (step 5) - PRE-REGISTRATION (24 Dec)
- Status: FIXED on 24 Dec after review, before anything of C-neural was built or run. A change before the
  first run is recorded here as a dated amendment.
- Question (RQ6): when C judges its plans on what the viewer will see (the learned model of F68) instead of
  on the control values, do its development moves reach the eye, without losing what C v1 keeps (emotion
  readable from the controls, coupling with the music)?
- Why: on the final engine some of C's moves are not visible (F66: palette alone, density alone, speed
  alone, the intensity layer at C's sizes). C v1's critic counts a DEVELOP or CONTRAST as fully realised
  when the controls move by 0.10 (critic.py, desired_change), whatever the image does.
- C-neural v1 = C v1 (C_MEMORY, every number copied; frozen files unchanged; new code in its own module)
  with only these changes:
  1. Prediction of the image: for every candidate, the control trajectory the hand-built world model
     already computes over the plan is appended to the last 5 s of controls sent (10 per second); the
     final model of F68 (average of the 15 TemporalCNN fold models) predicts the 7 critic qualities
     (brightness, density, warmth, folds, depth, motion, evolution) at the end of the plan, for the plan
     and for hold (current offsets kept), member by member.
  2. Goal of DEVELOP and CONTRAST, the visible change V = max over the 7 qualities of
     max(0, |D_q| - S_q) / sigma_q, where D_q is the mean over the 15 members of (plan - hold), S_q their
     standard deviation (prudence: only the change the members agree on counts), sigma_q the engine's
     own variation of the quality: the residual standard deviation of the model on the controllers' rows
     of the cross-validation (out of fold, seeds averaged): brightness 0.0155, density 0.0797, warmth
     0.0123, folds 0.0076, depth 0.0937, motion 0.0093, evolution 0.0184. goal = min(1, V): full when the
     change stands one sigma_q above the image's own variation in at least one quality. It replaces
     min(1, |change of controls| / 0.10).
  3. Image limits, a hard rule like the control limits: a plan is rejected if it pushes a predicted
     quality outside the 5-95% range of that quality on the controllers' rows of the dataset further than
     hold already is (upper: "too full"; lower: "empty"). Ranges: brightness 0.077-0.237, density
     0.356-0.849, warmth -0.108-0.113, folds 0.026-0.064, depth 0.608-0.995, motion 0.020-0.086,
     evolution 0.045-0.144.
  4. Everything else identical: perception (B v1), goals and their triggers, candidates, beat timing,
     memory, the emotion, control-limit and speed rules, the other score terms and their weights.
  No free parameter is tuned: 1 sigma_q, one standard deviation of prudence and the 5-95% range are fixed
  here from training data only.
- Conditions: C v1 (reference); C-neural (TemporalCNN). Exploratory, for the visual test only:
  C-neural-LGBM (the same with the LightGBM final model of F68, its own sigma_q and ranges computed the
  same way) and, if decided at the checkpoint of 15 January, C-multi-neural (C-multi v1 with changes 1-3).
- Procedure: smoke test (training, a few clips); the control-level evaluation on training songs (the E5
  inputs and code: steady clips seeds 2000+, A-B-A playlists seeds 4000+); T1. Changes allowed after the
  training run: bug fixes only, recorded here before the held-out run; any other change gets a new name.
  Then the held-out evaluations ONCE (T2-T4), then the visual test (T5).
- T1, verification on training songs (the check against a planner that exploits the model's errors): 16
  training steady clips (4 per quadrant, seed 69) run with C-neural, rendered with the dataset pipeline
  and measured. Criteria: (a) the model's per-row error on these renders, computed as in neural.analysis,
  is not higher than on the controllers' rows of the cross-validation (0.284) by more than 0.05; (b) for
  the accepted DEVELOP and CONTRAST moves, the correlation between the predicted and the measured change
  over the move (max over the 7 qualities, in sigma_q) is above 0. If T1 fails, C-neural is not frozen:
  diagnosis on training songs only, a new name, this entry amended before any held-out run.
- T2, control level, held-out (val + test songs, the E5 inputs), H11: non-inferiority of C-neural against
  C v1 with the margins of E5 (F58 H8): steady readable 1 pp, music r speed / density 0.02, palette jitter
  +0.001; A-B-A readable 1 pp, readable 4-10 s after a change 2 pp. Paired bootstrap, 10,000 resamples,
  seed 0. Reported, not tested: Vendi, identity, offset size and path, effort, moves per minute by goal,
  share of DEVELOP / CONTRAST plans rejected by the image limits.
- T3, image level, held-out, H12 (PRIMARY): 24 held-out steady clips (6 per quadrant, seed 69), run with
  C v1 and C-neural (same clip, seed and inputs), rendered and measured. For each accepted DEVELOP or
  CONTRAST move, the measured change over the move (max over the 7 qualities, in sigma_q, measured at the
  start and at the end of the move); one mean per clip and condition. H12: C-neural - C v1 > 0, the 95%
  bootstrap interval over the 24 clips (paired, 10,000 resamples, seed 0) above 0.
- T4, blind visibility test on the final engine at drift 1, H13: 12 accepted development moves of each
  condition, drawn at random (seed 69) from the T3 runs, plus 6 catch trials (the same moment without the
  move), 30 trials, random order, named only by number. Each trial is 14 s, rendered with the look and the
  music-driven part of the controls held at their values of that moment, so that only the move changes
  the controls (the engine keeps its own motion at drift 1); the move starts at 4 s. Same format as F66, so
  that the result compares directly with it. Question and scoring as F62 / F66 ("did the image change?":
  s 1, f 0.5, n 0). Valid if at most 1 of the 6 catch trials is scored above 0. H13: mean score of
  C-neural's moves > C v1's (95% bootstrap interval over the trials above 0). It measures the move in
  isolation, not the whole artwork with its music (that is T5).
- T5, blind visual comparison (exploratory): 8 new held-out clips (not in the dataset, not in F67, 25-45
  s, two per quadrant, seed 69), each rendered with C v1, C-neural, C-neural-LGBM and a fourth condition
  (C-multi-neural if decided on 15 January, else C-multi v1), in 2 x 2 grids with random positions, ranked
  on the five F67 criteria. Reported: mean ranks, Friedman p, share of grids where C-neural ranks above
  C v1 on "develop" and on "like".
- Expectations, written before anything is run: T1 passes (the error on C-neural's renders close to the
  cross-validation's); H11 holds (the emotion rules are unchanged); H12 holds, with fewer moves of palette
  or density alone; H13 holds but with a modest difference (one observer, 12 moves each); in T5 C-neural
  and C-neural-LGBM rank close to each other (their predictions differ little).
- Known caveats, fixed in advance: a larger visible change may come with larger moves (offset size and path
  reported next to H12, as in F58); the image limits may reduce the number of development moves (reported);
  sigma_q contains the model's error as well as the engine's variation, so the threshold is conservative;
  T4 removes the music-driven part to isolate the move, so it measures the move, not the whole artwork.
- Amendment (25 Dec, after the smoke test on two training clips, before any evaluation run): the image
  limits (change 3) apply when a new plan is chosen, not when the running plan is re-judged every second.
  Reason: in the smoke test (checks/check_c_neural.py, cneural_log.md) the running plan was declared
  unsafe and replaced 4 times by the image limits in a 33 s clip (C v1: 0), because the predicted image
  moves a little from second to second and a hard rule re-checked every second on a value that moves cuts
  moves short. The limits exist to avoid choosing a "too full" or "empty" plan; the emotion, control-limit
  and speed rules still re-judge the running plan, as in C v1.
- Expectation added (25 Dec, from the same smoke test, before any run): C-neural rarely chooses the
  turbulence move (texture_motion), because the seven qualities barely see turbulence (folds is the best,
  rank correlation 0.37; no simple image statistic isolates it, cneural_log.md), while the observer does
  see those moves (F63) and preferred the more turbulent versions in F67. In T4 C v1's turbulence moves may
  be visible; in T5 C-neural may lose on "like" for this reason. T3 measures change with the same seven
  qualities the critic uses, so it tests that the predicted change comes true on the renders, not that it
  is seen; T4 is the test by eye.
- Clarification (25 Dec, before any T1 run): the T1 clips are steady clips of 25-45 s (as F65 / F67), one per
  song, from training songs used neither in the dataset nor in F67 (neural/render_sets.py, t1); the moves'
  start and duration come from the decisions of the run that is rendered (saved next to its controls).
  Smoke test after the amendment: no running plan interrupted by the image limits (Q3 clip: 0, was 4).
- Clarification (25 Dec, before any T3 run): the T3 clips are 24 held-out steady clips of 25-45 s (val 13,
  test 11), 6 per quadrant, one per song, from songs used neither in the dataset, nor in F67, nor in T1
  (neural/render_sets.py, t3); each clip runs with C v1 and with C-neural on the same seed. The change over a
  move in T1 and T3 is the mean of the 0.5 s before the move starts against the mean of the 0.5 s after it
  ends (max over the 7 qualities, in sigma_q); moves without 0.5 s of defined qualities around them are
  skipped; a clip where one condition has no measurable development move is left out of H12 and counted.
- T1 result (25 Dec): PASSES. (a) per-row error 0.196 against the limit 0.334; (b) correlation 0.43 between
  the predicted and the measured change over 30 development moves (means 1.75 and 2.37 sigma_q). C-neural v1
  is frozen for T2-T5.
- T2 result (25 Dec, held-out, run once): H11 NON-INFERIOR on all six guard rails. Reported: Vendi +1.91
  [+1.45, +2.37], offset path +0.27 [+0.22, +0.32] per minute, identity +0.0009 [-0.0116, +0.0136], contrast
  moves -0.10 per minute, image rejections 7.7 per minute.
- T3 result (25 Dec, held-out, run once): H12 SUPPORTED. Measured change over a development move, mean per
  clip, C-neural - C v1 +0.338 sigma_q [+0.088, +0.576] over 22 clips (2 without measurable moves in either
  condition, left out); C-neural larger in 77% of clips. Moves above 1 sigma_q: 96% for C-neural, 83% for
  C v1. T4 (H13, by eye) follows.
- Clarification (29 Dec, before T4 is drawn or rendered): the 12 moves of each condition are drawn
  (random.Random(69)) from the development moves T3 measured (52 of C v1, 47 of C-neural;
  neural/verify_t3.py, development_moves); the 6 catch trials are 3 moments per condition drawn from those
  24 moves. Each trial re-runs its T3 run (checked to give the controls saved by the render) and takes, at
  the frame where the move starts, the mapping's action (the look of the shown emotion and the music-driven
  part, without the plan's offsets) and the move's own plan; it plays that action with the plan's offsets,
  the move starting at 4 s with its planned duration and held afterwards, through the shared Smoother
  starting on the held look, drift 1, 14 s, after 15 s of settling. The observer is also asked what
  changed, as in F66 (reported only). H13's interval resamples each condition's 12 scores on its own
  (10,000 resamples, seed 0). Script neural/verify_t4.py.
- Clarification (29 Dec, before any T5 render): the 8 T5 clips are held-out steady clips of 25-45 s, 2 per
  quadrant, one per song, from songs used neither in the dataset, F67 nor T3 (neural/render_sets.py, t5:
  pick(("val", "test"), 2, 69) with the T3 songs avoided; val 3, test 5). Each clip is run with every
  condition on the same seed (7500 + i), rendered with the dataset pipeline (neural.render_night --set t5)
  and tiled 2x2 with the clip's piano (neural/verify_t5.py, F67's grid); positions random per grid
  (random.Random(69)); questions, Friedman test and position check as F67. C-neural-LGBM: C-neural with the
  LightGBM final model of F68 (tuned settings, 5 fold models, seed 0; members = the 5 folds) and its own
  sigma_q, computed as for the TemporalCNN (residual standard deviation, out of fold, on the controllers'
  rows): brightness 0.0155, density 0.0796, warmth 0.0111, folds 0.0077, depth 0.0939, motion 0.0093,
  evolution 0.0188; image ranges unchanged (they are measured qualities, not predictions). The grids are
  made once the fourth condition is decided (15 January).
