"""Output smoothing shared by every controller, between its target and TouchDesigner.

Time-based glide per control (tau in seconds), so the glide length does not depend on
the frame rate, unlike VisualAction.blend. Deliberately light: it softens the
estimator's 2 Hz steps but keeps its noise, because separating change from noise is
B's job. Tau values are visual calibration, frozen for A, B and C.
"""

import math

from .types import VisualAction, ACTION_NAMES

DEFAULT_TAU = {
    "speed": 0.20,
    "turbulence": 0.08,    # fast, so onset accents survive
    "density": 0.20,
    "palette": 0.40,       # slow: colour flicker is the most visible artefact
    "deformation": 0.25,
    "feedback": 0.25,      # feedback is held fixed, so unused
    "drift": 0.50,         # a rate: TouchDesigner integrates it, so its changes never jump
}


class Smoother:

    def __init__(self, tau: dict | None = None):
        self.tau = {**DEFAULT_TAU, **(tau or {})}
        self.reset()

    def reset(self) -> None:
        """Neutral state at t = 0, so every run starts identically."""
        self.state = VisualAction()
        self.last_t = 0.0

    def __call__(self, target: VisualAction, t: float) -> VisualAction:
        dt = max(t - self.last_t, 0.0)          # wall time, not frames
        self.last_t = t
        values = {}
        for name in ACTION_NAMES:
            tau = self.tau[name]
            alpha = 1.0 if tau <= 0 else 1.0 - math.exp(-dt / tau)
            now, goal = getattr(self.state, name), getattr(target, name)
            values[name] = now + alpha * (goal - now)
        self.state = VisualAction(**values)
        return self.state
