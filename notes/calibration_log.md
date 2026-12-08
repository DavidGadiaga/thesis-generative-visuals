# Renderer calibration log

Record of how each visual control was tested and calibrated in
TouchDesigner.

Status: this patch is a **calibration prototype**, not the final artwork. It answered
"are these six controls understandable and separable?", not "is this the artwork?".
The visuals will be redesigned. What carries over is the meaning of each control
(the control interface below); the new artwork must be recalibrated with the same
procedure (`step_control.py`, same checks), and only that final version is frozen
before the A / B / C comparison.

## density  — KEEP
- Meaning: spatial scale / amount of visual detail.
- At 0: large, broad, smooth forms. At 0.5: medium forms. At 1: many small curves, fine detail.
- Visibility: very clear.
- Issue 1: blocky edges. Cause: `comp1` (Composite TOP inside the feedback loop) fell back to 128x128.
  Fix: `comp1` > Common > Output Resolution = Custom 1280x720, Output Aspect = Resolution.
- Issue 2: higher density also looked faster.
  Fix: Math CHOP `density_comp` between `math1` and `speed1`, Multiply = `1 - 0.6 * op('ctrl')['density']`
  (a first attempt, `(2.0 - 1.75*density)/2.0`, over-corrected: density 1 looked slower).
- Result: the density mapping was calibrated to reduce its perceived coupling with motion speed
  (judged by eye, not measured).

## speed  — KEEP
- Meaning: rate of motion of the pattern.
- At 0: slow drift. At 1: fast flow. Shape size stays the same across the range.
- Visibility: clear. No calibration needed.
- Observation: with feedback = 0.5, high speed also looked denser. Tested with feedback = 0:
  the effect disappears, so it comes from the trails (faster motion + persistence = longer,
  overlapping streaks). Accepted as a natural speed x feedback interaction, not a mapping error.
- Conclusion: the direct effects of speed and density are visually distinguishable; the apparent
  density increase at high speed was caused mainly by interaction with feedback.
- Note for later: combinations have consequences (high speed + low feedback = energetic but clean;
  high speed + high feedback = saturated; low speed + high feedback = lingering). The controller
  chooses points in a coupled control space, not six isolated sliders, which is an argument for
  stateful / planning control.
- Mapping: `select_speed` -> `math1` (range 0..1 -> 0.05..1.5) -> `density_comp` -> `speed1` (Speed CHOP, integrates) -> `clock` -> noise translate z.

## turbulence  — KEEP (provisional)
- Meaning: texture roughness / amount of fine detail inside the shapes (noise harmonics + roughness).
- Tested: `step_control.py turbulence 10 0 1` (others at 0.5).
- At 0: large, smooth, soft blobs. At 1: sharp, high-contrast, marbled / streaky bands with fine
  detail and some grainy, chaotic patches.
- Visibility: very clear.
- Observation (not fixed yet): at 1 the image is streaky and partly grainy. This may be amplified by
  the feedback trails and the 1.01 zoom (feedback was 0.5). Check with `feedback=0` only if it
  looks too messy in practice.

## deformation  — KEEP
- Meaning: how strongly the shapes are bent and warped (a second noise pushes the pixels around).
- Tested: `step_control.py deformation 10 0 1` (others at 0.5).
- At 0: soft, cloudy, fuzzy blotches (undistorted noise). At 1: smooth, liquid swirls; shapes bent
  and stretched.
- Visibility: clear.
- Turbulence vs deformation: clearly different. Turbulence adds fine texture / roughness (smooth ->
  rough, more detail). Deformation primarily warps and bends the large-scale geometry without adding
  the same kind of fine texture produced by turbulence.

## feedback  — KEEP
- Meaning: how long previous visual states stay visible (visual persistence / trails).
- Tested: `step_control.py feedback 10` (others at 0.5).
- At 0: cleaner image, mostly the current shapes, clear dark gaps, little or no persistence.
- At 0.5: lighter traces of previous shapes remain; short visual echoes; image starts to feel layered.
- At 1: many faded, lighter previous shapes stay in the background; long trails, streaking outward
  (from the 1.01 zoom); image feels fuller and more crowded. Current shapes are still visible, mixed
  with more history. Does not go solid white or freeze.
- Visibility: very clear.
- Interaction 1: higher feedback makes the image feel denser / fuller, because old frames accumulate
  (same family as speed x feedback).
- Interaction 2: higher feedback also makes the image lighter and lower in contrast. Cause: `comp1`
  uses Maximum, so each pixel keeps the brighter of the current and the previous frame; bright shapes
  persist and gradually cover the dark areas. Not fixed. If needed later: limit the useful range
  (e.g. 0-0.8) or try a different composite operation.
- Range: full 0-1 usable. Confirmed while moving: at 1 the past stays visible and the image gets busier,
  but the current motion is still readable and it does not become excessively chaotic.
- Why it matters: feedback is the only control that adds temporal persistence (visual memory), not
  just more spatial complexity.

## palette  — KEEP (midpoint fixed)
- Meaning: colour temperature, cold <-> warm.
- Tested: `step_control.py palette 10` (others at 0.5).
- At 0: black -> deep blue -> cyan. Clearly cold (water / ice). Looks good.
- At 1: black -> red -> orange. Clearly warm (fire). Looks good.
- At 0.5: magenta in the darker areas, pale green in the brighter areas. Neither cold nor warm; looks odd.
- Cause: the Cross TOP averages the two finished images pixel by pixel. Deep blue + red average to
  magenta; cyan + orange average to a pale green. So the in-between colours belong to neither palette.
- Finding: palette works as a control, but the interpolation path through colour space is
  artistically poor.
- Why it matters: intermediate palette values must be visually intentional, because the controller
  can frequently traverse them during continuous control. (This does not imply "neutral emotion =
  palette 0.5"; that only holds if a controller is explicitly designed that way, e.g. A with
  palette = (V+1)/2. B and C may choose palette from more than current valence.)
- Fix applied: three anchor palettes (cold / mid / warm). The artist defines the middle explicitly;
  palette 0 -> 0.5 blends cold -> mid, 0.5 -> 1 blends mid -> warm.
  - `ramp_mid` (copy of `ramp_cold`, own keys table `ramp2_keys`): black -> deep violet
    (H 273, S 0.9, V 0.6) -> soft lavender-pink (H 300, S 0.26, V 0.95).
  - `look_mid`: input 1 = `comp1`, input 2 = `ramp_mid`.
  - `cross1`: `look_cold` + `look_mid`, Cross = `min(1, 2 * op('ctrl')['palette'].eval())`.
  - `cross2`: `cross1` + `look_warm`, Cross = `max(0, 2 * op('ctrl')['palette'].eval() - 1)`.
  - `out` now takes `cross2`.
- Provisional colours (artist choices, not a thesis claim): cold = black -> deep blue -> cyan;
  mid = black -> deep violet -> lavender/pink; warm = black -> deep red -> orange.
- Result (`step_control.py palette 10 0 0.25 0.5 0.75 1`):
  - 0: deep blue / cyan.
  - 0.25: indigo darks, soft sky-blue / periwinkle highlights.
  - 0.5: violet with pale pink highlights.
  - 0.75: plum / wine darks, peach / salmon highlights.
  - 1: red / orange.
  - No colours outside the cold -> violet -> warm path (the pale green is gone). Reads as one
    continuous journey.
- Observation (not fixed): the middle of the range is softer / more pastel than the two vivid ends,
  because the mid ramp's bright key has low saturation. Artist choice; raise that key's saturation
  if a more vivid middle is wanted.

## Summary
- density -> spatial scale / detail
- speed -> movement rate
- turbulence -> fine texture / roughness
- deformation -> large-scale warping
- feedback -> visual persistence / trails
- palette -> colour temperature (cold <-> violet <-> warm)

All six controls calibrated and kept. The artwork will be redesigned; the final version is
recalibrated and frozen before A / B / C.

---

## To fix before real experiments
- `clock` red badge: checked and harmless. Textport: `clock` errors / warnings / scriptErrors,
  `speed1` errors and `op('/project1').errors(recurse=True)` are all empty; `clock` cooks
  normally at 60 samples/s. Closing and reopening the file removed the badge: it was a stale
  display. Resolved.
- `clock` grows without limit (about 8335 after a long session). Fine for now, but reset
  `speed1` at the start of every experimental run so each condition starts from the same
  noise state (reproducible, fair comparison).
- Check frame rate / smoothness on the final artwork, not on this prototype.
