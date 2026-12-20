"""Hand-built world model: what will the visuals do under this plan? (C-4, piece 2)

Each candidate plan is simulated a few seconds ahead and the critic judges the result. For
C-single and C-multi the simulation is exact knowledge of the system, built by hand
(C-neural learns it instead):

    for every future step:
        target  = A's mapping(shown emotion, expected music) + plan offsets   (clipped to [0, 1])
        visuals = the shared smoother gliding towards the target              (same glide times)

Over the 5 s horizon the emotion stays as B accepts it and the music stays at its last
second average (mean loudness, mean onset envelope). Single notes are not predicted: only
the plan's consequences matter (limits, readability, smoothness). The wobble the fast
music adds is measured in check_world_model.py.

Prediction holds the controls at every step and the emotion they decode to, so the critic
checks the emotion rule along the whole plan. Controls glide with different times
(palette 0.4 s, speed 0.2 s), so even a neutral direction can briefly shift the decoded
emotion mid-move; checking only the end point would hide it.
"""

import math
from dataclasses import dataclass

import numpy as np

from core import PerformanceFrame, VisualAction
from core.smoothing import DEFAULT_TAU
from controllers.reactive import ReactiveController
from .decoder import CONTROLS, decode

ALL = tuple(DEFAULT_TAU)              # every smoothed control, smoother order


@dataclass(frozen=True)
class Prediction:
    times: np.ndarray                 # (n,) absolute times
    controls: np.ndarray              # (n, 5) predicted sent controls, CONTROLS order
    decoded: np.ndarray               # (n, 2) emotion expressed by them
    step: float

    def max_rate(self) -> float:
        """Fastest predicted change of any control, per second."""
        return float(np.abs(np.diff(self.controls, axis=0)).max() / self.step) if len(self.times) > 1 else 0.0

    def max_distance(self, emotion) -> float:
        """Largest distance between the decoded emotion and `emotion` along the plan."""
        return float(np.hypot(self.decoded[:, 0] - emotion[0], self.decoded[:, 1] - emotion[1]).max())


class WorldModel:

    def __init__(self, horizon: float = 5.0, step: float = 0.1, tau: dict | None = None,
                 naive: bool = False):
        """naive=True is the "no world model" ablation: visuals jump to every target at once,
        so only what the plan asks for is judged, not what the system will do."""
        self.horizon, self.step, self.naive = horizon, step, naive
        self.tau = {**DEFAULT_TAU, **(tau or {})}
        self._mapping = ReactiveController()

    def predict(self, now: float, current: VisualAction, emotion, music, plan=None) -> Prediction:
        """Simulate the next `horizon` s at `step` resolution.

        At each step the target is A's mapping of the shown emotion and the mean music plus the
        plan's offsets, clipped to [0, 1]; the visual state follows it with the smoother's
        exponential glide per control, or jumps there in the naive ablation. Emotion and music are
        held constant over the horizon.

        Args:
            now: decision time, s.
            current: what is on screen now, the smoother's state.
            emotion: shown (valence, arousal).
            music: (mean loudness, mean onset envelope) of the last second.
            plan: candidate plan; None keeps the offsets at 0.

        Returns:
            Prediction: times (n,), controls (n, 5) in CONTROLS order, decoded emotion (n, 2).
        """
        v, a = emotion
        loudness, onset = music
        base = self._mapping.act(PerformanceFrame(t=now, valence=v, arousal=a, loudness=loudness,
                                                  onset=onset), current)
        base = np.array([getattr(base, c) for c in ALL])
        z = np.array([getattr(current, c) for c in ALL])
        alpha = np.array([1.0 if self.tau[c] <= 0 else 1.0 - math.exp(-self.step / self.tau[c]) for c in ALL])
        index = [ALL.index(c) for c in CONTROLS]

        n = int(round(self.horizon / self.step))
        times = now + self.step * np.arange(1, n + 1)
        out = np.empty((n, len(CONTROLS)))
        for k, t in enumerate(times):
            target = base.copy()
            if plan is not None:
                target[index] += plan.offsets_at(t)
            np.clip(target, 0.0, 1.0, out=target)
            z = target if self.naive else z + alpha * (target - z)
            out[k] = z[index]
        decoded = np.array([decode(row, loudness, onset) for row in out])
        return Prediction(times, out, decoded, self.step)