# Condition B: stateful controller - DRAFT v0 (for discussion with the professor)

Status 2026-10-24: draft structure, implemented and tested offline on scripted scenarios.
Nothing here is frozen (windows, thresholds, rules) until the professor has reacted.

## Definition

- A (reactive): "what is happening RIGHT NOW?" -> current input -> mapping.
- B (stateful): "what has been happening over the RECENT PAST?" -> current input + recent history
  (+ current visual state, open question) -> interpret the temporal situation -> mapping.
- C (planning): "given what has happened and is happening, what should happen NEXT?"

The same current arousal 0.7 can be the end of a sustained build-up, an isolated spike, or a high state
slowly declining. A treats them the same; B should not.

B is NOT "A + more smoothing": all conditions go through the same shared smoother, and a control
condition (A_strong = A with slower smoothing, delay matched to B) tests whether B's benefit is only lag.

## Draft architecture (controllers/stateful.py)

    1. REMEMBER  last 4 s of valence and arousal
    2. DESCRIBE  per dimension: level (mean of last 1 s), trend (slope over 4 s),
                 variability (spread around the trend, learned only while calm),
                 persistence (how long a deviation has lasted; time since last confirmed change)
    3. DECIDE    HOLD: keep the believed emotional state. A deviation larger than the noise counts as a
                       real change only if it lasts 1.5 s (a sudden jump could be a glitch) or is part of
                       a smooth ramp (a build-up is believed sooner). Isolated spikes are ignored.
                 TRACK: once confirmed, follow the level until the trend has really stopped (hysteresis),
                       then HOLD at the new state.
    4. MAP       interpreted emotion + CURRENT music (loudness, onsets, no delay) -> A's exact formulas
       -> shared smoother -> TouchDesigner

Design choice: B reuses A's mapping, so A and B differ ONLY in how they use time.
Removed from the first idea: "if a state lasts > 20 s, add slow variation" -> that is artistic
evolution / novelty management, closer to C (question for the professor).

## Literature search for B (round 2, 2026-10-25) - checked in originals, labels as for A

Labels: LIT = the paper implements/finds this mechanism; ADAPT = supports the principle, we translate
it to our controller; ENGINEERING/ARTIST = our own choice. Status column: how much of the original
was read. Nothing is cited unless it was read.

### Search protocol
Target (ideal paper): recent affect/music HISTORY + current VISUAL STATE -> temporal interpretation ->
next visual action, live. Ten areas searched or still open:
 1 stateful/history-aware audiovisual systems   6 previous visual state in choosing the next visual
 2 continuous emotion trajectories               7 memory-based/recurrent controllers for generative art
 3 temporal affect modelling, inertia            8 smoothing vs real temporal reasoning (evaluation)
 4 online change-point / trend detection         9 habituation, sustained states
 5 short-term vs long-term music features       10 agentic/planning control (kept for C)
Venues: ACM MM, NIME, ICCC, IMX, CHI/UIST, xCoAx, WACV/CVPR (video), Music Perception, affective computing.

### Sources by area

| Area | Source | Read | What it actually says | Use for B | Label |
|---|---|---|---|---|---|
| 1,5 | Huang, Weber & Rothe 2025, ACM IMX ("IMX25", in the review) | full text Sec. 3 | emotion/mood layer recomputed every 25 s from the last 25 s of audio; separate instant audio-reactive layer | visual precedent: emotion from HISTORY (fixed window) + instant music layer | LIT (system) |
| 1,6 | Chen, Weng, Jeng & Chuang, "Emotion-based Music Visualization using Photos" (Springer MMM 2008) | full text | music split into emotion-homogeneous sections (8 Hevner categories, 5 s segments merged); next photo chosen greedily: argmin alpha*fit(timbre->colour: centroid vs brightness, flux vs contrast) + beta*distance(previous photo, candidate); n=21 preferred it, no significance test | PREVIOUS VISUAL STATE enters the next visual choice as a coherence term | LIT (offline) -> ADAPT |
| 6 | Narasimhan, Ginosar, Owens, Efros & Darrell, "Strumming to the Beat" (WACV 2022) | full text | audio-conditioned video textures: next segment from T = alpha*Tv(previous segment -> next) + (1-alpha)*Ta(audio match), "audio-conditioning signal" vs "temporal coherence constraint"; low transitions thresholded to avoid abrupt jumps | second, independent precedent of the same trade-off: current visual state vs current audio | LIT (offline) -> ADAPT |
| 6 | Liu, Long, Raw & Chilton, Generative Disco (arXiv 2304.08551, 2023) | intro + study | music visualisation built from "transitions" (change in colour, subject, style, time) and "holds" (minimal subtle movement for consistency); users rejected intervals that broke visual consistency | continuity across time is a quality criterion, not only reactivity | ADAPT |
| 2 | Schubert 2004, Music Perception | abstract | continuous emotion ratings follow musical changes 1-3 s later; loudness dominates arousal | emotion is a seconds-scale signal -> history matters | ADAPT |
| 2,3 | Farbood 2012, Music Perception 29(4) | full text | tension model fitted to continuous ratings: 3 s attentional window gives the current TREND, 3 s memory window before it; agreeing trends amplified ("expectancy that the trend would continue"); recent windows weigh more | trend + persistence logic; ~3 s windows | LIT (perceptual model) -> ADAPT |
| 2 | Valstar et al., AVEC 2016 | full text | best windows ~5.3 s (arousal) vs ~9.3 s (valence); rater delay ~1.2 s vs ~1.8 s | valence slower than arousal -> different windows per dimension | ADAPT |
| 3 | Kuppens, Allen & Sheeber 2010, Psych. Science | abstract | emotional inertia = degree to which emotional states resist change | persistence is a property of affect | ADAPT |
| 4 | Adams & MacKay 2007, BOCPD | abstract + intro | causal online detection of changes; run length = time since last change | formal option B2 for "real change vs fluctuation" | LIT (method) |
| 5 | Brouwer 2022, TU Delft MSc thesis | full text Sec. 3.1, 4.1.1 | song sections (Laplacian segmentation), one latent per section, Gaussian-smoothed boundaries; long-term RMS average marks loud/quiet sections (offline) | long-term features drive visual regimes | ADAPT (minor source) |
| 5 | Antes, TU Wien thesis talk, 22 May 2026 | abstract only | offline LLM makes a section-aware configuration; runtime shader mappings deterministic with smoothing; evaluation announced, no results | contemporary context for fast/slow split | context only |
| 1 | Yang, Llano & McCormack, real-time music-to-image (ICCC 2024) | full text | no history/continuity mechanism; n=5 musicians: one wanted images to change at "a very distinct change in what I'm playing", another wanted it "less random because you've already kind of landed on this idea" | qualitative user need for exactly B's behaviour (stable, but change on real changes) | ADAPT (qualitative) |
| 7 | Tatar & Pasquier, MASOM (MuMe 2017) | abstract | live musical agent: Variable Markov Models for structure; "listens to itself and other performers to decide what to play next"; affective features (eventfulness, pleasantness) | stateful, self-listening agent - but music, not visuals | ADAPT (concept) |
| 9 | Rankin et al. 2009 (habituation) | NOT read | - | long-state evolution (C question) | - |
| - | Adaptive game music (Williams et al. 2015; Plut & Pasquier) | blocked | affect-driven music state transitions | possible transition rules | lead |
| - | "A Design Space for Live Music Agents" (ACM, DOI 10.1145/3772318.3791291) | blocked | - | may contain memory/temporal-scope dimensions | lead |

### Round 3 (2026-10-25): external 65-page search ("Stateful Audiovisual Controller Literature Search"),
### key claims re-checked in the originals

| Claim in the report | Check | Result |
|---|---|---|
| van 't Klooster & Collins 2014, "In A State" (NIME 2014, 545-548): live piano -> continuous VA -> visuals | full text | TRUE. 10 audio features; means over 1 s windows, 0.1 s hop; arousal/valence net uses a 4 s averaging window ("a compromise of performance and latency"); A-V sets background colour (colour wheel) and triggers animations; no smoothing, memory or visual state. NN test accuracy only 25%. Report's "chosen over 8 s and 15 s windows" is partly wrong (8 s tested for the discrete classifier; 15 s is from another paper). -> closest precedent for the WHOLE setting; a windowed version of A. LIT (system) |
| "Tran et al. 2017", IJMUE: threshold circle d = 16.6 holds the emotion regime, LED wall, real time | full text | AUTHORS WRONG: Nguyen, Xu, Li, Lin, Kim & Lim, IJMUE 12(1), 57-68. Circle rule TRUE (1 s points in Thayer plane; same emotion while inside the circle around the section's first point; diameter/radius ambiguous). Real time NOT established (MATLAB -> XML -> VVVV). -> LIT (offline) regime holding |
| Goodchild et al. 2019 (Musicae Scientiae): lingering intensity after reductions | abstract | TRUE: reductive gestures show "a plateau of lingering high emotional intensity". -> ADAPT (asymmetric decay option) |
| Verdade et al. 2020 (J. Vision): hysteresis in emotion recognition | abstract | TRUE but faces, not music; positive content abolishes history effects, negative shows hysteresis. -> weak ADAPT |
| WorldSonus as a two-timescale audiovisual precedent | abstract | FALSE: it generates AUDIO from world-model video. Not usable |
| Chen 2008 "feature term combines emotion agreement and timbre-colour" | full text | Partly: emotion is a hard filter per section; the fit term is timbre-colour |
| Revival is a false positive | - | agrees with our own finding |
| Not checked: Erdmann et al. 2025; Davis & Agrawala 2018; the "NIME critique of instantaneous mapping" claim | - | do not cite until read |

Assessment of the report's proposed B v1 (convergent with our draft): same mapping and smoother as A;
regime/run-length spike rejection; coherence weight relaxed at confirmed changes (= our "evidence-
controlled trade-off"); sustained-state evolution excluded (C). Useful NEW options: cross-modal
confirmation (confirm at once when a large loudness change coincides), asymmetric decay after peaks
(Goodchild), joint V-A regime (Nguyen 2017). Problems: confirmation of 3 ticks = 0.3 s is shorter than
one Part I update (0.5-1 s), so every spike would be accepted (B = A); saturation routing and trend
"push" change the mapping (breaks "same mapping as A"); reading Z back from TouchDesigner is not needed
(the controller knows what it sent); "10 Hz from In A State" confuses a feature hop with a control rate.

Corrections to earlier claims:
- An earlier version said "no direct precedent for a stateful emotion -> visual controller": wrong.
  IMX25 uses a 25 s history window. The remaining gap: no live system found that INTERPRETS recent
  history (trend, persistence, spike vs real change) together with the current visual state.
- Chen et al. 2008: the "fit" term is timbre-to-colour, not emotion; emotion is a section-level filter
  (categorical, not valence/arousal). The TU Wien abstract does not mention mood.

### What this means for B (key insight)
Chen 2008 and Narasimhan 2022 both choose the next visual by trading off "fit to the current input"
against "coherence with the previous visual", with a FIXED weight (alpha/beta). For continuous controls
like ours, a fixed coherence weight is mathematically just smoothing (= A_strong). The step B adds:
the coherence weight is NOT fixed but set by the interpreted history - high when the evidence for a
change is weak (noise, spike: hold the visual), low when a change is confirmed (move decisively).
This gives a clean definition that separates B from smoothing:
  smoothing   = fixed trade-off between input and visual continuity
  B           = trade-off controlled by temporal evidence (trend, persistence, change confidence)
The current draft does this implicitly (HOLD = coherence wins, TRACK = input wins).

### Parameters: what is grounded and what is not
| Parameter (draft value) | Basis | Label |
|---|---|---|
| trend window (4 s) | Farbood: 3 s attentional + 3 s memory windows | ADAPT (range, not the exact value) |
| level window (1 s) | - | ENGINEERING |
| confirmation (1.5 s) | Schubert 1-3 s lag gives the order of magnitude only | ENGINEERING |
| same windows for V and A | AVEC 2016 suggests valence slower | to change (ADAPT) |
| noise threshold (2.5 x noise, min 0.2) | - | ENGINEERING |
| >20 s sustained-state rule | removed (C) | - |

## Test scenarios (sources/scenarios.py)

- `spike`: neutral, two 1 s spikes (arousal +0.8 at 15 s, valence -0.7 at 35 s)        -> case 2
- `buildup`: sad/calm -> steady rise 10-25 s -> hold -> slow arousal decline 45-60 s    -> cases 1 and 3
- `sudden`: real abrupt change at 20 s and 40 s

## First offline results (compare_conditions.py, 10 noise seeds, scripted input)

| condition | jitter pal | jitter spd | delay pal (s) | delay spd (s) | spike pal | spike spd | track pal | track spd |
|---|---|---|---|---|---|---|---|---|
| A | 0.029 | 0.025 | 1.03 | 0.54 | 0.92 | 0.99 | 0.026 | 0.020 |
| B (draft) | 0.010 | 0.014 | 2.11 | 1.88 | 0.07 | 0.17 | 0.025 | 0.021 |
| A_strong (x2 / x3) | 0.021 | 0.018 | 1.76 | 1.47 | 0.72 | 0.79 | 0.024 | 0.016 |

(jitter = std of the sent value in stable parts of `sudden`; delay = time to 90% of the real jump at 20 s;
spike = share of a 1 s spike reaching the screen; track = mean error to the noise-free ideal in `buildup`.)

Reading:
- B is ~3x calmer than A and lets only 7-17% of 1 s spikes through (A: 92-99%).
- Cost: ~1-1.3 s extra delay on real sudden changes (the confirmation time).
- A slowed down to roughly B's delay (A_strong; still ~0.4 s faster) is still 2x more jittery and lets
  72-79% of spikes through -> B's benefit is not just slowness.
- On gradual build-ups all three track equally well (B is not worse on real trends).
Caveat: scripted input with independent Gaussian noise; real estimator errors are correlated, so B's
thresholds must be recalibrated on the professor's dataset.

## Questions for the professor

1. Is "same mapping as A, different use of time" the right meaning of stateful? Is a fixed history window
   (IMX25-style) a useful extra baseline, or is A_strong enough?
2. Change detection: B1 simple transparent rules (this draft) or B2 formal online changepoint detection
   (Adams & MacKay)?
3. Should B also use the current visual state Z explicitly (Chen 2008 / Narasimhan 2022 use the previous
   visual as a coherence term)? Is "coherence weight set by temporal evidence" the right definition?
4. Long-state evolution ("we have been intense for a long time -> evolve"): B or C?
5. Hand-designed B only, or also a learned B (the review mentions both)?
6. Is the A_strong control condition (delay-matched smoothing) convincing as a fairness check?
