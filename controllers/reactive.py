"""Controller A: reactive baseline, v1.

Maps the current emotion and the current music features straight to the controls, with
no memory and no use of the visual state. It reacts at once but passes every wobble of
the estimate through, which is what B and C must improve on. Onset envelope smoothing
lives in the feature source, so A itself stays memoryless.

Emotion sets each control's baseline, music adds fast modulation. One main driver per
control keeps the channels distinguishable:

  speed        arousal (main) + loudness           LIT: Ibanez 2013; Autolume-Live
  turbulence   onsets (main) + a little arousal    LIT/ADAPT: Autolume-Live; Sievers 2013
  density      loudness (main) + arousal           ADAPT: PerformaVis; Blair et al. 2024
  palette      valence, rendered mainly as         LIT: Ibanez 2013; Palmer 2013; Wilms & Oberfeld 2018
               lightness with a mild hue shift
  deformation  negative valence (main) + arousal   ADAPT: Ibanez 2011, 2014; arousal part ARTIST
  feedback     fixed at 0.5 in A, B and C          ARTIST: no affect evidence, and trails would
                                                   confound perceived speed

Literature fixes the direction of each mapping; magnitudes are visual calibration
(notes/conditionA_literature.md). Neutral emotion and loudness give 0.5 on every control
except turbulence (0.40 with no attacks), so typical playing stays near the artwork's
original look.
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
