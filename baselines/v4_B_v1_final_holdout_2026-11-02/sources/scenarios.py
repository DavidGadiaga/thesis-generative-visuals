"""Scripted valence/arousal scenarios: a stand-in for Part I.

Part I will estimate valence and arousal from the piano audio. Until it is
connected, these scripts produce the same kind of signal, so the controllers
can be built and compared on situations we know in advance:

    stable   one emotional state held for the whole piece
    gradual  a slow drift from one state to another
    sudden   calm, then an abrupt change, then calm again

Two details make the signal look like a real estimator's output rather than a
perfect curve:
  - it updates only `update_hz` times per second and holds its value in between
    (a real model analyses short windows of audio, not every instant);
  - each update carries a small random error (`noise`), seeded so that every
    run of the same scenario is identical (needed for a fair A / B / C comparison).

Music: the emotion scenarios carry no music, so they send a NEUTRAL loudness
(0.5, music term = 0) and no note attacks (onset 0). The 'music' scenario does
the opposite: emotion fixed at exactly 0 and only scripted music features move,
standing in for the real audio extractor until the professor's dataset arrives:
  - loudness follows key points, like the emotion;
  - each note attack becomes an onset pulse that fades linearly from 1 to 0
    in ONSET_FADE seconds (the 'onset envelope' Controller A reads).
"""

import math
import random
from bisect import bisect_right
from dataclasses import dataclass

from core import PerformanceFrame, PerformanceSource


@dataclass(frozen=True)
class Key:
    """At time t (s) the true emotion is (valence, arousal), both in [-1, 1]."""
    t: float
    valence: float
    arousal: float


@dataclass(frozen=True)
class Scenario:
    description: str
    keys: tuple                 # of Key, sorted by t; two keys at the same t = an instant jump
    loudness_keys: tuple = ()   # of (t, loudness); empty = no music, loudness stays neutral 0.5
    onset_times: tuple = ()     # time (s) of every note attack
    noise: float | None = None  # emotion noise for this scenario; None = the source's default


ONSET_FADE = 0.3   # seconds for an onset pulse to fade from 1 to 0


def _onsets_every(start: float, end: float, step: float) -> tuple:
    """Note attacks at a fixed interval: start, start + step, ... (before end)."""
    n = int(round((end - start) / step))
    return tuple(round(start + i * step, 3) for i in range(n))


def _onsets_accelerating(start: float, end: float, first_step: float, last_step: float) -> tuple:
    """Note attacks whose interval shrinks smoothly from first_step to last_step."""
    times, t = [], start
    while t < end:
        times.append(round(t, 3))
        t += first_step + (t - start) / (end - start) * (last_step - first_step)
    return tuple(times)


SCENARIOS = {
    "stable": Scenario(
        "Serene for 60 s: mildly positive, calm. Visuals should stay calm but alive.",
        (Key(0, 0.4, -0.5), Key(60, 0.4, -0.5)),
    ),
    "gradual": Scenario(
        "Sad and calm -> joyful and intense, slowly over 60 s. Visuals should follow smoothly.",
        (Key(0, -0.6, -0.6), Key(60, 0.7, 0.7)),
    ),
    "sudden": Scenario(
        "Calm (0-20 s) -> abrupt tense outburst (20-40 s) -> calm again (40-60 s). "
        "Tests reaction speed versus stability.",
        (Key(0, 0.3, -0.6), Key(20, 0.3, -0.6),
         Key(20, -0.7, 0.8), Key(40, -0.7, 0.8),
         Key(40, 0.3, -0.6), Key(60, 0.3, -0.6)),
    ),
    "spike": Scenario(
        "Mildly positive and neutral, with two SHORT spikes of 1 s: arousal +0.8 at 15 s, "
        "valence -0.7 at 35 s. Tests whether B ignores isolated spikes (B test, case 2).",
        (Key(0, 0.2, 0.0), Key(15, 0.2, 0.0),
         Key(15, 0.2, 0.8), Key(16, 0.2, 0.8),
         Key(16, 0.2, 0.0), Key(35, 0.2, 0.0),
         Key(35, -0.7, 0.0), Key(36, -0.7, 0.0),
         Key(36, 0.2, 0.0), Key(60, 0.2, 0.0)),
    ),
    "spike_none": Scenario(
        "Same as 'spike' but WITHOUT the two spikes (paired control: same seed -> same noise).",
        (Key(0, 0.2, 0.0), Key(60, 0.2, 0.0)),
    ),
    "small_steps": Scenario(
        "MODERATE real changes held 10 s each (valence 0.25, arousal 0.3): V up at 10 s, A up at 20 s, "
        "V down at 30 s, A down at 40 s, both down at 50 s. Tests whether B still follows real changes "
        "close to its threshold (the hidden cost of a high threshold).",
        (Key(0, 0.0, 0.0), Key(10, 0.0, 0.0),
         Key(10, 0.25, 0.0), Key(20, 0.25, 0.0),
         Key(20, 0.25, 0.3), Key(30, 0.25, 0.3),
         Key(30, 0.0, 0.3), Key(40, 0.0, 0.3),
         Key(40, 0.0, 0.0), Key(50, 0.0, 0.0),
         Key(50, -0.25, -0.3), Key(60, -0.25, -0.3)),
    ),
    "buildup": Scenario(
        "Sad and calm (0-10 s), steady BUILD-UP to joyful and intense (10-25 s), hold (25-45 s), "
        "then a SLOW decline of arousal (45-60 s). Tests whether B follows sustained trends "
        "(B test, cases 1 and 3).",
        (Key(0, -0.5, -0.5), Key(10, -0.5, -0.5),
         Key(25, 0.7, 0.7), Key(45, 0.7, 0.7),
         Key(60, 0.7, 0.3)),
    ),
    "music": Scenario(
        "Emotion fixed at exactly 0; only the music moves. Quiet with an attack every 2 s (0-20 s), "
        "loud with an attack every 0.3 s (20-40 s), crescendo with accelerating attacks (40-60 s).",
        (Key(0, 0.0, 0.0), Key(60, 0.0, 0.0)),
        loudness_keys=((0, 0.20), (20, 0.20), (20, 0.85), (40, 0.85), (40, 0.20), (60, 0.90)),
        onset_times=(_onsets_every(1, 20, 2.0)
                     + _onsets_every(20, 40, 0.3)
                     + _onsets_accelerating(40, 60, 2.0, 0.3)),
        noise=0.0,
    ),
}


def _clip(x: float) -> float:
    return -1.0 if x < -1.0 else 1.0 if x > 1.0 else x


class ScenarioSource(PerformanceSource):

    def __init__(self, name: str, update_hz: float = 2.0, noise: float = 0.1, seed: int = 0):
        if name not in SCENARIOS:
            raise ValueError(f"Unknown scenario '{name}'. Choose from {list(SCENARIOS)}")
        self.name = name
        self.scenario = SCENARIOS[name]
        self.update_hz = update_hz
        self._times = [k.t for k in self.scenario.keys]
        # One fixed random error per update, drawn once: same seed -> same run.
        if self.scenario.noise is not None:
            noise = self.scenario.noise
        rng = random.Random(seed)
        n = int(self.duration * update_hz) + 2
        self._noise = [(rng.gauss(0.0, noise), rng.gauss(0.0, noise)) for _ in range(n)]

    @property
    def duration(self) -> float:
        return self.scenario.keys[-1].t

    def true_emotion(self, t: float) -> tuple:
        """The scripted emotion at time t, without update steps or noise."""
        keys = self.scenario.keys
        if t <= keys[0].t:
            return keys[0].valence, keys[0].arousal
        if t >= keys[-1].t:
            return keys[-1].valence, keys[-1].arousal
        i = bisect_right(self._times, t) - 1       # last key at or before t
        k0, k1 = keys[i], keys[i + 1]
        span = k1.t - k0.t
        w = 0.0 if span == 0 else (t - k0.t) / span
        return (k0.valence + w * (k1.valence - k0.valence),
                k0.arousal + w * (k1.arousal - k0.arousal))

    def loudness(self, t: float) -> float:
        """Scripted loudness at time t; 0.5 (neutral) when the scenario has no music."""
        keys = self.scenario.loudness_keys
        if not keys:
            return 0.5
        if t <= keys[0][0]:
            return keys[0][1]
        if t >= keys[-1][0]:
            return keys[-1][1]
        i = bisect_right([k[0] for k in keys], t) - 1
        (t0, l0), (t1, l1) = keys[i], keys[i + 1]
        w = 0.0 if t1 == t0 else (t - t0) / (t1 - t0)
        return l0 + w * (l1 - l0)

    def onset(self, t: float) -> float:
        """Onset envelope: 1 at a note attack, fading linearly to 0 in ONSET_FADE s."""
        times = self.scenario.onset_times
        i = bisect_right(times, t) - 1          # last attack at or before t
        if i < 0:
            return 0.0
        return max(0.0, 1.0 - (t - times[i]) / ONSET_FADE)

    def read(self, t: float) -> PerformanceFrame:
        n = min(int(math.floor(t * self.update_hz)), len(self._noise) - 1)
        v, a = self.true_emotion(n / self.update_hz)   # value of the last update
        nv, na = self._noise[max(n, 0)]
        return PerformanceFrame(t=t, valence=_clip(v + nv), arousal=_clip(a + na),
                                loudness=self.loudness(t), onset=self.onset(t))
