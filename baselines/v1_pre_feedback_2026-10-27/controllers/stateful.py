"""Controller B: the stateful controller (DRAFT v0, for discussion).

A asks "what is happening RIGHT NOW?". B asks "what has been happening over
the RECENT PAST?" and only then decides. The same current arousal (say 0.7)
can be the end of a sustained build-up, an isolated spike, or a high state
that is slowly declining; A treats all three the same, B should not.

Pipeline, every frame:

  1. REMEMBER   keep the last few seconds of valence and arousal
  2. DESCRIBE   for each of them:
                  level        mean of the last LEVEL_WINDOW s   "where are we, robustly?"
                  trend        slope over the last TREND_WINDOW s "rising or falling?"
                  variability  spread around that trend           "how noisy is the estimate?"
                  persistence  how long a deviation has lasted,
                               and time since the last confirmed change
  3. DECIDE     HOLD   keep the current emotional state. A deviation counts as
                       a real change only if it is bigger than the noise AND
                         - it has lasted CONFIRM s (a sudden jump could be a
                           glitch, so B waits), or
                         - it is part of a smooth sustained trend (a ramp: it
                           fits a straight line as well as the noise allows),
                           which B believes sooner (a build-up).
                       -> isolated spikes are ignored
                TRACK  once a change is confirmed, follow the level until the
                       trend has stopped, then HOLD again at the new state
  4. MAP        the INTERPRETED emotion + the CURRENT music (loudness, onsets,
                no delay) go through Controller A's exact formulas

So A and B differ ONLY in how they use time, not in their mappings. Both then
go through the same shared smoother. B is not "A with more smoothing": it holds
still through noise and spikes but moves fully once a change is confirmed.

Draft choices to discuss (not frozen): the window lengths, the 1.5 s
confirmation, the noise threshold, and whether B should also use the current
visual state Z (it receives `current` but does not use it yet).
Literature: notes/conditionB_design.md (Schubert 2004; Adams & MacKay 2007 as
a possible formal alternative; Kuppens et al. 2010).
"""

from collections import deque
from dataclasses import replace

from core import Controller, PerformanceFrame, VisualAction
from .reactive import ReactiveController

LEVEL_WINDOW = 1.0     # s, "where are we now" (mean)
TREND_WINDOW = 4.0     # s, history used for trend and variability
CONFIRM = 1.5          # s a deviation must last before it counts as a real change
MIN_THRESHOLD = 0.20   # smallest deviation that can count as a change (emotion units)
NOISE_K = 2.5          # threshold = max(MIN_THRESHOLD, NOISE_K * estimated noise)
QUIET_EXIT = 1.0       # s without a significant trend before TRACK returns to HOLD
RAMP_FIT = 1.5         # a trend is "smooth" if its spread <= RAMP_FIT * noise
NOISE_RATE = 0.01      # per frame: how fast the noise estimate adapts (only while calm)


def _mean(values):
    return sum(values) / len(values)


def _fit(points):
    """Least-squares line through (t, x) points -> (slope per s, residual spread)."""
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
    """Temporal interpretation of ONE emotion dimension (valence or arousal)."""

    def __init__(self):
        self.reset()

    def reset(self) -> None:
        self.history = deque()     # (t, x) of the last TREND_WINDOW seconds
        self.state = None          # the emotional state B currently believes in
        self.mode = "HOLD"
        self.noise = 0.0           # estimated noise of the signal (learned in HOLD)
        self.pending = 0.0         # how long the current deviation has lasted (s)
        self.pending_sign = 0
        self.quiet = 0.0           # how long the trend has been insignificant (s), in TRACK
        self.calm = 0.0            # how long no deviation has been seen (s), for noise learning
        self.since_change = 0.0    # persistence: time since the last confirmed change (s)
        self.last_t = None
        self.info = {}

    def update(self, t: float, x: float) -> float:
        dt = 0.0 if self.last_t is None else max(t - self.last_t, 0.0)
        self.last_t = t

        # 1. REMEMBER
        self.history.append((t, x))
        while self.history and self.history[0][0] < t - TREND_WINDOW:
            self.history.popleft()
        if self.state is None:     # first frame: believe the first reading
            self.state = x

        # 2. DESCRIBE
        recent = [p[1] for p in self.history if p[0] >= t - LEVEL_WINDOW]
        level = _mean(recent)
        slope, spread = _fit(list(self.history))
        threshold = max(MIN_THRESHOLD, NOISE_K * self.noise)
        trending = abs(slope) * TREND_WINDOW > threshold          # significant change over the window
        smooth = spread <= RAMP_FIT * max(self.noise, 0.05)       # history looks like a ramp, not a jump
        self.since_change += dt

        # 3. DECIDE
        deviation = x - self.state          # how far the CURRENT reading is from B's belief
        sign = (deviation > 0) - (deviation < 0)
        if self.mode == "HOLD":
            if abs(deviation) > threshold:
                self.pending = self.pending + dt if sign == self.pending_sign else dt
                self.pending_sign = sign
                self.calm = 0.0
            else:
                self.pending, self.pending_sign = 0.0, 0
                self.calm += dt
                if self.calm >= TREND_WINDOW:   # learn the noise only from calm history
                    self.noise = spread if self.noise == 0.0 else (1 - NOISE_RATE) * self.noise + NOISE_RATE * spread
            ramp = trending and smooth and slope * sign > 0
            if self.pending >= CONFIRM or (self.pending > 0 and ramp):
                self.mode, self.quiet, self.since_change = "TRACK", 0.0, 0.0
        if self.mode == "TRACK":
            self.state = level                                     # follow the confirmed change
            # harder to leave TRACK than to enter it (hysteresis): the trend must really stop
            still = abs(slope) * TREND_WINDOW < 0.5 * threshold
            self.quiet = self.quiet + dt if still else 0.0
            if self.quiet >= QUIET_EXIT:
                self.mode, self.pending, self.pending_sign, self.calm = "HOLD", 0.0, 0, 0.0
                self.state = _mean([p[1] for p in self.history if p[0] >= t - 2.0])

        self.info = {"level": level, "slope": slope, "noise": self.noise,
                     "threshold": threshold, "mode": self.mode, "pending": self.pending,
                     "since_change": self.since_change, "effective": self.state}
        return self.state


class StatefulController(Controller):

    name = "B_stateful"

    def __init__(self):
        self._mapping = ReactiveController()     # A's exact formulas
        self._valence = _Dimension()
        self._arousal = _Dimension()
        self.info = {}

    def reset(self) -> None:
        self._valence.reset()
        self._arousal.reset()

    def act(self, frame: PerformanceFrame, current: VisualAction) -> VisualAction:
        v = self._valence.update(frame.t, frame.valence)
        a = self._arousal.update(frame.t, frame.arousal)
        self.info = {"valence": self._valence.info, "arousal": self._arousal.info}
        interpreted = replace(frame, valence=v, arousal=a)      # music stays current
        return self._mapping.act(interpreted, current)
