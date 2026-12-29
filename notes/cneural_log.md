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

## Planned after step 5: a learned taste (20 Dec)
- C-neural predicts what is seen; the choice stays with C's critic, whose rules can now be written on the
  predicted qualities (a development move must change folds or opening visibly; upper bounds on density
  and folds against "too full"; a lower bound against "empty"), drawn from the artistic analysis.
- Next step, decided: learn the observer's preferences instead of writing them as rules. Pairwise
  comparisons of short clips ("which do you prefer?") -> a preference model on the predicted qualities
  (Bradley-Terry / learning-to-rank) -> a term of the critic's score. The same session can carry the
  pairwise judgments planned for the known limits of the measures (opening, folds, depth).

## Step 4: the model
- Data (neural/dataset.py): each instant is one example, the last W instants of the five moving controls
  (oldest first) -> the nine qualities at that instant, normalized with the training mean and std. Split by
  rows, 20% of each kind to validation (seed 4): 93 training rows (98,190 examples at W = 50), 22 validation
  rows (22,850). The first 5 s of each row drop out anyway (evolution needs 5 s of past), so W = 20 and 50
  give the same examples; W = 100 loses 5 s more per row.
- Baselines (neural/baselines.py, W = 50, R2 on validation; brightness, density, warmth, folds, opening,
  depth, motion, jerk, evolution; mean of the nine):
    mean           ~0 everywhere (-0.02 to 0.00)
    linear now     0.85 0.71 0.90 0.45 0.08 0.33 0.47 0.01 0.17   mean 0.44
    linear window  0.87 0.73 0.91 0.48 0.08 0.37 0.49 0.07 0.28   mean 0.48
  Colour, brightness and density are set mostly by the current controls (R2 0.71-0.91 with no memory). Memory
  helps, linearly, mostly evolution (0.17 -> 0.28) and jerk. Opening, jerk, evolution and depth stay low:
  where the model has to earn its place. Part of it may be out of reach from the controls alone (the particle
  field has its own state), and per-frame jerk is noisy: a jerk target averaged over about 1 s is an option.
- Experimental plan for the model (20 Dec; the task is time series extrinsic regression, TSER: a multivariate
  series of controls -> continuous qualities). All of it is planned; scope is cut only if time runs short.
  1. Evaluation: 5-fold cross-validation by rows, stratified by kind; several seeds per model; mean +- std,
     confidence intervals and a paired test between models on the same folds; the F67 renders used once, at
     the end, with the chosen model and rules written beforehand.
  2. Models: baselines (mean, linear now, linear window); MLP; temporal CNN (dilated 1-D convolutions);
     GRU and LSTM; a small Transformer (positional encoding); a diagonal state space model (S4D-like, written
     in plain PyTorch, the family of S4 / Mamba); xLSTM if it installs on the training machine. Mamba itself is
     left out (its CUDA kernels are hard to install on Windows); time series foundation models (Chronos,
     TimesFM) are forecasting models of the same series, cited as related work only.
  3. Training: AdamW with weight decay, cosine learning-rate schedule, early stopping, gradient clipping;
     hyperparameters searched with Optuna inside the cross-validation; several horizons (now, +1 s, +2 s);
     jerk averaged over about 1 s.
  4. Uncertainty: deep ensembles (spread of five seeds) or a quantile loss, so that C knows when not to trust a
     prediction.
  5. Interpretation: saliency / integrated gradients over time (which seconds of the past matter for each
     quality: the memory of the artwork), permutation importance of each control, attention maps.
  6. Data: learning curves (R2 against the number of training rows), training without the random sequences,
     training on random only and testing on controllers (and the reverse).
- Literature review of the plan (20 Dec; dossier and paper list in Thesis/Ricerca C-neural). Changes it led to:
  1. Two strong non-deep baselines: gradient-boosted trees on the window, and MiniRocket features + ridge
     regression (in the TSER benchmark, ROCKET is best overall but not distinguishable from tree ensembles
     that ignore time order).
  2. Nested validation: early stopping and Optuna use an inner validation split of the training rows only;
     the same tuning budget for every model family (otherwise the comparison measures tuning effort).
  3. Statistics with the row as the unit: out-of-fold predictions, error per row, Wilcoxon on paired rows,
     bootstrap over rows (instants inside a row are not independent).
  4. Uncertainty: ensemble of five networks with a mean + variance head (Gaussian NLL), checked for calibration.
  5. Interpretation as a check against the known engine: permutation importance computed on the random rows
     (controls independent by design), a memory curve by occluding the older part of the window, comparison
     with the Lag time constants (0.5 s up / 1.5 s down), learned time constants of the SSM.
  6. Horizons +1 s / +2 s are not needed for planning: the model uses controls only, so a planned sequence is
     evaluated by applying it to windows that contain the planned controls. Kept as an optional analysis.
  7. Optional noise ceiling: render 3-5 sequences twice and take R2 between the two measurements.
  8. Step 5: compare predicted and measured qualities on the plans the planner actually chooses (choosing the
     maximum of noisy predictions is biased upward).
- Network architectures (20 Dec, neural/model.py). Six networks with one interface: input batch x W x 5 (the
  five moving controls, oldest instant first), output batch x 9 (the normalized qualities). No activation on the
  output: normalized targets are signed, and a sigmoid would bound them to 0..1. Each network embodies a
  different hypothesis (inductive bias) on how the controls become the image, so the comparison is a way of
  questioning the artwork, not only a search for the highest score. Sizes are kept comparable so that the
  comparison is about the architecture, not the size; sizes are then tuned with the same budget for all.
      network       weights   hypothesis
      MLP            49,801   no temporal structure
      TemporalCNN    21,033   local patterns, the same at every moment (a learned filter bank)
      GRU            14,217   a state carried from instant to instant
      LSTM           18,761   same, with a separate memory cell
      Transformer    21,257   specific events anywhere in the window matter
      SSM            24,073   a bank of first-order lags with learned time constants (the Lag CHOP)
  MLP. The window flattened to 250 numbers, two hidden layers of 128 (ReLU, dropout 0.2), 9 outputs. It has no
  notion of order or adjacency: instant 30 and instant 31 are two unrelated inputs, and the same event at
  different positions of the window has to be learned separately. It is the control for the question "does
  temporal structure matter?".
  TemporalCNN. Four 1-D convolutions along time, kernel 5, dilations 1, 2, 4, 8, 32 channels, ReLU; padding
  2 x dilation keeps the length at W. Receptive field 1 + 4 x (1 + 2 + 4 + 8) = 61 instants, more than the window.
  The same filter slides over the whole window (weight sharing), so a pattern such as "speed is rising" is
  recognized wherever it happens. Summary before the head: the features of the last instant (the present)
  next to their mean over the window (the last 5 s), then 64 -> 64 -> 9. The padding is symmetric, not
  causal; there is no leakage from the future because the window ends at t: only a boundary effect (zeros).
  Conv1d expects batch x channels x time, so the window is transposed; a reshape would give the right shape
  with scrambled content, a silent error.
  GRU / LSTM. One recurrent layer, hidden state of 64 numbers, read from the oldest instant to the newest;
  gates are learned values between 0 and 1 that decide how much of the old state to keep and how much new
  input to write (analogous to a lag that decides how fast to follow). The state after the last instant goes
  to the head (dropout, linear). The batch-first layout must be declared: with the default (time first) the
  windows of a batch would be read as successive instants, again with no error. Live, the state can be
  updated one instant at a time without reading the whole window again (streaming).
  Transformer. Every instant becomes a token (linear 5 -> 32) plus a learned positional vector (one per
  position, shared by all windows, initialized at 0.02 x N(0,1)); two encoder layers (self-attention with 4
  heads of 8 dimensions, feed-forward 64, dropout 0.1, residual connections and layer normalization inside);
  summary last + mean (time is axis 1 here, axis 2 in the CNN); head 64 -> 32 -> 9. In self-attention each
  instant compares its query with the keys of all instants, turns the scores into weights that sum to 1
  (softmax) and averages the values: an instant can look directly at any other ("a jump of turbulence 3 s
  ago"). Attention alone ignores order: without positional vectors, shuffling the 49 past instants (keeping
  the last) changed the output by about 1e-7; with them it changes.
  SSM. A diagonal state space model with real values (the S4D-Real variant of S4D). In each layer every
  channel feeds 16 first-order lags in parallel:
      x <- a * x + (1 - a) * B * u,   y = sum(C * x) + D * u,   a = exp(-dt / tau),  dt = 0.1 s
  which is the Lag CHOP formula, and the exact (zero-order hold) discretization of tau * dx/dt = -x + B * u.
  The time constants start log-spaced from 0.1 s to 10 s and are learned as log(tau): tau stays positive and
  a stays between 0 and 1, so the layer is stable by construction. Comparing fast and slow lags of the same
  signal tells its recent history (0.3 s after a jump a 0.15-s lag is at 0.88 and a 1-s lag at 0.27; 3 s
  later both are near 1). The initial state is the steady state at the first value of the window
  (x = B * u_0), because the window is cut from a longer video: starting from zero would make slow lags encode
  the time since the start of the window (a 10-s lag reaches only 39% in 5 s). Block: SSM -> GELU -> linear
  mixing of the channels (the lags work channel by channel) -> dropout -> residual -> layer normalization; two
  blocks after a linear embedding 5 -> 64; summary last + mean; head 128 -> 64 -> 9. Check: with tau = 1.5 s
  the step response reaches 0.632 after 1.5 s. The learned time constants can be read after training
  (time_constants) and compared with the Lag CHOP of the artwork (0.5 s up, 1.5 s down). Computed here with a
  plain loop over the 50 instants; S4 computes the same output as one long convolution, faster, if needed.
  Diagonal versus general SSM: a general state matrix A (16 x 16 per channel) couples every state with every
  other; a diagonal one leaves independent lags (16 numbers per channel), simple to keep stable and readable
  in seconds. S4D and DSS show that diagonal models perform close to the full S4. Complex diagonal values (S4D)
  allow oscillations; real ones only decays, coherent with an engine made of lags, not oscillators. In the
  code, DiagonalSSM is one layer (one bank of lags) and SSM the whole network with two such layers.
  Shared components: residual connections (a block learns a correction added to its input, so a useless block
  can stay close to the identity and the training signal crosses the network more easily; He et al. 2016),
  layer normalization (Ba et al. 2016), GELU (Hendrycks and Gimpel 2016), dropout.
- First trained network (20 Dec, neural/train.py version 1: one split; rows fit 79 / stop 14 / test 22; the
  normalization from the fit rows; AdamW 1e-3, cosine over at most 100 epochs, batch 512, patience 10, clipping
  at 1.0; seed 0; GPU). TemporalCNN stopped at epoch 60 (best 50), 3.6 min. R2 on the 22 test rows:
                    bright  density  warmth  folds  opening  depth  motion  jerk  evolution   mean
    TemporalCNN      0.91    0.77     0.96   0.58    0.08    0.35   0.73   0.48    0.69      0.62
    linear window    0.87    0.73     0.91   0.48    0.08    0.37   0.49   0.07    0.28      0.48
  The gain is in the qualities of movement: jerk 0.07 -> 0.48, evolution 0.28 -> 0.69, motion 0.49 -> 0.73;
  folds +0.10. Opening (0.08) and depth (about 0.36) do not move: either they are not set by the controls of the
  last 5 s (state of the particle field, longer memory), or their measurement is noisy; the noise ceiling and
  the window sweep (W = 100) can tell which. Training curve: the error on the fit rows kept falling, the error on
  the stop rows flattened from about epoch 30 (mild overfitting, handled by early stopping). Clipping was active
  in about a third of the batches: to check in version 2. One split and one seed: differences of a few
  hundredths are within the noise until the cross-validation.
- First comparison of the six networks (20 Dec, train.py version 1, same split, seed 0, default settings for all,
  R2 on the 22 test rows; minutes on the GPU; best epoch):
                    bright  density  warmth  folds  opening  depth  motion  jerk  evolution   mean   min  best
    TemporalCNN      0.91    0.77     0.96   0.58    0.08    0.35   0.73   0.48    0.69      0.62   3.6   50
    Transformer      0.91    0.78     0.97   0.59    0.10    0.36   0.72   0.44    0.71      0.62   1.8   21
    SSM              0.92    0.78     0.97   0.58    0.06    0.38   0.70   0.42    0.71      0.61  27.9   22
    MLP              0.91    0.77     0.96   0.57    0.08    0.37   0.73   0.24    0.69      0.59   1.1   89
    GRU              0.91    0.78     0.96   0.57    0.09    0.37   0.67   0.08    0.66      0.56   0.5   19
    LSTM             0.90    0.77     0.96   0.56    0.05    0.34   0.62   0.05    0.64      0.54   0.4   15
    linear window    0.87    0.73     0.91   0.48    0.08    0.37   0.49   0.07    0.28      0.48
  1. Every network beats the linear baseline. Most of the gain is the non-linearity itself: the MLP, with no
     temporal structure, already reaches evolution 0.69 and motion 0.73.
  2. The networks differ almost only in jerk: 0.42-0.48 for the three that can spot a short event at a precise
     moment of the window (convolution, attention, fast lags), 0.24 for the MLP, 0.05-0.08 for GRU and LSTM. The
     other qualities agree within a few hundredths, which one split cannot separate from chance.
  3. GRU and LSTM stopped early (best epochs 15-19): the error on the stop rows rose while the fit error kept
     falling. With default settings they may be poorly tuned rather than unable: the cross-validation and the
     same hyperparameter budget for all will say.
  4. Opening and depth stay where the linear baseline was for every architecture: the limit is the information
     (the controls of the last 5 s, or the measurement), not the network.
  5. The SSM written as a loop over the 50 instants takes 40-80 s per epoch (28 min in all), about 15 times the
     others: it must be rewritten as a convolution (same output) before the cross-validation.
  6. Clipping was active in a third of the batches for the TemporalCNN and the Transformer late in training,
     almost never for the GRU and the SSM.
- SSM as a convolution (20 Dec). The lag layer is linear, so its output is the input convolved with its impulse
  response, K[l] = sum over the lags of C (1 - a) B a^l (how much an input l instants ago still counts), plus the
  steady starting state fading away (sum of C B a^(t+1), times the first input) and the direct path D. The
  convolution is written as a lower-triangular matrix T[t, s] = K[t - s] for s <= t (a lag cannot feel the
  future) and applied with one einsum. Same output as the loop (largest difference about 2e-7, checked by
  python -m neural.model); same training run to four decimals; 2-2.5 s per epoch instead of 40-80 s (1.3 min
  instead of 28). Two faces of one model, as in S4: the convolution for training (all instants in parallel), the
  loop for live use (one instant at a time, as the controls arrive).
- Choice of the model and confirmation on F67 pre-registered as F68 (thesis_findings.md, 20 Dec), while the
  cross-validation was running and before its results were read: best by mean per-row error; candidates
  non-inferior within 0.02 (upper limit of the 95% bootstrap interval over rows); among them the fastest
  in C; qualities usable by the critic if R2 >= 0.30 on the controller rows and on F67; F67 = the 32
  versions re-rendered with the dataset pipeline, the clip as unit, the linear window as the bar to beat.
- Correction to the noise ceiling planned on 20 Dec: the engine is frame-exact (a render repeated gives the
  same frames), so rendering a sequence twice would give a ceiling of 1 and say nothing. What a 5-s window
  cannot see is the earlier history and the state it left in the particle field. A meaningful ceiling:
  render sequences that share the same last 5 s of controls after different earlier histories, and measure
  how much the qualities still differ. Optional.
- Cross-validation of the six networks (20 Dec, cv.py, 5 folds of 23 rows x 3 seeds = 90 trainings, default
  settings, 184 min on the GPU; R2 on the out-of-fold rows, mean over seeds; +-fold and +-seed are spreads of
  the mean R2):
                    bright  density  warmth  folds  opening  depth  motion  jerk   evolution   mean   +-fold  +-seed  best epochs
    TemporalCNN      0.901   0.759   0.965  0.562   0.091  0.404  0.732  0.453    0.678    0.616   0.012   0.002    36-65
    SSM              0.904   0.765   0.967  0.568   0.078  0.407  0.722  0.424    0.711    0.616   0.012   0.001    17-36
    Transformer      0.901   0.761   0.967  0.562   0.083  0.399  0.736  0.424    0.697    0.614   0.010   0.001    15-42
    MLP              0.900   0.760   0.963  0.562   0.087  0.408  0.735  0.200    0.693    0.590   0.011   0.002    13-94
    GRU              0.899   0.761   0.963  0.558   0.098  0.407  0.693  0.081    0.669    0.570   0.010   0.003    17-28
    LSTM             0.896   0.760   0.958  0.558   0.092  0.408  0.650  0.056    0.606    0.554   0.009   0.002     9-23
    linear window    0.849   0.722   0.915  0.486   0.092  0.382  0.512  0.086    0.324    0.485   0.011
  1. The first split is confirmed: same order, same gaps. Three networks tie at the top (TemporalCNN and SSM
     0.616, Transformer 0.614); the differences are 1-2 thousandths, the size of the seed spread and far below
     the 0.02 margin of F68.
  2. Inside the tie each has its own strength: the TemporalCNN on jerk (0.45 against 0.42), the SSM on
     evolution (0.71 against 0.68-0.70), consistent with its slow lags.
  3. The fold spread (about 0.01) is shared: fold 2 is the hardest for every network (0.59 for the top three,
     0.57 for the MLP) and fold 4 the easiest. The paired per-row comparison of analysis.py is therefore the
     fair test, not the overlap of the fold spreads.
  4. Brightness, density, warmth, folds, opening and depth agree within 0.01 across all six networks: the
     architectures separate only on the movement qualities, mostly jerk.
  5. GRU and LSTM again stop early (best epochs 9-28) and stay last on jerk (0.06-0.08, below the linear
     window): the tuning will say whether they are poorly tuned or unable.
  6. Opening stays at 0.08-0.10 for every model, linear included; depth at about 0.40, just above the 0.30
     threshold of F68.
- Non-deep baselines on the same 5 folds (20 Dec, classic.py, default settings, seed 0; R2 as above):
                    bright  density  warmth  folds  opening  depth  motion  jerk   evolution   mean   folds 0-4
    LightGBM         0.911   0.770   0.980  0.568   0.102  0.420  0.763  0.495    0.673    0.631   0.636 0.628 0.612 0.635 0.646
    MiniRocket       0.860   0.731   0.943  0.532   0.068  0.392  0.645  0.075    0.536    0.531   0.528 0.528 0.515 0.539 0.546
  LightGBM trains in about 1 min for all five folds (the six networks x 3 seeds took 184 min); MiniRocket about
  3 min per fold, ridge alpha 10^4.5 in every fold (inside the grid). On Windows with the Microsoft Store
  Python, numba could not write its cache (path of 261 characters, over the 260 limit): fixed by setting
  NUMBA_CACHE_DIR to a short folder, no change to the code.
- Per-row comparison (analysis.py, 115 rows, error = MSE over the variance of each quality, mean over the 9
  qualities and the seeds; 95% bootstrap interval over rows; Wilcoxon signed-rank):
    LightGBM against   difference   95% interval     Wilcoxon p   rows better
    SSM                   0.014     [0.009, 0.018]    1.4e-07        69%
    TemporalCNN           0.014     [0.010, 0.018]    3.6e-10        75%
    Transformer           0.015     [0.010, 0.020]    5.5e-07        66%
    MLP                   0.039     [0.030, 0.049]    2.4e-13        80%
    MiniRocket            0.093     [0.075, 0.112]    1.7e-19        95%
    linear window         0.139     [0.119, 0.159]    1.3e-20       100%
  Among the networks, SSM against TemporalCNN: 0.000 [-0.002, 0.003], p 0.36; against the Transformer 0.001
  [-0.001, 0.004], p 0.053.
  Error per row by kind:          A      B v1    C v1   C-multi v1   random
    LightGBM                    0.285   0.285   0.272     0.299      0.458
    SSM                         0.287   0.282   0.274     0.297      0.490
    TemporalCNN                 0.289   0.287   0.276     0.302      0.486
    MLP                         0.288   0.286   0.275     0.303      0.544
    linear window               0.335   0.332   0.341     0.356      0.704
  1. With default settings, LightGBM on 70 multi-scale summaries is the best model: ahead of every network
     in every fold, better or equal on 8 qualities of 9 (largest gains on jerk 0.49 and motion 0.76), behind
     only on evolution (0.67 against 0.71 for the SSM, whose slow lags fit that quality).
  2. The whole gain is on the random rows (abrupt hold-and-jump sequences). On the controllers' rows, the
     realistic ones, LightGBM and the networks (even the MLP) are equal within 0.01; only the linear window
     is clearly worse there.
  3. MiniRocket, the reference method of TSER benchmarks, is below every network and almost blind to jerk
     (0.08): its features count how often a pattern occurs in the window (proportion of positive values),
     not when, so a change now and one 4 s ago look alike.
  4. Provisional reading of F68 (the rule applies after the tuning): LightGBM best; SSM and TemporalCNN
     non-inferior (upper limits 0.018 < 0.02), the Transformer at the limit (0.020); the choice among them
     would then go to the fastest in C. Tuning of all candidates, LightGBM included, launched on 20 Dec.
- Hyperparameter tuning (20-21 Dec, neural/tune.py: Optuna TPE + MedianPruner, 15 trials per candidate and
  fold, nested in the 5 folds; during the search half the fit windows and at most 60 epochs; final models
  on the full fit windows, seeds 0-2, LightGBM seed 0; about 9 h). Mean R2 over folds and seeds:
                    default   tuned    diff     jerk default -> tuned   evolution default -> tuned
    MLP              0.590    0.580   -0.010         0.20 -> 0.16              0.69 -> 0.69
    TemporalCNN      0.616    0.610   -0.007         0.45 -> 0.40              0.68 -> 0.68
    GRU              0.570    0.581   +0.011         0.08 -> 0.15              0.67 -> 0.68
    LSTM             0.554    0.566   +0.012         0.06 -> 0.16              0.61 -> 0.63
    Transformer      0.614    0.608   -0.006         0.42 -> 0.39              0.70 -> 0.70
    SSM              0.616    0.619   +0.002         0.42 -> 0.46              0.71 -> 0.71
    LightGBM         0.631    0.630   -0.001         0.49 -> 0.48              0.67 -> 0.67
  1. Tuning helps the two recurrent networks, which stopped very early with the default settings (higher
     learning rates, little dropout), but they stay well below the top group.
  2. It slightly hurts the MLP, the TemporalCNN and the Transformer. The search chose higher learning rates
     (TemporalCNN: 1.2e-3 to 2.5e-3 in 4 of 5 folds) and the final trainings stopped sooner: a low-fidelity
     search (half the data, 60 epochs, which also shortens the cosine schedule, pruning after 5 epochs)
     rewards settings that learn fast rather than those that generalise best with full training.
  3. SSM and LightGBM are essentially unchanged; LightGBM stays first (0.630 against 0.619).
  4. Default or tuned per candidate is decided on the stop rows (F68 addendum, written before these
     results of the competing candidates were read); not yet computed.
- Default or tuned settings per candidate (22 Dec, neural/select_settings.py, F68 addendum): stop error
  (mean squared error on the normalised qualities of the stop rows, mean over 5 folds x 3 seeds; LightGBM
  refitted with seed 0, 5 folds). Saved in runs/neural_results/settings_choice.json.
                    default   tuned   tuned lower   chosen
    MLP              0.4299   0.4384      1/15       default
    TemporalCNN      0.3969   0.4041      3/15       default
    GRU              0.4512   0.4395     15/15       tuned
    LSTM             0.4673   0.4495     15/15       tuned
    Transformer      0.3979   0.4066      1/15       default
    SSM              0.3959   0.3926      9/15       tuned
    LightGBM         0.3825   0.3811       4/5       tuned
  1. The stop rows agree with the test rows on the direction for six candidates of seven: tuning helps GRU
     and LSTM in every fold and seed, hurts MLP, TemporalCNN and Transformer. LightGBM is the exception
     (tuned slightly lower on the stop rows, slightly higher on the test rows: 0.630 against 0.631 R2),
     consistent with the known bias of the addendum (tuned settings picked on these stop rows).
  2. SSM and LightGBM are close calls (9/15 and 4/5); the rule is applied as written. Next: the choice
     rule of F68 on these settings (neural.analysis --chosen).
- Choice rule of F68 on the chosen settings (22 Dec, neural.analysis --chosen; * = tuned settings).
  Mean R2 over all instants and mean per-row error: LightGBM* 0.631 / 0.361, SSM* 0.620 / 0.371,
  TemporalCNN 0.617 / 0.374, Transformer 0.616 / 0.375, MLP 0.590 / 0.399, GRU* 0.582 / 0.407,
  LSTM* 0.567 / 0.421, MiniRocket 0.532 / 0.454, linear window 0.486 / 0.499.
  LightGBM* against the others (per-row error difference, 95% bootstrap interval over the 115 rows,
  Wilcoxon p, share of rows where LightGBM* is better):
    SSM*            0.010  [0.005, 0.015]  2e-05    68%
    TemporalCNN     0.013  [0.009, 0.017]  2.6e-10  77%
    Transformer     0.014  [0.009, 0.019]  3e-08    71%
    MLP             0.038  [0.029, 0.048]  3.9e-14  82%
    GRU*            0.046  [0.035, 0.058]  2.4e-15  83%
    LSTM*           0.060  [0.047, 0.073]  1.6e-17  90%
    MiniRocket      0.092  [0.074, 0.111]  1.4e-19  94%
    linear window   0.138  [0.118, 0.158]  1.3e-20  99%
  Error per row by kind (A, B v1, C v1, C-multi v1, random): LightGBM* 0.286 0.284 0.270 0.298 0.461;
  SSM* 0.287 0.282 0.274 0.298 0.484; TemporalCNN 0.289 0.287 0.276 0.302 0.486; Transformer 0.288
  0.284 0.272 0.298 0.492.
  1. Step 1, best: LightGBM (tuned).
  2. Step 2, non-inferior (upper limit below 0.02): SSM (tuned), TemporalCNN, Transformer (0.019, at the
     edge). Out: MLP, GRU, LSTM, MiniRocket, linear window.
  3. As before, the four are equal on the controllers' rows (within 0.005 per kind); LightGBM's lead
     comes from the random rows.
  4. Step 3 (the fastest in C) decides among the four: timing of the final models, interpretation fixed
     in thesis_findings.md F68 before any timing.
- Why opening is not predictable (22 Dec, exploratory, training data only: the 115 rows of the dataset,
  same 5 folds; numpy checks, scripts not kept). Every model stays at R2 0.07-0.11 for opening.
  1. Not measurement noise: within a row, opening is smooth. The mean of its 1 s neighbours (the instant
     itself left out) explains R2 0.95 of it (depth 0.97, folds 0.98, brightness 0.99).
  2. Fast: its correlation with itself is 0.98 after 0.1 s, 0.67 after 1 s, 0.27 after 3 s, 0.09 after
     5 s, -0.02 after 10 s. The sphere opens and closes on a 1-3 s scale.
  3. Not set by the controls, even on average: linear window (W = 50) R2 0.09 for opening at the
     instant, 0.11 for its mean over the last 2 s, 0.13 over the last 5 s (depth: 0.38, 0.44, 0.52).
  4. Not set by the engine's integrated state either. Every row starts from the same state (reset, then
     settle with drift 0: field position and rotation at 0), so the field position is a function of the
     time since the start (drift fixed at 1.0) and the rotation of the integral of the speed control.
     Mean opening of the training rows at the same time since the start: R2 0.095; at the same rotation
     integral: 0.05 (depth 0.03 and 0.02, folds 0.03 and -0.01).
  Reading: opening is the engine's own fast breathing (the particle flow in the noise field), real and
  visible, but not driven by the five controls nor by the time since the start. A longer window would not
  help (its memory is gone by 5 s and the window adds 0.01 over the instant). It stays out of the critic
  under the F68 rule (R2 < 0.30). Ways to use it would need a change outside the model: a control of the
  engine that sets the opening (engine v2 is frozen: future work), or a live measure of the opening that
  C reacts to (it predicts the next second, correlation 0.67), analogous to a performer listening to the
  instrument.
- Step 3 of the F68 rule, speed (22 Dec, neural/final_model.py builds the final models, neural/speed.py
  times them as fixed in thesis_findings.md F68 before any timing). Time to predict 1,000 windows, median
  of 20 after 3 warm-up calls, milliseconds (one fold model / final model = average of all fold models):
                    device   one model   final model
    LightGBM*        cpu        52.8        256.6      (5 members)
    SSM*             cpu       165.6       2705.1      (15 members)
    SSM*             cuda       37.4        602.4
    TemporalCNN      cpu        36.6        344.4      (15 members)
    TemporalCNN      cuda       10.0         65.9
    Transformer      cpu        49.2       1003.6      (15 members)
    Transformer      cuda       27.5        202.1
  1. Chosen by the rule: TemporalCNN (default settings), on the GPU: 65.9 ms against 202.1 (Transformer),
     256.6 (LightGBM) and 602.4 (SSM); no tie (the next is 3 times slower).
  2. Final model of C-neural: the average of the 15 TemporalCNN fold models (5 folds x 3 seeds, neural.cv,
     default settings), in runs/neural_results/final/. Per-row error 0.374 against 0.361 for LightGBM
     (difference 0.013, interval [0.009, 0.017], inside the 0.02 margin); equal on the controllers' rows.
  3. What it means for C: about 66 ms per 1,000 windows; a decision that scores 64 plans over a 5 s horizon
     (64 x 50 windows) costs about 0.2 s with the full ensemble, within the slow agent's 1 s tick.
  4. The SSM is slow despite its convolution form: at every call it rebuilds its kernel from the time
     constants and applies it as a full W x W matrix per channel (neural/model.py, DiagonalSSM.forward).
  Next: confirmation on F67 (neural.render_night --f67, neural.measure_dataset --f67, then the criteria).
- F67 confirmation data (22 Dec): the 32 versions (8 clips x A, B v1, C v1, C-multi v1; runs/f67_plan.csv)
  re-rendered with the dataset pipeline (neural.render_night --f67; one compression started before
  TouchDesigner had closed the movie, fixed by waiting until the movie is readable, the version rendered
  again) and measured (neural.measure_dataset --f67): 11,400 instants in runs/neural_f67/.
  Checks fixed in F68 before any prediction was looked at:
  1. By eye: six frames (g01 W 12 s, g03 Z 20 s, g05 Y 8 s, g08 X 25 s, g06 X 30 s, g02 Z 15 s) next to the
     same moment of the F67 grid videos (runs/neural_f67/eyecheck.jpg): the same image in every pair.
  2. Range: every quality of every F67 instant lies within the range of the dataset (0% outside for all
     nine); means close to the dataset's (evolution 0.084 against 0.104, the largest gap).
- F68 confirmation on F67 (22 Dec, neural/confirm_f67.py; final model = average of the 15 TemporalCNN fold
  models; linear window = average of its 5 fold fits; 32 versions, 8 clips, 9,800 instants with 5 s of past).
  Error per clip (mean of its 4 versions), model / linear: g01 0.343 / 0.366, g02 0.056 / 0.185,
  g03 0.061 / 0.159, g04 0.156 / 0.197, g05 0.343 / 0.379, g06 0.227 / 0.265, g07 0.163 / 0.186,
  g08 0.220 / 0.256.
  PRIMARY: linear - model 0.053, 95% bootstrap interval over the clips [0.032, 0.080]; the model is better
  in 8 of 8 clips. Holds.
  SECONDARY: mean R2 0.601 on the controllers' rows of the cross-validation (out of fold, seeds averaged),
  0.605 on F67: no drop (margin 0.10). Holds.
  VERDICT: CONFIRMED.
                           bright  density  warmth  folds  opening  depth  motion  jerk  evolution  mean
    controllers' rows (CV)  0.90    0.74     0.98    0.57   0.12     0.42   0.80    0.26   0.61     0.601
    F67, TemporalCNN        0.92    0.81     0.99    0.55   0.15     0.42   0.84    0.15   0.62     0.605
    F67, linear window      0.85    0.75     0.97    0.49   0.08     0.39   0.74   -0.28   0.36     0.482
  Qualities C's critic may use (R2 >= 0.30 on both): brightness, density, warmth, folds, depth, motion,
  evolution. Out: opening (see the diagnosis above) and jerk (0.26 and 0.15).
  Error by controller (model): A 0.194, B v1 0.197, C v1 0.176, C-multi v1 0.217.
  Not pre-registered, for step 5: correlation between the spread of the 15 members and the absolute error,
  per quality: brightness 0.14, density 0.12, warmth 0.06, folds 0.33, opening 0.26, depth 0.30, motion
  -0.05, jerk 0.11, evolution -0.04. On new music played by the same controllers the spread says little
  about the error: the error there comes mostly from the engine's own variation, which members trained on
  the same kind of data share. Whether the spread rises for control sequences unlike the training data (the
  case it is meant for in step 5) is not tested here; step 5 measures the chosen plans directly.
- What the model has learned (22 Dec, neural/interpret.py; TemporalCNN, out of fold, seeds averaged: mean
  R2 0.630 over all rows; training data only).
  1. Drop in R2 when one control is shuffled between windows (random rows, where the controls are
     independent | controllers' rows). Largest per control:
       density      brightness 0.86 | 1.31, evolution 0.87 | 1.21, density 0.65 | 0.79, motion 0.56 | 0.51
       palette      warmth 1.91 | 1.76, brightness 0.63 | 1.07, evolution 0.62 | 0.66, jerk 0.56 | 1.67
       deformation  folds 0.40 | 0.30, depth 0.25 | 0.32
       speed        folds 0.30 | 0.33, motion 0.24 | 0.35, depth 0.21 | 0.38
       turbulence   folds 0.16 | 0.09, everything else 0.06 or less
     (A drop above 1 means the prediction becomes worse than the mean.) As expected from the engine:
     palette sets warmth, density sets density and brightness, deformation and speed set the form (folds,
     depth), speed the motion. Palette and density also drive the time qualities: a change of colour or of
     the amount of light is change of the image. Not expected: turbulence moves none of the nine qualities
     much. In F67 the observer's preference followed turbulence (C v1 the most turbulent in every clip):
     what the eye responded to may be only partly inside the nine measures. Not tested.
  2. Memory curve (R2 when only the last k s are kept and older instants are held at the value k s ago):
       k (s)        0.5   1     2     3     4     5
       brightness   0.90  0.90  0.91  0.91  0.91  0.91   (density, warmth, folds, depth: flat the same way)
       motion       0.67  0.74  0.75  0.75  0.75  0.75
       jerk         0.48  0.49  0.48  0.48  0.48  0.48
       evolution    0.16  0.20  0.28  0.40  0.55  0.69
     The look of the image depends on the last half second (the engine's lags are short: turbulence 0.5 s
     rising, 1.5 s falling); motion needs about 1 s (the inertia of the particles); evolution needs the whole
     window, because it is itself a change measured over 5 s. The 5 s window is set by evolution.
- Time constants learned by the SSM (24 Dec, neural/ssm_lags.py; tuned SSM, 15 fold models, not the chosen
  model). Share of the weight (|C x B| of each lag; first layer split by control through the embedding,
  a rough reading) by time constant, and the weighted median:
                      direct  < 0.3 s  0.3-0.7  0.7-2   2-5   > 5 s   median
    at the start       0.00    0.25     0.19    0.19   0.19   0.19    0.86 s
    1st, density       0.10    0.33     0.22    0.12   0.10   0.12    0.47 s
    1st, speed         0.11    0.32     0.22    0.13   0.11   0.12    0.47 s
    1st, turbulence    0.10    0.31     0.21    0.13   0.11   0.13    0.55 s
    1st, palette       0.11    0.47     0.14    0.10   0.08   0.10    0.30 s
    1st, deformation   0.11    0.29     0.23    0.13   0.11   0.13    0.53 s
    2nd layer          0.09    0.27     0.26    0.13   0.10   0.16
  1. Training moved the weight towards short lags for every control (median 0.86 s -> about 0.5 s; lags
     over 2 s from 38% to about 22%), in agreement with the memory curve (the look depends on the last
     half second).
  2. Palette is clearly the fastest (47% under 0.3 s, median 0.30 s): the engine applies it through the
     shader at once.
  3. Turbulence and deformation are the slowest (0.55 and 0.53 s against 0.47 for density and speed), in
     the direction of turbulence's Lag (0.5 s rising, 1.5 s falling), but the differences are small and
     there is no separate peak near 1.5 s. A partial rediscovery of the engine: the fast-slow order is
     right, the exact constants are not recovered.
  4. Why not, in order of evidence: (a) the measured qualities depend little on turbulence (shuffling it
     costs at most 0.16 of R2, folds; the other controls cost up to 1.9), so the targets carry little of
     its lag to learn from; (b) the first layer mixes the controls, so a lag is rarely one control's
     alone; (c) every window restarts each lag at its first value, so lags longer than the window are
     not separable from a slow drift. (a) is measured; (b) and (c) are plausible, not tested. A direct
     test (an SSM trained on a signal passed through a known Lag) is left as a possible check.
- Mixing different models (24 Dec, exploratory, after the F68 choice; not a candidate of F68 and not tested
  on F67). Average of the out-of-fold predictions already saved (seeds averaged inside each model):
                              R2 mean   row error   controllers' rows   random rows
    TemporalCNN                 0.630      0.363           0.284            0.465
    LightGBM (tuned)            0.631      0.361           0.284            0.461
    TemporalCNN + LightGBM      0.644      0.350           0.280            0.440
    + SSM + Transformer         0.647      0.347           0.278            0.436
  TemporalCNN + LightGBM against TemporalCNN alone: 0.013 lower error per row, 95% bootstrap interval over
  rows [0.011, 0.016], better on 90% of rows (all four: 0.016 [0.013, 0.019], 94%). A tree model and a
  convolutional network make partly different errors, so their average is better than either; the gain is
  mostly on the random rows (unusual control sequences), little on the controllers' rows. Cost inside C:
  about 0.32 s per 1,000 windows instead of 0.07. Kept out of C, which uses the TemporalCNN chosen and
  confirmed under F68; reported as a direction for future work (and possibly a better uncertainty: the
  disagreement between two different kinds of model, not tested).
- Step 5, smoke test of C-neural (25 Dec, checks/check_c_neural.py; two training steady clips, seed 691,
  not those of T1; not a test of F69, used only to find bugs). Q1_ANZf1QXsNrY_4 and Q3_9Xg69XrVaYU_1:
  1. It runs; about 0.1-0.3 s per decision on the CPU (C v1: 15-30 ms), inside the 1 s tick.
  2. Development directions adopted: C v1 texture_motion 2 + motion_trade 1 / texture_motion 2; C-neural
     motion_trade 2 + colour_form 1 / motion_trade 3 + colour_form 2. C-neural stops choosing the
     turbulence move: the nine measures barely see turbulence (interpretation, 22 Dec), so for the critic
     those moves are nearly invisible. Expectation written now, before any run: in T5 C-neural may lose
     on "like" for this reason, since the F67 preference followed turbulence.
  3. Development plans judged on the image: 54 and 60; V median 0.44 and 0.26; V >= 1 for 15% and 13%.
     Rejected by the image limits: brightness 10, warmth 4 / brightness 16, evolution 2, motion 4,
     folds 4 (the Q3 clip is dark already; plans that would darken it further are refused).
  4. In the Q3 clip the running plan was declared unsafe 5 times (4 by the image limits, 1 by the
     emotion rule) and replaced, against 0 for C v1; no fallback release. Not a code error: the running
     plan is re-judged every second under all hard rules, as in C v1, and the image limits are now among
     them. Consequence: more and shorter moves (C-neural 5 development moves against 2 in that clip).
- Turbulence and the measures (25 Dec, exploratory, training renders only; scripts not kept). The blind
  visibility tests show that the eye does see turbulence moves (F63, after the TouchDesigner changes:
  texture_motion 0.06 scored 0.75, 0.12 scored 1.00, turbulence alone 0.75; F62 before them: 0.00, 1.00,
  0.00), while C-neural's critic finds them nearly invisible. Can a simple image statistic isolate
  turbulence? Rank correlation with each control over frames of random rows (controls independent),
  density / speed / turbulence / palette / deformation:
    folds (as measured, 160 px)                       0.05   0.27   0.37   0.07   0.39
    mean gradient at 720 px                           0.01   0.16   0.36   0.51   0.09
    detail finer than 2 px at 720 px                  0.00   0.09   0.24   0.59  -0.09
    gradient ratio 720 / 160 px                      -0.10  -0.27  -0.25   0.32  -0.41
    incoherence of the flow lines (structure tensor)  0.11  -0.43  -0.14   0.30  -0.62
    bending (Laplacian / gradient)                   -0.23   0.43   0.33  -0.13   0.58
    fine-scale motion over 0.1 s (360 px)             0.08   0.36   0.34   0.55   0.12
  None isolates turbulence: what turbulence does is entangled with deformation, speed and the light, and
  folds already carries as much of it as any of these (0.37). What the eye recognises as "turbulence"
  (the character of the texture) is not reached by plain image statistics. Not changed before F69's runs:
  T4 (blind visibility, independent of the measures) and T5 are the checks; a learned perceptual feature
  in place of hand-made statistics is the way to close the gap (future work).
- Smoke test after the F69 amendment (25 Dec): the running plan is no longer interrupted by the image
  limits (Q3 clip: 0 interruptions, was 4; development moves 2, as C v1). E6 quick run (every 10th input,
  83 steady + 12 A-B-A, training; numbers not used, only to check the code): runs in about a minute with
  21 workers; every H11 guard rail non-inferior; Vendi +2.0; offset size +0.008 and path +0.35; image
  limits about 5 rejections per minute; median V of the development plans judged 0.50, V >= 1 for 27%.
- After the F69 amendment (25 Dec): the smoke test shows no running plan cut by the image limits (Q3 clip:
  0 against 4 before; development moves 2, as C v1). E6 (evaluation/evaluate_c_neural.py) checked with
  --quick on training (every 10th input: 83 steady clips + 12 A-B-A, 58 s with 21 workers): the script
  runs; numbers not used (the training run uses every input).
- E6 training run (25 Dec, evaluation/evaluate_c_neural.py --split train, runs/c7_train_20261225_1651.csv;
  827 steady clips + 120 A-B-A playlists; F69 procedure: after this run only bug fixes).
  Steady (C v1 / C-neural): Vendi 15.15 / 16.92; readable 98.09% / 98.16%; music r speed 0.635 / 0.636,
  density 0.656 / 0.654; palette jitter 0.0009 / 0.0009; effort 50.6 / 51.0 per min; offset size 0.067 /
  0.074; offset path 0.97 / 1.23 per min; energy r 0.163 / 0.163.
  A-B-A: identity 0.040 / 0.029; recall 0.065 / 0.076; distinct 0.106 / 0.104; Vendi 57.1 / 59.6;
  readable 98.40% / 98.38%; readable after a change 98.72% / 98.72%.
  Moves per minute (steady): develop 2.60 / 2.61, contrast 1.86 / 1.80, build 1.27 / 1.40, release 1.11 /
  1.27, resolve 1.05 / 1.15. Image test: 5.8 plans per minute rejected by the image limits; V median 0.50;
  V >= 1 for 26% of the development plans judged.
  H11 on training (not the test): every guard rail non-inferior (steady readable +0.0007 [+0.0002,
  +0.0014]; music r speed +0.0003, density -0.0012 [-0.0015, -0.0011]; jitter +0.0001; A-B-A readable
  -0.0002 [-0.0015, +0.0009], after a change -0.0000). Reported: Vendi +1.77 [+1.60, +1.94]; offset size
  +0.007 and path +0.26 per min (larger moves, the caveat of F69); identity -0.012 [-0.023, +0.000]
  (recall up, distinct equal: the sections of one emotion spread a little more).
  C-neural v1 is frozen from here. Next: T1 (renders of 16 training clips).
- F69 T1 (25 Dec, neural/verify_t1.py; 16 training clips run with C-neural, rendered, measured; 4,640
  instants, 30 accepted DEVELOP / CONTRAST moves). (a) per-row error of the final model 0.196 (reference
  0.284 on the controllers' rows, limit 0.334); R2 brightness 0.92, density 0.80, warmth 0.99, folds 0.73,
  depth 0.46, motion 0.87, evolution 0.66. (b) change over the moves, predicted 1.75 sigma on average,
  measured 2.37 sigma; correlation 0.43. T1 PASSES. No sign of a planner exploiting the model: on the controls
  C-neural chooses the model is more accurate than on the controllers' rows, and the moves change the image
  more than predicted (the prudence term discounts the change the members disagree on). C-neural v1 goes to
  the held-out tests unchanged.
- F69 T2 / E6 held-out (25 Dec, evaluation/evaluate_c_neural.py --split heldout, run once; 192 steady clips +
  120 A-B-A playlists; runs/c7_heldout_20261225_1741.csv). H11: all six guard rails NON-INFERIOR (steady
  readable +0.0006, music r speed +0.0001, music r density -0.0010, jitter +0.0001; A-B-A readable +0.0016,
  readable after a change +0.0003). Reported, C-neural - C v1: Vendi +1.91 [+1.45, +2.37] (16.79 -> 18.70);
  offset size +0.0073 [+0.0038, +0.0106]; offset path +0.27 [+0.22, +0.32] per minute; effort +0.40 per
  minute; identity +0.0009 [-0.0116, +0.0136] (the small loss seen on training does not appear on held-out
  songs); develop moves -0.03 per minute (n.s.), contrast moves -0.10 [-0.18, -0.03] per minute. Image
  rejections 7.7 per minute (5.8 on training); V median 0.48; V >= 1 for 25% of development plans.
- F69 T3 / H12 (25 Dec, neural/verify_t3.py, run once; 24 held-out clips x {C v1, C-neural}, rendered and
  measured). Development moves with 0.5 s of defined qualities around them: C v1 52 (2.2 per clip), measured
  change mean 1.97 sigma, median 1.73, 83% above 1 sigma; C-neural 47 (2.0 per clip), mean 2.29, median 2.23,
  96% above 1 sigma. H12: C-neural - C v1 +0.338 [+0.088, +0.576] over 22 clips, C-neural larger in 77%:
  SUPPORTED. 2 clips (both Q2) had no measurable development move in either condition.
  Descriptive only, after the test: the quality that changes most over a move is brightness for 21 of
  C-neural's 47 moves (C v1: brightness 14, evolution 14 of 52); mean paired difference by quadrant Q1 +0.47
  (6 clips), Q2 +0.70 (4), Q3 +0.09 (6), Q4 +0.21 (6), too few clips per quadrant to read as a pattern.
- T5 preparation (29 Dec). sigma_q of the LightGBM final model (tuned, seed 0), the same computation as the
  TemporalCNN's (residual of the out-of-fold prediction on the controllers' rows, 63,540 instants; the
  TemporalCNN values recomputed this way agree to the 4th decimal): 0.0155, 0.0796, 0.0111, 0.0077, 0.0939,
  0.0093, 0.0188 (brightness, density, warmth, folds, depth, motion, evolution); within 0.001 of the
  TemporalCNN's except warmth (0.0111 against 0.0123). T5 clips (render_sets t5): Q1_4dXC1cC7crw_0,
  Q1_xrhWli_R98g_1, Q2_Iq6g_4AwUWs_0, Q2_CxFXrYgdSSI_0, Q3_E5qEloUO3SM_1, Q3_DYBBfpEx-JI_4, Q4_g15aRCHUJEI_0,
  Q4_3TYeU9idRGI_1; their piano rendered with blind_tests/render_audio.py (fluidsynth, FluidR3_GM), checked by
  rendering an F67-era file again: identical to the sample.
