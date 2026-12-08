# Controller log

## Inputs
- `sources/scenarios.py`: scripted valence/arousal stand-in for Part I (stable, gradual, sudden),
  updates 2x per second with seeded noise (sd 0.1), identical every run. Checked on the
  main machine (`show_scenario.py sudden`): calm 0-20 s, outburst 20-40 s, calm 40-60 s.

## Controller A: reactive baseline (`controllers/reactive.py`)
- Maps the current emotion straight to the six controls every frame; no memory, ignores the visual
  state. Neutral emotion (0, 0) -> all 0.5 (original look).
- Provisional artist mapping:
  speed = turbulence = 0.5 + 0.45 A; density = 0.5 + 0.30 A; feedback = 0.5 - 0.35 A;
  palette = 0.5 + 0.45 V (negative = cold, positive = warm); deformation = 0.5 + 0.30 A - 0.20 V.
- `run_live.py <scenario> [--controller A] [--fps 30] [--dry]`: real-time loop source -> controller ->
  OSC, prints once per second, logs every frame to `runs/<time>_<scenario>_<controller>.csv`.
- Dry run (sudden): calm -> speed ~0.2, feedback ~0.72, palette ~0.6, deformation ~0.27;
  outburst -> speed ~0.85, feedback ~0.22, palette ~0.2 (cold), deformation ~0.87.
- Expected weakness: copies every wobble of the 2 Hz noisy estimate onto the visuals (steps every
  0.5 s) and jumps abruptly at 20 s / 40 s. This is what B must smooth without lagging too much.

## 2026-10-22 - end of session
- Condition A v1 FROZEN for simulated inputs (details: conditionA_literature.md).
- New in code: core/smoothing.py (shared smoother), music scenario in sources/scenarios.py,
  run_live.py --no-smooth + raw_/sent logging, palette_hue_v8.glsl (v8.1, pasted in TouchDesigner).
- To do: save TouchDesigner as design2_controls_v2.toe.
- NEXT: Condition B design, step 1 = literature check (originals only; LIT/ADAPT/ARTIST), then decide
  B's history, derived quantities (trend, persistence, rate of change, variability), behaviour, then code.
  B definition: recent affect + music history + current visual state -> decision (not "A + more smoothing").
  Control condition to add: A + stronger smoothing with delay matched to B.

## 2026-10-24/25 - Condition B draft v0
- B literature: two rounds, originals only (notes/conditionB_design.md: protocol, sources by area, labels,
  corrections, parameter table, professor questions).
- New: controllers/stateful.py (B draft: REMEMBER -> DESCRIBE -> DECIDE HOLD/TRACK -> A's mapping),
  "B" in controllers/__init__.py, scenarios spike + buildup in sources/scenarios.py,
  compare_conditions.py (offline A vs B vs delay-matched A_strong, 10 seeds).
- Result (scripted input): B 3x calmer than A, lets 7-17% of 1 s spikes through (A 92-99%), +1-1.3 s delay on
  real sudden changes; A_strong at ~B's delay still 2x jitter and 72-79% spike leakage; build-ups tracked equally.
- Not frozen: windows, confirmation, thresholds, same windows for V and A. Waiting for professor (Monday).

## 2026-10-26 - Evaluation state of the art (after professor feedback)
- New file notes/evaluation_literature.md: verified sources for objective evaluation
  (control step response, Basseville & Nikiforov change detection, 1euro filter jitter/lag,
  Lai warping error, VBench flicker/dynamic degree, van den Burg & Williams F1-with-margin,
  AVEC 2016 CCC + annotation delay, MediaEval 2013 agreement, AV-Align, Beat Align, perceptual
  AV-sync tolerances, Mariooryad & Busso annotator lag).
- Finding: live affective music visualisation is evaluated only subjectively (Graf 2021,
  PerformaVis, Ibanez 2013, Eigenfeldt 2015, In A State). Objective metrics come from neighbouring fields.
- Framework: 4 levels (control signals, rendered video, affect alignment, human study);
  trade-off curves instead of single points; two time scales (events < ~100 ms, emotion in seconds).
- Clarification: AVEC 2016 delays 1.2/1.8 s in conditionB_design.md are averages over 8 modalities;
  for audio: 2.8 s arousal, 3.6 s valence.
- Next: sensitivity sweep (trade-off curves) + 1euro baseline in compare_conditions.py.

## 2026-10-27 - Evaluation round 2 (controllers) + plan
- Added Sec. 2.7 + table 3a "Evaluation v1" to notes/evaluation_literature.md.
- Control engineering precedents: total variation of controller output and IAE (Grimholt & Skogestad,
  PID'12); trade-off curves by sweeping a tuning parameter (SIMC tau_c) = precedent for our sensitivity analysis.
- NIME (McPherson et al. 2016): "jitter" = variation of latency. Ours is a different thing ->
  rename to "output fluctuation"; timing jitter only for the onset -> visual path.
- Plan agreed: evaluation v1 -> sensitivity analysis -> C v1 -> dataset -> artistic research at the end.

## 2026-10-27 (b) - Baseline frozen + audit of compare_conditions.py
- 1€ filter PDF read in full (user upload): compares filters at EQUAL JITTER and measures lag;
  added to evaluation notes. Our A_strong = the dual (equal delay, compare fluctuation).
- Baseline: baselines/v1_pre_feedback_2026-10-27/ (controllers, core, sources, compare_conditions.py,
  run_live.py, baseline_results.txt). Numbers reproduced exactly.
- Audit (notes/evaluation_literature.md Sec. 8): delay is noise-sensitive -> measure noise-free;
  A_strong ~0.5 s faster than B on noise-free delay -> rematch with bisection; spike metric has a
  fluctuation floor -> paired with/without-spike runs; 12 numbers in B -> BConfig.

## 2026-10-27 (c) - External deep-research report on evaluation checked
- Convergent with our framework. Adopted: t_d / t_r / t_s / overshoot names, TV (source: Grimholt &
  Skogestad), CCC zero-lag + best-lag, C metrics (control effort, saturation %, plan error, Vendi, RR).
- Rejected/corrected: "Transient Attenuation Ratio" (not established), Schutz & Lipscomb as AV-sync
  JND (wrong), Chambolle as TV source, 1-3 s ground-truth lag, sweep without CONFIRM.
  Details: notes/evaluation_literature.md Sec. 9.

## 2026-10-27 (d) - BConfig
- controllers/stateful.py: all 12 numbers of B moved into a frozen dataclass BConfig (8 named +
  4 previously hidden: noise_floor 0.05, exit_factor 0.5, settle_window 2.0 s,
  calm_before_learning 4.0 s - the last one was tied to trend_window, now separate).
  StatefulController(config=None) -> BConfig() defaults; BConfig exported from controllers.
- Check: B's six sent controls frame by frame, 6 scenarios x 3 seeds (32,418 frames):
  max difference vs baseline = 0.0. Behaviour unchanged.
- Evaluation v1 frozen (notes/evaluation_literature.md Sec. 10).

## 2026-10-27 (e) - compare_conditions.py upgraded (steps 1-6)
- jitter -> fluct; simulate(noise=...); step_response() (t_d, t_r, t_s, overshoot vs the IDEAL
  target, nan if never reached / not settled; guard for channels that do not change); excess TV;
  two tables; paired spike test with new scenario "spike_none" (same seed -> same noise).
- Result: B has the SAME rise time as A (0.87 / 0.43 s) and a later start (t_d 1.73 / 1.60 s):
  B waits, then moves as fast as A. A_strong (x2/x3) rises slowly (t_r 1.77 / 1.33 s). This is the
  step-response signature that separates B from smoothing.
- Paired spike: A 0.918 / 0.993, A_strong 0.713 / 0.811 (identical in every seed: linear),
  B 0.073 / 0.225 but ALL-OR-NOTHING: in seeds 0 and 6 the arousal spike passes at ~85%.
  Cause (traced): B was ALREADY IN TRACK before the spike, because of noise: the noise estimate is
  still 0 (it needs 4 s of continuous calm), so the threshold stays at the 0.20 minimum (= 2 sd of
  the noise); the ramp shortcut (noise_floor 0.05) can fire on noise; and the TRACK exit
  (|slope| x 4 s < 0.5 x threshold for 1 s) is hard to satisfy with noisy slopes -> B gets stuck.
  -> needs a change-detection false-alarm metric (time in TRACK / TRACK entries on unchanging input)
     and is a target for the sensitivity analysis. B NOT changed yet (baseline stays).
- Measured on spike_none (input never changes), arousal dimension, seeds 0-9: B is in TRACK
  0-26% of the time (mean ~15%), with 0-5 false TRACK entries per 60 s. = false alarms.

## 2026-10-27 (f) - notes/thesis_findings.md
- New file: 27 findings (F1-F27) from all logs so far, in the form assumption -> evidence -> cause ->
  decision -> result -> thesis section. Add a block for every new finding.

## 2026-10-27 (g) - Evaluation v1 implemented in compare_conditions.py (steps 6B-8)
- Tables: RESPONSE (t_d, t_r, t_s, overshoot; noise-free, ideal target), STABILITY (fluct, exTV),
  SPIKES (paired; mean/median/max), TRACKING (MAE, RMSE, CCC on buildup), CHANGE DETECTION (B only:
  false entries/min, TRACK fraction on spike_none). Old noisy 90% delay removed.
- A_strong replaced by A_strong@50 and A_strong@90, matched by bisection on the noise-free step.
- Snapshot: baselines/v2_evaluation_v1_2026-10-27/ (code + results.txt). Interpretation: thesis_findings F28.
- Next: sensitivity analysis (trade-off curves; first priority: B's false TRACK entries) + 1€ baseline.
- t90 column added to RESPONSE (permanent check of the @90 match); v2 snapshot updated.

## 2026-10-27 (h) - end of session: sensitivity analysis planned
- Plan: (1) one-at-a-time sweep of the 12 BConfig parameters, (2) save CSV, (3) trade-off curves
  (B vs A's tau sweep, later 1€), (4) grid on the 2-3 influential parameters, knee -> B v1.
  Tuning seeds 100+ for choosing, test seeds 0-9 for reporting.
- Resume at: S0 (run_condition(..., first_seed=0) in compare_conditions.py) and S1 (new file
  sensitivity_analysis.py with sweep("confirm", [0.5, 1, 1.5, 2, 3])); code in the chat of 27 Oct.

## 2026-11-02 - Sensitivity analysis started
- S0 (first_seed in run_condition) and S1 (sensitivity_analysis.py, sweep()) done; output as expected.
- First sweeps: confirm (dead time only; no effect on false alarms above 1 s) and ramp_fit (main source
  of false alarms; also drives build-up tracking). Details: thesis_findings F29.
- S2 done: sensitivity_analysis.py sweeps all 12 parameters, CSV runs/sensitivity_oat_20261102_0031.csv.
  Screening result: thesis_findings F30; metric gaps found: F31 (fluct pooled, hold error, small changes).
- Evaluation v1.1: fluct per calm window + new bias metric; new scenario
  small_steps (sources/scenarios.py) with "followed" share and CCC; measure() has a 5th input; new
  table SMALL CHANGES; sensitivity_analysis.py shows bias / small / TRACK A (width 10). See F31, F32.
- Next: re-run sensitivity_analysis.py (about 5 min) -> new CSV; then S3 plots.
- Re-run OAT with Evaluation v1.1: runs/sensitivity_oat_20261102_0045.csv (51 settings, 299 s).
- S3: plot_sensitivity.py -> 3 figures in runs/figures/. Reading: thesis_findings F33.
- S5 prepared: sensitivity_analysis.py --grid = every combination of trend_window {4,6,8} x
  noise_k {2.5,3} x min_threshold {0.15,0.2,0.25} x ramp_fit {0.5,1,1.5} (54), 20 tuning seeds
  (100-119), confirm and the rest at default; CSV runs/sensitivity_grid_<date>.csv. ~20 min.
  Plain `python sensitivity_analysis.py` still runs the OAT sweep.

## 2026-11-02 (b) - S5-S7: interaction sweep, B v1, one-time test
- S5 grid (54 settings, 20 tuning seeds): runs/sensitivity_grid_20261102_0122.csv (30 min run).
- S6: plot_sensitivity.py <grid csv> prints the Pareto front + knee and writes the _pareto.png.
  Guard rails (worst spike <= 0.33, build-up CCC >= 0.95) -> "robust" chosen: B v1 =
  BConfig(trend_window=6, noise_k=3), defined as B_V1 in controllers/stateful.py; CONTROLLERS["B1"].
- S7: compare_conditions.py now includes "B v1"; test seeds 0-9 run once. Results: F35.
  Snapshot baselines/v3_B_v1_2026-11-02/. Test seeds 0-9 are now used; next test set 1000+.

## 2026-11-02 (c) - Final selection for B v1 written down before the holdout (F36)
- B v1 = minimal change (trend_window 6). Robust renamed B_ROBUST_ALT (secondary). Holdout seeds 1000-1049.
- Code: B_V1 = BConfig(trend_window=6) (minimal), B_ROBUST_ALT = trend_window 6 + noise_k 3; CONTROLLERS
  "B1" / "Brob"; compare_conditions.py --first-seed; smoke test on development seed 0 only (holdout untouched).
- FINAL holdout run (seeds 1000-1049, once, 454 s): results + code in baselines/v4_B_v1_final_holdout_2026-11-02/.
  B v1 frozen. Interpretation: thesis_findings F37.
- Statistics step prepared: stats_holdout.py = paired per-seed comparison on holdout seeds
  1000-1049, 10,000-resample bootstrap 95% CIs, fixed metric set; spike failures = leakage > 0.33
  (threshold fixed before the holdout). compare_conditions.py refactored: tau_for() and
  a_strong_factors() now module-level (output checked identical on dev seed 0).
- Statistics on the holdout done (stats_holdout.py, ~4 min run). Results: thesis_findings F38.
  Condition B finished. Next: Condition C.

## 2026-11-02 (d) - Meeting material
- notes/Parte2_presentazione_IT_nov.pptx (18 slides, Italian, speech in the notes) and
  notes/Part2_summary_since_26Oct.pdf (English, 10 pages, plain-language summary of F20-F38).
  Sources to rebuild them: notes/sources_meeting_nov/ (build.js = pptxgenjs, summary.tex = LaTeX).

## 2026-11-02 (e) - Meeting material: "how B works" overview added
- Deck now 19 slides: new slide 3 "Ripasso: come funziona B" (pipeline Ricorda -> Descrive ->
  Decide -> Mappa, fast music path, HOLD <-> TRACK diagram with entry/exit conditions, notes).
- Summary now 12 pages: new section 3 "Refresher: how B works" (two paths, four steps,
  HOLD/TRACK diagram, two examples, what B v1 changed, what B does not do).
- Sources updated in notes/sources_meeting_nov/ (build.js, summary.tex).

## 2026-11-02 (f) - Meeting outcome
- Professor: material and evaluation approved. His performance dataset is too small ->
  use EMOPIA (Hung et al., ISMIR 2021) for now instead.
- EMOPIA facts (checked): 1,087 pop-piano clips / 387 songs, licence CC BY-NC-SA 4.0 per the authors' GitHub
  README (Zenodo/MusPy say CC BY 4.0; follow the stricter), one Russell quadrant
  label per clip (clips ~32-41 s, cut at cadences; Q1 250, Q2 265, Q3 253, Q4 310), MIDI
  included (auto-transcribed, velocity + pedal), audio only via YouTube links + timestamps.json.
- Consequences: ground truth is piecewise constant (quadrant -> V/A point, numbers to justify);
  real transitions only at clip boundaries; music features from MIDI; B thresholds to re-check.
- Classifier code for a real Part I stand-in: github.com/SeungHeonDoh/EMOPIA_cls (trained on whole clips;
  accuracy on short sliding windows must be measured).

## 2026-11-02 (g) - EMOPIA downloaded and explored
- EMOPIA 2.2 in data/EMOPIA_2.2/EMOPIA_2.2/. explore_emopia.py (stdlib only) checks labels vs MIDI vs
  timestamps, durations, songs, consecutive transitions, tempo column; writes runs/emopia_clips.csv
  (one row per clip, with conflict flag). Results: thesis_findings F39.

## 2026-11-02 (h) - EMOPIA source
- sources/emopia.py: EmopiaSource(playlist) + load_clips, official_split, velocity_range,
  transition_pairs (natural 26, same_song 100). Exported in sources/__init__.py.
- show_emopia.py: 4-panel plot (valence, arousal, loudness, onset) of a playlist -> runs/figures/.
- Choices and numbers: thesis_findings F40.

## 2026-11-02 (i) - Evaluation E1 on EMOPIA prepared
- evaluate_emopia.py: A, B v1, A_strong@50 (x6.3 / x11.5) on EMOPIA with the simulated Part I.
  Ideal target = A's mapping of the TRUE emotion + the REAL music at t. STEADY set = all 1,019 clean
  clips alone (seeds 2000+); TRANSITIONS = natural 26, same_song 100, cross_song 120 (10 per ordered
  quadrant pair, seed 0) (seeds 3000+). Metrics and paired bootstrap CIs fixed before the full run.
- Quick test (--quick, 21 clips + 20 transitions) works; full run launched next.
- Full E1 run done (836 s). Output saved as runs/emopia_eval_20261102_1935_output.txt.
  Interpretation: thesis_findings F41.
- evaluate_emopia.py extended: + A_strong@90 (x2.6 / x4.1), --level (quadrant encoding, for the
  0.3 / 0.7 check), parallel runs (spawn pool, --workers; identical results to serial, checked on
  --quick: A / B v1 / A_strong@50 numbers unchanged). Output file now emopia_eval_L<level>_<date>.csv.
  Planned: full runs at level 0.5 (main), 0.3 and 0.7 (encoding check).
- Full E1 runs at levels 0.5 / 0.3 / 0.7 done. Exact reproducibility vs the first run;
  verdicts identical across levels. Interpretation: thesis_findings F42. E1 finished.

## 2026-11-03 - Direction for C and full roadmap
- C will be a real agent (goal, plan alternatives, world model, critic, memory, receding horizon),
  using B's accepted emotion as fixed input (F43: the gap is development during stable emotion).
- Plan to do everything: C-single -> C-multi (specialist agents: colour / form / motion + coordinator)
  -> C3 (neural world model on rendered-frame descriptors), real Part I estimator, TD recording
  pipeline, human study, writing. Week-by-week plan, gates and cut list: notes/roadmap.md.
- notes/conditionC_design.md v0 written (18 sections + beat prediction + agent framing); literature
  round 1 for C: Musebots, Kinetic Engine, Contract Net, blackboard, ReAct, Reflexion, Colton 2008,
  Dixon & Cambouropoulos 2000, LLM-agent planning survey. Key rule: C-null (agent off) == B.
- conditionC_design.md wording softened: "the progression is ANALOGOUS to reflex /
  state-informed / goal-directed agents"; A and B are controllers, the agent contribution is C.

## 2026-11-03/04 - Working mode for C, steps C-1 to C-3
- Working mode: C is the core of the thesis, so every idea is explained before coding and the code is
  added piece by piece, each piece with its own check script. Each piece is first tested on a copy of
  the project; the runs on the main machine are the reference.
- C-1 beat prediction: controllers/agentic/beat.py + check_beat.py. Results: F44.
- C-2 skeleton: controllers/agentic/agent.py (CreativeAgentController, AgentConfig, C_NULL) +
  check_c_null.py: C-null == B exactly. F45.
- C-3 beat timing: _Commit (stage 4), C_BEAT; first attempt failed, diagnosed, fixed with a faster
  beat tracker (window 3 s, confidence from the last 2 s; BeatTracker(confidence_window=...)).
  check_beat_timing.py. F46.

## 2026-11-05 - Reproducibility fix, checks folder, step C-4 (pieces 1-4)
- sources/emopia.py load_clips: file names sorted case-insensitively. Windows and Linux sorted them
  differently -> transition pairs got different seeds -> slightly different numbers on the
  Linux test copy. Windows results unchanged by the fix (verified), now identical on every OS.
- All check scripts moved to checks/ (package, checks/__init__.py); run from Codes with
  python -m checks.<name>.
- C-4 piece 1 decoder.py + check_decoder (F47); piece 2 plan.py + world_model.py +
  check_world_model (F48); piece 3 critic.py (CriticConfig, Context, Verdict) + check_critic (F48);
  piece 4 planner.py (PlannerConfig, choose_goal, candidates, neutral_part) + agent.py full slow
  loop (C_PLAN) + check_plan (F49). C-null still == B after every piece.
- F43 corrected (seed-0 artefact): B's emotion-driven controls move during stable emotion only
  through false alarms. Development metric changed accordingly (deliberate offsets + Vendi).
- Next: full C-4 evaluation (all clips + transitions, paired bootstrap vs B and C-beat, ablation
  "no critic" = first candidate), metrics fixed before running.
- Reference run of check_c_null, check_critic, check_plan: identical to the test copy (F49 confirmed).
- Next step prepared: evaluate_c.py (E3) + ablation switches in AgentConfig (use_critic=False ->
  RandomChoiceCritic; naive_world_model=True -> WorldModel(naive=True)); the agent now stores the
  world model's prediction of every adopted plan (agent.predictions) for the world-model error.
  Hypotheses and margins pre-registered in thesis_findings F50 before the full run.

## 2026-11-05 - E3 (C-4) full evaluation run + readability diagnosis
- Reference run of evaluate_c.py (319 s): runs/c4_eval_20261105_1908.csv. Results in
  thesis_findings F51: H1 supported (Vendi +79%), H2 partly (readable -2.5 pp fails the 1 pp
  margin; music, jitter, readable-after non-inferior), H3 not supported (random choice not worse
  on the guard rails; critic's effect = timing), H4 null (as flagged).
- Diagnosis on the test copy, training songs only (F52): the loss comes entirely from BUILD /
  RELEASE (arousal offsets held for long stretches; budget 0.20 vs ~0.10 of room left by B's own
  error). Counterfactual variants measured: no BUILD, resolve, budget 0.10, resolve + budget.
- Decision pending: how to fix BUILD (options in F52), then confirmation on held-out songs.
- Fix chosen (training songs only): C-4.1 = two layers (neutral creative + temporary intensity),
  new goal RESOLVE, intensity budget 0.10. Code prepared on the test copy: planner.py (layered,
  resolve_min, intensity_part / neutral_part / intensity_size, RESOLVE rule and candidate),
  critic.py (RESOLVE score), agent.py (C_LAYERS), evaluate_c.py (C-layers in CONFIGS, run_one takes
  the conditions, new metrics intensity_time, build_min, resolve_min), new checks/check_layers.py,
  new evaluate_c_heldout.py (E3b). C_PLAN unchanged: check_c_null and check_plan identical.
- E3b pre-registered in F53 before any held-out run.
- Reference run of the C-4.1 pieces 1-4 (planner.py, critic.py, agent.py, checks/check_layers.py):
  check_layers identical to the test copy (split exact ~1e-16, RESOLVE keeps the neutral layer
  exactly, diary BUILD +0.10 -> RESOLVE; intensity layer present 36% -> 17% of the diary clip);
  check_c_null OK; check_plan identical (C_PLAN untouched). Next: E3b pieces (evaluate_c.py edits +
  evaluate_c_heldout.py): first the training split (reference numbers + mechanics), then held-out once.
- Before the held-out run: RELEASE made symmetric to BUILD in layered mode (planner.py RELEASE
  branch "arousal_down", critic.py RELEASE score = decoded arousal lost, mirror of BUILD);
  check_layers part 3 extended (BUILD / RELEASE / RESOLVE of either sign keep the neutral layer);
  evaluate_c.py: release_min + energy_r (energy coupling, reported only); evaluate_c_heldout.py
  shows them. Training split on the test copy: E3 rows reproduced (8e-14), C-layers -0.60 pp /
  Vendi 15.15. F53 amended (before any held-out run).
- Sync check before E3b: the reference files were compared with the test copy. Not yet applied:
  symmetric RELEASE (planner.py, critic.py), energy_r and RESOLVE in "starts on a note"
  (evaluate_c.py); in evaluate_c_heldout.py the H2b loop header had been replaced by the
  "Reported" one (margin undefined). Reference files replaced by the tested versions (content
  verified identical by checksum, Windows line endings kept). No result had been produced with the
  broken files.
- E3b reference run (held-out songs, once): runs/c4b_heldout_20261105_2046.csv. Consistency with E3
  exact (0.0); test copy reproduces every number. H2b and H1b supported (F54). C-4 closed with
  C-4.1 (C_LAYERS) as the planning agent to build on. The training-split run of evaluate_c_heldout
  was not run on the reference machine (training numbers in F53 come from the test copy).
- Training split run on the reference machine: E3 rows exact; C-layers numbers as on the test copy
  except one clip (exact score tie between mirror DEVELOP moves, broken differently by last-bit
  float differences Windows vs Linux). Noted in F54; explicit tie-break planned for C-5.

## 2026-11-06 - C-5 memory (RETURN + IDENTITY), E4 prepared
- Test copy: memory.py (MemoryConfig, quadrant, most_held, Section, EpisodicMemory), planner.py
  (RETURN rule + candidate, return_rate), critic.py (identity term, Context.avoid, RETURN neutral),
  agent.py (memory per slow tick, pending motif, tie_tolerance, C_MEMORY + ablation configs),
  checks/check_memory.py, evaluate_c_memory.py (E4). Older checks identical (check_critic prints one
  more part). E4 on training songs (test copy): H5 and H6 supported (F55). Pre-registered before any
  held-out run. Design choice and reserve options in conditionC_design.md (C-5 section).
- Reference run of the C-5 files: check_memory identical to the test copy (all 5 parts OK);
  check_c_null OK; check_plan identical. E4 training split (runs/c5_train_20261106_1522.csv, 180 s):
  every printed number identical to the test copy (H5 +0.0527 [+0.0419, +0.0643], H6 all
  non-inferior). Next: E4 held-out, once.
- E4 held-out reference run (once): runs/c5_heldout_20261106_1537.csv. H5 and H6 supported (F56).
  C-5 v1 = C_MEMORY confirmed; G1 criterion met (C v1 guard rails non-inferior to B).
- sensitivity_c.py (pieces 1-4; piece 4 = rows sorted before the bootstrap so CIs are identical on
  every run): full run 1,839 s, runs/sensitivity_c_20261106_1708.csv. 39 / 43 settings hold all
  claims; failures = more / longer intensity only (F57). C v1 FROZEN = C_MEMORY (md5s in F57).

## 2026-11-06 - C-multi v1 (team of specialists, complement negotiation)
- Roadmap re-plan: Part II first (Part I multimodal estimator after Part II); EMOPIA MIDI classifier
  parked (partI_design.md).
- Test copy: controllers/agentic/team.py (TeamConfig, TeamPlan, JointPlan, TeamController, complements,
  C_MULTI, C_MULTI_NO_NEGOTIATION); evaluate_c.make() builds a config's own controller (team configs);
  checks/check_multi.py. Older checks unchanged (check_c_null OK, check_plan identical, check_memory OK).
  Design record: conditionC_design.md (C-multi v1 as built). Next: E5 script + pre-registration.

## 2026-11-09 - Meeting material (Part II since 2 Nov, C-multi as preview)
- notes/Parte2_presentazione_IT_9nov.pptx: 21 slides in Italian with speaker notes (EMOPIA and E1,
  architecture of C, C-1/C-3 beat, C-4 and E3, two layers and E3b, C-5 memory and E4, sensitivity and
  freeze of C v1, C-multi preview with training-only numbers, next steps and open questions).
- notes/Parte2_riepilogo_9nov.pdf: 6-page Italian summary with the same numbers (F39-F57).
- No code or result changed. Next after the meeting: E5 (evaluate_c_multi.py) + pre-registration F58.

## 2026-11-09 - E5 (C-multi vs C v1) prepared
- evaluate_c_multi.py (test copy, given in 6 pieces): E3 / E4 metric code reused unchanged; a wrapper
  around run() keeps the last controller of each condition so the team's messages can be counted.
  Quick run on the test copy (83 steady + 12 A-B-A training inputs, 238 s, 1 worker): runs end to end.
- F58 pre-registration written (H7 Vendi C-multi > C v1; H8 non-inferiority vs B v1; H9 C-multi >
  C-multi-noneg; H10 A-B-A identity > 0). Next: full training run, then held-out once.
- 10 Nov: E5 quick run on the reference machine identical to the test copy in every number except
  "starts on a note" (and its chance level). Cause: the reference evaluate_c.py (edited 9 Nov with the
  make() change) had lost RESOLVE from the moves counted in "starts on a note" (restored on 5 Nov,
  F53) and two docstring lines (intensity_time, energy_r). Verified on 3 clips x 3 conditions: leaving
  RESOLVE out reproduces the reference values exactly. E3b / E4 / sensitivity were run before that edit
  and are not affected. Fix given as a one-line change; the full E5 runs come after it. Also one
  C-multi clip differs by one frame in intensity_time (decoded size at the 0.05 threshold, floating
  point Windows vs Linux; not used in E5).
- After the fix: E5 quick run on the reference machine (runs/c6_train_20261110_1328_quick.csv)
  identical to the test copy in every printed number. Next: full training run.
- E5 training run (runs/c6_train_20261110_1340.csv): H7-H10 supported; energy coupling lower (F58).
  Decision before the held-out run: C-multi v1 unchanged; v1.1 later, on training only (F58).
- E5 held-out run, once (runs/c6_heldout_20261110_1353.csv): H7-H10 supported; costs reported:
  identity lower than C v1, energy coupling lower (F59). C-multi v1 FROZEN (md5s in F59).
  Next: C-multi v1.1 (MOTION music priority) on training only, then C-neural.

## 2026-11-10 - C-multi v1.1 (shared intensity layer), training only
- Diagnosis of v1's missed music requests on 104 training clips; design chosen: one shared intensity
  layer added to the negotiated creative layer (F60).
- Test copy: team.py (intensity_layer, LayerPlan, _intensity_step, C_MULTI_V11; v1 bit-identical),
  checks/check_multi_v11.py, evaluate_c_multi_v11.py (quick run OK). F60 pre-specification written.
  Next: pieces to the reference files, check, quick run, full training run.
- 11 Nov: reference files updated with the v1.1 pieces (team.py identical to the test copy except one
  line break), check_multi_v11 OK, E5 quick unchanged, v1.1 quick identical. Full training run
  (runs/c6b_train_20261111_1819.csv): Q1-Q4 supported (readability close to the margin), Q5 not
  shown (F60 result). v1.1 closed as a training-only follow-up.
- 11 Nov: F60 diagnosis of the creative layer (shared-budget blocking 19% -> 36%); Q5 found
  underpowered. F61 pre-registered: larger training-only identity test, v1 vs v1.1, song-sharing robust
  CI (evaluate_identity_v11.py, quick run OK on the test copy).
- 11 Nov: checks/check_ci_coverage.py (CI validation) and the F61 run: identity v1.1 - v1
  -0.0028 [-0.0070, +0.0014] -> NO PROBLEM, stop (F61 result). v1.1 follow-up closed.

## 2026-11-11 - Written record of the whole Part II work (requested by the professor)
- notes/latex_part2/ (LaTeX sources, English): Part2_complete_history.tex (high-level account + in-depth
  account of every step, glossary, index of F1-F61, files, references; ~35 pages), Part2_summary.tex
  (5 pages), Part2_report_9-11Nov.tex (new report: E5, C-multi v1.1, F61), Part2_all_reports.tex (the
  main reports of 7 Oct - 9 Nov reproduced as written, unified layout, 9 Nov summary in English, plus the
  new report; needs figures/). No code or result changed.
- 11 Nov (evening): the written record was extended after comparison with a separate thesis-chapter draft.
  Added to the history (and partly to the summary and the 9-11 Nov report): formal framing of the
  controller (I_t = G(Z_t), a_t = pi(S_t)), the overarching research question and a cautious gap
  statement, why Part II comes first (about four to five in-house performances), the logic of the
  development (each step against a measured limitation, and what was deliberately not built), negative
  and null results with wording to avoid, the status of every component, B's decision rule as
  implemented, the planner's numbers, the critic's score formula, the C-multi "who can cancel whom"
  table and diary details, the F61 coverage / decision-behaviour table, why Arms A and B were not built,
  and an overall conclusion. Every added number was checked against thesis_findings.md,
  conditionC_design.md, the code or the check scripts. Draft statements not adopted because they do not
  match the project: the one-million-particle renderer and its ~52 fps describe the archived particle
  prototype, not Design 2; B's level window is 1 s (not one sample).
- New: notes/latex_part2/Parte2_spiegata_semplice.tex, the whole of Part II explained in simple Italian
  (analogies, few numbers, TikZ figures, glossary; ~20 pages). No code or result changed.

## 2026-11-28 - artistic analysis, stage 1 prepared
- Artistic analysis started before C-neural (plan and criteria: notes/artistic_analysis.md).
- New: check_visibility.py, a blind live test of whether C's moves are visible on Design 2 (moves
  taken from the code: DEVELOP / CONTRAST sizes, BUILD / RELEASE, one team move, single controls;
  catch trials; answers and truth to runs/visibility_*.csv; --summary merges runs). Written and
  dry-tested on the test copy (no OSC, random answers; OSC checked on a local listener).
- F62 pre-registered (thesis_findings.md): decision rule, consequences and expectations written before
  the first live run. No controller changed.

## 2026-11-28/29 - artistic analysis: drift, frame rate, F62
- Design 2 changed its composition by itself (noise2 tz = absTime * 0.08, plus rotation): new control
  drift (VisualAction, default 0.5, outside the decoder; TouchDesigner: drift_rate -> drift_speed ->
  drift_z, tz and rotation scaled by drift), seed fixed at 92. Checks on the test copy unchanged.
- Realtime was off in TouchDesigner (speed depended on the computer's load): now Realtime on, cookRate 30.
- checks/check_visibility.py (run from the project root: python -m checks.check_visibility): F62 run
  with drift 0. Result: single DEVELOP moves and BUILD / RELEASE not visible; CONTRAST-size moves with
  turbulence / deformation and the team move visible; density and palette weakest (thesis_findings.md F62).
- 29 Nov: meeting deck "Analisi artistica – Parte II" (12 slides, Italian, speaker notes): the question,
  eight steps (blind test design, autonomous evolution, hidden clock, drift, Realtime, F62 result,
  thresholds per control, palette v9), lessons and next steps; frames from the live checks used as
  images. No code or result changed.


## 2026-12-03 - F64: intensity direction with turbulence (pre-registered; code applied; F64 fails on guard rails and blind test, beta stays 0)
- Planner: PlannerConfig.intensity_beta (default 0 = frozen); intensity_direction(beta) = PURE_AROUSAL
  + beta * texture_motion; layer split intensity_part / neutral_part = oblique projection on
  [PURE_VALENCE, w(beta)] with the frozen decoder (cached basis). Critic Context.beta; agent, team and
  evaluate_c_memory use the controller's own beta.
- Team: TeamConfig.composition_range; C_MULTI_V12 = C_MULTI_V11 + the composition stays in range by
  itself (the intensity layer can always be removed).
- New: checks/check_intensity_beta.py, evaluate_intensity_beta.py (training only).
- Regression on the test copy: frozen configurations bit-identical (checks + 27 runs). Applied to the
  project; checks/check_intensity_beta.py passes there.
