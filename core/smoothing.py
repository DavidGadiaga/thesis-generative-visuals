"""Shared output smoothing, applied after EVERY controller (A, B and C).

    controller -> target action -> Smoother -> what TouchDesigner receives

Each control glides toward the controller's target with its own glide
time tau (seconds). It is time-based: the glide lasts the same time
whatever the frame rate (the problem found in VisualAction.blend).

It is deliberately LIGHT: it turns the estimator's 2 Hz steps into soft
glides so the image does not jump, but it does not remove the estimator
noise. Telling a real change from noise is the job of controller B.

The tau values are engineering/calibration values, not literature claims;
they are tuned visually in TouchDesigner, then frozen for A, B and C.
"""

import math

from .types import VisualAction, ACTION_NAMES

DEFAULT_TAU = {
    "speed": 0.20,
    "turbulence": 0.08,    # fast, so onset accents survive
    "density": 0.20,
    "palette": 0.40,       # slow, colour flicker is very visible
    "deformation": 0.25,
    "feedback": 0.25,      # fixed for now, so this does nothing
    "drift": 0.50,         # a rate: TouchDesigner integrates it, so changes never jump
}


class Smoother:

    def __init__(self, tau: dict | None = None):
        self.tau = {**DEFAULT_TAU, **(tau or {})}
        self.reset()

    def reset(self) -> None:
        """Start every run from the same state: neutral, at t = 0."""
        self.state = VisualAction()
        self.last_t = 0.0

    def __call__(self, target: VisualAction, t: float) -> VisualAction:
        dt = max(t - self.last_t, 0.0)          # real time since the last frame
        self.last_t = t
        values = {}
        for name in ACTION_NAMES:
            tau = self.tau[name]
            alpha = 1.0 if tau <= 0 else 1.0 - math.exp(-dt / tau)
            now, goal = getattr(self.state, name), getattr(target, name)
            values[name] = now + alpha * (goal - now)   # move a fraction alpha of the way
        self.state = VisualAction(**values)
        return self.state
