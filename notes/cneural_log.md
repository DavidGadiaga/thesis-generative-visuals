# C-neural log: a learned perceptual world model

Goal: predict what the viewer SEES (rendered frames of Design 2, engine v2) from the control sequence,
and give that prediction to condition C in place of the hand-built model. Steps, each one decided before
the next: (1) the visual qualities to predict, (2) an eye check that each measure matches what the
artist sees, (3) the dataset of control sequences to render, (4) the model, (5) integration into C and
a pre-registered evaluation.

## Step 1: qualities (11 Dec)
- Kept: motion, rhythm of change (jerk), slow evolution (the visual effect of drift; the drift control
  stays fixed at 1.0 for now), amount of colour, warmth, folds, opening, depth, brightness, density.
- Dropped: symmetry (in this piece symmetry is a defect, not a quality to aim for); glow, then
  sharpness: perceived sharpness follows density (denser looks softer) and folds (more folds look
  sharper), so it adds nothing of its own (a sharpness measure had rho 0.11 with folds and -0.20 with
  brightness, and its strip showed no visible progression).
- Code: neural/descriptors.py (plain image statistics, no learned part); strips and clips for the eye
  check: neural/strips.py, outputs in runs/neural_strips/. Source: the 32 versions of the F67 grids
  (engine v2), quadrants cropped at 158 px, 10 fps.

## Step 2: eye check
- First pass on the strips: brightness, density, warmth, folds match; colour uncertain; depth unclear;
  glow and the first opening measure do not match.
- Opening (12 Dec). Meaning fixed during the check: gathered vs wide, i.e. how far the form expands and
  in which directions. Fullness is density, not opening. Light that reaches the edge on one side only
  is NOT open: the expansion has to be in every direction.
  - Tried and rejected: luma-weighted radius of gyration (a bright, continuous rim reads open, a broken,
    irregular rim reads closed); spatial entropy (rho 0.84 with density); rim continuity (reversed);
    non-compactness; reach of the visible light averaged over directions (one far side compensates the
    others).
  - Kept (v6): white light only (min of RGB; the halo is coloured), thin lines removed (grey morphological
    opening, 5 px at 158 px), for each of 16 directions the radius that holds half of that light, then
    the 25th percentile over directions (the weakest directions decide).
  - Agreement with the observer's rankings: 22 of 25 pairs (three rankings of 4-6 frames each). The three
    misses are one case: a bright core at the centre with a thin ring on the edge reads too open; about
    70 formula variants were tried and none separates it without a rule made for that case alone.
  - Validation on 6 frames not used for the choice (strip_opening_v6.png): order judged acceptable.
  - Correlation over the 1,248 stored frames: rho 0.30 with density, 0.22 with brightness.
  - Plan for the known limit: one session of pairwise comparisons at the end of step 2, for all the
    qualities still uncertain, so that the learned model can also take the observer's judgments.
- Colour (12 Dec): dropped as a separate quality. The palette moves on one line (blue - neutral -
  orange), so the measured amount of colour, mean (max - min) of RGB over the lit pixels, equals |warmth|
  (rank correlation 1.00). On its strip the frames read as two groups, blue-grey and warm, with no
  further step in amount. Warmth (signed) carries it.
- Depth (12 Dec): kept as measured (std / mean of the blurred luma inside the disk: layers of light and
  dark, a bright core inside a dark shell). On its strip one frame of six is out of place (rank 3 judged
  rank 5: g06X, a curled form beside a dark void). Caveat: rho -0.74 with density (emptier frames read
  deeper), so the model has to be judged on depth beyond density.
- Joint check (12 Dec): brightness, density and warmth match. Folds: a bright, crumpled frame read
  flatter than two soft, hazy ones, because the measure divided the mean gradient by the mean lit luma.
  Kept (v2): mean luma gradient over the lit pixels, no division (rank correlation with brightness -0.49
  -> +0.10, with density -0.56 -> -0.13). On a strip of new frames one pair stays swapped: the reset
  shell (t = 0, the same start image in every clip) reads more folded than a crumpled frame. Inner-disk
  only, band-pass and Hessian ridge variants did not fix it (its sharp-edged patches and rim count as
  structure). Left for the pairwise session; the first second of each render (reset) can be left out of
  the dataset in any case.
- Time qualities (12 Dec), low | high clips from the same renders: motion (3 s) and evolution (8 s)
  match at first viewing. Jerk (3 s) matches once it is clear what to watch: the speed, not the form.
  The high window is a surge (frame-to-frame change rises from about 0.022 to 0.037 within 0.6 s and
  falls to 0.015), the low one a constant speed. The engine changes smoothly, so jerk measures
  acceleration and deceleration rather than true jumps; it is kept with that meaning.
- Step 2 closed: nine qualities (brightness, density, warmth, folds, opening, depth; motion, jerk,
  evolution). Known limits left for one pairwise-comparison session: opening (bright core + thin ring),
  folds (sharp-edged patches, reset shell), depth (one frame of six off; tied to density).

## Step 3: the dataset (17 Dec)
- Split: half random sequences, half the four controllers' own outputs. Controller outputs are realistic
  and the final test (the F67 renders) is made of them; random sequences cover combinations the
  controllers never use and move the controls independently (in the controllers palette, speed and
  density all follow the emotion, so their effects cannot be told apart).
- Random sequences (neural/random_streams.py): each of the five moving controls holds a value for a
  random 1-6 s, then jumps to a new uniform value in [0, 1], each on its own clock; the jumps go through
  the shared Smoother used after A, B and C, so the dynamics match the controllers'. Feedback 0.5 and
  drift 1.0 as in every condition. Seeded: the same seed gives the same sequence.
- Pairwise coverage (share of grid cells visited for at least 1 s, mean over the 10 pairs of controls),
  120-s sequences: 5 x 5 grid 0.86 with one sequence, 1.00 with five; 10 x 10 grid 0.36 / 0.96 / 1.00
  (worst pair 0.99) / 1.00 with 1 / 5 / 10 / 20 sequences. Pairs are covered after 20-40 min; the rest of
  the budget buys combinations of all five controls and more transitions.
- Render speed (runs/play_log.tsv): TouchDesigner computes about 29 of the 60 frames a second of sequence
  needs, so a render takes about 2 x (sequence + 11 s of reset and settle). One night of about 8 h gives
  about 3.7 h of sequences (about 130,000 frames measured at 10 a second).
- Plan (neural/dataset_plan.py, runs/neural_plan.json, seed 7000): 50 random sequences of 120 s (100 min)
  and 65 playlists (111 min, 27-29 min per controller); a playlist is 2-3 EMOPIA clips of different
  quadrants, about 90 s; 196 clips, none used twice; training songs only, no song of F67, 25-45 s, no
  label conflict. Rows in a shuffled order, so a short night still holds every kind. Estimated 7.7 h.
- Render night (neural/render_night.py): each row is played by TouchDesigner as in F65 / F67; the controls
  are saved (runs/neural_data/<id>_controls.npz, 30 values a second) and the raw Motion JPEG movie
  (about 1 GB every 2 min) is compressed to the full central square, 720 px, H.264 crf 18 as for F67 (540 px crf 20 looked grainy on the two test rows) (Videos/thesis_stage2/
  neural/<id>.mp4, written under a temporary name and renamed at the end) and deleted. The final video
  marks a row as done, so a stopped night resumes at the first missing row. The recording starts with the
  first value of the sequence, so video and controls are aligned. The nine qualities are measured in a
  separate pass, so they can be measured again if a measure changes.
- First rows of the night (17 Dec): engine v2 confirmed in the running TouchDesigner (turb_lag present, amp
  expression with the speed top and the slow bottom). Kept videos are about 300 MB each (about 35 GB for the
  night). The remaining grain is the particles' own texture at TouchDesigner's 720-px render width, the same
  in the F67 grids; it does not reach the measures (taken at 160 px). For the final videos a higher render
  resolution can be tried separately, on the few clips shown.
- Render night done (17-18 Dec, two runs: the computer switched off after 19 rows; the night resumed from
  the first missing row as designed). 115 / 115 rows, every video as long as its row, 115 control files,
  36 GB of video. TouchDesigner's speed varied between about 16 and 84 frames a second (steady at about
  16-18 for most of the night), so the night took about 12 h instead of 4-8 h.
- Measures (18 Dec, neural/measure_dataset.py): every video read at 10 frames a second and 160 px, the nine
  qualities per frame (neural.descriptors.Meter), the controls taken one in three (30 -> 10 a second) at the
  same instants; runs/neural_data/<id>_qualities.npz. 115 rows, 126,790 instants (about 3.5 h): random
  60,000, A 17,150, B v1 16,640, C v1 16,470, C-multi v1 16,530. Missing values only at the start of each row
  (motion 0.5 s, evolution 5 s).
- First look (rank correlation of each control with each quality, same instant, all rows; not a test):
  palette -> warmth +0.91 (the alignment holds), palette -> brightness +0.65 and density +0.62; density ->
  motion +0.59, brightness +0.53; speed -> folds +0.52, motion +0.49; deformation -> folds +0.48, depth +0.47,
  brightness -0.34; turbulence -> folds +0.36; opening at most +0.26 with any single control. Each quality
  depends on several controls and on their history, which is what the model has to learn.
- Step 3 closed.
