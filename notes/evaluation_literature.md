# Evaluation: state of the art and our framework

Started 2026-10-26, after the professor's feedback: the thesis needs MEASURABLE, OBJECTIVE
evaluation ("why these numbers, how do we measure, how does the state of the art evaluate").

Rule (same as the A and B notes): every claim below was checked in the original source.
Labels for metrics:
- USED  = the cited paper defines and uses this metric (we report what they did)
- ADAPT = the metric exists, but we apply it to a different object (control signals, an abstract
          particle sphere, live piano). The adaptation is ours and must be stated in the thesis.
- OURS  = no precedent found; our own definition.

---

## 1. Key finding: how the closest systems are evaluated

| System | What they evaluate | Objective metric? |
|---|---|---|
| In A State (van 't Klooster & Collins, NIME 2014) - live piano -> VA -> visuals | classifier test accuracy (25%) | none for the visuals |
| PerformaVis (Tsai et al., UIST Adjunct 2025) - live piano, affect + audio | pilot n=14, Likert (affective engagement 4.21, interest 3.71) | none |
| Graf, Opara & Barthet, "An Audio-Driven System for Real-Time Music Visualisation" (AES paper 10498, 2021) | n=34 online: 3 one-minute videos, 10-point "visuals complement the music"; Friedman chi2(2)=15.6, p<.001, Wilcoxon + Bonferroni; n=9 SUS (58.6) and CSI (68.1) | none: no sync metric, no latency measured; synchronicity only from comments |
| Ibanez 2013, "Emotional clouds" (IJHCS) - abstract flock, continuous VA | n=30, 4 quadrant videos, SAM ratings, Friedman + Wilcoxon | none |
| Eigenfeldt et al. 2015, "Applying Valence and Arousal Values to a Unified Video, Music, and Sound Generative Multimedia Work" (GA2015) | none formal: artist judgement, anecdotal audience feedback | none |
| Chen et al. 2008 (MMM) - emotion-based photo music visualisation | n=21 preference, no significance test | none |
| Yang, Llano & McCormack 2024 (ICCC) - real-time music-to-image | n=5 musicians, interviews | none |

=> In live / artistic music visualisation, evaluation is SUBJECTIVE (if done at all). Objective
metrics exist only in NEIGHBOURING fields: video generation, audio-to-video and dance generation,
continuous affect recognition, change detection, input filtering for interaction, control engineering.
Our evaluation contribution: bring these together, on four levels (Section 3), and say clearly
which ones we adapt.

---

## 2. Verified sources, by evaluation aspect

### 2.1 Temporal responsiveness

**Control engineering - step response** (Zywno, *Introduction to Control Systems*, TMU Pressbooks,
Sec. 4.3; standard textbook definitions)
- Rise time: 10% -> 90% of the final value (or 0 -> 100%). Settling time: until the output stays
  within 5% or 2% of the final value. Overshoot: (peak - final) / final x 100%.
- Our "delay to 90%" = a 0 -> 90% response time to a step in the input. ADAPT (input = VA step,
  output = sent control value). Add overshoot (B must not overshoot after TRACK) and settling time.

**Basseville & Nikiforov 1993, *Detection of Abrupt Changes: Theory and Application* (Prentice-Hall)**, Sec. 1.1.2
- On-line change detectors are judged by two criteria: "the delay for detection" and the
  "mean time between false alarms". The usual goal: "minimizing the delay for detection for a fixed
  mean time between false alarms". Other indexes: probability of non-detection, accuracy of the
  change time and magnitude.
- USED (theory). For us: B's HOLD -> TRACK switch IS an on-line change detector. So B is evaluated as
  a change detector: delay to a real change vs false alarms on spikes/noise. ADAPT.
- Consequence: compare conditions as TRADE-OFF CURVES (delay vs false alarms), never one point.

**Perceptual tolerances - event level (onsets, attacks)**
- ITU: audio-visual offset detectable from -125 ms (audio late) to +45 ms (audio early);
  acceptable "up to 185 ms" (ITU BT.1359, as cited in Goncalves et al., "Perceptual Evaluation of
  Audio-Visual Synchrony Grounded in Viewers' Opinion Scores", ECCV 2024).
- Integration window about 30 ms audio lead to 170 ms audio lag (van Wassenhove et al. 2007, as cited
  in Schwartz & Savariaux 2014, PLoS Comput Biol 10(7): e1003743).
- VJ software recommends < 50 ms delay (Autolume-Live, Kraasch & Pasquier, xCoAx 2022, Sec. 3.1.2).
- => Requirement (LIT-anchored): the onset -> turbulence path must stay under ~100 ms end to end.
  Our smoother tau for turbulence is 0.08 s: must be measured, not assumed.

**Perceptual / annotation time scale - emotion level**
- Continuous emotion ratings follow musical changes 1-3 s later (Schubert 2004, Music Perception).
- Mariooryad & Busso, "Correcting Time-Continuous Emotional Labels by Modeling the Reaction Lag of
  Evaluators" (IEEE Trans. Affective Computing, 2015): annotator delay "varies from one to six
  seconds"; manual analysis: mean 3.18 s (activation) and 3.45 s (valence). Shifting labels by the
  estimated lag improved classifiers by >7% relative; a fixed shift of ~3 s worked comparably.
- AVEC 2016 (Valstar et al.), Table 5, AUDIO modality: best annotation delay 2.8 s (arousal),
  3.6 s (valence); best window 4 s (arousal), 6 s (valence).
  NOTE: the numbers in conditionB_design.md (delay ~1.2 / 1.8 s, window ~5.3 / 9.3 s) are AVERAGES over
  all 8 modalities (physiological ones have delay ~0). For audio, the delays are larger.
- => Requirement (LIT-anchored): emotion-driven controls work on a SECONDS time scale. B's extra
  ~1 s is smaller than the delay inside the ground truth itself. This gives a principled answer
  to "is B's delay too long?": two time scales, two requirements (ms for events, s for emotion).

### 2.2 Stability (jitter, flicker)

**Casiez, Roussel & Vogel, "1€ Filter: A Simple Speed-based Low-pass Filter for Noisy Input in
Interactive Systems" (CHI 2012, pp. 2527-2530, doi 10.1145/2207676.2208639)** - FULL PDF read (4 pages)
- Problem: filtering reduces jitter but adds lag; "people are very sensitive to jitter at low speeds,
  and more sensitive to lag at high speeds" -> the cutoff adapts to speed.
- Equations: alpha = 1 / (1 + tau/Te), tau = 1 / (2 pi fc), fc = fc_min + beta * |dX/dt| (Eq. 4-7);
  the speed is itself low-pass filtered with a fixed 1 Hz cutoff. Two parameters: fc_min, beta.
- Tuning: beta = 0, fc_min ~1 Hz, adjust fc_min at rest/slow movement to remove jitter; then raise
  beta during fast movement to reduce lag.
- Guidelines cited for pointing: jitter < 1 mm mean-to-peak, lag < 60 ms.
- COMPARISON METHOD (USED): cursor sampled, Gaussian white noise added (50 dB SNR). Moving average
  tuned first (n = 14) = REFERENCE JITTER; all other filters (single exp alpha = 0.11, LaViola double
  exp alpha = 0.06, Kalman, 1€ fc_min = 1 Hz, beta = 0.007) tuned "to primarily match the jitter
  reduction of moving average, and secondarily attempting to reduce lag". Then: ~1 h of cursor
  logged at 60 Hz, noise added, distance filtered vs true position, binned by SPEED interval
  (Fig. 1). 1€ has the least lag in every MOVING speed interval
  (at rest all filters are near 0 by construction). Double exponential OVERSHOOTS when the pointer
  decelerates abruptly; a badly tuned Kalman can also create overshoot.
- The authors call this evaluation illustrative ("to illustrate ... in an intuitive way under
  realistic conditions"); user experiments and synthetic reference movements are future work.
- For us: (1) "jitter" = fluctuation of the filtered value = our output fluctuation. ADAPT.
  (2) MATCHED COMPARISON IS THEIR METHOD: equal jitter -> compare lag. We do the dual (equal delay
  -> compare fluctuation / spike leakage); the trade-off curve contains both directions.
  (3) Error binned by input speed ~ our metrics per scenario (stable / jump / ramp). (4) Overshoot
  matters -> metric 2 in table 3a. (5) 1€ = the standard ADAPTIVE baseline: it adapts to SPEED,
  B adapts to EVIDENCE (persistence, trend, noise level). Expect "why not a 1€ filter?".

**Lai et al., "Learning Blind Video Temporal Consistency" (ECCV 2018)**
- Temporal stability measured as warping error between consecutive output frames (frame t vs frame
  t-1 warped by optical flow, with an occlusion mask M = exp(-alpha ||I_t - warped I_t-1||^2)),
  reported together with a learned perceptual similarity to the processed frames: they look for a
  "good balance between maintaining the temporal stability and perceptual similarity".
- USED for video. For us ADAPT on the rendered TouchDesigner output (optical flow on particles is
  hard; the simpler VBench flicker below may be better).

**Huang et al., VBench (CVPR 2024)** - supplementary definitions checked
- Temporal Flickering: mean absolute error between consecutive frames (on static videos),
  normalised (255 - MAE)/255. Motion Smoothness: drop odd frames, re-create them with a frame
  interpolation model, MAE vs the originals. Dynamic Degree: RAFT optical flow, mean of the top 5%
  flow values decides if a video is static.
- KEY WARNING (Sec. 5): "Models strong in temporal consistency often have a lower Dynamic Degree";
  static scenes can "cheat" to get high consistency scores.
- => For us: stability must ALWAYS be reported together with responsiveness/motion. A B that just
  holds still would win on jitter. This is exactly why we compare at matched delay (A_strong).

### 2.3 Change detection (B's decision)

**van den Burg & Williams, "An Evaluation of Change Point Detection Algorithms" (arXiv 2003.06222, 2020)**
- F1 with a margin M (M = 5 samples): a true change counts as found if a detection is within M;
  each detection matches at most one change. Precision uses the union of all annotators' changes;
  recall is averaged over annotators. Plus segmentation Covering (Jaccard-based). Five annotators
  per series.
- ADAPT: when the dataset has annotated emotion changes (labels / sections), we can score B's
  TRACK entries as detections: F1 with margin (e.g. 2-3 s, to cover annotator lag).

### 2.4 Tracking / affect alignment

**Valstar et al., AVEC 2016 (ACM AVEC workshop)** + Lin 1989 (Biometrics 45(1))
- Concordance correlation coefficient: rho_c = 2 rho sx sy / (sx^2 + sy^2 + (mx - my)^2).
  Penalises correlated predictions that are shifted in value (and, through the variances, in scale).
- Gold standard: 6 annotators, ICC(3,1) .775 arousal / .811 valence (RECOLA), averaged after
  Evaluator Weighted Estimator normalisation; annotation delay searched 0-8 s in 0.4 s steps.
- USED for VA prediction. ADAPT for us: CCC between the ideal control trajectory (A's formula on
  clean, lag-corrected ground truth) and the sent control. Replaces our "tracking error" (keep RMSE too).

**Soleymani, Caro, Schmidt & Yang, "The MediaEval 2013 Brave New Task: Emotion in Music"**
- Dynamic VA annotations at 1 s resolution, >= 10 workers per clip; first 5 s discarded "due to
  instability of their values". Agreement per song (Kendall's W): 0.23 +/- 0.16 arousal,
  0.28 +/- 0.21 valence -> LOW. Static valence prediction at chance level.
- => Ground truth for music emotion can be noisy and lagged. We must ask how the professor's labels
  were made (Section 4).

**Rendered-level affect proxies** (from the A notes, verified there)
- Ibanez 2013: darkness read as valence, movement read as arousal (n=30, SAM).
- Wilms & Oberfeld 2018: valence rises with brightness; arousal with saturation, brightness, red.
- => ADAPT: measure mean frame lightness vs valence, mean optical-flow magnitude vs arousal, on the
  rendered video. An objective "manipulation check" of the whole chain (controller + TouchDesigner).

**Choi, Kim & Kang, MMVA (arXiv 2501.01094; AAAI 2025 per page notice)**
- Learned VA predictors per modality (CLIP for images, MERT for music); matching score from the
  Euclidean distance in VA space. Image VA training data: IAPS, NAPS, EMOTIC (photos).
- ADAPT, weak: trained on photos of scenes and people, not abstract particles (domain mismatch).
  Optional extra, not a main metric.

### 2.5 Audio-visual correspondence (music level)

**Yariv et al., "Diverse and Aligned Audio-to-Video Generation via Text-to-Video Model Adaptation" (AAAI 2024)**
- AV-Align: audio peaks = onset detection; video peaks = rapid changes of mean optical-flow magnitude;
  a peak is aligned if the other modality has a peak within 3 frames;
  AV-Align = (1 / 2|A u V|) (sum_a 1[a in V] + sum_v 1[v in A]), IoU-like, in [0,1].
  Real VGGSound videos score 0.51; their model 0.35.
- USED for generated video. ADAPT: with MIDI onsets as EXACT audio events (no onset-detection error).

**Li, Yang, Ross & Kanazawa, "AI Choreographer" (ICCV 2021)**
- Beat Align Score = (1/m) sum_i exp(-min_j ||t_x_i - t_y_j||^2 / (2 sigma^2)), sigma = 3 (all
  sequences at 60 fps); kinematic beats = local minima of motion velocity; music beats from librosa.
  One-directional: each motion beat should have a music beat nearby, not vice versa.
- Diversity: average feature distance between generated motions (Dist_k, Dist_g).
- ADAPT: visual "beats" = peaks of turbulence / optical flow; music beats = MIDI onsets.
  Its one-directional design fits us: not every note must cause a visual event.

**Goncalves et al. 2024 (PEAVS, ECCV 2024)** - learned AV-synchrony score trained on >120K human
ratings; also uses a CCC loss. Shows that sync metrics should be checked against human ratings.
Context only (needs their model; for natural video).

### 2.6 Diversity / expressive range
- VBench Dynamic Degree (above); AI Choreographer Dist (above).
- ADAPT: coverage of the 6-D control space over a performance (e.g. per-control range used,
  entropy of the control histogram). Answers "does B make the piece monotonous?".

### 2.7 Controller evaluation (control engineering, input filtering, NIME) - round 2, 2026-10-27

**Grimholt & Skogestad, "Optimal PI-Control and Verification of the SIMC Tuning Rule" (IFAC PID'12, Brescia, 2012)**
- Performance = IAE (integrated absolute error). Input usage = TOTAL VARIATION of the controller
  output: TV = sum_i |u_i - u_(i-1)| ("we have found total variation (TV) to be a good measure").
- They compare tunings as TRADE-OFF CURVES (performance J vs robustness Ms); the SIMC curve is traced
  "by varying the tuning parameter tau_c from a large to a small value". In their plots TV is a
  supporting check (it correlates with Ms), not an axis.
- USED (control). For us ADAPT: our sent control value = the controller output u.
  -> excess TV = TV(sent) - TV(ideal) measures useless movement over a WHOLE run (no need to define
     "stable parts"). -> IAE is the control-engineering name for our tracking error.
  -> The sensitivity analysis has a direct precedent: sweep one tuning parameter, plot the curve.
**Grimholt & Skogestad, DYCOPS 2013** (same authors, PID): Pareto-optimal curve = minimise J for each
  fixed Ms (1.1 to 3); SIMC within 10% of optimal for PI. Confirms the method.

**McPherson, Jack & Moro, "Action-Sound Latency: Are Our Tools Fast Enough?" (NIME 2016, pp. 20-25)**
- Latency = "the delay between a user's action and the corresponding reaction"; JITTER = "variation
  in latency", measured as longest minus shortest latency (outliers trimmed).
- Guideline: Wessel & Wright 2002, digital musical instruments < 10 ms latency; < 1 ms jitter is the
  authors' own inference.
- NAMING WARNING: in NIME, "jitter" = TIMING variation. Our current "jitter" = FLUCTUATION of the
  control value (the 1€ filter sense, Casiez et al. 2012). In the thesis: call ours
  "output fluctuation" (or "output jitter, in the sense of Casiez et al.") and use "timing jitter"
  only for the onset -> visual latency variation (Level 2).
- The 10 ms guideline is for action -> SOUND. For visuals the AV-sync tolerances (Sec. 2.1, ~45 / 125 ms)
  are the relevant ones; do not transfer 10 ms.

---

## 3a. Evaluation v1 - one metric set for A, B and C (candidate for freezing)

| # | Metric | What it measures | Precedent | How computed | Label |
|---|---|---|---|---|---|
| 1 | Response time 0-90% | speed on real emotion changes | step response (control); detection delay (Basseville & Nikiforov) | time from input step until the sent value covers 90% of its final change | ADAPT |
| 2 | Overshoot | going too far after a change | step response (control) | (peak - final) / size of change | ADAPT |
| 3 | Output fluctuation | useless oscillation when input is stable | jitter at rest (Casiez et al. 2012) - NOT NIME timing jitter | std of the sent value in stable parts | ADAPT |
| 4 | Excess total variation | useless movement over a whole run | TV of controller output (Grimholt & Skogestad 2012) | TV(sent) - TV(ideal), TV = sum abs(u_i - u_(i-1)) | ADAPT |
| 5 | Spike pass-through | how much a short fake change reaches the visuals | false alarms (Basseville & Nikiforov) | peak deviation during a 1 s spike / spike size | OURS (on ADAPT basis) |
| 6 | Selectivity | follows real changes, ignores spikes, at equal delay | none found | response to a step / response to a spike, at matched delay | OURS |
| 7 | Tracking | following a trajectory (build-up) | IAE (control); RMSE + CCC (AVEC 2016) | IAE, RMSE, CCC vs ideal trajectory | ADAPT |
| 8 | Change detection F1 (B, C) | switching at real changes only | van den Burg & Williams 2020 | F1 with margin (2-3 s) vs annotated changes | ADAPT |
| 9 | Trade-off curve | the whole compromise, not one point | Pareto / tuning-parameter sweep (Grimholt & Skogestad) | sweep tau (A), CONFIRM / NOISE_K (B), fcmin / beta (1€); plot 1 vs 3/4/5 | ADAPT |
| 10 | Event latency + timing jitter | onset -> visual delay and its variation | McPherson et al. 2016; AV-sync tolerances (ITU, van Wassenhove) | on rendered video with MIDI onsets; target < ~100 ms | ADAPT |
| 11 | AV-Align, Beat Align | visual events coincide with notes | Yariv et al. 2024; Li et al. 2021 | as defined in the papers, MIDI onsets as audio events | ADAPT |
| 12 | Flicker, motion amount | video-level stability vs dynamism | VBench (Huang et al. 2024) | frame MAE; mean optical flow | ADAPT |
| 13 | Affect alignment | visuals follow the emotion | CCC + lag search (AVEC 2016); proxies (Ibanez 2013, Wilms & Oberfeld 2018) | CCC(VA, palette/speed); CCC(V, frame lightness), CCC(A, flow) | ADAPT |
| 14 | Coverage / diversity | uses the visual range, not monotonous | VBench dynamic degree; AI Choreographer Dist | range and entropy per control | ADAPT |
| 15 | Human ratings | perceived fit, responsiveness, stability | Graf et al. 2021; Ibanez 2013 | Likert + SAM, Friedman + Wilcoxon (Bonferroni) | USED (protocol) |

Rows 1-9 can be computed NOW on scripted input (no dataset). Rows 10-14 need recorded video and/or
the dataset. Row 15 is the user study at the end. C is evaluated with the SAME table.

## 3. Proposed evaluation framework (four levels)

Level 1 - CONTROL SIGNALS (offline, exact, from the OSC log; cheap; all conditions)

| Aspect | Metric | Origin | Label |
|---|---|---|---|
| responsiveness | 0-90% response time to emotion steps; settling time; overshoot | control engineering | ADAPT |
| stability | output fluctuation = std in stable parts; excess total variation | 1€ filter (jitter at rest); TV (Grimholt & Skogestad 2012) | ADAPT |
| spike rejection | false-alarm response: share of a 1 s spike passed to the output | Basseville & Nikiforov (false alarms) | ADAPT |
| tracking | IAE, RMSE, CCC vs ideal trajectory | control (IAE); AVEC 2016 (CCC) | ADAPT |
| B as detector | F1 with margin of TRACK entries vs annotated changes | van den Burg & Williams 2020 | ADAPT |
| trade-off | delay vs false alarms (or fluctuation) CURVE, sweeping tau (A), CONFIRM / thresholds (B), fcmin/beta (1€) | Basseville & Nikiforov; Grimholt & Skogestad (tuning sweep); 1€ | ADAPT |

Level 2 - RENDERED VIDEO (record TouchDesigner output per condition, same input)

| Aspect | Metric | Origin | Label |
|---|---|---|---|
| flicker | VBench temporal flickering (frame MAE) | VBench | ADAPT |
| motion amount | mean optical-flow magnitude; dynamic degree | VBench | ADAPT |
| music sync | AV-Align and Beat Align with MIDI onsets | Yariv 2024; Li 2021 | ADAPT |
| latency | measured onset -> visual peak delay vs ~100 ms requirement; timing jitter = its variation | ITU / van Wassenhove / Autolume; McPherson et al. 2016 | ADAPT |

Level 3 - AFFECT ALIGNMENT (objective proxy)

| Aspect | Metric | Origin | Label |
|---|---|---|---|
| control level | CCC(ground-truth VA, lag-searched 0-8 s, vs palette / speed) | AVEC 2016; Mariooryad & Busso | ADAPT |
| rendered level | CCC(valence, frame lightness), CCC(arousal, flow magnitude) | Ibanez 2013; Wilms & Oberfeld 2018 | ADAPT |

Level 4 - HUMAN STUDY (subjective, but with a standard protocol)
- Within-subject: A vs B vs A_strong (vs 1€) on the same performance excerpts, order randomised.
- Ratings: SAM valence/arousal of the visuals (Ibanez 2013); "visuals complement the music"
  (Graf et al. 2021); perceived responsiveness; perceived stability; preference.
- Analysis: Friedman + Wilcoxon with Bonferroni (Graf 2021; Ibanez 2013). Prior n: 14-34.
- Optional: viewers rate the visuals' emotion continuously -> CCC vs ground truth.
- Optional: the pianist's view (Yang, Llano & McCormack 2024; PerformaVis).

How this answers "why these numbers":
1. Parameters are not picked once: we sweep them and show the trade-off curve; the chosen value
   is the knee of the curve, and results are reported for the whole sweep (sensitivity analysis).
2. Two time scales are anchored in perception literature: events < ~100 ms (AV sync), emotion
   in seconds (annotator lag 1-6 s; AVEC audio 2.8 / 3.6 s).
3. Each objective metric is validated, where possible, against the human study (Level 4).

---

## 4. Ground truth: assumptions to check (review correction 1)
Ground truth VA is not automatically clean:
- annotator lag (1-6 s; Mariooryad & Busso) -> search the delay 0-8 s as AVEC does;
- smoothing / low rate of the labels -> B may see few "spikes";
- disagreement between annotators (MediaEval 2013: Kendall's W 0.23 / 0.28) -> report agreement.
Questions for the professor / dataset:
- continuous VA or per-segment labels? sample rate? scale (-1..1, 1..9)?
- how many annotators? agreement measure? self-report by the pianist or external raters?
- was lag already compensated? were the emotions planned (pianist told to play "sad")?

## 5. Music inputs (review correction 2)
- MIDI (exact): onsets, velocity, note density, tempo/IOI, register. Use for onset -> turbulence
  AND as exact event times for AV-Align / Beat Align.
- Audio: loudness/RMS (velocity is not loudness: pedal, register, room), spectral features.

## 6. What B must show on clean ground truth (review correction 3)
- With clean input, noise rejection matters less. B v0 is mostly spike/noise rejection, so on clean
  ground truth it may be almost equal to A (which is fine: "no harm").
- Two ways to show B's value: (a) NOISE ROBUSTNESS CURVE: add Part I-like noise to the ground truth
  (sd 0 -> 0.2) and plot jitter / spike share / CCC for A, A_strong, 1€, B; (b) trajectory behaviour
  that A cannot have: build-up vs decay (e.g. asymmetric decay after peaks, Goodchild et al. 2019).

---

## 7. Plan (agreed 2026-10-27; artistic research moved to the end)
1. DONE: evaluation literature (rounds 1-2, this file).
2. Freeze Evaluation v1 (table 3a): implement rows 1-9 in compare_conditions.py
   (add overshoot, excess TV, IAE/CCC, selectivity; rename jitter -> output fluctuation).
3. Sensitivity analysis: sweep tau (A), CONFIRM / NOISE_K / windows (B), fcmin / beta (1€ baseline);
   trade-off curves; pick the knee. Then noise robustness curve (sd 0 -> 0.2).
4. Condition C v1: single planner, short horizon, same mapping and smoother, evaluated with table 3a.
5. Dataset arrives: lag search, agreement, RealPerformanceSource, rows 10-14, rerun A / B / C.
6. Later: video-level tools (TouchDesigner recording), human study (row 15), artistic research.

## Not verified / do not cite yet
- IMX25 (Huang, Weber & Rothe 2025): whether it has a user study.
- Valdez & Mehrabian 1994 (still not accessible).
- Lima, dos Santos & Meiguins, "A Survey of Music Visualization Techniques" (ACM Computing Surveys 54(7), 2022):
  Second-hand claim that it reports poorly formalised evaluations; full text not accessible -> do not cite that claim yet.
- Balasubramanian et al. 2015, SPARC smoothness measure (motor control): possible extra smoothness metric; not read.

---

## 8. Audit of compare_conditions.py v1 (2026-10-27)
Baseline frozen in baselines/v1_pre_feedback_2026-10-27/ (code copy + baseline_results.txt; numbers
reproduced exactly). Channels: palette <- valence, speed <- arousal. 30 fps, 10 noise seeds
(Part I simulated at 2 Hz, Gaussian sd 0.1). Units: control units (0-1) unless stated.

| Current name | Test scenario | Exact computation in the code | Lower = better | Literature name |
|---|---|---|---|---|
| jitter | `sudden`, t in [5,19) and [45,59) (same true emotion in both) | population std of the sent value over those frames | yes | output fluctuation (1€ "jitter") |
| delay (s) | `sudden`, jump at 20 s | before = mean sent value in [17,20); after = IDEAL value of the outburst; first time t >= 20 the sent value crosses before + 0.9 (after - before); minus 20. Never crossed -> 20 s | yes | 0-90% step response time |
| spike | `spike`: arousal +0.8 at 15-16 s, valence -0.7 at 35-36 s | speed: (max in [15,19) - mean in [10,15)) / (0.30 x 0.8); palette: (mean in [30,35) - min in [35,39)) / (0.45 x 0.9). Denominator = full ideal response (A's gain x spike size) | yes | ours (false-alarm response) |
| track err | `buildup`, t >= 10 | mean abs(sent - ideal(true VA)), ideal = A's formula, no noise, no delay | yes | MAE (-> add IAE, RMSE, CCC) |

Problems found by testing (scratch diagnostic, 10 seeds):
1. DELAY DEPENDS ON THE NOISE. First crossing of a noisy signal: noise can cross the 90% line early
   or late. Noisy vs noise-free (noise = 0) delay, palette / speed:
   A 1.03 / 0.54 vs 0.90 / 0.43; B 2.11 / 1.88 vs 2.37 / 1.90; A_strong 1.76 / 1.47 vs 1.83 / 1.37.
   -> measure response time (and overshoot, settling) on a NOISE-FREE run, as a control step response;
      measure fluctuation on noisy runs. Deterministic, no seeds needed.
2. A_STRONG IS NOT REALLY DELAY-MATCHED. Noise-free delays: B 2.37 / 1.90 s vs A_strong 1.83 / 1.37 s
   (about 0.5 s faster). Causes: coarse grid (x0.25 steps), matching on the noisy delay with 3 seeds,
   early stop. -> match on the noise-free delay with bisection (to 1 frame). This also removes the
   tuning/test seed overlap (matching uses no noise seeds at all).
3. SPIKE HAS A NON-ZERO FLOOR. The same formula in a window WITHOUT a spike ([20,25) / [25,29)) gives
   palette / speed: A 0.08 / 0.17, A_strong 0.05 / 0.11, B 0.00 / 0.01: the max/min picks up
   fluctuation. Noise-free spike share: A 0.92 / 0.99, A_strong 0.71 / 0.81, B 0.00 / 0.00, so B's
   0.07 / 0.17 in noisy runs = in some seeds noise + spike gets confirmed (real, but rare).
   -> paired design: same seed, scenario with vs without the spike; leakage = max abs difference of
      the two outputs / full ideal response. The noise cancels exactly.
4. HARD-CODED NUMBERS in measure(): time windows, 90 frames, 0.30 x 0.8, 0.45 x 0.9 (copied from A's
   gains and the scenario). -> compute the ideal jump with ideal() so the metric follows any change.

Inventory of B's numbers (controllers/stateful.py) - all must become parameters (BConfig):
- named: LEVEL_WINDOW 1.0 s, TREND_WINDOW 4.0 s, CONFIRM 1.5 s, MIN_THRESHOLD 0.20, NOISE_K 2.5,
  QUIET_EXIT 1.0 s, RAMP_FIT 1.5, NOISE_RATE 0.01 per frame (frame-rate dependent!).
- hidden: noise floor 0.05 in the ramp test; hysteresis factor 0.5 (TRACK exit); 2.0 s window for the
  new state when TRACK -> HOLD; noise learning starts after calm >= TREND_WINDOW (coupled to the
  trend window); TREND_WINDOW is also the slope multiplier (coupled).

---

## 9. External deep-research report (received 2026-10-27: "Objective Evaluation Methodologies for
## Real-Time Affect-Driven Audiovisual Systems") - checked

Overall: CONVERGENT with Sections 2-8 (TV for stability, standard step-response terms, CCC for
tracking, Pareto curve + knee for parameter choice, objective vs subjective matrix, assumptions table).

ADOPT (with our checks):
- Step-response names (Ogata, Modern Control Engineering): delay time t_d = time to 50% of the final
  change; rise time t_r = 10% -> 90%; settling time t_s (2% or 5% band); overshoot. Measure on a
  NOISE-FREE run (Sec. 8, problem 1). Our old "delay" (0 -> 90%) is replaced by t_d + t_r (+ t_s).
- TV of the sent control. Source: Grimholt & Skogestad 2012 (control) - NOT Chambolle 2004 (image
  denoising, the source the report gives). Use EXCESS TV (sent minus ideal), so real changes are not
  counted as instability (the report's own listed limitation of plain TV).
- Tracking: CCC at zero lag + CCC at the best lag (with the lag reported) instead of DTW as the main
  shape measure: same idea as AVEC's delay search, easier to explain. DTW with a Sakoe-Chiba band
  (Sakoe & Chiba 1978) optional; warning: DTW can hide delay -> always report t_d next to it.
- Ground truth lag check before CCC (cross-correlation shift) = Sec. 4. Khorram et al. 2019
  (IEEE TAC, "Jointly Aligning and Predicting Continuous Emotion Annotations") = extra source; not read.
- Falsification criterion for B: if B's trade-off curve lies ON A_strong's curve for all inputs,
  B adds nothing beyond smoothing. Good sentence for the thesis.
- For C (later): control effort sum |Delta u| (MPC cost term; Borrelli, Bemporad & Morari 2017,
  textbook, not read); % of time in saturation (0 or 1); plan prediction error (planned value for
  t+H vs value actually sent at t+H); diversity in static phases: Vendi Score and Recurrence Rate.
  Vendi Score CHECKED (Friedman & Dieng, TMLR 07/2023): exp of the Shannon entropy of the eigenvalues
  of K/n, k positive semidefinite with k(x,x) = 1; "effective number of unique elements".
  Recurrence Rate (Marwan et al. 2007, Physics Reports): not read.
- Knee of the trade-off curve: Kneedle (Satopaa et al., ICDCS Workshops 2011; defines knees with
  curvature) as a citable knee detector - abstract only.

CORRECT / DO NOT USE:
- "Jitter strictly = latency variance in HCI/NIME": OVERSTATED. The 1€ filter (CHI 2012, HCI) uses
  jitter for fluctuation of noisy VALUES. Both meanings exist; we rename ours anyway (output fluctuation).
- "Transient Attenuation Ratio" (Azimi 2010 lecture notes): no evidence it is an established metric
  (web search: no hits). Our spike measure stays OURS: "spike leakage" = peak output deviation caused
  by a short input spike / ideal full response (= normalised peak transient gain), paired runs.
  Also their formula max(u_out)/max(u_in) mixes units and uses a 1-frame impulse; our input arrives
  at 2 Hz, so a 1 s (2-update) spike is the realistic test.
- Schutz & Lipscomb 2007 (Perception 36(6), 888-897) is NOT a JND for audiovisual synchrony: it shows
  that a percussionist's visual gesture changes PERCEIVED TONE DURATION. Do not cite for sync tolerances
  (use ITU / van Wassenhove, Sec. 2.1).
- Ground-truth lag "usually 1-3 s": too low. Verified: 1-6 s (Mariooryad & Busso), AVEC audio
  2.8 s / 3.6 s.
- Sensitivity protocol sweeps only window (0.5-10 s) and threshold (0.05-0.5): it MISSES CONFIRM,
  B's main delay-vs-spike parameter. Better: one-at-a-time screening of all 12 B parameters around
  the defaults, then a full grid on the 2-3 that matter. "Affective expressions unfold over 2-6 s
  [LIT/ADAPT]": no source given.
- LPIPS: forbidden in its Sec. J (natural-image network on abstract particles) but proposed in its own
  assumptions table: inconsistent. Agree with Sec. J (same as our MMVA note).
- Wessel & Wright "10 ms +/- 2 ms": not verified; McPherson et al. attribute only "< 10 ms" to them.
- Yang et al. 2020 (legged robots, CoRL): not relevant for us.

Useful rebuttal from their assumptions table ("a short spike may be a real sforzando"): in our
architecture B holds only the EMOTION path; loudness and onsets stay instant in A and B, so a
sforzando still reaches turbulence / density immediately.

---

## 10. Evaluation v1 - FROZEN for A / B / A_strong / 1€ (2026-10-27)
1. Controller response (noise-free step): delay time t_d (50%), rise time t_r (10-90%),
   settling time t_s, overshoot.
2. Stability (noisy runs): output fluctuation (std while the input is stable) AND excess total
   variation (TV sent - TV ideal). Both kept: they measure slightly different things.
3. False-transient robustness: spike pass-through, paired runs (same seed with / without spike).
   Label OURS/ADAPT ("Transient Attenuation Ratio" is not an established name).
4. Tracking: MAE, RMSE, CCC (zero lag; best-lag CCC + lag as extra). Thesis wording: "For a
   fixed-duration, uniformly sampled test, IAE (= sum |e| dt) is proportional to MAE (= mean |e|),
   IAE = MAE x T, and therefore produces the same ranking."
5. Change detection (B, C): detection delay, false positives, F1 with tolerance. BOCPD is an
   algorithm (possible inside B), NOT an evaluation metric.
6. Trade-off: stability <-> responsiveness Pareto curves from parameter sweeps; knee point.
   Ranges are engineering choices informed by the temporal literature, not dictated by it.
LATER (C / dataset): DTW (secondary, never instead of timing metrics), Vendi, recurrence,
saturation time, plan consistency, AV alignment, rendered-video metrics, human study.
Not a requirement: < 10 ms (Wessel & Wright is gesture -> SOUND); visuals keep the two time
scales (events < ~100 ms, emotion in seconds).
