# Design 2 (luminous orb): integration log

Chosen candidate after the particle patch was dropped (see `particle_integration_log.md`).
Look: one coherent body of light inside a glowing sphere; over time it becomes an eclipse,
a smoke plume, a spiral vortex, a half-moon glow. White light, film grain, chromatic fringes.

## How the network works (from screenshots)
Same family as the particle patch (positions stored in images, feedback loop, instancing):

1. Shape: `pointGenerator` (Base COMP) -> `null4`: the birth positions, points forming a sphere.
2. Motion loop (TOPs): `feedback1` -> `over1` (with `null4` -> `level3`) -> `noise2` -> `pointtransform1`
   -> `level1` -> `end` (target of `feedback1`).
   - `noise2` pushes the points (position-based noise).
   - `pointtransform1` rotates the whole cloud with rx / ry / rz from `null1` (CHOP section).
   - `over1` + `level3` mix the original sphere positions back in every frame: this pull-back keeps
     the points one coherent body (the key difference from the stringy particle patch).
   - `end` -> `math3` -> `math2` -> `comp1` -> `pos` -> instancing.
3. Rotation (CHOPs): `keyboardin1` -> `select2` + `noise1` -> `hold1` (holds a new random value when a
   key is pressed) -> `select1` -> `math1` -> `speed1` (integrates) -> `null1` (rx, ry, rz).
   `select3` -> `count1` -> `null3` counts key presses. Keyboard = uncontrolled input, like the mouse
   before: must be off or fixed during experiments.
4. Render and look: `add1` -> `convert1` -> `geo1` (instances from `pos`), `cam1`, `constant1` (MAT,
   white) -> `render1` -> `feedback2` -> `level2` -> `rgbaDelay` -> `add2` (+ `render1`) -> `bloom1`
   -> `rgbaDelay1` -> `add3` -> `transform1` (output).

## Planned control mapping (provisional, to test)
| Control | Where | Meaning |
|---|---|---|
| speed | `noise2` amplitude (flow step per frame) + `math1` gain (rotation rate) | how fast the body flows and turns |
| turbulence | `noise2` Harmonic Gain (0 smooth sheets -> 0.5+ crumpled folds) | fine chaotic agitation of the light |
| deformation | `level3` pull-back strength (less pull = shape dissolves further) | how far the body leaves its sphere |
| feedback | `level2` opacity (render trails) | smoke / light persistence |
| palette | new Lookup TOP right after `render1` (three ramps), before trails/fringes/bloom | cold -> mid -> warm light |
| density | `constant1` alpha / point size / visible point count (to design) | how full / bright the mass is |
| (optional) | `rgbaDelay` amount | chromatic split as extra tension cue |

## Findings
- `render1` warning: "Resolution limited to max 1280x1280 with Non-Commercial key". Harmless; render is
  720x1280 (portrait 9:16). Note: the free licence caps output at 1280 px; a bigger demo output would
  need a paid / educational licence.
- `render1` is 32-bit float RGBA -> switch to 16-bit float (same fix that gave +11 fps on the particle
  patch). Keep the POSITION textures (pointGenerator, feedback1, noise2, pointtransform1, end, pos) at
  32-bit: positions need the precision.
- fps: ~31 (project set to 60) before any fix.
- Agitation test 1: `noise2` Amplitude 1 -> 3 made the motion clearly FASTER, not obviously bigger.
  Reason: `noise2` sits inside the feedback loop, so its amplitude is the step each point is pushed per
  frame = flow speed. -> noise2 Amplitude is a natural SPEED knob (with `math1` for rotation speed).
  Agitation must come from elsewhere: test harmonics / roughness / period next.

- `noise2` is Simplex 3D (GPU): Roughness is unused (greyed out); its role is taken by
  Harmonic Gain (strength of the extra harmonic layers). Original: Harmonics 3, Spread 2, Gain 0
  (so the harmonics had no effect), Period 2, Amplitude 1, Seed 92, Monochrome On.
- Agitation test 2: Harmonic Gain 0 -> 0.5. Gain 0 = big smooth sheets of light; gain 0.5 = the body
  breaks into crumpled folds and many small wisps, more complex and restless. -> TURBULENCE knob =
  `noise2` Harmonic Gain. Combined with speed (Amplitude), this gives the agitated end of the range.
- `project.cookRate` = 60 but fps ~31 even with `render1` at 16-bit: a real slowdown, cause unknown.
  Next: particle count (`pos` resolution), then bypass tests (rgbaDelay, rgbaDelay1, bloom1).

- Particle count: `pos` = 1000x1000 (1M points, 32-bit), same as the particle patch.
- fps diagnosis (all stayed ~30): skipping both `rgbaDelay` COMPs (palette component: cache of past
  frames, R/G/B taken from different moments -> rainbow fringes); render1 at quarter resolution
  (360x640); Transparency Sorted Draw -> Order Independent. So the cost is not pixels, not the fringes,
  not sorting. render1 settings: Anti-Alias 4x, Render Mode 2D, Transparency Sorted Draw with Blending.
- Decision: stop optimising. A steady 30 fps is fine for this slow, smoky artwork and for latency
  (33 ms per frame vs the ~1 s budget for agent decisions). Set `project.cookRate = 30` so the patch is
  stable instead of failing to reach 60. What matters for experiments is that fps stays STEADY, because
  the motion is a fixed step per frame. Revisit only if fps drops below 30 once Python, audio and the
  controller run on the same laptop (option: fewer points, e.g. 700x700).

## Step 0: control input  — DONE
- `oscin1` (OSC In CHOP, port 7000) -> `ctrl` (Null). Six channels arrive; `set_control.py speed 0.9`
  shows live. `project.cookRate` = 30 (saved in design2_thesis.toe).

## Step 1: speed  — DONE (flow + rotation; better with rotation slowing too)
- `noise2` Amplitude: `3 ** (2 * op('ctrl')['speed'] - 1)` -> 0: 0.33, 0.5: 1 (original), 1: 3
  (exponential so each half of the range feels like an equal change; 3 = the tested "fast" value).
- At speed 0 the body still moves (by design: amplitude floor 0.33, a frozen image reads as broken;
  plus the rotation was not yet connected).
- Rotation joined to speed: `math1` (CHOP, Mult-Add) Multiply was 25, now
  `25 * 2 ** (2 * op('ctrl')['speed'] - 1)` -> 0: 12.5, 0.5: 25 (original), 1: 50. Gentler factor (x2)
  than the flow (x3) so the fast end is not dizzying. Safe to change live: `speed1` integrates the rate,
  so the rotation angle never jumps.

## Step 2: turbulence  — DONE
- Retest (Harmonics 3, speed=0): clear difference. 0 = one soft glowing mass with smooth gradients
  (silk / fog). 1 = crumpled: many small folds and wrinkles, sharp bright creases, chromatic fringes on
  the edges (crumpled foil / torn cloth). No visible increase in flow speed: only more local activity
  of the small folds, which is the intended meaning (complexity, not velocity). No compensation needed.
- Check (in progress): compensate flow at high turbulence to see whether turbulence was
  secretly adding speed. `noise2` Amplitude temporarily
  `3 ** (2 * op('ctrl')['speed'] - 1) * (1 - 0.3 * op('ctrl')['turbulence'])` (turbulence 1 = 30% slower
  flow). Test at normal speed: `step_control.py turbulence 15 0 1`. If turbulence 1 now feels slower than
  0 -> over-corrected, revert; if it feels the same as 0 -> keep the compensation.
- Result at normal speed: turbulence 1 still looks FASTER even with -30%. (At speed=0 everything was
  too slow to notice.) Likely cause: harmonic layers are added on top of the base noise, so the total
  push per frame grows to ~1 + g + g^2 + g^3 (about 3x at g = 0.8); fine layers also make points
  zigzag, which reads as faster.
- Next try: normalise by the total harmonic weight:
  `3 ** (2*op('ctrl')['speed']-1) / (1 + 0.8*op('ctrl')['turbulence'] + 0.64*op('ctrl')['turbulence']**2
  + 0.512*op('ctrl')['turbulence']**3)` (turbulence 1 -> flow / 2.95; 0.5 -> / 1.62).
- `noise2` Harmonic Gain (original 0): `0.8 * op('ctrl')['turbulence']` -> 0: 0 (original smooth
  sheets), 0.5: 0.4, 1: 0.8 (crumpled folds, small wisps). Neutral 0.5 is a little busier than the
  original; acceptable (the original look is the calm end here).
- First test hard to judge: Harmonics was at 1 (originally 3), so the gain had only one weak
  layer to act on; and the overall shape changes constantly. Retest with Harmonics = 3 and
  `step_control.py turbulence 15 0 1 speed=0` (slow motion so texture is visible); judge the
  texture of the surfaces (silk vs crumpled), not the overall shape.
- Watch: extra harmonics add displacement, so higher turbulence may also look FASTER (coupling with
  speed, like density/speed in the first patch). If so, compensate amplitude.

- Normalised compensation applied; visual verdict: looks good.

## Step 3: deformation  — DONE (final: try 3, pull range 10% -> 0.1%; 0 still moves; both ends approved)
(history below)
- Speed check: no clear speed difference.
- Why weak/slow: the pull sets how far the body CAN drift, but it takes about 1/pull frames to get
  there. 3% -> ~1 s, 1% -> ~3 s, 0.33% -> ~10 s at 30 fps. A 15 s test only shows part of it.
- Try 1: wider range `1 - 0.01 * 5 ** (1 - 2 * op('ctrl')['deformation'])` -> 0: 0.95, 0.5: 0.99,
  1: 0.998; test `step_control.py deformation 30 0 1`.
- Try 1 result: better but still needs to be stronger. Keep the wider pull range.
- Try 2: add an immediate large-scale warp of the rendered image:
  `noise_warp` (Noise TOP, Period 1, Monochrome Off, Transform translate z = `absTime.seconds * 0.1`)
  -> `displace_def` (Displace TOP, input 1 = `render1`, input 2 = `noise_warp`,
  Displace Weight x and y = `0.2 * op('ctrl')['deformation']`); `displace_def` replaces `render1` as the
  input of `feedback2` and `add2`, so trails, fringes and bloom follow the warp.
  Deformation = slow dissolve of the body (pull) + instant bending of the light (warp).
- Try 2 result: image warp rejected; removed (render1 wired back to feedback2 + add2).
- Try 3: pull only, wider still: `1 - 0.01 * 10 ** (1 - 2 * op('ctrl')['deformation'])`
  -> 0: 0.90 (10% pull), 0.5: 0.99, 1: 0.999 (0.1% pull). Risk: at 0 the body may look frozen;
  at 1 the dissolve develops slowly (~30 s). Fallback: expansion push in `pointtransform1` scale.
- Try 3 result (`step_control.py deformation 15 0 1`): clear difference. 0 = a full, evenly glowing
  ball, the light filling the whole sphere, soft (full moon, contained). 1 = the body breaks open: half
  the sphere goes dark, the light gathers into sharp, carved folds and a bright crescent with chromatic
  fringes (dramatic, torn). Pending: does 0 look frozen while moving?
- (original note) If still weak or too slow: add an immediate image-level warp (Displace TOP after the render) as part
  of deformation, so the change is visible at once while the slow dissolve builds up.
- Test `step_control.py deformation 15`: 0 = the light fills a tight, round sphere with a bright,
  sharp outer shell (eclipse rim); "held, contained". 0.5 = original. 1 = the shell fades and
  dissolves, the light gathers into a free-floating plume / flame inside; looser, less round. Stays
  inside the frame, no mess.
- Side effect: deformation 1 is darker overall (fewer points sit on the shell, so less light piles
  up there). Natural; note for density / brightness later.
- `level3` is at defaults (Opacity 1). The pull-back lives in `level1` (just before `end`):
  Post > Opacity = 0.99. Each frame the moving points keep 99% and 1% of the original sphere shows
  through in `over1` -> a 1% pull per frame toward the sphere.
- Mapping: `level1` Opacity = `1 - 0.01 * 3 ** (1 - 2 * op('ctrl')['deformation'])`
  -> 0: 0.97 (3% pull, tight round body), 0.5: 0.99 (original), 1: 0.9967 (0.33% pull, spreads out).
- Watch: at 1 the body may leave the frame or dissolve too much; may also look faster (points travel
  further before being pulled back).

## Step 4: feedback  — in progress
- Trail loop: `feedback2` -> `level2` (Post > Opacity, original 0.7) -> `rgbaDelay` -> `add2` (+ render).
- Mapping: `level2` Opacity = `1 - 0.3 * 2 ** (1 - 2 * op('ctrl')['feedback'])`
  -> 0: 0.4 (short trails), 0.5: 0.7 (original), 1: 0.85 (long trails).
- Watch: the trails are ADDED to the new frame, so total brightness ~ 1 / (1 - opacity): about 1.7x at
  0, 3.3x now, 6.7x at 1. Expect feedback 1 brighter/whiter and 0 darker. If too strong, add a
  brightness compensation (Level after add2 scaled by (1 - opacity) / 0.3).

- Test result: brightness side effect confirmed and strong. feedback 0 = dim, faint wisps;
  feedback 1 = blown-out white/orange mass (structure lost).
- Transient red/colour flash right after each jump: `rgbaDelay` takes R, G, B from different past
  frames, so a sudden brightness change arrives in the channels at different moments -> a short red
  (or cyan) tint. Harmless; smaller once brightness is compensated, and the controller will glide
  between values (blend) instead of jumping.
- Fix: brightness compensation on the fresh frame. New Level TOP `level_comp` between `render1` and
  `add2` (render1 -> feedback2 unchanged), Post > Brightness 2 =
  `(1 - op('level2').par.opacity.eval()) / 0.3`. Steady-state brightness = render / 0.3 at every
  feedback value (same as the original); feedback then changes only trail length.

- Compensation result: brightness now roughly constant across the range (no blowout).
  feedback 0 = crisp, raw and GRAINY (sparkling film-grain noise visible: short trails no longer
  average out the per-frame point scatter). feedback 1 = smooth, soft, smoky and layered, with
  chromatic fringes. Grain at 0 is a natural consequence; if unwanted, raise the floor (0.4 -> 0.5).

- Visual verdict: 0 too grainy, 1 should be a bit more luminous. Changes:
  `level2` Opacity = `0.55 + 0.3 * op('ctrl')['feedback']` -> 0: 0.55, 0.5: 0.7 (original), 1: 0.85.
  `level_comp` Brightness 2 = `(1 - op('level2').par.opacity.eval()) / 0.3 * (1 + 0.8 * max(0, op('ctrl')['feedback'] - 0.5))`
  -> same brightness for 0 to 0.5, gradually up to 1.4x at feedback 1 (glow follows).

- Visual verdict: overcorrected both ways -> in between: `level2` Opacity = `0.48 + 0.37 * op('ctrl')['feedback']`
  (0: 0.48, 0.5: 0.665, 1: 0.85); `level_comp` boost factor 0.8 -> 0.5 (1.25x at feedback 1).

- Visual verdict: back to the first, grainier version at 0. `level2` Opacity = `1 - 0.3 * 2 ** (1 - 2 * op('ctrl')['feedback'])`
  (0: 0.4, 0.5: 0.7, 1: 0.85); boost factor stays 0.5 (1.25x at feedback 1).

- Luminosity boost factor 0.5 -> 0.35 -> 0.15 -> 0 (full compensation; negative values make feedback 1
  dimmer, e.g. -0.3 -> 0.85x). Feedback DONE: approved ("perfect") with boost 0 (full compensation) and the
  original range 0.4 -> 0.85.

## Step 5: palette  — in progress (plan changed)
- Observation: in this design colour lives only in the LIGHT (rainbow fringes, halo), not in the particles.
  Keep that concept: particles stay white, palette changes the colour of the light around them.
- New plan: tint only the glow branch. Constant TOP `tint` (colour from palette) and Composite TOP
  `tint_glow` (Operation Multiply, input 1 = `rgbaDelay1`, input 2 = `tint`) -> `add3` in place of
  `rgbaDelay1`. Tint: p=0 icy blue (0.35, 0.65, 1), p=0.5 white (1, 1, 1) = original, p=1 amber
  (1, 0.6, 0.25), piecewise linear through white:
  R `1 - 0.65 * max(0, 1 - 2 * op('ctrl')['palette'].eval())`
  G `1 - 0.35 * max(0, 1 - 2 * op('ctrl')['palette'].eval()) - 0.4 * max(0, 2 * op('ctrl')['palette'].eval() - 1)`
  B `1 - 0.75 * max(0, 2 * op('ctrl')['palette'].eval() - 1)`
  (Values kept <= 1 so an 8-bit Constant does not clip.) The fringes on the body (rgbaDelay in the trail
  loop) stay rainbow; extend the tint there too if wanted.
- Build notes: `add3` must have exactly two inputs (add2 + tint_glow; dropping on the node adds a
  third). `tint_glow` Common: Output Resolution Custom 720x1280, Output Aspect = Resolution, Pixel Format
  16-bit float (it had taken the square `tint`'s size/aspect -> blocky, stretched image; `add3` has
  Fixed Layer = Input 2, so input 2 sets its frame). Checked: `add3` 720x1280, 9:16, 16-bit float.
- Test: glow-only tint barely visible (the bloom branch is a small part of the light; most of the
  halo / smoke light is in the trail loop).
- Next: tint the TRAILS too, inside the loop. Constant `tint_trail` (720x1280, aspect Resolution) +
  Composite `trail_tint` (Multiply, 720x1280, aspect Resolution, 16-bit float), input 1 = `rgbaDelay`,
  input 2 = `tint_trail`, output -> `add2` in place of `rgbaDelay`. The multiply repeats every frame,
  so mild values give clear colour in the smoke while fresh particles (render1 -> level_comp) stay white.
  Values: cold (0.75, 0.9, 1), neutral (1, 1, 1), warm (1, 0.88, 0.7):
  R `1 - 0.25 * max(0, 1 - 2 * op('ctrl')['palette'].eval())`
  G `1 - 0.1 * max(0, 1 - 2 * op('ctrl')['palette'].eval()) - 0.12 * max(0, 2 * op('ctrl')['palette'].eval() - 1)`
  B `1 - 0.3 * max(0, 2 * op('ctrl')['palette'].eval() - 1)`
  Note: colour strength then grows with feedback (longer trails = more passes) -> palette x feedback
  interaction, acceptable / to note.
- Tinting the trails would colour everything; the aim is to KEEP the white light + rainbow-fringe
  look. -> Trail tint dropped (rgbaDelay -> add2 directly). Glow tint (imperceptible) can be removed too.
- New meaning of palette for this design: amount of colour / chromatic intensity, not temperature.
  0 = pure white light (no fringes, calm, clean), 0.5 = as now, 1 = strong rainbow fringes (vivid).
  Knob: the two `rgbaDelay` components (palette RGBA Delay comp: cache of past frames, R/G/B from
  different moments, `drywetMix` inside) -> their delay amount and/or dry/wet mix. Need the custom
  "RGBA Delay" parameter page to map it. Still an artist-defined colour space, as the thesis requires.
- Clarified: palette should change the COLOUR of the rainbow and of some particles, not make
  everything one colour; white stays white.
- Solution: hue-family shift at the end. GLSL TOP `palette_shift` between `add3` and `transform1`,
  shader `palette_hue.glsl`: converts to HSV, pulls every hue toward a target (cold 0.58 blue, warm
  0.07 orange) keeping a spread of a quarter of the hue circle at the ends; 0.5 = unchanged. White
  (no saturation) is unaffected, variety survives. Uniform `uPalette` = `op('ctrl')['palette']`.
  Pixel Format 16-bit float (HDR-safe: rgb2hsv works with values > 1).
- Shader works; 0.5 identical to original. Warm side too subtle (the original rainbow already
  leans warm/orange). Shader v2: warm squeeze 0.9 (cold 0.75) + saturation boost at the ends
  (warm 0.6, cold 0.3); white stays white.
- Verdict unsure (maybe v1 preferred). v3 = middle: warm squeeze 0.82, boost warm 0.3 / cold 0.15.
  Final colour tuning deferred to the all-controls review (artist choice, controller-independent).
- Jump test: calm preset (palette 0.15) showed a GREEN rainbow. Cause: the dominant orange halo sits
  opposite the cold target (blue) on the hue wheel, so with shortest-path wrapping slightly yellower
  oranges were moved through green. Shader v4: the wheel is cut at a fixed hue (cold: 0.30 green, warm:
  0.42 cyan) and hues move toward the target without crossing it; colours right at the cut are faded.
  Checked hue mapping: palette 0 -> 186-261 deg (cyan..blue-violet), 0.15 -> orange 294 (violet-magenta),
  green 166 (teal), 0.85 / 1 -> warm range 342-42 deg; 0.5 identity.
- v4 made intense look less warm: with the warm cut at cyan, cyan/green fringes went to
  pink-magenta (~315 deg) instead of gold/yellow (~78 deg). v5: warm cut back at 0.57 (= v3 warm
  behaviour), cold cut stays at 0.30 (green fix).
- v5 calm still read green. Offline check (numpy re-implementation run on a screenshot of the
  original look): v3 calm sent most of the orange halo to 120-150 deg (green); v4/v5 calm sent it to
  270-330 deg (violet/magenta) - no longer green but not cold either. Root cause: any hue ROTATION from
  orange toward blue must pass through green or magenta.
- Shader v6: build the full cold/warm version of each colour (cold: target 0.57, squeeze 0.88 -> about
  195-240 deg; warm: target 0.07, squeeze 0.82), then CROSS-FADE in RGB from original to full by k.
  In-between colours become soft/whitish instead of green/magenta. Offline: palette 0 and 0.15 -> blue /
  blue-lavender halo (no hue in 90-180 deg), 0.85 and 1 -> orange, 0.5 identical.
- Found: `palette_shift_pixel` still contained v1 (file never reloaded), so ALL palette tests so far
  (v2-v5 judgements, jump test colours) were v1. v6 pasted directly into the DAT; File link to be
  cleared. Palette range to be re-judged with v6 (`step_control.py palette 10 0 0.25 0.5 0.75 1`).
  Tuning knobs in the shader: target, squeeze, satBoost per side.
- Visual verdict: warmer. v7: warm target 0.06, squeeze 0.90, satBoost 0.60; new `whiteTint` (default 0.5) gently
  tints the white light too (cold: icy 0.8/0.9/1.0, warm: candle 1.0/0.82/0.62), scaled by k. Preview
  (rows whiteTint 0 / 0.5 / 1, columns palette 0.15 / 0.5 / 1): `palette_v7_tint_preview.png`.
- Decision: whiteTint = 0 for now (particles stay pure white; only the rainbow/halo changes colour).
- Earlier three-ramp plan (superseded):
- Plan: colour the white light right after the render. Three Ramp TOPs (horizontal): `ramp_cold`
  (black -> deep blue H215 S0.9 V0.7 -> icy white H200 S0.15 V1), `ramp_mid` (default black -> white =
  the original look at palette 0.5), `ramp_warm` (black -> deep orange-red H20 S0.95 V0.8 -> warm
  white-gold H40 S0.2 V1). Blend with `cross_pal1` / `cross_pal2` (same expressions as the particle
  patch) -> Lookup TOP `look_pal` (input 1 = `render1`, input 2 = `cross_pal2`) -> `level_comp`.
  Cold -> white -> warm is a colour-temperature path with no off-path midpoint colours.

## Step 6: density  — DONE (option C: population + drifting feedback echoes)
- Palette v3 check skipped for now; colours to be reviewed with all controls together.
- Density = how full / rich the mass of light looks. First try: brightness of each point via the
  particle material `constant1` (Constant MAT, white). Color R, G, B = `0.4 + 1.2 * op('ctrl')['density']`
  -> 0: 0.4 (only the densest folds show, sparse), 0.5: 1.0 (original), 1: 1.6 (full, rich mass).
  With overlapping points the light piles up, so dim points read as a thinner cloud, bright points as
  a fuller one. Watch: overlaps with overall brightness and with feedback's look.

- Try 1 (brightness) skipped: risk of overlap with feedback/brightness.
- Try 2 (population): `geo1` Instance Count Mode = Manual, Num Instances =
  `int(1000000 * (0.1 + 0.9 * op('ctrl')['density']))`. Visual verdict: at high values it looks like high feedback
  (both give a full, smooth, continuous body; both low ends look sparse/grainy). Overlap -> rejected.
  Revert: Instance Count Mode = Instance OP(s) Length.
- Try 3: density = spatial scale of the forms, the same meaning as in the calibration patch
  (density -> spatial scale / amount of structure). `noise2` Period (original 2):
  `2 * 2 ** (1 - 2 * op('ctrl')['density'])` -> 0: 4 (one or two big lobes), 0.5: 2, 1: 1 (many smaller
  forms). Distinct from feedback (time) and turbulence (fine roughness on top). Watch: may look faster
  (points cross smaller features faster) -> compensate amplitude if so, as in the first patch.

- Try 3 (noise Period / size of forms): does not read as density. Reverted (Period = 2).
- Comparison of three candidates:
  - A, orb size (`geo1` Uniform Scale `0.65 + 0.7 * density`): reads as bigger / smaller, not density.
    Kept as an idea (possible extra control "expansion"). Reverted to 1.
  - B, thickness of the light: particles are one point each (`add1`), `convert1` Particles Per Point,
    Render as Lines (= 1 px dots). Tried point sprites (`sprite_d`, size 1-3 px, brightness compensated):
    Verdict: bad. Reverted (geo1 Material = constant1, convert1 Render as Lines).
  - C, population + reworked feedback: population as in try 2 (`geo1` Manual instance count); make
    feedback distinct by letting the light's memory DRIFT: Transform TOP `fb_drift` in the trail loop
    between `level2` and `rgbaDelay`, Uniform Scale `1 + 0.03 * max(0, op('ctrl')['feedback'] - 0.5)`
    (no change up to 0.5; at 1 the trails expand outward as echoing shells). Then high feedback = echoes /
    afterimages, high density = full solid body.
  - D (fallback): replace density with rainbow spread ("shimmer").
  - C result (screenshots): density 1 (feedback 0.5) = solid, bright, compact body, strong white core,
    clean shell. feedback 1 (density 0.5) = hazy, diffuse, dreamy, with faint expanding echo shells
    around the body and a softer core. Now visibly different at the high ends. Awaiting the visual verdict.
  - Verdict: approved. Echo strength in `fb_drift` 0.03 -> 0.05 (scale 1.025 per frame at
    feedback 1): `1 + 0.05 * max(0, op('ctrl')['feedback'] - 0.5)`.
  - Cleanup: leftover tint nodes (`tint`, `tint_glow`, `tint_trail`, `trail_tint`) to delete if not in
    the output chain.

## Control mapping v1 (all six connected)
| Control | Node / parameter | Expression | Meaning in this artwork |
|---|---|---|---|
| speed | `noise2` Amplitude (normalised by turbulence) + `math1` Multiply | see steps 1-2 | how fast the light flows and turns |
| turbulence | `noise2` Harmonic Gain (Harmonics 3) | `0.8 * turbulence` | smooth silk -> crumpled folds |
| deformation | `level1` Opacity (pull back to sphere) | `1 - 0.01 * 10 ** (1 - 2 * deformation)` | whole, contained ball -> broken open |
| feedback | `level2` Opacity + `level_comp` brightness compensation + `fb_drift` scale | `1 - 0.3 * 2 ** (1 - 2 * feedback)` | crisp, grainy -> hazy, dreamy, echoing |
| palette | GLSL `palette_shift` (`palette_hue.glsl`) uniform `uPalette` | `palette` | cold rainbow -> original -> warm rainbow; white stays white |
| density | `geo1` Instance Count (Manual) | `int(1000000 * (0.1 + 0.9 * density))` | thin, ghostly -> full, solid body |

Next: jump test (CALM <-> INTENSE) for responsiveness, disable keyboard input for experiments, then the
controller side (scenarios + controller A).

## Jump test 1 (all six connected, shader v7, whiteTint 0)
- Observed: about 7-8 s - but probably misread as how long each state is held (script holds 10 s). To redo:
  count from the jump line appearing to the image clearly showing the new mood.
- Redone: transitions are quite immediate (about 1 s) in both directions. Responsiveness OK; the slow
  deformation dissolve continues afterwards but the mood change reads at once. Diagnosis above kept as
  background (inertia note still valid for the thesis).
- Prime suspect: deformation. The pull sets how far the body can spread, but reaching it takes about
  1/pull frames: intense 0.9 -> pull 0.16% -> ~625 frames = ~21 s at 30 fps; calm 0.2 -> pull 4% ->
  ~25 frames = ~0.8 s. Prediction: calm -> intense slow, intense -> calm fast (asymmetric).
- Instant channels: palette (post shader), density (instance count), feedback (trail length, few
  frames), speed/turbulence (field changes at once, shape follows in ~1 s).
- Next: test deformation alone (`step_control.py deformation 10 0.2 0.9 0.2 0.9`), then fix: weaker
  minimum pull (faster, less dissolve) and/or a fast outward push component for deformation.
- Thesis note: the visual system has inertia (state takes seconds to follow the controls) -> real
  argument for stateful / anticipatory control (B, C).

## Responsiveness question: are quick emotion changes visible enough?
- Design is slow and smoky by nature. Lag sources: (1) `level2` render trails smear changes;
  (2) speed/turbulence only change the NEXT steps of the point simulation, the shape needs a moment
  to evolve; (3) the only instantly visible channel (colour) is not connected yet.
- Realistic target: emotion estimates change on a scale of seconds (estimator ~2 updates/s), so a
  change should read within about 1-2 s; musical events (onsets) are a separate, faster layer.
- Fast channels available: palette (instant), feedback / trail length (shorter = more responsive),
  brightness / bloom / chromatic split as possible extras.
- Test: `jump_test.py` jumps CALM <-> INTENSE presets; count seconds until clearly different
  (<1 s great, 1-3 s fine, >3 s too slow). Run now (speed + turbulence) and again after palette and
  feedback are connected.

## Open checks
- fps (hands-off), and the warning on `render1`.
- Agitation test: can it look tense / chaotic, not only faster?
- Colour test: does it stay beautiful through the three palettes?
- Work in a copy: `design2_original.toe` untouched, `design2_thesis.toe` for changes.

## Drift control (28 Nov) - artistic analysis, see artistic_analysis.md
- Working file from now on: `design2_thesis.toe` (copy of dancing lights sphere.toe = .17; TouchDesigner
  2025.32050 also keeps numbered copies, e.g. design2_thesis.1.toe).
- New CHOP chain: `drift_rate` (Constant, channel `rate` = `0.16 * op('ctrl')['drift']`) -> `drift_speed`
  (Speed, Limit Type Off, Reset on Start On, Reset pulse available) -> `drift_z` (Null).
- `noise2` Transform tz: `150 + op('drift_z')['rate']` (was `absTime.seconds*0.08`): the field slides at
  0.16 * drift per second, 0.08 at drift 0.5 as before, never jumps, and restarts from 150 when the
  project starts (same starting field).
- `math1` Multiply: `25 * 2 ** (2 * op('ctrl')['speed'] - 1) * 2 * op('ctrl')['drift']` (rotation now
  scaled by drift; 25 at speed = drift = 0.5, as before).
- `noise2` Seed: constant 92 (was `op('null3')['k3']`, the key-press counter).
- Original keyboard controls of the patch (note "controls" in the network): 1 = reset, 2 = change seed,
  3 = change noise TOP. Not to be used during experiments; the reset is a candidate for a per-run reset.
- `perform1` (Perform CHOP) shows the actual fps (61 at this point): use it for the frame-rate check.
- Python side: VisualAction.drift (default 0.5) and Smoother tau 0.5 s; OSC sends /drift with the others.

## Palette shader v9 (29 Nov) - artistic analysis
- DAT `/project1/palette_shift_pixel` (the shader of `palette_shift`; `glsl1_pixel` is a different DAT).
- Change from v8.1: `float kh = smoothstep(0.1, 0.8, k);` used for the halo hue (`mix(rgb, full, kh *
  hueAmt)`) and the lightness (`1.0 - light * kh`, `1.0 + light * kh`). light 0.45 / 0.30 unchanged.
  Steeper where the controllers work (palette 0.15-0.45 and 0.55-0.85), same extremes, no change for
  0.45-0.55. Edited from the Textport; copy of the text to be saved as palette_hue_v9.glsl.
- 30 Nov, turbulence: `noise2` Harmonic Gain (par `gain`) =
  `0.8 * (lambda u: u*u*(3-2*u))(min(max((op('ctrl')['turbulence'] - 0.1) / 0.8, 0), 1))`
  (was `0.8 * op('ctrl')['turbulence']`): steeper in the middle (x1.6-1.9 at 0.35-0.5), same 0, 0.5, 1.
- 30 Nov, speed normalisation fixed: `noise2` Amplitude was `3 ** (2*speed-1) / (1 + 0.8t + 0.64t^2 +
  0.512t^3)`, i.e. 1 + g + g^2 + g^3 with the OLD gain g = 0.8 t (3 harmonics). After the turbulence
  curve it no longer matched (flow -11 % at 0.35, +9 % at 0.59: turbulence leaking into speed). Now
  `(lambda g: 3 ** (2*op('ctrl')['speed']-1) / (1 + g + g*g + g*g*g))(me.par.gain.eval())`, which follows
  whatever gain curve is used. Check: 0.6158 with all controls at 0.5, as before.


## 3 Dec - reset over OSC for stage 2 (repeatable runs)
- Inventory of the state kept by design2_thesis.toe (Textport): integrators drift_speed (field slide,
  -> drift_z -> noise2 tz = 150 + drift_z) and speed1 (rotation: hold1 -> select1 -> math1 -> speed1
  -> null1 -> pointGenerator Rx/Ry/Rz); image feedback loops feedback1 (null4 -> over1) and feedback2
  (render1 -> level2); the colour-delay caches rgbaDelay/cache5 and rgbaDelay1/cache5. No POPs.
  hold1 samples noise1 only on a key press in TouchDesigner (select2) and also gives pointtransform1
  its translate / rotate (null2); count1 -> null3 (old seed counter) and trail1 (perform1 monitor)
  are not read by anything. Time expressions left: only `rate` parameters and the movie index inside
  rgbaDelay; no absTime.
- The `reset` toggle of drift_speed, speed1, feedback1, feedback2 and both cache5 is now the expression
  (op('/project1/oscin1')['reset'] or 0) > 0.5: Python sends /reset 1 to zero the integrators and clear
  the feedback / caches, /reset 0 to release. Nothing else changed (look and mappings unchanged).
- hold1 LOCKED on its current values (same look, now identical in every session): rx 0.0611,
  ry 0.1851, rz -0.5424, sx 0.1027, sy 0.2512, sz -0.1494, x 0.1114, y 0.2649, z 0.2062.
- snap_exec (CHOP Execute DAT on oscin1 channel `snap`): when /snap > 0 arrives it saves every TOP of
  /project1 without outputs (pos, tint_glow, transform1) to Codes/runs/snaps/snap_<value>_<TOP>.png.
  A test helper only: it does not change the image.
- 4 Dec, the two feedback loops (Textport): PARTICLES positions -> null4 -> feedback1 (target end)
  -> over1 (over level3 = the home positions: the pull back to the sphere) -> noise2 / pointtransform1
  (displacement by the noise field) -> level1 -> end -> comp1 -> pos (instanced by geo1). On reset
  feedback1 outputs its input null4 = the home positions, so /reset 1 does restore the particles.
  TRAILS render1 -> feedback2 (target add2) -> level2 -> transform2 -> rgbaDelay -> add2 / add3 ->
  palette_shift -> transform1 (final image). snap_exec now saves only transform1, asynchronously
  (TOP.save(..., asynchronous=True)), so a snapshot no longer freezes TouchDesigner.
- 4 Dec, FRAME-LOCKED PLAYBACK (td/setup_playback.py, run once in the Textport; rebuilds its own
  pieces if run again): play_table (rows of runs/stage2_play.tsv, one per frame at 30 fps), play_state
  (start frame, playing, run), play_out (row k at frame k after the start), ctrl_switch (ctrl reads
  oscin1 when not playing, play_out when playing), play_exec (/load reads the file; /start <run> turns
  Realtime OFF so no frame is skipped and records the frame; /start 0 back to Realtime on),
  snap_frames (with /snaps 1, saves transform1 at frames 150, 450, 750, 780, asynchronously).
  Reset, settle and live use still go over OSC. The look of Design 2 is unchanged. snap_exec and the
  probe component removed. The cook rate was found at 60 (F62 / F63 ran at 30): set back to 30.
- 4 Dec, recording: with the Non-Commercial licence rec_out accepts H.264 but writes nothing; Motion
  JPEG (.mov) records (about 4 MB per second at 720 x 1280). rec_out now writes Motion JPEG; ffmpeg
  (imageio-ffmpeg) converts each render to H.264 .mp4 with the piano and the .mov is deleted. A render
  of 1141 frames took 38 s (30 fps of computing, Realtime off, before recording was active).
- 6 Dec, ERROR found (introduced on 3 Dec with the reset over OSC): rgbaDelay/cache5 and
  rgbaDelay1/cache5 evaluate their parameters in tscript, so the Python reset expression fails
  ("Unknown function in expression (Parameter: Reset)") and the two colour-delay caches stop working;
  the image loses part of its glow and fringes. Every live test and render of 4 Dec ran with this
  error (F62, F63, F64 ran before it). Fix: the two caches get a constant reset, driven by a script
  each frame instead of an expression. tint_glow ("Not enough sources specified") is an old leftover
  outside the output chain.
- 7 Dec, ENGINE CLOSED (chosen on renders by the observer, same for every condition; Python
  control-space results unchanged): cook rate 60, Realtime off (timing of the 22 Oct patch), cache5
  reset by script (no tscript error), renders at nominal speed (60 TouchDesigner frames per second of
  music), baseline drift 1.0 (field slide 0.16 / s, rotation x 2), top of the speed range slowed:
  noise2 amplitude and math1 gain x k(speed) = 1 - 0.25 * smoothstep((speed - 0.4) / 0.3)
  (td/speed_top.py; unchanged up to speed 0.4, 3/4 from 0.7; 0.935 at the neutral 0.5). Save of the
  .toe required after each Textport script.
- 11 Dec, folder clean-up: the TouchDesigner files not in use (dancing lights sphere.toe / .17, the
  22 Oct reference; design2_controls_v1.toe; step2_controls.toe / .20 / .11 copy) moved to
  `touchdesigner alternative designs/`; design2_thesis.21.toe (numbered copy) moved to Backup/. In use:
  design2_thesis.toe (engine v2). Removed: the "Claude outputs" working copies, the __pycache__ folders,
  data/EMOPIA_2.2.zip (the dataset stays unpacked), runs/snaps (4 Dec snapshots; the images used are in
  docs/media), two empty F67 answer files from restarts; in Videos/thesis_stage2 the check, look, speed,
  v2 and deck_frames renders (kept: stage2, f66, f67, the stimuli of the tests).

- 19 Dec, repository layout: the 28 scripts at the top level moved into packages: evaluation/ (evaluate_*,
  compare_conditions, sensitivity_*, stats_holdout, plot_sensitivity), blind_tests/ (stage2, render_stage2,
  stage2_test, f67, render_audio), tools/ (early manual tools). Imports, path roots (HERE) and the commands
  in docstrings and README updated (python -m <package>.<script>); every module checked to import; the
  TouchDesigner files stay at the top level for now. baselines/ keeps its frozen copies as they were.
- 20 Dec, TouchDesigner files moved into touchdesigner/: design2_thesis.toe, shaders/ (palette_hue*.glsl),
  scripts/ (the Textport scripts, formerly td/), alternative designs/, Backup/ (TouchDesigner's own
  incremental saves) and touchdesigner_setup.md. Before the move the palette DAT (palette_shift_pixel) was
  checked: it still named palette_hue.glsl (the October shader) as its file, but with Sync to File and Load
  on Start off, so the text saved in the .toe (shader v10) was the one in use, also during the render night;
  the file reference was cleared and the .toe saved. engine_v2.py now reads the shaders from
  touchdesigner/shaders/; the Textport commands become exec(open('.../Codes/touchdesigner/scripts/<name>.py').read()).
