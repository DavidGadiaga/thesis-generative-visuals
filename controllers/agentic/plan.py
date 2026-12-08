"""A plan of the agent (step C-4, piece 2).

A plan says how the agent's OFFSETS on the five emotion-driven controls should move:
from `begin` (the offsets when the plan is made) to `end`, starting at `start` and taking
`duration` seconds, along a smooth S-curve. After that it holds `end`.

Why an S-curve (smoothstep 3u^2 - 2u^3): it starts and ends with zero speed, so a plan never
jerks the visuals at its first or last frame; its top speed is 1.5 x the average speed.

`goal` and `direction` are names for the decision log ("DEVELOP along motion_trade").
"""

from dataclasses import dataclass

import numpy as np

from .decoder import CONTROLS

ZERO = (0.0,) * len(CONTROLS)


@dataclass(frozen=True)
class Plan:
    goal: str                  # TRANSITION, HOLD, DEVELOP, CONTRAST, BUILD, RELEASE
    direction: str             # e.g. "motion_trade", "pure_arousal", "to_zero", "none"
    start: float               # s, when the offsets start to move
    duration: float            # s, how long the move takes
    begin: tuple = ZERO        # offsets at the start, CONTROLS order
    end: tuple = ZERO          # offsets after `duration`
    reason: str = ""

    def offsets_at(self, t: float) -> np.ndarray:
        """Offsets of the five controls at time t."""
        b, e = np.asarray(self.begin), np.asarray(self.end)
        if self.duration <= 0 or t >= self.start + self.duration:
            return e if t >= self.start else b
        if t <= self.start:
            return b
        u = (t - self.start) / self.duration
        return b + (e - b) * (u * u * (3.0 - 2.0 * u))

    def offsets_dict(self, t: float) -> dict:
        return dict(zip(CONTROLS, self.offsets_at(t).tolist()))

    def describe(self) -> str:
        change = np.asarray(self.end) - np.asarray(self.begin)
        moved = ", ".join(f"{c} {x:+.3f}" for c, x in zip(CONTROLS, change) if abs(x) > 1e-9)
        return f"{self.goal} {self.direction} [{moved or 'no change'}] in {self.duration:.1f} s from {self.start:.2f} s"