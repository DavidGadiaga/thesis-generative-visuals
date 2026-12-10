# Artistic analysis of Part II (from 28 Nov 2026)

## Purpose
- Check that what was built has a real visual counterpart on Design 2: the mechanisms measured so far
  (B's holding, C's development moves, the intensity layer, the team's negotiated moves, memory /
  RETURN) must produce changes a viewer can see, and the differences between the conditions (A, B,
  C v1, C-multi v1, C-multi v1.1) must be visible.
- Why it is needed: every result so far is measured on the control values, never on the image. A move
  that does not reach the screen would leave every control-space result true but artistically empty.
- Done before C-neural.

## Order (fixed)
1. Visibility test (F62): do C's single moves reach the screen? Live in TouchDesigner, blind, no
   recording. Script: check_visibility.py.
2. Live comparisons on music (F63 and later): the same training clips under two conditions (A vs B,
   B vs smoothing only, B vs C v1, C v1 vs C-multi v1, v1 vs v1.1, memory on an A-B-A playlist),
   judged with the criteria below. Expectations written before looking, for each comparison.
3. Findings into thesis_findings.md (F62+), then a document in Italian with the findings.
4. Videos at the end of the analysis: MIDI played as piano + TouchDesigner capture; training clips
   chosen at random with a fixed seed. Held-out songs only for confirmation, never for choices.

## Artistic evaluation criteria (draft, used from stage 2)
1. Emotional expression: the look conveys the intended emotion (its quadrant).
2. Coherence with the music: changes in the image correspond to changes in the music (energy,
   sections), without copying every note.
3. Temporal appropriateness: changes arrive at the right moment, neither jittery nor late.
4. Development and intentionality: within a section the image evolves, and the changes look meant
   rather than random.
5. Identity and recurrence: an emotion that returns looks like itself again.
6. Visual quality: no artefacts or broken states; every operating point stays legible and beautiful.

## Visual facts that matter for the test (from earlier logs)
- Control mapping v1: design2_integration_log.md (deformation = pull back to the sphere
  1 - 0.01 * 10^(1 - 2d) per frame; density = instance count 1e6 * (0.1 + 0.9 d); turbulence =
  harmonic gain 0.8 t; palette = shader uniform; speed = noise amplitude normalised by turbulence).
- Inertia (F7): the shape follows deformation in about 1 / pull frames. At A's quadrant looks
  (30 fps): Q4 (deformation 0.275) 1.2 s, Q1 (0.425) 2.4 s, Q3 (0.575) 4.7 s, Q2 (0.725) 9.4 s.
- Instant channels: palette, density, feedback; speed and turbulence about 1 s.

## Findings
- 28 Nov: the artwork changes by itself. With every control fixed at 0.5 (send_neutral.py) the form
  keeps changing type; the blind visibility test (F62) is ON HOLD, because a viewer cannot tell a
  controller move from the artwork's own change.
- 28 Nov: rotation is NOT the cause. With the rotation stopped (math1 Multiply = 0) and controls fixed,
  8 frames over ~2 min show a different form every 10-40 s: ring / eclipse with a dark core, crescent,
  spiral (twice), vortex "eye", dark figure inside the sphere, bright core with broken arcs, horizontal
  band. Size, position and colour halo stay about the same; the distribution of light changes
  completely. The source is inside the motion loop (noise2 + feedback1): either the noise is animated
  in time (then its rate can become a control) or the points flow chaotically through a fixed noise
  field (then the evolution is intrinsic, its pace set by the flow step). To identify next.
- 28 Nov: source found in `noise2` (Simplex 3D, Period 2, Scale 0.4): Transform translate z =
  `absTime.seconds*0.08`. The noise field slides continuously through the cloud, about one period
  (2 units) every 25 s, which matches the 10-40 s form changes. It is a clock inside the artwork,
  independent of every control. Consequences: (1) the form evolves by itself (what a viewer reads as
  development); (2) the image depends on how long TouchDesigner has been running, so two runs of the
  same condition at different times see different noise fields (reproducibility, F8).
- 28 Nov: second uncontrolled input in `noise2`: Seed = `op('null3')['k3']`, the key-press counter
  (keyboardin1 -> select3 -> count1 -> null3): every key press gives a completely new noise field.
- Plan: (A) tz constant + rotation off -> does the form settle into one shape that only flows
  inside? (B) tz constant + rotation on -> is the rotation a second, smaller source? If (A) settles:
  the slide rate becomes a control `drift` (0 = form holds, 0.5 = today's 0.08 / s), integrated by a
  Speed CHOP like the rotation so tz never jumps; seed fixed; clock and feedback reset at each run.
- Framing: the earlier results stay valid in control space (C explores more than B, readability,
  identity, negotiation). What is not yet established is the step "more change in control space ->
  more visible, meaningful development on screen"; that is what this analysis tests.
- Two kinds of motion, kept apart: LOCAL motion (light flowing and shimmering inside the body; keeps
  the work alive, allowed during HOLD) and autonomous COMPOSITIONAL drift (the large-scale form
  changing type without any controller decision; the confound).
- Consequence for C-neural: a world model trained on rendered frames would also learn the hidden
  clock (tz = absTime * 0.08) as if it were a consequence of the controls. The clock must be fixed,
  controlled, or given to the model as an input before any frames are recorded for training.
- Implementation constraint for a `drift` control: tz must INTEGRATE the rate (Speed CHOP, as for the
  rotation). `absTime.seconds * 0.08 * drift` would make tz jump whenever drift changes (at t = 1,600 s
  a change of 0.1 moves tz by 12.8 units, about 6 noise periods: the whole field is replaced at once).
- 28 Nov, test A started: tz set to the constant 150 (close to its value at that moment, so no jump).
- 28 Nov, test A (tz = 150 constant, rotation off, controls fixed): 5 frames over ~2 min show the SAME
  composition (same dark figure, same bright wisps in the same places); only the light flows inside
  it. -> the clock in noise2 (tz = absTime * 0.08) is the main source of the compositional drift.
- 28 Nov, test B (tz = 150, rotation back on, `25 * 2 ** (2 * speed - 1)`): the composition shifts
  gradually (the bright core and wisps move and rearrange) but stays the same kind of image (sphere,
  dark interior, bright wisps); much less change than with the clock running. -> the rotation is a
  second, smaller source: the cloud turns through the now fixed noise field.
- So Design 2 has three temporal layers: (1) local flow (noise2 amplitude, speed): the life of the
  image; (2) rotation (math1 -> speed1, tied to speed): slow rearrangement; (3) field slide (tz
  clock): large changes of composition, not controlled by anything.
- Side observation: TouchDesigner was running at 60 fps (FPS 60, timeline at 60). F8 recorded the
  decision cookRate 30. Every per-frame quantity (flow step, pull, follow times) depends on it: the
  cook rate must be fixed and recorded before any measurement or recording.
- DECIDED 28 Nov: `drift` = how fast the global composition evolves by itself; it drives BOTH the
  field slide (tz integrates 0.16 * drift per second, so 0.5 = the original absTime * 0.08 and a change
  of drift never jumps) and the rotation (math1 = today's expression * 2 * drift). speed keeps only the
  local flow (noise2 amplitude). drift = 0: composition still, light still flowing; 0.5: the original
  artwork; 1: about twice the evolution. noise2 seed fixed at 92 (no longer the key-press counter).
- drift enters VisualAction with default 0.5 and stays outside the decoder, A, B and C: an explicit
  parameter, not yet a behaviour. Test copy: with drift added (VisualAction + Smoother tau 0.5 s),
  check_c_null, check_world_model, check_layers and check_multi_v11 print exactly the same output as
  before (C-null == B, largest control difference 0.0).
- Frame rate, facts: the whole visual calibration of Design 2 (control mapping v1, visual verdicts,
  jump test) was done at about 30 fps, and cookRate 30 was decided (design2_integration_log.md); the
  intended design2_thesis.toe was never created, and the latest file (dancing lights sphere.toe =
  .17, 22 Oct) runs at 60. At 60 fps the per-frame loop (flow step, pull to the sphere, render trails)
  runs twice as often per second; rotation and tz are per second and do not change. Decision pending:
  30 (the calibrated look, more margin for Python + audio + capture) or 60 with the per-frame
  quantities recalibrated per second; either way it must stay steady.
- Interpretation: what was treated as one quality, "movement" (speed), held two visually distinct
  time scales: internal activity (local flow, keeps the work alive) and compositional evolution
  (slow change of the global structure: mainly the field slide, secondarily the rotation). Making
  drift explicit makes the visual language easier to read and to attribute.
- Possible future semantics (NOT decided, to be tested on training songs only if adopted): HOLD =
  speed > 0 with drift near 0 (the work lives but keeps its compositional identity); DEVELOP = drift
  may rise (the composition evolves on purpose). This would make the image match what B and C
  declare.
- Frame-rate requirement: whichever rate is chosen, check it hands-off for 2-3 min with the full scene
  and record the actual fps; a target of 60 with an actual rate that varies with load is not
  acceptable, because the same speed would not always mean the same visual speed. Going to 30 needs
  no recalibration (the calibrated look); keeping 60 needs the per-frame quantities rescaled per
  second. drift itself is per second (Speed CHOP, absolute time) and does not depend on the rate, so
  its Python and TouchDesigner changes can be made before the frame-rate decision.
- Draft wording for the Italian document: "L'analisi artistica ha mostrato che il parametro inteso
  genericamente come movimento conteneva in realta' due scale temporali visivamente distinte: un
  flusso locale che mantiene l'opera viva e una deriva compositiva che modifica progressivamente la
  struttura globale. La seconda dipende soprattutto dalla traslazione nel tempo del campo di noise, con
  un contributo minore della rotazione. Le due dinamiche sono state separate introducendo un parametro
  esplicito, drift, che a 0,5 riproduce il comportamento originale dell'opera."
- 28 Nov, drift verified live (design2_thesis.toe, set_control.py): drift 0 -> the composition does not
  change (two frames identical); drift 0.5 -> it evolves as the original artwork (spiral, vortex with
  bright core); drift 1 -> it evolves much faster (cloud, ring, ring with core within seconds). The
  control works as designed. drift = 0 removes the confound found earlier: any change of composition
  on screen can now be attributed to the controls.
- Consequence for F62: the visibility test can run as planned, with drift fixed at 0 during the test
  (amendment made after this discovery and before any live run); frame rate to be fixed first,
  because the settle times use the follow time in frames.
- Continuity verified: at drift 0 the light keeps flowing inside a still composition (the work stays
  alive); switching 0 -> 1 the image starts from the still form and evolves quickly from there, with
  no jump to a different form (tz and the rotation angle are integrated).
- 29 Nov, frame-rate check: `project.realTime` was False in design2_thesis.toe. With Realtime off,
  TouchDesigner cooks as fast as it can and advances its clock by one frame per cook, so the clock
  of the artwork (flow, trails, and also the Speed CHOPs of drift and rotation) runs faster or
  slower with the load of the computer. Observed: cookRate 30 with Realtime off -> 40-90 cooks per
  second, constantly oscillating, i.e. the artwork ran at about 1.3-3x real speed and changed speed
  all the time; this is why "30" looked less calm than 60, not a property of 30 fps. Earlier visual
  judgements may have been made with Realtime off (not recorded). Requirement: Realtime ON for every
  experiment and recording; then choose the cook rate (30 or 60) by stability and look.
- 29 Nov, Realtime ON: cookRate 30 -> 30-31 fps, cookRate 60 -> 60-61 fps, both steady with the scene
  alone (no Python loop, audio or capture running). Choice between them by look; a 60 choice must be
  re-checked under full load (run_live + audio + capture).
- DECIDED 29 Nov: cookRate 30 with Realtime ON. With Realtime on, 30 and 60 look practically identical
  to the eye; 30 keeps more margin for Python + audio + capture, lighter recordings, and matches the
  rate of the original calibration and of F8. To save in design2_thesis.toe.
- check_visibility.py adapted (test copy): starting looks sent with drift = 0 (DRIFT), follow times
  computed at the TouchDesigner cook rate (TD_FPS = 30). Dry run and OSC listener check repeated:
  /drift 0.0 is sent with every frame, the other values unchanged.
- 29 Nov, F62 RESULT (thesis_findings.md): valid session (0 / 7 false alarms). Single DEVELOP moves
  (0.06) and BUILD / RELEASE are not visible; CONTRAST-size (0.12) moves with turbulence or deformation
  and the team move are visible; density and palette are the weakest channels. Next decision: how to
  make the weak channels visible on the TouchDesigner side.
- Why palette and density are weak (from palette_hue_v8.glsl and the density log): palette acts as
  k = |palette - 0.5| * 2, linear; with whiteTint 0 the white body never changes colour, only the
  thin rainbow edges shift hue, and lightness changes by at most 45 % (cold, darker) or a gamma lift
  of 1 / 1.3 (warm). At A's looks (0.275 / 0.725, k = 0.45) a 0.06 step changes k by 0.12: about 5 %
  lightness and 12 % of the edge hue shift. Density = instance count 1e6 * (0.1 + 0.9 d), linear: at
  A's looks a 0.06 step is 54,000 points out of 482,500 / 617,500 (9-11 %), 0.12 is 18-22 %; in a dense
  additive body near white this does not read.
- Consequence for the decoder: M (and the neutral directions) assume every control expresses emotion
  as A's mapping says. If density does not reach the screen, motion_trade (speed +0.5, density -1) is
  seen as a speed change only, i.e. not visually neutral. "Neutral in control space" holds visually
  only if every control in the direction is visible; another reason to fix the weak channels first.
- Plan for the weak channels (TouchDesigner side, one at a time, judged live with step_control.py at
  A's operating points with drift = 0, then confirmed with the blind test on the affected moves):
  palette first (shader knobs whiteTint and light), then density.
- Artist decision confirmed 29 Nov: only the halo changes colour, the points stay white (whiteTint
  stays 0). Levers for palette that respect it: (B) `light`, the darkening / lightening that carries
  valence (F6: valence -> lightness), which makes the points darker or lighter but never coloured;
  (C) a steeper hue shift of the halo where the controllers work (k 0.3-0.6).
- Observation during F62: between blocks (change of starting look, e.g. palette 0.725 -> 0.275, a 0.45
  step that also crosses from the warm to the cold side) the colour change was clearly visible. So
  A's colour cue for valence reaches the screen; what does not read is a SMALL step within the same
  side (0.06, the size of C's moves). Two separate questions: colour expresses the emotion (yes);
  colour can carry a small nuance (no, at present).
- 29 Nov, palette baseline (shader v8.1, abrupt 0.06 steps held 6 s, drift 0, other controls 0.5):
  cold side 0.275 <-> 0.335: a change of brightness is noticeable, not large; warm side 0.725 <->
  0.785: harder to see. Consistent with the shader: the cold side darkens every pixel (white points
  included), the warm side is a gamma lift that leaves whites unchanged. Abrupt steps are easier than
  C's 4 s smooth moves (the blind test gave palette 0 / 2).
- 29 Nov, palette test B (shader DAT /project1/palette_shift_pixel, `light` 0.45 / 0.30 -> 0.70 / 0.50,
  set from the Textport, not yet saved): abrupt 0.06 steps now show an evident (not strong) brightness
  change on BOTH sides (warm side was hard to see before); full sweep 0 -> 1 goes from dark, cold deep
  blue to a brighter, intense warm orange-red, gradually, with every 0.25 step visible. Look accepted
  at the extremes.
- 29 Nov, palette test B+C (`kh = smoothstep(0.1, 0.8, k)` for the halo hue, on top of B): the halo hue
  now changes with a 0.06 step; steps seen as well as or better than with B alone; but the top of the
  sweep (palette 1) looks LESS warm. Cause: B's stronger warm lift (exponent 1/1.5 at palette 1 instead
  of 1/1.3) washes the halo towards white. Next try ("curve"): light back to 0.45 / 0.30 and the same
  curve kh also for the lightness. Computed at A's looks (k 0.45 -> 0.57): cold darkening step 14.3 %
  (original 6.8 %, B 12.3 %), warm exponent step 0.053 (original 0.027, B 0.038), extremes identical
  to the original v8.1. Cost: no change for palette 0.45-0.55 (k < 0.1) and none beyond 0.1 / 0.9.
- DECIDED 29 Nov, palette shader v9 ("curve"): `light` 0.45 / 0.30 as in v8.1, plus
  `kh = smoothstep(0.1, 0.8, k)` used for the halo hue AND the lightness. Live (abrupt 0.06 steps):
  the colour change of the halo is visible on both sides, the full sweep is judged very good and the
  extremes are the original ones; small brightness changes are not noticed on their own (the hue of
  the halo carries the small step). Points stay white (whiteTint 0). To confirm with the blind test
  on the affected moves after density.
- NEXT (end of 29 Nov): density threshold (step_control density 0.425 -> +0.06 / +0.12 / +0.24, drift 0)
  and strengthening; turbulence; speed check; blind confirmation of the affected moves (new seed);
  then stage 2 (comparisons on music) and the role of drift. Open: BUILD / RELEASE may stay invisible
  (largest change 0.03) -> possible C-side decision after the confirmation test.
- 30 Nov, density baseline (abrupt steps from A's 0.425, drift 0): +0.06 not visible at all; +0.12 and
  +0.24 (about +220,000 points, +45 %) visible only a little, and what changes is BRIGHTNESS. In the
  dense additive body more points add light, not "fullness". Strengthening density would make it a
  stronger brightness cue, which collides with palette (valence -> lightness, F6). Proposed: leave
  density in TouchDesigner as it is, treat it as a large-change channel, and decide on the C side
  (no reliance on density for small moves / neutral directions) together with the intensity question.
- 30 Nov, turbulence baseline (abrupt steps from A's 0.35, drift 0): the form stays identical, only
  the folds become a little more jagged; +0.06 barely, +0.12 / +0.24 a bit more evident; no change of
  brightness or speed -> a clean, distinct channel, just weak. Try: noise2 Harmonic Gain (par `gain`)
  `0.8 * S(t)` with S = smoothstep over 0.1-0.9: neutral 0.5 and the extremes unchanged, about 1.6-1.85x
  more change per step at A's looks (0.35-0.45); calm looks become smoother (gain 0.19 instead of
  0.28 at 0.35), i.e. more contrast between calm and intense.
- DECIDED 30 Nov, turbulence curve: noise2 `gain` = `0.8 * S((t - 0.1) / 0.8)`, S = smoothstep, set from
  the Textport. Live: the +0.06 step from 0.35 is a little more visible than before; in the full sweep
  the steps 0 -> 0.25 and 0.75 -> 1 are much flatter (expected). Accepted because A keeps turbulence in
  0.30-0.50 for emotion (0.40 + 0.10 a) and onset accents reach about 0.85, where the curve makes the
  accent larger (0.45 -> 0.80: gain +0.46 instead of +0.28); below 0.25 is reached only by large C
  offsets. Extremes 0 and 1 unchanged.
- 30 Nov: the turbulence curve had broken the speed normalisation (turbulence leaking into flow speed);
  fixed by normalising with noise2's actual gain (design2_integration_log.md). Lesson: a mapping change
  on one control must be checked against every expression that uses that control.
- 30 Nov, speed (drift 0): baseline steps +0.06 / +0.12 / +0.24 from 0.35 -> the velocity change is
  noticed only with difficulty, nothing else changes. With a curve on the amplitude (same smoothstep
  0.1-0.9, x1.25 per 0.06 instead of x1.14): velocity still does not seem to change at all; in the sweep
  0.75 and 1 show slightly more folds, form otherwise unchanged.
- Interpretation (to verify): with drift 0 the noise field does not move and the rotation is off, so
  the amplitude (speed) mostly sets how far the points are pushed per frame against the pull back to
  the sphere, i.e. the spread / folds, not a visible velocity. The integration log's "amplitude 1 -> 3 =
  clearly faster" was observed with the field sliding (absTime) and the rotation on. So perceived
  velocity depends on speed AND drift: at drift 0 speed loses most of its velocity meaning. Check: the
  same steps at drift 0.5. Consequences if confirmed: (1) the blind test at drift 0 underestimates the
  visibility of speed; (2) drift near 0 during HOLD would also remove speed's arousal cue.
- 30 Nov, speed at drift 0.5 (same abrupt steps, curve active): the velocity now visibly changes,
  small steps still very little. Hypothesis confirmed: speed reads as velocity only when the field
  moves (drift > 0); at drift 0 it mostly changes the spread / folds. Speed curve kept pending F63.
  Open design point for stage 2: the performance needs a baseline drift > 0 for speed to carry arousal.
- 3 Dec, F63 RESULT (thesis_findings.md): valid (0 / 7). Neutral group 0.38 -> 0.75, team 1.00;
  DEVELOP visible in 2 of 3 directions; intensity, density, palette-only and speed-only (drift 0) still
  not visible. Next: C-side decision on these, then stage 2.
- 3 Dec, C-side PROPOSAL (not decided): "visible directions".
  The readability limit is on the DECODED emotion; the decoder does not care which controls carry a
  shift, the eye does. Decoded arousal per unit of control (D = pinv(M), A's mapping): speed 2.17,
  density 1.09, deformation 0.75 (valence -0.91), turbulence 0.72 (valence 0.11), palette 0.50
  (valence 1.62). Turbulence is the cheapest in decoded arousal and, after the TouchDesigner curve,
  visible at 0.06.
  (1) Intensity layer: replace PURE_AROUSAL (A's arousal recipe, mostly speed: +0.03 at k = 0.10,
  invisible) by W = turbulence 1.225 + deformation 0.150 per unit of decoded arousal (D W = (0, 1),
  valence cancelled): k = 0.05 -> turbulence +0.061, deformation +0.007; k = 0.10 -> +0.122, +0.015.
  Same decoded shift, same budget, now visible. The layered decomposition must become an oblique
  projection on [PURE_VALENCE, W] instead of M, so RESOLVE removes the whole visible intensity move.
  (2) Neutral moves: use only visible controls. In span(palette, deformation, turbulence) the decoded-
  neutral direction is palette 0.444, deformation 0.667, turbulence -1 - exactly the team move that
  scored 1.00 in F63. Keep texture_motion (turbulence / speed); drop motion_trade (relies on density);
  replace colour_form (relies on density) by this visible one. Density stays only in A's mapping
  (large emotional changes).
  Cost: planner / team code change, then training-only checks (readability, music response, variety,
  identity). Held-out songs untouched.

- 3 Dec, F64 PRE-REGISTERED (thesis_findings.md): the intensity layer moves along
  PURE_AROUSAL + beta * texture_motion (same decoded shift, more turbulence), with the oblique layer
  split on [PURE_VALENCE, w(beta)] and the frozen decoder. Grid beta {0, 0.5, 0.8, 1.0, 1.2}; training-
  only guard rails for C v1 and C-multi v1.2 (v1.1 + the composition stays in range by itself, so the
  layer can always be removed), then a blind intensity-only test; the smallest beta passing both is
  chosen, otherwise nothing changes.
- 3 Dec, F64 TRAINING RESULT (thesis_findings.md): no beta passes for both controllers, so F64 fails
  and the intensity layer stays as frozen (not visible on Design 2). C v1 alone would pass at beta 0.8
  (turbulence of the layer about +0.05 more); the team fails on identity non-inferiority (variable,
  not worse) and, at 0.5, on A-B-A readability by 0.0001. Blind intensity-only test still to run
  (reported). The v1.2 range rule fixes a latent stuck-layer case of v1.1 at no measurable cost.
- 3 Dec, F64 BLIND TEST (thesis_findings.md): valid (0 / 10). The small intensity step is never
  visible; the large one only at beta 1.0 (0.88), uncertain at 0.8 / 1.2. F64 fails on both criteria:
  the intensity layer stays as frozen and is reported as not visible on Design 2 at C's sizes.
  Visible intensity needs about turbulence 0.11 per step. Next decision open: close the intensity
  question and move to stage 2, or a declared post-hoc step for the single agent.
- 3 Dec, DECISION: F64 closed as negative (engineering FAIL, visual FAIL, no beta adopted, intensity
  layer frozen, limitation recorded). Next: stage 2, comparisons on real music over whole sections.
  Drift fixed at 0.5 (the original evolution) for EVERY condition, as part of the visual engine and
  not controlled by any controller, so that speed reads as velocity (30 Nov). Already the default of
  VisualAction; checked: A, B v1, C v1, C-multi v1 and v1.1 all send drift 0.5 on every frame.
- 3 Dec, STAGE 2 PLAN (approved; details pre-registered before running):
  0. Repeatability test first: same clip, controller, input and seed played twice with a reset in
     between; the two runs must look essentially the same. If not, find which other TouchDesigner
     state (besides the drift integrators) needs a reset. Nothing else starts before this passes.
  2a. Controller comparisons, blind pairs on the same music (piano audio rendered from the MIDI,
     controls computed beforehand with the evaluation code and streamed in sync): A vs B, B vs C v1,
     C v1 vs C-multi v1, C-multi v1 vs v1.1 (expected close to a negative comparison, after F64);
     4 training clips each (one per quadrant, fixed seed) = 16 pairs + about 4 X-vs-X catch pairs,
     randomised. Primary question "were they different?" (s 1 / f 0.5 / n 0): >= 0.75 visibly
     different, <= 0.25 no reliable difference, otherwise uncertain; session valid if X-vs-X false
     alarms <= 0.25. Then, descriptive only: which follows the music better, which develops more
     intentionally, which is smoother, which is preferred (1 / 2 / =).
  2b. Memory, a separate final block: C-memory (C v1) vs C-layers on 4 training A-B-A playlists;
     main question: when A returns, which version brings back a look closer to the first A.
  Single observer; drift 0.5 for every condition; no controller or Design 2 change during the test.
- 4 Dec, repeatability test, first attempts (checks/check_repeat.py, C-multi v1.1, clip Q1_e8NQ2NH0nc8_0):
  (1) the frame saving used for the objective check froze TouchDesigner for 2.5-4 s at every snapshot
  (three large PNGs into the OneDrive folder): it disturbs the run itself; to be replaced by one
  asynchronous save of the final image (transform1). (2) Even so, with the same freezes in both runs,
  run 1 vs run 2 differ as much as one run changes in 10 s, also at coarse scale (80 px blocks): the
  reset is not enough yet; the particle loop has to be inspected. (3) Observation on this clip: the
  shape barely changes (deformation 0.41-0.54, one C move), turbulence changes all the time (0.33-0.74:
  A's mapping follows the note attacks, plus one C move): consistent with the stream, not an error.
  Files of the second attempt: runs/snaps/try1/.
- 4 Dec, repeatability test, third attempt (snapshots asynchronous, no freezes; runs/repeat_*.csv,
  runs/snaps/): observer "almost the same" (f): "the second had more turbulence, more folds". Image
  difference run 1 vs run 2 at 5 / 15 / 25 / 26 s: 0.029 / 0.031 / 0.029 / 0.029, while one run changes
  0.020-0.022 in 1 s. Much better than with the freezes (there: as much as 10 s of change), but not
  identical, and the difference does not fade during the run. The reset itself is correct (feedback1
  goes back to the home positions); what remains is timing: values arrive over OSC on Python's clock,
  TouchDesigner reads them on its own frames, and the particle loop amplifies a one-frame difference.
  Note: drift was 0.5 (original evolution) during both runs; 0 only in the 9 s settle before each.
- 4 Dec, repeatability test, fourth attempt (first with frame-locked playback): not valid. In run 1
  playback never started (the OSC channels start / load did not exist yet in oscin1, and their first
  value is not seen as a change), so the image stayed still on the settle look; run 2 played
  correctly (snapshots at the right frames). Fix: stage2.Stage.prepare now sets start / load / snaps
  to 0 before every version. Observer's note, consistent with this: "one was completely still, the
  other varied the turbulence". Files: runs/snaps/try3/.
- 4 Dec, repeatability test, fifth attempt (frame-locked playback working; runs/snaps/try4/):
  observer "identical" (s). Image difference run 1 vs run 2: 0.010 at 5 s, 0.0055 at 15 s, against
  0.020 for 1 s of change within a run: well below, and shrinking during the run (what is left comes
  from the settle before the start, still timed over OSC, and fades out). The 25 / 26 s frames of run
  2 were not saved: TouchDesigner (Realtime off while playing) was probably slower than real time and
  Python stopped the playback before frame 750; if so the audio drifts too. play_exec now logs frames
  and seconds of every playback (runs/play_log.tsv) and Python prints the real frame rate.
- 4 Dec, repeatability test, sixth attempt (speed logged): TouchDesigner played 722 and 639 of 811
  frames in 28 s, i.e. 25.8 and 22.8 fps: with every frame computed (Realtime off) it cannot hold 30 fps
  on this computer, so the images fall behind the audio and the two runs stop at different points of
  the clip (observer: "different"). At the same frame the runs are still alike (0.013 at 5 s, 0.008 at
  15 s vs 0.020 for 1 s of change). Consequence: live, the frame-locked playback is either repeatable
  (Realtime off) or in time with the music (Realtime on, frames skipped), not both. Note: the particle
  loop moves once per frame, so at 23-26 fps the motion is also slower than at the 30 fps it was
  designed for; in a live performance on this computer this holds for every condition alike.
- 4 Dec, DECISION: stage 2 stimuli are RENDERED, not live. TouchDesigner computes every frame (Realtime
  off, as slowly as needed) and records the clip with a Movie File Out; reset and settle are rows of
  the same file (frame-locked too), so two renders of the same rows should be identical; the piano is
  added with ffmpeg; the blind pairs are watched as videos (X, 2 s black, Y; neutral file names).
  Every version gets exactly 30 frames per second of music, as Design 2 was designed. Renders go to
  Videos/thesis_stage2 (outside OneDrive). Same questions and rules as planned. Check first:
  checks/check_repeat.py renders one clip twice and compares every frame.
- 4 Dec, before the renders: drift look (checks/check_drift.py), asked by the observer, who misses the
  opening and closing of the shape. Not blind, an artistic look to fix the baseline drift of stage 2:
  B v1 on two training clips not used in stage 2 (Q1_e8NQ2NH0nc8_0 excited, Q3_9Xg69XrVaYU_1 calm),
  drift 0 / 0.5 / 1.0, reset and settle before each, live with the piano; ratings 0-3 for opening /
  closing, liveliness, link with the music, liking, plus notes (runs/drift_*.csv).
- 4 Dec, DRIFT LOOK result (runs/drift_20261204_173359.csv; B v1, live; ratings 0-3 open / alive /
  music / like): Q1 drift 0: 0/1/2/1, 0.5: 1/2/2/1, 1.0: 1/2/2/2; Q3 drift 0: 0/0/1/0, 0.5: 1/1/1/1,
  1.0: 1/1/1/2. Drift 1.0 liked most in both clips, with no loss of liveliness or link with the music
  against 0.5; drift 0 the worst. Notes: "only the turbulence moves", "too jerky, not fluid" (every
  run), "does not open and close enough", "always too much the same" (also at 1.0).
  Two causes, from the streams of these clips: (1) jerky: A's mapping pulses turbulence on every note
  attack (shared smoothing 0.08 s, chosen so that accents survive): turbulence changes faster than
  1 unit / s in about 22 % of frames; live, the 23-26 fps with skipped frames adds to it. (2) static
  shape: deformation depends only on the emotion, which B holds within a section (B v1: 0.42-0.44 on
  the Q1 clip, 0.57-0.59 on Q3); C v1 does not move it on these clips, C-multi v1 up to +0.10.
  Drift does not fix either. Next: checks/check_render_look.py renders the clips at a true 30 fps to
  separate the frame-rate jerk from the turbulence pulses, and to see C-multi's opening and closing.
- 4 Dec, render look (checks/check_render_look.py): 5 renders made (Videos/thesis_stage2/look), each at
  exactly 30 fps of computing (1141 frames in 38 s, 1321 in 44 s) with Motion JPEG recording, so the
  renders are real-time speed on this computer too; the 23-26 fps of the repeatability test came with
  the image snapshots. Observer's judgement of the videos pending.
- 4 Dec, render look, observer: C-multi better than B, but a new problem: in the original patch,
  before drift, the image opened and closed a lot and took many different shapes; now it stays about
  a circle with two brighter points in the centre and does not change as before.
  Likely cause (to check): the original's variety came OVER TIME ("over time it becomes an eclipse, a
  smoke plume, a spiral vortex, a half-moon glow", integration log): the field slid for minutes through
  new regions of the noise (tz grew with absTime), the rotation kept accumulating, and the keys could
  reseed. Every render now starts from the reset (field at tz 150, rotation 0, particles home) and
  lasts 27-33 s, so every clip shows the same first half-minute of the evolution: the sphere still
  close to its start. Check: let the current patch run for some minutes without reset (neutral
  controls, drift 0.5) and compare with the original.
- 4 Dec, long run without reset (neutral controls, drift 0.5, several minutes): the shapes do NOT come
  back. So it is not only the short clips from reset. Candidates in the thesis calibration, at
  neutral: turbulence 0.5 -> noise2 harmonic gain 0.4 (original 0: smooth sheets) and the flow
  amplitude normalised by 1 + g + g^2 + g^3 -> 0.62 of the original large-scale push (0.39 at
  turbulence 0.74, common in music): the big flows that make plumes / vortices / eclipses are weaker,
  the fine folds stronger; density 0.5 -> 550 000 instances. Test next: original-like values
  (turbulence 0, density 1), then one change at a time.
- 6 Dec, test A (turbulence 0, density 1, rest 0.5, drift 0.5, minutes without reset): shapes still do
  not come back. At these values the mapped parameters equal the original ones (flow amplitude 1,
  harmonic gain 0, pull 0.99, rotation gain 25, trails 0.7, seed 92), so the calibration is not the
  cause. What is still different from the original: hold1, locked on 4 Dec, which gives the rotation
  rates of the birth sphere (rx 0.06, ry 0.19, rz -0.54: mostly a spin in the screen plane) and the
  per-frame transform of pointtransform1 inside the particle loop; in the original every key press
  drew new random values from noise1. Next test: unlock hold1 and press keys in TouchDesigner.
- 6 Dec, the 22 Oct version (dancing lights sphere.toe, the last one before drift, neutral controls
  sent over OSC): it behaves as the observer wants (opens and closes, many shapes) without touching
  anything. So the loss happened between 22 Oct and design2_thesis.toe. Both networks are dumped with
  td/dump_network.py and compared parameter by parameter.
- 6 Dec, network dump of the liked version (runs/td_dump_dancing_lights_sphere.17.toe.json, 22 Oct):
  same hold1 values as now (so the lock is not the cause), same mapping expressions (at neutral the
  same flow amplitude 0.616, harmonic gain 0.4, pull 0.99, rotation 25, trails 0.7, seed 92), tz =
  absTime * 0.08. The one global difference: cook rate 60 with Realtime OFF there, against cook rate 30
  with Realtime on in design2_thesis (changed on 28-29 Nov). The particle loop works per FRAME (noise
  push, 1 % pull to the sphere, and pointtransform1 turns the whole cloud by rx 2.7, ry 8.3, rz -24.4
  degrees every frame), while the field slide and the rotation of the birth sphere work per SECOND. At
  30 frames per second the per-frame part runs half as often against the per-second part, so the
  balance that made the plumes / vortices / eclipses is lost. Test next: design2_thesis at cook rate
  60, Realtime off, neutral controls.
- 6 Dec, design2_thesis at cook rate 60, Realtime off: the shape is no longer a circle (two lobes,
  open), but the image is dim because of the cache5 error above (design2_integration_log.md). The
  4 Dec tests (repeatability, drift look, render look) ran with that error AND at cook rate 30: the
  observer's "always a circle" judged a degraded image. Judgement of the 60 fps look after the fix.
- 6 Dec, CONFIRMED by the observer: design2_thesis at cook rate 60, Realtime off, with the cache5 error
  fixed, looks as liked (the original behaviour). Decision: the timing of the original patch is part
  of the visual engine and is restored for everything from now on: td/setup_playback.py sets cook rate
  60 and Realtime off; the renders play 60 rows per second (controllers' 30 fps values interpolated
  linearly) and record 60 fps movies; the two caches get their reset from a script.
  Consequences to decide: (1) F62, F63 and the F64 blind test ran at cook rate 30 with Realtime on, so
  on an engine whose particle loop moved half as often per second as the original: their visibility
  results are for that engine, and the particle response at 60 is faster (e.g. deformation follows in
  about half the seconds). (2) The drift look (4 Dec) ran at 30 fps and with the cache error: the
  drift choice (0.5 original, 1.0 preferred then) to be re-judged on the corrected renders. (3) Live,
  with Realtime off, the speed of the whole piece depends on how fast the computer renders (the reason
  of the 28 Nov change); the renders are exact.
- 6 Dec, REPEATABILITY PASSED (checks/check_repeat.py, 60 fps renders, C-multi v1.1, clip
  Q1_e8NQ2NH0nc8_0): 1622 of 1622 frames identical between the two renders (mean difference 0.00000,
  against 0.044 for 1 s of change). Rendering runs at 30 frames of computing per second (2282 rows in
  76 s), i.e. half real time; the movies play at 60 fps, in time with the music. Note: the 22 Oct
  version, live with Realtime off, runs at the speed the computer manages, so its time may have passed
  slower than real time; the renders show the piece at its nominal speed. Render look redone at 60 fps
  (Videos/thesis_stage2/look); observer's judgement of fluidity and drift pending.
- 6 Dec, render look at 60 fps, observer: "definitely better than before". Drift 1.0 preferred. The Q1
  (excited) videos are very fast, maybe too fast to follow the music; the Q3 (calm, blue) ones are
  liked very much. Note: the 22 Oct patch ran live at the speed the computer manages (renders compute
  30 frames per second, so live it ran at about half the nominal speed). Next: the same clips at 3/4
  and 1/2 of the nominal speed (checks/check_time_scale.py; stage2 TIME_SCALE: rows per second of music
  = 60 x scale, movie played at that frame rate, everything slows together, the look per frame and the
  music unchanged) to fix the overall speed together with drift.
- 6 Dec, speed check (Videos/thesis_stage2/speed): Q1 (excited) best at 3/4 speed, Q3 (calm) best at
  full speed. One global speed cannot give both. The speed control explains the split (B v1, 12
  training clips per quadrant, median speed): Q1 0.69, Q2 0.74 vs Q3 0.27, Q4 0.30; with the F63 curve
  the particle flow of an excited clip is about 4.8 times that of a calm one. Proposal (engine side,
  same for every condition, control-space results unchanged): td/speed_top.py multiplies the noise2
  flow and the math1 rotation by k = 1 - 0.25 * smoothstep((speed - 0.4) / 0.3): unchanged up to speed
  0.4, 3/4 from 0.7 up. To be judged on Q1 / Q3 renders at full speed (tag slowtop).
- 7 Dec, ENGINE CLOSED. Observer on the slowtop renders: "I like it" (Q1 now right, Q3 unchanged).
  Final visual engine for everything that follows: cook rate 60, Realtime off, renders at nominal
  speed, drift 1.0 for every condition (stage2.ENGINE_DRIFT), speed top slowed to 3/4, cache fix
  (design2_integration_log.md). From now on no change to Design 2 or to the controllers.
  Open before stage 2: F62 / F63 / F64-blind measured visibility on the 30 fps engine with half the
  per-frame motion (and F62 / F63 before the cache error, F64-blind too): their move-level visibility
  results describe that engine, not the final one.
- 7 Dec, F66 RESULT (thesis_findings.md): on the final engine the weak moves stay invisible (intensity
  0.05 / 0.10, density, palette, speed alone: all NOT VISIBLE; valid, 0 / 3 false alarms). The
  intensity limitation of F64 holds for the real artwork. Next: stage 2 (pre-registration, renders,
  blind pairs).
- 7 Dec, STAGE 2 (F65) PRE-REGISTERED (thesis_findings.md): rendered blind pairs on the final engine,
  render_stage2.py (all versions + pairs, about 2 h, resumable), stage2_test.py (3 blocks, then
  --summary). Then the Italian document and the final videos.
- 9 Dec, STAGE 2 (F65) RESULT (thesis_findings.md): valid (catch 0.12). C v1 vs C-multi v1 VISIBLY
  DIFFERENT (0.88), and C v1 preferred on every question in 4 / 4 pairs, order balanced: the team's
  larger joint moves are seen and judged worse. A vs B v1, C-multi v1 vs v1.1 (0.50), B v1 vs C v1 and
  memory (0.38) UNCERTAIN. A preferred over B v1 and C-multi v1 over v1.1 in 3 / 3 judged pairs; the
  B v1 vs C v1 and memory preference counts are confounded with order. Recall: C v1 never chosen.
  Next: the Italian document of the artistic analysis, then the final videos.
- 9 Dec, after F65, observer (artistic judgement, not a test): (1) the colour should be clearly more
  visible; (2) the calm extreme is never really slow: it should be able to almost stop when the music
  is quiet; (3) the piece often looks more music-driven than emotion-driven. Diagnosis: (1) at the
  emotion looks (palette 0.275 / 0.725, k = 0.45) shader v9 applies only half of the halo hue (kh 0.5)
  and no saturation; (2) the flow never goes below 1/3 of neutral and drift 1.0 slides the field at a
  constant rate whatever the speed (calm clips, B v1: speed median 0.29-0.31, p10 0.19-0.24, many
  quiet passages at 0.225); (3) in A's mapping turbulence follows the note attacks (0.35 x onset vs
  0.10 x arousal) and density the loudness, while the emotion travels through palette and deformation,
  the least visible channels (F62-F66).
- 9 Dec, ENGINE v2 PROPOSED (engine side only, same for every condition, controllers and control-space
  results unchanged; F62-F66 and F65 stay results of engine v1, whose .toe is in the git history):
  td/engine_v2.py. (1) palette shader v10 (palette_hue_v10.glsl): hue and saturation curve kh =
  smoothstep(0, 0.6, k) (0.84 at the emotion looks), saturation x1.4 at full hue, lightness on the v9
  curve, points still white. (2) Slow bottom: flow, sphere rotation and field slide x k_low(speed) =
  0.03 + 0.97 smoothstep((speed - 0.18) / 0.22): 0.135 at 0.225, 0.26 at 0.25, 0.58 at 0.30, 1 from
  0.40; the 3/4 top kept. (3) Turbulence through a Lag CHOP (0.5 s up, 1.5 s down) before the noise
  harmonic gain: folds follow phrases rather than every attack. To be judged on renders
  (checks/check_engine_v2.py: 3 look clips with the v1 versions to compare, 5 constant-speed clips to
  measure the remaining motion), then repeatability on v2, then a declared visibility check of the
  palette.
- 9 Dec, ENGINE v2 first look (checks/check_engine_v2.py; motion = mean absolute change of the frame
  over 0.5 s, colour = mean chroma of the lit pixels, same clips and seeds as the v1 looks): excited Q1
  motion 0.042 -> 0.041 (unchanged), chroma 0.054 -> 0.094; calm Q3 motion 0.019 -> 0.008, chroma
  0.031 -> 0.058; calm and quiet Q3 motion 0.017 -> 0.004, chroma 0.027 -> 0.057. Constant controls:
  motion at speed 0.18 / 0.225 / 0.25 / 0.30 / 0.50 = 0.003 / 0.007 / 0.011 / 0.024 / 0.039.
  Observer: the single-state clips do not show the transitions; side-by-side v1 | v2 renders of two
  stage 2b A-B-A playlists made (checks/check_engine_compare.py: b02 Q1 -> Q3 -> Q1, b04 Q4 -> Q1 -> Q4,
  C v1). On those: the v2 colour and the clearer split between music and emotion preferred; speed
  "perhaps better before". Decision: halfway for the slow bottom, LOW_FLOOR 0.03 -> 0.50
  (k_low 0.55 at speed 0.225, 0.62 at 0.25, 0.78 at 0.30, 1 from 0.40); colour and lag kept.
- 9 Dec, ENGINE v2 CLOSED. Observer on the halfway compare renders (checks/check_engine_compare.py,
  v1 | v2 side by side, b02 and b04, C v1): "perfect". Engine v2 for everything that follows: shader
  v10 (halo hue and saturation), turbulence through turb_lag (0.5 s up, 1.5 s down), slow bottom
  k_low = 0.50 + 0.50 smoothstep((speed - 0.18) / 0.22), speed top 3/4, cook rate 60, Realtime off,
  nominal speed, drift 1.0, cache fix (td/engine_v2.py; the v1 .toe is in the git history). Control-
  space results unchanged; F62-F66 and F65 describe engine v1. Next: repeatability on v2, then F67.
- 9 Dec, repeatability on engine v2 (checks/check_repeat.py, as on 6 Dec): NOT identical: 0 of 1622
  frames identical, mean difference 0.0025 (largest 0.0051 at 3.7 s; 0.0031 / 0.0019 / 0.0014 at
  5 / 15 / 25 s) against 0.058 for 1 s of change. Cause: turb_lag keeps its state across runs and the
  10 s settle does not erase it fully (1.5 s down lag: about e^-6.7 of the previous difference left);
  the particle loop carries the small difference, which fades during the clip. Fix (td/engine_v2.py):
  lag 0 while reset is on, so the lag state equals its input at the end of every reset. To re-check.
- 9 Dec, repeatability on engine v2 after the lag fix: PASSED, 1622 of 1622 frames identical (mean
  difference 0.00000, against 0.058 for 1 s of change). Engine v2 ready for F67.
- 10 Dec, F67 phase 1 RESULT (thesis_findings.md): C v1 preferred (mean rank 1.38, Friedman p 0.041),
  also first on development (p 0.009) and fluidity (p 0.024); emotion and music: C v1 first, not
  established. A, B v1 and C-multi v1 not separated. Top-row tendency; C v1 placed in the top row 6 of
  8 times, still first or second when in the bottom row. Next: phase 2 (reveal).
- 10 Dec, ARTISTIC SYNTHESIS by the observer (the author, after F67 and the post-hoc turbulence check;
  an artist's judgement with the names known, not a test):
  A: the most turbulent and immediate, but does not respond well in time.
  B v1: a middle way, often not interesting.
  C v1: artistically good, with a lot of turbulence, but can become too full and complex.
  C-multi v1: the most ordered and clean, with the best developments, visually less complex and so it
  can look less interesting; excellent response in time and well linked to the emotions.
  Proposal: the artistic analysis has reached its aim (the trade-offs between the controllers are
  understood); close it with the Italian document and the final videos.
- 10 Dec, ARTISTIC ANALYSIS CLOSED. F67 phase 2 not run (replaced by the synthesis above). Italian
  document of the results written (Docs: "Analisi artistica di Design 2: risultati"). Next: final videos
  on engine v2 (the F67 grids with the controllers' names are candidate material), then C-neural.
