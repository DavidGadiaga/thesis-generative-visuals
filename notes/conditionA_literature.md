# Condition A: literature evidence

Rule: every claim below was checked in the ORIGINAL paper, not in the review
(the review was wrong about Revival once already).

Labels:
- LIT    = the paper explicitly does this
- ADAPT  = the paper supports the principle; translating it to our six controls is our step
- ARTIST = no support found; artist-authored design choice (acceptable, but say so)

Methods principle: literature decides the DIRECTION of a mapping (e.g. louder -> faster);
artist calibration in TouchDesigner decides the NUMBERS (e.g. usable range 0.05-0.95).

---

## Revival (Lee, Pasquier, Yuri; arXiv 2503.15498)
- Visuals driven by "spectral and Bark coefficients", sent via OSC to Autolume and a human VJ (Sec. 2, Audiovisual).
- Valence/arousal: linear regression on audio features, inside "the affective computing module of the agent"
  -> used by the MUSICAL agent only. No sentence connects VA to the visuals (checked whole PDF).
- Mapping: not specified; visuals "shaped by VJ Amagi's artistic techniques" (a human does the mapping).
- Lights "react to the amount of sound produced by each performer" (App. A.2).
- Temporal mechanism for visuals: not stated. Evaluation of visuals: none.
- For A: precedent for "audio features -> OSC -> live visuals", with an artist-authored mapping.
  NO support for VA -> visual parameters.
- TO FIX: review (Thesis 1.pdf p.16, p.18), spreadsheet (Literature Table row Revival,
  Application row 79) and agents paper (EN + IT) say VA feeds the visuals. Wrong.

## Autolume-Live (Kraasch & Pasquier; xCoAx 2022, pp. 152-169)
- Features: mel-spectrogram amplitude, onset strength (threshold = moving RMS over last 1 s),
  pitch via chromagram. Chunk 1024 @ 44.1 kHz, FFT 2048 (Sec. 3.2).
- LIT amplitude x amplitude change -> latent step size: "bigger steps when the amplitude is high or
  the amplitude shifts drastically" (Sec. 3.4.1). = motion speed.
- LIT onset strength -> "multiplier to the standard deviation of the noise", "creates a perceivable
  change in the image" (Sec. 3.4.1). = small-scale irregularity.
- LIT pitch -> interpolation between user keyframes (Sec. 3.4.1, 3.4.5).
- LIT smoothing: "moving average over the last 3 steps of the audio signal" to reduce flicker (Sec. 3.2).
- Noise sampled once at startup to avoid jitter (Sec. 3.1.1).
- Describes another system (Lucid Sonic Dreams): harmonic -> loop speed; percussive -> momentary
  "pulse" (Sec. 2.2). Secondary source.
- VJ software recommends < 50 ms delay (Sec. 3.1.2).
- General remark, no study: affective features "can be used to modify parameters, such as colour,
  shape and position" (Sec. 2.1).
- Emotion: not used (future work only, Sec. 5).

## PerformaVis (Tsai et al.; UIST Adjunct 2025) - real pianist, real time
- Two layers (Sec. 2.3): (1) visual EFFECTS chosen per affect quadrant (4, circumplex);
  (2) audio features -> visual PARAMETERS (brightness, saturation, particle density).
- LIT "research-based defaults": tempo -> movement timing; energy (RMS) -> intensity;
  pitch -> hue; spectral centroid -> brightness. Directions not given; the research is not cited.
- Affect recognition: 1.11 s inference, 0.90 FPS -> affect updates about once per second.
- Pilot n=14: Audio Only vs AudioVis vs Affective-AudioVis; affect + audio best on affective
  engagement (4.21) and interest (3.71).
- For A: structure "affect = coarse character, audio = fine modulation"; precedent for a
  music-only ablation of A; supports our 2 Hz simulated update rate as realistic.

## MESA-MIG (Shi & Li; arXiv 2512.23320) - offline, static images
- LIT colour agent: "high valence -> warm tones" (hue and brightness) (Sec. 3.3), cites Zhao et al. 2020.
- LIT verb agent: higher arousal -> "more dynamic motion", i.e. action verbs in a STATIC image
  (Sec. 3.3), cites Zhao et al. 2020.
- Composition agent: rhythmic intensity -> framing / viewpoint.
- No temporal mechanism; not real time.
- For A: valence -> palette (verify in Zhao 2020); arousal -> speed only as an adaptation.
- CHECKED Zhao et al. 2020 ("Emotion-Based End-to-End Matching Between Image and Music in
  Valence-Arousal Space", ACM MM 2020, arXiv 2009.05103): it contains NO statement about colour,
  warmth, brightness or motion. MESA-MIG's citation does not support its rules.
  -> MESA-MIG is a system that USES these rules (practice), not evidence FOR them.
  Verified on the full PDF (10 pages): the only colour mention is that PRIOR work extracted
  "low-level color" features for emotion classification (Sec. 2). No direction is stated.

## Palmer et al. 2013 (PNAS, "Music-color associations are mediated by emotion") - primary evidence
- US and Mexican participants; 18 classical orchestral pieces (Bach, Mozart, Brahms).
- LIT "faster music in the major mode produced color choices that were more saturated, lighter,
  and yellower"; "slower, minor music produced the opposite pattern (... desaturated, darker, and bluer)".
- Emotional mediation: strong correlations (0.89 < r < 0.99) between music-emotion and colour-emotion
  ratings, in both cultures.
- For A: happy/positive -> yellow/warm, sad/negative -> blue/cold = our palette axis.
  Read from the abstract only; the full text says which colour dimension follows which emotion dimension.
- Calibration idea: Palmer's sad side is also DARKER and LESS SATURATED; our cold side is neither.

## Sievers et al. 2013 (PNAS, "Music and movement share a dynamic structure...") - primary evidence
- US students (25 music + 25 movement) and Kreung villagers, Cambodia (42 + 43). One slider program
  with 5 features (rate, jitter, direction, step size, consonance) drove BOTH a piano melody and a
  bouncing ball.
- LIT "happy" music and movement faster than "peaceful"; "angry" fast and downward;
  sad = "low rate, low jitter" (main text; full per-emotion values are in the Supporting Information).
- For A: arousal -> speed (perceptual evidence, but for ONE bouncing ball; particles = ADAPT).
  Jitter (~ our turbulence) only reported for sad in the main text: read the SI.

## Ibanez 2011 ("Showing emotions through movement and symmetry", Computers in Human Behavior,
## doi 10.1016/j.chb.2010.10.004) - abstract checked
- Minimalist ABSTRACT lines. LIT "the arousal value is expressed through the movement of these lines"
  (flocking algorithm influenced by arousal); "the valence value is expressed through their symmetry"
  (rotation and length).
- User study: "movement and symmetry are perceived as arousal and valence respectively",
  "independent of each other".
- For A: arousal -> movement (strong, abstract visuals); valence -> symmetry/asymmetry ~ our deformation (ADAPT).

## Ibanez 2013 ("Emotional clouds", Int. J. Human-Computer Studies 71, 967-977,
## doi 10.1016/j.ijhcs.2013.07.002) - full text checked. CLOSEST PRECEDENT TO OUR SYSTEM.
- A flock of abstract clouds (Reynolds flocking), continuous VA.
- LIT arousal -> maximum speed: MVef = arousal normalised to [0,1] scales MaxVelocity;
  "the greater the arousal, the greater the speed" (Sec. 3.1). Side effect noted by the author:
  faster entities drift apart (same as our particle "speed x lifespan" observation).
- LIT valence -> darkness: grey from RGB 0.2 (most negative) to 1.0 (most positive);
  "The more negative the valence is, the darker the clouds are" (Sec. 3.2).
- KEY WARNING (Sec. 2, earlier work Ibanez et al. 2007): valence shown by adding WARMER colours made
  users also perceive MORE AROUSAL ("hot colours are associated to energy and excitation").
  That is why he moved valence to darkness. Same finding as Wilms & Oberfeld.
- Study: 30 participants, 4 quadrant conditions (5-min video), SAM ratings, Friedman + Wilcoxon:
  movement read as arousal, darkness read as valence, independently.
- For A: arousal -> speed (LIT, abstract flock); valence -> lightness (LIT) -> our palette must
  include lightness, and hue warmth should stay mild or it leaks into arousal.

## Blair, Wang & Perin (IEEE VIS 2024 / TVCG, arXiv 2407.18427) - checked
- Study 5: static charts with 10 / 20 / 100 points, 50 participants, SAM.
- LIT "Higher data density induces higher arousal"; in line charts higher density also LOWERED valence.
- Static charts, no motion, no semantics -> density <- arousal is ADAPT (weak-to-moderate).

## Leads not yet verified (from a preliminary search; do not cite until read)
- Sommer et al. 2018 (visual complexity and affect: "arousal-complexity bias").
- Kawagashira et al. 2013 / Omata et al. 2012 (affective visual effects: colour, shape, size,
  density, motion for VA quadrants).
- Motion smear / trails make motion look faster; Eschner et al. 2023 (motion trails).
  If true: feedback changes PERCEIVED SPEED -> calibrate speed and feedback together.

## Ibanez & Delgado-Mata 2014 ("Emotional Line", Smart Graphics, LNCS 8698) - abstract checked
- LIT "the valence value is expressed through the sharpness of the curves"; arousal through
  "height, width and speed". User study: perceived correctly and independently.
- For A: arousal -> speed; negative valence -> sharpness ~ deformation (ADAPT).

## Wilms & Oberfeld 2018 ("Color and emotion: effects of hue, saturation, and brightness",
## Psychological Research) - full text checked
- 62 participants, 27 colours (3 hue x 3 saturation x 3 brightness) + 3 greys, SAM ratings, skin conductance.
- LIT "saturated and bright colors were associated with higher arousal"; arousal "increased from blue
  and green to red".
- LIT valence highest for saturated and bright colours; valence rises with brightness; the hue effect on
  valence was NOT significant (p = .051; green > blue > red at high saturation).
- WARNING for our palette: warm hue goes with AROUSAL here, not with valence. Valence follows BRIGHTNESS.

## Valdez & Mehrabian 1994 ("Effects of color on emotions") - NOT accessible yet
- Wilms & Oberfeld report: U-shaped brightness-arousal relation. Other claims unverified.

---

## FROZEN semantic directions, v1

| Control     | Rises with                                  | Label                         |
|-------------|---------------------------------------------|-------------------------------|
| speed       | arousal (baseline) + loudness (fast)        | LIT (Ibanez 2013) + LIT (Autolume-Live) |
| turbulence  | onsets (fast) + small arousal part          | LIT/ADAPT (Autolume-Live) + ADAPT (Sievers) |
| density     | arousal (baseline) + loudness (fast)        | ADAPT (Blair) + ADAPT (PerformaVis) |
| palette     | valence: mainly LIGHTNESS + mild hue shift, saturation kept stable | LIT principle (Ibanez 2013, Wilms, Palmer); colours ARTIST |
| deformation | negative valence + arousal                  | ADAPT (Ibanez 2011/2014) + ARTIST |
| feedback    | FIXED, same artist value in A, B and C      | ARTIST renderer setting       |

Why saturation stays stable: saturation itself raises arousal (Wilms & Oberfeld) -> would mix the channels.
Why feedback is fixed: no affect evidence, and trails change perceived speed (confound with speed).
Same value for A/B/C = no condition gets an extra control. Later, exploratory only: C may control feedback.
Tempo, pitch, spectral centroid: not used in v1 (piano tempo is unreliable with rubato; pitch lost to valence;
no brightness control).
Structure: emotion sets the BASELINE of a control (slow character); music adds FAST modulation on top.
Rule: A stays memoryless. Short-window features (onset, loudness change) are computed in the feature
extractor, not remembered by the controller.


## STATUS (2026-10-22): Condition A v1 FROZEN for simulated inputs
Works on screen as designed with scripted affect (sudden) and scripted music (music): affect mappings,
music mappings, shared smoothing, palette shader v8.1, TouchDesigner response. NOT yet validated on real
piano audio (extractor + soundcheck wait for the professor's dataset). Do not retune the formulas unless a
clear problem appears; recalibrate only with real audio.

## FROZEN formulas, v1 (numbers = starting values, tuned later in TouchDesigner)
- speed = 0.5 + 0.30 * arousal + 0.15 * (2 * loudness - 1)
  Emotion has twice the weight of loudness. Order between two emotional states is kept only when their
  arousal differs by more than 1.0 (e.g. calm -0.6 vs intense +0.8); closer states can be reversed by
  loudness, which is intended (music should matter, not dominate).
- Emotion-only scenarios use loudness = 0.5 (neutral: music term = 0), NOT 0 (= silence).
- Real audio: RMS must be normalised/calibrated to [0, 1]; raw RMS does not sit at 0.5.
  Plan: dB scale, fixed soundcheck per setup (quiet dB -> 0, loud dB -> 1), clipped. No adaptive
  normalisation (it would be hidden memory).
- turbulence = 0.40 + 0.10 * arousal + 0.35 * onset   (onset-led; weights after review)
  Base 0.40, not 0.5: onset is one-sided (0 = no attacks, an extreme, not neutral), so the base is set
  so that TYPICAL playing averages ~0.5 (original look) and the smooth end stays reachable.
  Re-check the base once the real average onset envelope is measured on a recording.
  frame.onset = onset ENVELOPE: each onset becomes a pulse that fades over ~0.3 s, computed by the
  feature extractor (keeps A memoryless). Turbulence may need a shorter smoothing time than the others.
  Emotion-only scenarios: onset = 0 = "no hits", turbulence only 0.30-0.50.
  Smoothing per control (e.g. faster for turbulence) must be IDENTICAL in A, B and C.
- density = 0.5 + 0.15 * arousal + 0.30 * (2 * loudness - 1)   (loudness-led)
  Rule: each control has its OWN main driver (speed: arousal, turbulence: onsets, density: loudness,
  palette: valence, deformation: negative valence) so the channels stay distinguishable (less coupling).
- palette = 0.5 + 0.45 * valence   (unchanged; valence only). The MEANING (mainly lightness + mild hue,
  saturation stable) is implemented in the renderer shader, not in the controller.
  Shader v8.1 (palette_hue_v8.glsl, pasted into palette_shift_pixel): cold side 45% darker (multiply),
  warm side lighter via gamma lift (no white blowout), saturation not boosted, full v7 hue (hueAmt 1.0,
  artist choice: v8 with hueAmt 0.5 lost too much colour). Visual verdict: "better". Calibration may still change.
  Palette flicker from estimator noise is very visible -> slower smoothing for palette.
- deformation = 0.5 - 0.30 * valence + 0.15 * arousal   (negative valence leads; Ibanez symmetry/sharpness)
- feedback = constant, same artist value in A, B and C (start 0.5 = original look; choose visually later)

## Shared smoothing v1 (core/smoothing.py, wired into run_live.py)
- Time-based, per-control glide time tau (s): speed 0.20, turbulence 0.08, density 0.20, palette 0.40,
  deformation 0.25 (calibration values). Same smoother after A, B and C. Light on purpose.
- LIT principle (Autolume-Live smooths noisy live features); placement after the controller = ADAPT;
  per-control taus and values = calibration.
- Run 20261022_162720 vs 20261022_155258 (sudden): biggest one-frame palette jump in calm 0.189 -> 0.012;
  calm palette range 0.53-0.74 -> 0.57-0.71 (softened, not removed: noise removal = B's job);
  90% of the 20 s jump: speed 0.6 s, palette 0.9 s, turbulence 0.4 s.
- Visual check in TouchDesigner: change at 20 s / 40 s still "pretty fast"; no flicker noticed in calm.
  Re-check after palette shader v8 (lightness changes are more visible than hue changes).
- DONE: run_live.py --no-smooth (ablation 'A without smoothing', file name ends _nosmooth);
  CSV now logs loudness, onset, the 6 SENT controls and the 6 raw_ controller targets.

## Music test (scenario 'music', run 20261022_170826, V = A = 0)
- Numbers: quiet density 0.32 / speed 0.41; loud 0.71 / 0.60; crescendo density +0.38 vs speed +0.19
  (loudness owns density); palette, deformation, feedback stay 0.50.
- Attack at 11 s: target turbulence 0.75, smoothed peak 0.62 after 0.1 s, back to calm after ~0.4 s.
  Loud section (attack every 0.3 s): turbulence stays 0.50-0.65 (continuous agitation).
- Visual check in TouchDesigner: as designed - brief shiver every 2 s in quiet; fuller, a bit
  faster and constantly agitated when loud; gradual build-up in the crescendo. The ~1 s visual inertia
  does NOT swallow the 0.3 s onset pulses.

---

## Per control (draft)

| Control     | Driver            | Evidence                                                   | Label        |
|-------------|-------------------|------------------------------------------------------------|--------------|
| speed       | loudness          | Autolume-Live: amplitude -> step size                      | LIT          |
| speed       | tempo             | PerformaVis default: tempo -> movement timing              | LIT (default)|
| speed       | arousal           | Ibanez 2013 (flock max speed), 2011, 2014; Sievers 2013    | LIT (abstract flock)  |
| turbulence  | onset             | Autolume-Live: onset -> noise std; LSD "pulse"             | LIT / ADAPT  |
| turbulence  | arousal           | Sievers 2013: sad = low jitter (SI not read yet)           | weak         |
| density     | loudness (energy) | PerformaVis: energy -> intensity; particle density a target| ADAPT        |
| density     | arousal           | Blair et al. 2024: more data points -> higher arousal      | ADAPT (weak) |
| palette     | valence           | Ibanez 2013 (darkness); Palmer 2013; Wilms 2018 (brightness, not hue) | LIT, DECIDED; trajectory = ARTIST |
| feedback    | arousal (down)    | none found                                                 | ARTIST       |
| deformation | -valence (asymm./sharp) | Ibanez 2011 (symmetry), 2014 (sharpness)             | LIT -> ADAPT |
| deformation | arousal           | none found                                                 | ARTIST       |
| smoothing   | -                 | Autolume-Live: 3-step moving average                       | LIT          |

## Open
- AUDIO: real piano audio will come from the dataset the professor is building (not available yet).
  Ask: file format, sample rate, mono/stereo, are VA labels time-aligned to the audio, when available.
  Until then: scripted 'music' scenario (emotion fixed, loudness and onsets vary) to test A's music half.
- DONE Zhao et al. 2020: does not support MESA-MIG's rules (see above).
- DECIDED: valence -> palette. Pitch unused for now (maybe later for a subtler parameter).
- DONE Ibanez 2013 read: negative valence = darker; warm colours for valence leak into arousal.
- Feedback: keep arousal -> feedback as ARTIST, or fix it at one artist value in A? (fairness: B/C
  would still use it).
- Palette: make the cold side darker + less saturated and the warm side lighter + more saturated
  (Palmer; Wilms) instead of hue only? (GLSL change, artist calibration)
- Read Palmer 2013 full text (which colour dimension goes with which emotion dimension).
- Read Sievers 2013 Supporting Information (jitter per emotion -> turbulence).
- Decide: spectral centroid -> brightness (PerformaVis), but we have no brightness control.
- Fix the Revival claim in review, spreadsheet, agents paper.
