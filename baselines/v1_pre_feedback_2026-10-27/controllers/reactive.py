"""Controller A: the reactive baseline (v1).

Every frame it maps the CURRENT performance state straight to the visual
controls: the current emotion (valence, arousal) and the current music
features (loudness, onset envelope). It keeps no memory and ignores the
current visual state, so it reacts at once but also passes every wobble of
the emotion estimate on. That is what B (stateful) and C (agentic) must
improve on. Short-window audio processing (the onset envelope) happens in
the feature source, not here, so A itself stays memoryless.

Structure: emotion sets each control's baseline, music adds fast modulation.
Each control has its own main driver, so the channels stay distinguishable:

  speed        arousal (main) + loudness           LIT: Ibanez 2013; Autolume-Live
  turbulence   onsets (main) + a little arousal    LIT/ADAPT: Autolume-Live; Sievers 2013
  density      loudness (main) + arousal           ADAPT: PerformaVis; Blair et al. 2024
  palette      valence                             LIT: Ibanez 2013; Palmer 2013; Wilms & Oberfeld 2018
               (the renderer turns it into mainly lightness + a mild hue shift)
  deformation  negative valence (main) + arousal   ADAPT: Ibanez 2011, 2014; arousal part ARTIST
  feedback     fixed at 0.5, identical in A, B, C  ARTIST (no affect evidence; trails would
                                                   confound perceived speed)

The literature decides the DIRECTION of each mapping; the numbers are
starting values, calibrated visually in TouchDesigner. Full evidence and
decisions: notes/conditionA_literature.md.

Neutral emotion and neutral loudness (0.5) give 0.5 on every control except
turbulence (0.40 when there are no note attacks), so typical playing stays
close to the artwork's original look. The output then goes through the
shared smoother (core/smoothing.py), the same for A, B and C.
"""

from core import Controller, PerformanceFrame, VisualAction


class ReactiveController(Controller):

    name = "A_reactive"

    def act(self, frame: PerformanceFrame, current: VisualAction) -> VisualAction:
        v, a = frame.valence, frame.arousal       # both in [-1, 1]
        return VisualAction(
            speed=0.5 + 0.30 * a + 0.15 * (2 * frame.loudness - 1),
            turbulence=0.40 + 0.10 * a + 0.35 * frame.onset,
            density=0.5 + 0.15 * a + 0.30 * (2 * frame.loudness - 1),
            feedback=0.5,
            palette=0.5 + 0.45 * v,
            deformation=0.5 - 0.30 * v + 0.15 * a,
        ).clipped()
