"""Episodic memory of the performance (step C-5).

C-4 only has WORKING memory: the last move (for CONTRAST) and how long each direction has been idle
(the critic's balance term). It forgets everything else, so when an emotion comes back after a
different one, the composition is whatever the drift in between produced. C-5 adds an EPISODIC
memory of the whole performance, used in two ways: RETURN (recall) and IDENTITY (contrast).

SECTIONS. A section is a stretch of the performance with one emotion QUADRANT, as B accepts it
(signs of valence and arousal, only where |value| >= margin; near 0 the quadrant is unknown and
the current section simply continues). A new quadrant starts a new section. B's short false alarms
can create tiny sections: a section shorter than `min_section` s is not stored.

MOTIF. While a section runs, the memory samples the NEUTRAL CREATIVE layer (the composition, never
the temporary intensity) once per slow tick, after the first `settle` s. When the section ends, its
motif is the composition that was on screen the longest: the sample with the most other samples
within `eps` (largest change of any control), averaged over that cluster. It is what that emotion
LOOKED like, in the agent's own composition, most of the time.

RETURN (used by the planner). When a new section starts in a quadrant that already has a motif from
an EARLIER section, the agent brings its neutral layer back to that motif (a leitmotif: the emotion
returns, and so does its look). The intensity layer is not touched. Skipped when the composition is
already within `return_min` of the motif.

IDENTITY (used by the critic). While the agent composes in one emotion, DEVELOP / CONTRAST plans get
a bonus when their composition is far from the motifs of the OTHER emotions: a new emotion gets its
own look instead of inheriting the previous one's.

Not built (yet): motif confidence (do not RETURN to a weak motif, e.g. one on screen for only a
small share of its section) - first robustness improvement if E4 shows bad recalls; the share is
reported (`held` / samples). Reflection (predicted vs observed outcome) - needs a world model that can
be wrong (C-neural); the hand-built one never changed a decision (E3 H4).

EPISODES. Every adopted plan is also stored (time, goal, direction, quadrant, layers it aims at): the
record for later uses (reflection on predicted vs observed, repetition) and for the thesis plots.
"""

from dataclasses import dataclass, field

import numpy as np


@dataclass(frozen=True)
class MemoryConfig:
    margin: float = 0.10        # |valence|, |arousal| below this: quadrant unknown (same as the sign rule)
    settle: float = 4.0         # s at the start of a section not sampled (the change is still settling)
    min_section: float = 10.0   # s; shorter sections (false alarms) are not stored
    eps: float = 0.02           # two compositions closer than this (any control) count as the same look
    return_min: float = 0.03    # no RETURN if the composition is already this close to the motif
    blank: bool = False         # ABLATION "reset": every new section returns to a blank composition (0)


def quadrant(v: float, a: float, margin: float):
    """(+-1, +-1) from B's accepted emotion, or None near 0."""
    if abs(v) < margin or abs(a) < margin:
        return None
    return (1 if v > 0 else -1, 1 if a > 0 else -1)


def most_held(samples, eps: float):
    """The composition seen the longest: the sample with the most neighbours within eps, averaged
    with them. Samples are 1 s apart, so neighbours = seconds on screen."""
    x = np.asarray(samples, dtype=float)
    close = np.abs(x[:, None, :] - x[None, :, :]).max(-1) <= eps
    best = int(close.sum(1).argmax())
    return x[close[best]].mean(0), int(close[best].sum())


@dataclass
class Section:
    quadrant: tuple
    start: float
    end: float
    samples: list = field(default_factory=list)
    motif: np.ndarray | None = None
    held: int = 0               # seconds the motif was on screen


class EpisodicMemory:
    def __init__(self, config: MemoryConfig | None = None):
        self.cfg = config or MemoryConfig()
        self.sections = []      # finished sections that were long enough (with their motif)
        self.current = None     # the section running now
        self.episodes = []      # every adopted plan (dicts)

    def observe(self, now: float, v: float, a: float, neutral) -> bool:
        """Called at every slow tick with B's accepted emotion and the current neutral layer.
        Returns True when a NEW section starts at this tick."""
        q = quadrant(v, a, self.cfg.margin)
        if q is None:
            if self.current is not None:
                self.current.end = now
            return False
        if self.current is None or q != self.current.quadrant:
            self._close(now)
            self.current = Section(q, now, now)
            return True
        self.current.end = now
        if now - self.current.start >= self.cfg.settle:
            self.current.samples.append(np.asarray(neutral, dtype=float))
        return False

    def _close(self, now: float) -> None:
        s = self.current
        if s is None:
            return
        s.end = now
        if s.end - s.start >= self.cfg.min_section and s.samples:
            s.motif, s.held = most_held(s.samples, self.cfg.eps)
            self.sections.append(s)

    def motif_for(self, q):
        """The motif of the most recent EARLIER section in quadrant q, or None.
        (ABLATION blank: always the blank composition, remembered or not.)"""
        if self.cfg.blank:
            return np.zeros(5)
        for s in reversed(self.sections):
            if s.quadrant == q:
                return s.motif
        return None

    def other_motifs(self, q) -> tuple:
        """The motif of every OTHER emotion (latest section of each other quadrant): what IDENTITY
        keeps the current emotion's composition away from."""
        latest = {}
        for s in self.sections:
            if s.quadrant != q:
                latest[s.quadrant] = s.motif
        return tuple(latest.values())

    def remember(self, **episode) -> None:
        self.episodes.append(episode)
