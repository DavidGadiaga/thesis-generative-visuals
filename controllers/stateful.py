"""Controller B: stateful controller. Defaults are the draft; the frozen selection is B_V1.

A reacts to the present; B interprets the recent past first. An arousal of 0.7 can end a
sustained build-up, be an isolated spike, or sit on a slow decline: A treats them alike,
B does not.

Per frame and per emotion dimension:
  remember  the last trend_window s of readings
  describe  level (mean over level_window), trend (slope), variability (spread around
            the trend), persistence (age of the current deviation, time since the last change)
  decide    HOLD keeps the believed state. A deviation larger than the noise becomes a
            change after lasting `confirm` s, or sooner if it fits a smooth ramp (a
            build-up). Isolated spikes never qualify.
            TRACK follows the level until the trend stops, then HOLD at the new state.
  map       interpreted emotion plus current, undelayed music through A's formulas

A and B differ only in their use of time and share the smoother. B is not A with more
smoothing: it holds through noise and spikes, then moves fully.

Every number lives in BConfig so the sensitivity analysis can vary it without editing
this file. `current` (visual state Z) is received but unused.
References: notes/conditionB_design.md (Schubert 2004; Adams & MacKay 2007 as a formal
alternative; Kuppens et al. 2010).
"""

from collections import deque
from dataclasses import dataclass, replace

from core import Controller, PerformanceFrame, VisualAction
from .reactive import ReactiveController

@dataclass(frozen=True)
class BConfig:
    """All of B's numbers. Defaults are the draft baseline of 2026-10-27."""
    level_window: float = 1.0          # s, mean window for the current level
    trend_window: float = 4.0          # s, history used for trend and variability
    confirm: float = 1.5               # s a deviation must last to count as a change
    min_threshold: float = 0.20        # smallest countable deviation, emotion units
    noise_k: float = 2.5               # threshold = max(min_threshold, noise_k * noise)
    quiet_exit: float = 1.0            # s without significant trend before TRACK returns to HOLD
    ramp_fit: float = 1.5              # ramp test: spread <= ramp_fit * max(noise, noise_floor)
    noise_rate: float = 0.01           # per frame, not per second; adapts only while calm
    # formerly hardcoded (F19)
    noise_floor: float = 0.05          # smallest noise used in the ramp test
    exit_factor: float = 0.5           # hysteresis: TRACK ends when trend < exit_factor * threshold
    settle_window: float = 2.0         # s averaged for the new state on TRACK -> HOLD
    calm_before_learning: float = 4.0  # s without deviations before the noise estimate updates;
                                       # decoupled from trend_window, same value


# frozen B v1, chosen before the holdout seeds 1000+ (F36): only trend_window 4 -> 6 s,
# which cuts false TRACK entries
B_V1 = BConfig(trend_window=6.0)
# secondary robustness alternative (F35, seeds 0-9); never replaces B v1
B_ROBUST_ALT = BConfig(trend_window=6.0, noise_k=3.0)


def _mean(values):
    return sum(values) / len(values)


def _fit(points):
    """Least-squares line through (t, x) points: (slope per s, residual spread).
    (0, 0) with fewer than 3 points or no spread in time.
    """
    n = len(points)
    if n < 3:
        return 0.0, 0.0
    mt = _mean([p[0] for p in points])
    mx = _mean([p[1] for p in points])
    stt = sum((p[0] - mt) ** 2 for p in points)
    if stt == 0:
        return 0.0, 0.0
    slope = sum((p[0] - mt) * (p[1] - mx) for p in points) / stt
    resid = [p[1] - (mx + slope * (p[0] - mt)) for p in points]
    spread = (sum(r * r for r in resid) / n) ** 0.5
    return slope, spread


class _Dimension:
    """Temporal interpretation of one emotion dimension."""

    def __init__(self, config: BConfig):
        self.cfg = config
        self.reset()

    def reset(self) -> None:
        self.history = deque()     # (t, x) over the last trend_window s
        self.state = None          # the emotional state B currently believes in
        self.mode = "HOLD"
        self.noise = 0.0           # learned only in HOLD
        self.pending = 0.0         # s the current deviation has lasted
        self.pending_sign = 0
        self.quiet = 0.0           # s of insignificant trend while in TRACK
        self.calm = 0.0            # s without deviation, gates noise learning
        self.since_change = 0.0    # s since the last confirmed change
        self.last_t = None
        self.info = {}

    def update(self, t: float, x: float) -> float:
        """Feed one reading and return the value B believes in.

        HOLD keeps `state` fixed. A reading farther than the threshold (max of min_threshold and
        noise_k times the learned noise) starts a pending deviation; it becomes a change after
        `confirm` s with the same sign, or at once if the history fits a smooth ramp in that
        direction (a build-up rather than a jump). TRACK then follows the windowed level until the
        trend stays below exit_factor x threshold for quiet_exit s (hysteresis), and HOLD resumes at
        the mean of the last settle_window s. Noise is learned only after calm_before_learning s
        without deviations, so real changes never inflate it.

        Args:
            t: time in s; frames may be irregular, every duration uses the real dt.
            x: raw reading of this dimension, e.g. estimated valence in [-1, 1].

        Returns:
            The believed value: unchanged in HOLD, the level in TRACK. Diagnostics go to self.info.
        """
        c = self.cfg
        dt = 0.0 if self.last_t is None else max(t - self.last_t, 0.0)
        self.last_t = t

        self.history.append((t, x))
        while self.history and self.history[0][0] < t - c.trend_window:
            self.history.popleft()
        if self.state is None:     # first frame: trust the first reading
            self.state = x

        recent = [p[1] for p in self.history if p[0] >= t - c.level_window]
        level = _mean(recent)
        slope, spread = _fit(list(self.history))
        threshold = max(c.min_threshold, c.noise_k * self.noise)
        trending = abs(slope) * c.trend_window > threshold
        smooth = spread <= c.ramp_fit * max(self.noise, c.noise_floor)       # history looks like a ramp, not a jump
        self.since_change += dt

        deviation = x - self.state
        sign = (deviation > 0) - (deviation < 0)
        if self.mode == "HOLD":
            if abs(deviation) > threshold:
                self.pending = self.pending + dt if sign == self.pending_sign else dt
                self.pending_sign = sign
                self.calm = 0.0
            else:
                self.pending, self.pending_sign = 0.0, 0
                self.calm += dt
                if self.calm >= c.calm_before_learning:   # calm history only, so real changes do not inflate the noise
                    self.noise = spread if self.noise == 0.0 else (1 - c.noise_rate) * self.noise + c.noise_rate * spread
            ramp = trending and smooth and slope * sign > 0
            if self.pending >= c.confirm or (self.pending > 0 and ramp):
                self.mode, self.quiet, self.since_change = "TRACK", 0.0, 0.0
        if self.mode == "TRACK":
            self.state = level
            # hysteresis: leaving TRACK needs the trend to really stop
            still = abs(slope) * c.trend_window < c.exit_factor * threshold
            self.quiet = self.quiet + dt if still else 0.0
            if self.quiet >= c.quiet_exit:
                self.mode, self.pending, self.pending_sign, self.calm = "HOLD", 0.0, 0, 0.0
                self.state = _mean([p[1] for p in self.history if p[0] >= t - c.settle_window])

        self.info = {"level": level, "slope": slope, "noise": self.noise,
                     "threshold": threshold, "mode": self.mode, "pending": self.pending,
                     "since_change": self.since_change, "effective": self.state}
        return self.state


class StatefulController(Controller):

    name = "B_stateful"

    def __init__(self, config: BConfig | None = None):
        self.config = config or BConfig()
        self._mapping = ReactiveController()     # A's exact formulas
        self._valence = _Dimension(self.config)
        self._arousal = _Dimension(self.config)
        self.info = {}

    def reset(self) -> None:
        self._valence.reset()
        self._arousal.reset()

    def act(self, frame: PerformanceFrame, current: VisualAction) -> VisualAction:
        v = self._valence.update(frame.t, frame.valence)
        a = self._arousal.update(frame.t, frame.arousal)
        self.info = {"valence": self._valence.info, "arousal": self._arousal.info}
        interpreted = replace(frame, valence=v, arousal=a)      # music is never delayed, only emotion is interpreted
        return self._mapping.act(interpreted, current)
