# Part I - real emotion estimator on EMOPIA (design notes, started 6 Nov)

STATUS: PARKED (6 Nov). Part I of the thesis is a MULTIMODAL affect estimator (face + body + piano +
physiology): a different research question ("how is affect estimated?") from Part II's ("how should
affect and music control the temporal evolution of the visuals?"). The professor's priority is
Part II, so Part I comes after the Part II work. The notes below (literature on symbolic emotion
recognition from piano MIDI) are kept for later: the piano modality, or a realistic stand-in for E2.

## Why
Every evaluation so far (E1-E4) feeds the controllers a SIMULATED Part I: the true clip label
(+-0.5) plus independent noise (2 Hz, sd 0.1). A real estimator makes different errors: whole stretches
misclassified (errors correlated in time), and a delay after the music changes (it needs a window of
past notes). B's perception (HOLD / TRACK) was tuned against the simulated noise. Part I replaces the
simulation, and E2 re-runs A, B, C with the real estimator. Part I is on the never-cut list.

## What the literature reports (symbolic, EMOPIA, 4 classes = quadrants)
- EMOPIA paper (Hung et al., ISMIR 2021), clip level, split 7:2:1 stratified by class:
  logistic regression on hand-crafted features (note density, length, velocity, key one-hot)
  4Q .581, arousal .849, valence .651; LSTM-Attn on MIDI-like tokens 4Q .684, A .882, V .833;
  LSTM-Attn on REMI 4Q .615. Arousal is easy, valence is hard. Wider inputs help.
- Song-level split 8:1:1 (all clips of a song in one subset), 4Q accuracy, as reported in the
  mode-injection paper (AAAI 2026): SVM .477, LSTM-Attn .647, MIDIBERT-Piano .634, MT-MIDIBERT
  .676, BiLMA .708, mode-guided MoFi .752. Mode (major / minor) is a primary valence cue: removing the
  mode injection costs ~3.6 points.
- Continuous / live emotion from piano (mid-level features, linear regression): 5-s window for
  continuous prediction, 15-s for static; onset density + loudness explain arousal well (adj. R2 .74)
  but valence poorly (.39); adding mode / tonal / dissonance features helps valence (.65).
- Large pretrained music encoders (e.g. CLaMP 2) are evaluated by linear probes on VGMIDI, not EMOPIA;
  heavy (hundreds of M parameters), GPU-oriented.

## Constraints of this thesis
- LIVE and CAUSAL: at time t only the notes before t; output (valence, arousal) at 2 Hz, the same
  interface as the simulated Part I (values around +-0.5).
- Official song split already in use (323 / 32 / 32 songs). Held-out songs (val + test) have confirmed
  C twice and chosen nothing: the estimator's choices must be made on TRAINING songs (cross-validation
  grouped by song); held-out songs only for its final numbers and for E2.
