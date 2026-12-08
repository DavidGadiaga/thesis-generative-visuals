# Particle renderer: integration log

The calibration prototype (`calibration_log.md`) proved the six controls. This log tracks
moving them onto the particle system (1000 x 1000 = 1M GPU particles, TOP-based positions,
feedback loop, life system, instanced point sprites).

Files: `particle_original.toe` (untouched tutorial build), `particle_thesis_v1.toe` (work copy).

Plan: connect OSC + one control (speed) -> visual redesign (Version 1: soft sprites, glow,
background, palette, camera) -> map all six -> recalibrate -> freeze -> A / B / C.

Planned mapping (provisional, revisit after the redesign):

| Control | Where | Meaning here |
|---|---|---|
| speed (CONNECTED) | `math2` velocity multiply (orig. 0.002) | step size through the flow field |
| palette (CONNECTED) | `cross_pal1/2` -> `lookup1` | cold -> pink -> fire colour path |
| deformation | `pointtransform2` (currently mouse) | large-scale swirl / expansion of the cloud |
| turbulence | `noise4` / `noise5` harmonics, roughness | small-scale irregularity of the flow |
| density | visibility mask / sprite size (to design) | how full / populated the cloud looks |
| feedback | new post-render feedback after `render1` | visual persistence (NOT `feedback2`, which is the simulation) |

Experiment rule: mouse disabled during A / B / C runs; reset the simulation at the start of
each run so every condition starts from the same state.

## Step 0: control input  — DONE
- `oscin1` (OSC In CHOP, port 7000) -> `ctrl` (Null CHOP). Six channels arrive.
- Live test: `set_control.py speed 0.9` -> `ctrl` speed = 0.9. OK.
- Note: the OSC node had been locked by accident (yellow padlock); a locked node freezes values.

## Step 1: speed  — CONNECTED (provisional)
- `math2` (Math TOP, Multi-Add) Multiply: original constant 0.002, now
  `0.0002 + 0.0036 * op('ctrl')['speed']` (0 -> 0.0002, 0.5 -> 0.002 = original look, 1 -> 0.0038).
- Test `step_control.py speed 10`: motion clearly accelerates from 0 to 1. The cloud also
  expands at high speed: compact dense mass at 0, more spread with long trailing strands at 1.
- Cause: each particle lives a fixed time (10 s), so faster particles travel further before
  respawning -> bigger cloud. Natural speed x lifespan interaction, kept for now (calm = compact,
  energetic = expansive reads coherently).
- If speed and size must be separated later: scale the lifespan inversely with the speed
  multiplier, so travel distance per life stays constant (faster = more turnover, same size).
- Not calibrated in detail: mappings are revisited after the visual redesign.

## Visual redesign, Version 1
- V1.1 soft sprites: `sprite_soft` (Ramp TOP, Circular, centre white alpha 1 -> edge black
  alpha 0, Extend Right = Hold so corners are transparent) as `pointsprite1` Color Map;
  Constant Point Size 1 -> 3. Alone it looked darker/dustier (soft edges drawn over each other).
- V1.2 additive blending on `pointsprite1` (Common): Blending On, Source = Source Alpha,
  Destination = One, Write Depth Values Off. Overlaps now add light: dense strands glow
  pink-white, sparse areas stay faint. Reads as luminous material instead of dust. fps ~53.
- Note: the densest core clips to pure white; lower sprite Alpha if structure inside the core
  is wanted (especially once glow is added).
- V1.3 glow: Bloom TOP between `transform2` and `null4`. Strong luminous halo and atmospheric
  purple haze; but the core blows out into a flat white area (structure lost). To tune: lower
  sprite Alpha first, then bloom threshold / intensity.
- Sprite Alpha 0.8 -> 0.5: core keeps visible strands inside the glow. Good.
- fps dropped 53 -> ~36 after blending + bloom. Bypassing `bloom1` did not restore it, so the
  cost is likely the additive blending (1M soft sprites blended, no depth rejection) into a
  heavy render target: `render1` is 1280x1280, 32-bit float RGBA (157 MB).
  Fix order: `render1` Pixel Format -> 16-bit float (keeps HDR range for additive light and bloom,
  half the bandwidth); then point size 3 -> 2 if needed; widescreen resolution at the framing step.
- Applied: `render1` Pixel Format = 16-bit float RGBA -> ~47 fps (from ~36), look unchanged.
- V1.4 framing: `render1` Output Resolution Custom 1280x720 (16:9). `null4` confirmed 1280x720,
  16-bit float. Cloud fills the wide frame better. fps 48-50 hands-off.
- V1.5 palette: DONE and connected to `ctrl` palette.
  `ramp_cold` = black -> deep blue (H220 S1 V0.8) -> pale icy cyan (H190 S0.35 V1);
  `ramp2` (original pink) = mid; `ramp_warm` = black -> deep red-orange (H10 S1 V0.85) -> pale gold
  (H38 S0.4 V1). `cross_pal1` (cold + ramp2, `min(1, 2*palette)`), `cross_pal2` (cross_pal1 +
  ramp_warm, `max(0, 2*palette - 1)`) -> `lookup1` 2nd input.
  Test `step_control.py palette 10 0 0.25 0.5 0.75 1`: 0 icy blue / cyan; 0.25 violet-lavender;
  0.5 magenta-pink (original look); 0.75 rose / coral pink; 1 fire orange-gold. No off-path colours,
  one continuous journey. 0.75 is a little softer / less saturated (normal for a blend of two
  hues); acceptable. fps unaffected (blends 256-px ramps only).
- Original plan note for V1.5: keep `ramp2` (pink/magenta) as the MID palette (magenta sits between blue and
  red on the hue wheel, a natural bridge); copy it to `ramp_cold` and `ramp_warm`; blend the three
  small ramps with two Cross TOPs (same expressions as the calibration patch) and feed the result
  into `lookup1` instead of `ramp2`. Blending tiny ramps instead of rendered images is cheap.
- Observation: the overall shape changes a lot over time (flat horizontal cloud vs tall vertical
  threads rising from a glowing base), driven by the flow and the mouse (`pointtransform2` drift).
  The vertical-thread look is strong; could become intentional later (e.g. part of deformation).

## Direction check (after V1.5)
- The look is not convincing overall: colours, shape and movement. Target: Anadol-style
  data sculpture (one coherent volumetric mass, smooth folding motion, interwoven cool/warm
  colour families with soft whites, depth).
- Diagnosis: the gap is in the simulation (flat grid start, noise push -> thin hair/lightning
  strands, scattered composition), not in the rendering. More render polish won't close it.
- Carries over to any new base: `oscin1` -> `ctrl`, speed-as-step-size, three-ramp palette chain,
  soft sprites + additive blending + bloom, 16-bit float render, 1280x720, calibration method.
- Candidate base: Jack DiLaura, "Refik Anadol Particles in TouchDesigner" parts 1-2 (Derivative /
  Interactive & Immersive HQ, 2023): Particle SOP + surface attractors + instancing + Depth TOP depth
  of field. Particle SOP is CPU-based (fewer particles): check fps.
- Time box: about one week to choose and build the new base, then reconnect the controls.
- Decision: start a new design from scratch. This particle patch is archived as a
  reference (`particle_thesis_v1.toe`); its techniques above are reused in the new one.

## Performance
- Project cook rate 60 (`project.cookRate`), but only ~30 fps.
- Performance Monitor: patch CPU time ~11 ms; ~55 ms spent in "Presenting Windows"
  (waiting on the GPU). Halving the particles (count 700) did not help.
- Cause: TouchDesigner ran on the integrated Intel Arc GPU; the NVIDIA GeForce RTX 40-series
  laptop GPU sat at 0%.
- Fix: Windows Settings -> System -> Display -> Graphics -> TouchDesigner -> High performance
  (NVIDIA). Charger plugged in. Result: ~52 fps in the editor at 1M particles.
- Hands-off test (nothing touched, other apps open): steady ~50 fps. Dips to ~30 happen while
  working in the editor (redraws; frame time just over one refresh snaps 60 -> 30). Fine for now.
- To check later: fps in Perform mode (no editor overhead) and after each visual upgrade.
- Before A / B / C: motion is a fixed step per frame, so an fps dip slows the particles (a visual
  change not caused by the controller). Either guarantee steady fps or make the motion time-based.
