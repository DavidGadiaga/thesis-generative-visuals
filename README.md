<div align="center">

# Music and emotion driven generative visuals

**How should feelings and music shape a living image over time?**<br>
Master's thesis · Politecnico di Milano · work in progress 

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![TouchDesigner](https://img.shields.io/badge/TouchDesigner-particles-1f1f1f)
![OSC](https://img.shields.io/badge/protocol-OSC-e07a1f)
![PyTorch](https://img.shields.io/badge/PyTorch-deep%20learning-EE4C2C?logo=pytorch&logoColor=white)
![Status](https://img.shields.io/badge/status-work%20in%20progress-c9a227)

<img src="docs/media/hero.gif" width="650" alt="The particle artwork driven by an excited piano clip (left) and a calm one (right)">

<sub>The same particle sculpture driven by an excited piano clip (left) and a calm one (right). Frames rendered by the thesis pipeline.</sub>

</div>

---

## The idea

A pianist plays. A system estimates the emotion (valence and arousal) and listens to the music.
A **controller** turns both into seven numbers, thirty times a second, and sends them over OSC to a
particle sculpture built in TouchDesigner.

Mapping an emotion to a colour is easy. The hard part is **time**: when should the image change, how
fast, how much, and when should it hold still? A naive mapping flickers with a noisy estimate, heavy
smoothing makes it sluggish, and a fixed look per emotion gets boring after a minute. The thesis builds
and compares controllers that answer this question in increasingly deliberate ways, from a direct
mapping to a team of planning agents with a memory.

```mermaid
flowchart LR
    M["Piano music<br/>loudness · note onsets"] --> C
    E["Emotion estimate<br/>valence · arousal"] --> C
    C{{"Controller<br/>A · B · C · C-multi"}} --> S["Shared smoother"]
    S -- "OSC · 7 controls · 30 fps" --> TD["TouchDesigner<br/>particle sculpture"]
    subgraph L ["C-neural · learned offline from a night of renders"]
        direction RL
        Q["9 perceptual qualities<br/>measured on the frames"] --> N["learned world model<br/>controls → what the viewer sees"]
    end
    TD -. "rendered frames" .-> Q
    N -. "judges C's plans" .-> C
```

## Artistic objective

The sculpture is not a music visualiser that copies every note. The aim is closer to a second performer
who listens: it should carry the feeling of the music, answer its large changes, develop when the music
stays put, and recognise a mood it has already been through. Six criteria guide the artistic analysis:

1. **Emotional expression.** The look conveys the intended emotion.
2. **Coherence with the music.** Changes in the image follow changes in the music (energy, sections),
   without copying every note.
3. **Timing.** Changes arrive at the right moment, neither jittery nor late.
4. **Development and intention.** Within a section the image keeps evolving, and its changes look meant
   rather than random.
5. **Identity and recurrence.** An emotion that returns looks like itself again.
6. **Visual quality.** No artefacts or broken states; every operating point stays legible and beautiful.

A few choices are the artist's own, not results of the measurements: only the halo carries colour while the
points of light stay white; the piece keeps a slow life of its own (`drift`), so that even a held emotion
keeps breathing; and the sphere should open and close and pass through many forms (rings, eclipses,
crescents, spirals, vortices) rather than settle into one.

## Seven controls, one sculpture

| Control | What you see |
|---|---|
| `speed` | how fast the light flows and turns |
| `turbulence` | smooth silk → crumpled folds |
| `deformation` | a whole, contained ball → broken open |
| `density` | thin and ghostly → a full, solid body |
| `feedback` | crisp and grainy → hazy, echoing trails |
| `palette` | cool → warm halo (the points themselves stay white) |
| `drift` | how fast the underlying field slides and the sphere turns: the slow life of the piece |

<table>
<tr><td><img src="docs/media/excited_q1.jpg" alt="Five moments of an excited piano clip"></td></tr>
<tr><td align="center"><sub>Excited piano (high arousal, positive valence): warm halo, fast flow, forms that break open</sub></td></tr>
<tr><td><img src="docs/media/calm_q3.jpg" alt="Five moments of a calm, sad piano clip"></td></tr>
<tr><td align="center"><sub>Calm, sad piano (low arousal, negative valence): cool halo, slow veils and spirals</sub></td></tr>
<tr><td align="center"><sub>Frames from the final engine (engine v2), controller C v1, frame-exact renders</sub></td></tr>
</table>

## Four controllers, four questions, and a fifth on the way

| | The question it asks | How it answers |
|---|---|---|
| **A** · reactive | *What is happening right now?* | maps the current estimate straight to the controls |
| **B** · stateful | *What has been happening lately?* | waits until a change is confirmed, then moves decisively, and holds the look within a section |
| **C** · agentic | *What should happen next?* | sets goals and plans the visual development (develop, contrast, build, release), predicts the result with a world model, lets a critic reject bad plans, times changes on the music and remembers motifs to bring back when an emotion returns |
| **C-multi** · team | *What if specialists decide together?* | colour, form and motion agents negotiate complementary moves through a shared state |
| **C-neural** · learned *(in progress)* | *What will the viewer actually see?* | the same agent as C, with a world model learned from a night of renders: a network predicts nine qualities measured on the frames from the last 5 s of controls, so plans are judged on the image rather than on the control values |

## Highlights so far

- **B is late but decisive, not slow.** It waits about 1.7 s to confirm a change, then rises exactly as
  fast as A. Smoothing matched to the same delay finishes its changes about three times later.
- **Planning adds development without losing the emotion.** On held-out songs, visual variety (Vendi
  score) grows from 10.5 with B to 16.8 with C and 28.4 with C-multi, while the emotion stays readable
  from the controls 97.7–97.9% of the time (98.2% with B) and the coupling with the music is unchanged.
- **Memory gives the piece an identity.** In A → B → A playlists, when the first emotion returns, the
  agent with memory brings back its earlier look: the same emotion looks closer than different ones in
  79% of the playlists, against 40% without memory.
- **Not everything reaches the eye.** Blind tests on the rendered artwork show that most of C's
  development moves and the team's joint moves are visible, but the intensity layer (build / release)
  is not, at the sizes the controllers use. It is reported as a limitation, not tuned away.
- **Side by side, the single agent wins, and the viewer's taste shows.** With the four versions
  playing in sync on the same music, C is ranked first as an artwork (mean rank 1.38 of 4, consistent
  across 8 clips, Friedman p 0.04), and also on development and fluidity. Its moves also add the most
  folds, and the ranking follows the amount of turbulence: the team, the most ordered and clean, first
  reads as "empty". More variety in the controls is not automatically more artwork.
- **The engine is part of the work.** A comparison of two TouchDesigner network dumps showed that one
  setting, the cook rate, had halved how often the particle loop runs per second and flattened the
  sculpture into a circle.
  Fixed, and the renders are now frame-exact: 1622 of 1622 frames identical between two renders.
  After the blind tests a revised engine (v2) gives the colour more presence, lets the folds follow
  phrases rather than single notes, and slows calm passages down.

- **A network learns what the viewer will see.** C-neural is a perceptual world model: from the last
  5 s of controls it predicts nine qualities measured on the rendered frames (brightness, density,
  warmth, folds, opening, depth, motion, jerk, evolution). The dataset is one night of renders (115
  rows, about 3.5 hours: random sequences for coverage, the controllers' own playlists for realism).
  Six architectures, each a different hypothesis on how the artwork works, are compared in a 5-fold,
  3-seed cross-validation: the gain over a linear model is where history and thresholds matter (R² for
  jerk 0.09 → 0.45, evolution 0.32 → 0.68, mean 0.49 → 0.62), three networks (temporal CNN, state
  space model, Transformer) tie at the top, and opening stays out of reach of every model. A
  gradient-boosted tree model on 70 multi-scale summaries of the window edges them out (0.63), with the
  whole gain on the random rows: on the controllers' rows all the good models are equal. A rule written
  before the results (best error, non-inferior within a margin, then the fastest inside the agent) chose
  the temporal CNN: an average of 15 fold models, 66 ms for 1,000 windows on the GPU. Confirmed on music
  it never saw (the 32 versions of the blind side-by-side test, re-rendered): better than the linear model
  on 8 clips of 8, and as accurate as in the cross-validation (mean R² 0.61). Seven qualities are
  predictable enough to judge plans; opening turns out to be the engine's own breathing, smooth and fast
  but set by none of the controls.

| Before: cook rate 30 and a broken colour cache | After: the final engine |
|---|---|
| <img src="docs/media/engine_before.jpg" alt="Three moments of the same clip before the fix: always a circle with two bright points"> | <img src="docs/media/engine_after.jpg" alt="Three moments of the same clip after the fix: forms that open, fold and swirl"> |

## How it is tested

- **Pre-registered.** Every test has its hypotheses, margins and decision rule written in
  [`notes/thesis_findings.md`](notes/thesis_findings.md) before it runs, failures included (F64).
- **Training vs held-out songs.** Everything is chosen on EMOPIA's training songs; the held-out songs
  are used once, to confirm.
- **Guard rails.** A controller may add development only if it is non-inferior to B on readability and
  music coupling (paired bootstrap 95% confidence intervals against fixed margins).
- **Blind visual tests.** Rendered trials named only by number, with catch trials that contain no change,
  to measure how often a difference is seen that is not there.
- **Frame-exact rendering.** The controls are written as one row per frame; TouchDesigner computes every
  frame offline and ffmpeg adds the piano rendered from the MIDI.

## Fields and skills behind the project

The thesis is an artwork, but most of the work is general engineering and research that transfers to
other fields.

| Field | What the thesis does | Where else it applies |
|---|---|---|
| **Real-time media systems** | TouchDesigner particle pipeline, GLSL shaders, OSC networking, frame-exact offline rendering, ffmpeg automation | live events, installations, VFX, game and XR pipelines |
| **Signal processing and control** | noisy estimates turned into smooth but responsive control: filters, state machines with confirmation, step-response metrics (delay, rise, settling, overshoot) | robotics, IoT and sensor data, UX of adaptive interfaces |
| **Deep learning for time series** | six architectures (MLP, temporal CNN, GRU / LSTM, Transformer, diagonal state space model) compared under grouped, stratified cross-validation with leakage control; a state space layer written both as a recurrence and as a convolution | forecasting, sensor and biosignal analytics, audio, surrogate models of simulators |
| **AI agents and planning** | goal-driven agents with plans, a world model, a critic and episodic memory; a team of specialist agents coordinating through a shared state | agentic AI products, game AI, decision support |
| **Music and affective computing** | valence / arousal model, features from piano MIDI (loudness, note onsets), online beat prediction, emotion decoded from visual parameters | music tech, recommendation, emotion-aware interfaces |
| **Experimental design and statistics** | pre-registration, training vs held-out splits, ablations, paired bootstrap confidence intervals, non-inferiority margins, sensitivity analysis and Pareto fronts | data science, A/B testing, ML evaluation, applied research |
| **Perception and user research** | blind visibility tests with catch trials and false-alarm control, perceptual thresholds, artistic evaluation criteria, study design | UX research, HCI, product and design validation |
| **Software engineering** | modular Python architecture, reproducible runs with fixed seeds, frozen baselines, frame-by-frame regression checks, parallel evaluation | any data-heavy or research codebase |
| **Debugging complex systems** | a visual regression traced by dumping and diffing two TouchDesigner networks parameter by parameter | QA, technical art, production support |

## Quick start

```bash
pip install numpy matplotlib pretty_midi python-osc imageio-ffmpeg

# no TouchDesigner, no dataset: a scripted 60 s scenario through B, controls printed and logged
python -m tools.run_live sudden --controller B1 --dry

# live: open the TouchDesigner project (not included, see Inspiration and credits), then
python -m tools.run_live sudden --controller B1
```

With EMOPIA in place (see [Data](#data)):

```bash
python -m evaluation.evaluate_emopia --quick                  # A vs B on real piano music (small subset)
python -m evaluation.evaluate_c_multi --split train --quick   # C vs C-multi on training songs
```

C-neural (needs PyTorch and the rendered dataset in `runs/neural_data/`, not included):

```bash
python -m neural.dataset                      # rows, split and the five cross-validation folds
python -m neural.baselines                    # mean and linear baselines
python -m neural.model                        # the six networks: shapes, weights; SSM convolution = loop check
python -m neural.train --model TemporalCNN    # one network on one split, with early stopping
python -m neural.cv                           # 5-fold cross-validation of every network, 3 seeds
python -m neural.cv --summary                 # R² per quality, spread over folds and seeds
python -m neural.classic                      # non-deep baselines: LightGBM and MiniRocket
python -m neural.tune                         # hyperparameter search nested in the folds (Optuna)
python -m neural.select_settings              # default or tuned settings, per candidate, on the stop rows
python -m neural.analysis --chosen            # per-row comparison of all candidates (the choice rule)
python -m neural.final_model --build LightGBM SSM TemporalCNN Transformer   # final models: fold averages
python -m neural.speed                        # time of the final models inside the agent
python -m neural.confirm_f67                  # confirmation on new music (needs render_night --f67)
python -m neural.interpret                    # what the model learned: control importance, memory
```

## Repository layout

| Path | Content |
|---|---|
| `core/` | shared types, interfaces and smoothing |
| `controllers/` | A (`reactive.py`), B (`stateful.py`), C and C-multi (`agentic/`) |
| `sources/` | input streams: EMOPIA clips and scripted scenarios |
| `renderers/` | OSC output to TouchDesigner |
| `evaluation/` | offline evaluations on EMOPIA: `evaluate_*.py`, `compare_conditions.py`, `sensitivity_*.py`, `stats_holdout.py` |
| `checks/` | focused checks and the blind visibility tests |
| `blind_tests/` | frame-exact renders and the blind comparisons on music (`stage2.py`, `render_stage2.py`, `stage2_test.py`: pairs; `f67.py`: 2 × 2 grids); piano audio from the MIDI clips (`render_audio.py`, FluidSynth) |
| `neural/` | C-neural, the perceptual world model: the nine qualities measured on the frames (`descriptors.py`, eye-check strips in `strips.py`); the render night (`random_streams.py`, `dataset_plan.py`, `render_night.py`, `measure_dataset.py`); windows, split and folds (`dataset.py`); baselines (`baselines.py`, `classic.py`); six networks (`model.py`); training (`train.py`), cross-validation (`cv.py`), tuning (`tune.py`) and per-row analysis (`analysis.py`); the choice of the model (`select_settings.py`, `final_model.py`, `speed.py`), its confirmation on new music (`confirm_f67.py`) and its interpretation (`interpret.py`, `ssm_lags.py`) |
| `tools/` | early manual tools: live runs, OSC control of single knobs, plots of clips and scenarios |
| `touchdesigner/` | the artwork's parts written for the thesis (the `.toe` project files are not included, see Inspiration and credits): `shaders/` (palette shader, v10 in use); `scripts/` run in the Textport (playback, engine v1 / v2 settings, network dump); `touchdesigner_setup.md` |
| `baselines/` | frozen snapshots of earlier evaluation states |
| `notes/` | research log: findings, design notes, literature |
| `docs/` | the artistic analysis results (Italian PDF) and the images of this page |

## Status

- [x] Controllers A, B, C, C-multi and episodic memory; offline evaluations on EMOPIA
- [x] Artistic analysis, phase 1: do single moves reach the screen?
- [x] Final visual engine and frame-exact rendering
- [x] Blind comparisons of the controllers on music: one after the other, then side by side
- [x] Artistic analysis closed: [results, in Italian](docs/analisi_artistica_design2.pdf)
- [x] C-neural: nine perceptual qualities, checked by eye; a night of renders (115 rows) measured
- [x] C-neural: six networks and three baselines compared in a 5-fold, 3-seed cross-validation, with tuning
- [x] C-neural: model chosen by a pre-registered rule and confirmed on new music
- [ ] C-neural: the learned model inside C, plans judged on the predicted image
- [ ] Real emotion estimator and a study with viewers

## Data

EMOPIA 2.2 (Hung et al., ISMIR 2021) is not included. Download it from its official page and unpack it
so that `data/EMOPIA_2.2/EMOPIA_2.2/` exists. Result files (`runs/`) and rendered videos are not included
either.

## Disclaimers

- **Work in progress.** Code, numbers and notes change as the thesis develops. The notes are a working
  research log, not the final text of the thesis.
- **Simulated emotion.** The offline evaluations use an emotion estimate simulated from EMOPIA's labels
  (updated twice a second, with noise), not a real emotion recogniser. The real estimator is a separate
  part of the thesis and is not in this repository yet.
- **Measured on the controls.** Readability, variety and identity are computed on the control values
  sent to TouchDesigner, not on the image. "Readable" means that the emotion quadrant can be decoded
  from the controls, not that a viewer feels it. The artistic analysis checks what actually reaches the
  screen.
- **One observer.** The blind visual tests so far were judged by one person, the author. They show what
  is perceptible, not what an audience prefers; a study with viewers is planned.
- **Timing depends on the machine.** The look relies on TouchDesigner's timing (cook rate 60, real time
  off). Live on a slower computer the piece runs slower; the renders show it at its nominal speed.
- **Not a measuring tool.** Nothing here diagnoses or measures anyone's emotions. Valence and arousal
  quadrants are a deliberate simplification for an artwork.
- **Third-party data.** EMOPIA belongs to its authors and is not redistributed here; the piano audio is
  rendered from its MIDI files with a General MIDI soundfont.

## Inspiration and credits

The particle sphere started from a TouchDesigner file by **supermarket sallad (Simon David Ryden)**,
distributed on his Patreon. The seven controls and their mapping, the changes to the engine (palette
shader, compensations, drift control, engine v2) and the controllers studied here were built for this
thesis. For this reason the TouchDesigner project files (`.toe`) are not included in this repository:
the original network is available from its author.

- Patreon: [patreon.com/supermarketsallad](https://www.patreon.com/supermarketsallad)
- Instagram: [@simondavidryden](https://www.instagram.com/simondavidryden/)

## Author

**David Gadiaga** · MSc student, Politecnico di Milano · [github.com/DavidGadiaga](https://github.com/DavidGadiaga)

No licence yet: all rights reserved. Please get in touch before reusing code or media.
