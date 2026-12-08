# Music- and emotion-driven generative visuals

Code and research notes of a Master's thesis at Politecnico di Milano (work in progress,
graduation planned for March 2027).

The thesis asks how affect and music should control the temporal evolution of a live generative
artwork. An emotion estimate (valence / arousal) and the music feed a controller; the controller
sends seven control values (density, speed, turbulence, palette, deformation, feedback, drift) over
OSC to a particle artwork made in TouchDesigner (`design2_thesis.toe`, "Design 2").

## Controllers compared

- **A, reactive**: maps the current emotion estimate directly to the controls.
- **B, stateful**: interprets the recent history, accepts an emotion and holds it before acting.
- **C, agentic**: plans the visual development on top of B: goals, alternative plans, a world model,
  a critic, beat timing and an episodic memory (`controllers/agentic/`).
- **C-multi**: a team of specialist agents (colour, form, motion) with a coordinator.

The offline evaluations run the controllers on the EMOPIA piano dataset with a simulated emotion
estimate. The artistic analysis renders the controllers' output on the artwork frame by frame
(`stage2.py`) and compares the versions in blind tests.

## Layout

| Path | Content |
|---|---|
| `core/` | shared types, interfaces and smoothing |
| `controllers/` | A (`reactive.py`), B (`stateful.py`), C and C-multi (`agentic/`) |
| `sources/` | input streams: EMOPIA clips and scripted scenarios |
| `renderers/` | OSC output to TouchDesigner |
| `evaluate_*.py`, `compare_conditions.py`, `sensitivity_*.py`, `stats_holdout.py` | offline evaluations |
| `checks/` | focused checks and the blind visibility tests |
| `stage2.py`, `render_stage2.py`, `stage2_test.py` | frame-exact renders and the blind comparison on music |
| `render_audio.py` | piano audio from the MIDI clips (FluidSynth) |
| `td/` | scripts run in the TouchDesigner Textport (playback, engine settings, network dump) |
| `*.toe`, `palette_hue*.glsl` | TouchDesigner projects and the palette shader |
| `baselines/` | frozen snapshots of earlier evaluation states |
| `notes/` | research log: `thesis_findings.md` (pre-registered tests and results), design notes, literature |

## Requirements

- Python 3.10+, `numpy`, `matplotlib`, `pretty_midi`, `python-osc`, `imageio-ffmpeg`
- TouchDesigner (the Non-Commercial licence works; renders are recorded as Motion JPEG)
- FluidSynth and the FluidR3_GM soundfont, for `render_audio.py`

## Data

EMOPIA 2.2 (Hung et al., ISMIR 2021) is not included. Download it from its official page and unpack
it so that `data/EMOPIA_2.2/EMOPIA_2.2/` exists. Result files (`runs/`) and rendered videos are not
included either.
