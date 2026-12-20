# Step 2: a minimal TouchDesigner scene for the six controls

Goal: test whether the six controls are useful, not make the final artwork.
Python sends six numbers; TouchDesigner turns each into one visible change.

```
Python (OSCRenderer)  --OSC, port 7000-->  OSC In CHOP  ->  ctrl  ->  parameter expressions
```

| Control | What it changes in this test scene |
|---|---|
| density | Size of the noise pattern: 0 = large soft shapes, 1 = fine dense detail |
| speed | How fast the pattern flows |
| turbulence | Noise harmonics and roughness: 0 = smooth, 1 = chaotic |
| deformation | How strongly a second noise warps the image |
| feedback | Length of the trails (how much of the previous frame stays) |
| palette | Blend between a cold/dark and a warm/bright colour ramp |

Install TouchDesigner first if needed (free non-commercial licence, Windows or macOS).
In Python: `pip install python-osc`.

Tip: press **Tab** in the network to add an operator; type its name to find it.
To write an expression in a parameter, click the parameter name until the field
turns light blue (expression mode), then type it.

---

## Part A: receive the numbers (CHOPs)

1. Add an **OSC In CHOP**. Set **Network Port** = `7000`.
2. In a terminal, from the `thesis_part2` folder, run `python -m tools.send_neutral`.
   Six channels should appear in the OSC In CHOP viewer.
   - Check their names. If they read `density`, `speed`, ... go on.
   - If they read `/density`, add a **Rename CHOP** after it with
     **From** = `/*` and **To** = `*`.
3. Add a **Null CHOP** after it and rename it `ctrl`.
   Every expression below reads from `ctrl`, e.g. `op('ctrl')['density']`.

**Speed needs one extra chain**, because speed must accumulate over time
(multiplying the clock by a changing speed makes the image jump):

4. **Select CHOP** (`select_speed`): **CHOP** = `ctrl`, **Channel Names** = `speed`.
5. **Math CHOP**: on the **Range** page set **From Range** = `0` `1`,
   **To Range** = `0.05` `1.5`.
6. **Speed CHOP**: integrates the rate into a growing time value.
7. **Null CHOP**, rename it `clock`. Its channel is still called `speed`.

## Part B: the image (TOPs)

8. **Noise TOP** (`noise1`). On the **Common** page set **Resolution** = `1280` `720`.
   On the **Noise** page set **Type** = `Simplex 3D` and turn **Monochrome** on, then:
   - **Period**: `2.0 - 1.75 * op('ctrl')['density']`
   - **Harmonics**: `int(1 + 5 * op('ctrl')['turbulence'])`
   - **Roughness**: `0.3 + 0.5 * op('ctrl')['turbulence']`
   - **Translate** (Transform page), third field (z): `op('clock')['speed']`
9. **Noise TOP** (`noise2`), same resolution, **Period** = `3`,
   translate z = `op('clock')['speed'] * 0.5`.
10. **Displace TOP** (`displace1`): input 1 = `noise1`, input 2 = `noise2`.
    **Displace Weight**: `0.3 * op('ctrl')['deformation']` (both fields).

**Feedback (trails):**

11. **Feedback TOP** (`feedback1`): input = `displace1`.
12. **Transform TOP** after `feedback1`: **Scale** = `1.01` `1.01`
    (a slight zoom makes the trails drift outward).
13. **Level TOP** (`level_fb`) after the Transform. On the **Post** page:
    **Opacity** = `0.95 * op('ctrl')['feedback']`.
14. **Composite TOP** (`comp1`): input 1 = `displace1`, input 2 = `level_fb`,
    **Operation** = `Maximum`.
15. Back on `feedback1`, set **Target TOP** = `comp1`. The loop is closed.

**Palette:**

16. Two **Ramp TOP**s, `ramp_cold` and `ramp_warm` (horizontal, resolution `256` `1`).
    Edit their colour keys: e.g. black → deep blue → cyan for cold,
    black → red → orange/yellow for warm. This is the artist's choice.
17. **Lookup TOP** `look_cold`: input 1 = `comp1`, input 2 = `ramp_cold`.
    **Lookup TOP** `look_warm`: input 1 = `comp1`, input 2 = `ramp_warm`.
18. **Cross TOP** (`cross1`): input 1 = `look_cold`, input 2 = `look_warm`.
    **Cross**: `op('ctrl')['palette']`.
19. **Null TOP** named `out`. Turn on its display flag to see the result.

Save the file as `step2_controls.toe` in the `thesis_part2` folder.

---

## Part C: test each control

With TouchDesigner open:

```
python -m tools.sweep_controls              # all six, 6 s each
python -m tools.sweep_controls feedback     # just one
```

For each control, write one line of notes:

1. Can I clearly see it change?
2. Does it look different from the other five, or do two overlap (turbulence vs deformation is the likely pair)?
3. Is the range useful, or is something ugly or invisible at 0 or 1?
4. Is something missing that I wanted to control (particle size, brightness, symmetry...)?

These notes decide whether we keep, merge or replace controls before building
the emotion scenarios. If an expression shows an error (red), send me a
screenshot of the parameter and the error text.
