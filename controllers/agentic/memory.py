"""Episodic memory of the performance (step C-5).

C-4 has only working memory: the last move (for CONTRAST) and how long each direction has
been idle (the critic's balance term). When an emotion returns after another one, the
composition is whatever drifted in between. This adds episodic memory, used twice: RETURN
(recall) and IDENTITY (contrast).

sections   stretches with one emotion quadrant as B accepts it (signs where |value| >=
           margin; near 0 the quadrant is unknown and the section continues). Sections
           shorter than min_section s are B's false alarms and are not stored.
motif      the neutral creative layer (composition, never the temporary intensity) is
           sampled once per slow tick after `settle` s. At section end the motif is the
           look held longest: the sample with most neighbours within `eps` (max change of
           any control), averaged with them.
RETURN     planner side: a new section in a quadrant with an earlier motif brings the
           neutral layer back to it, like a leitmotif. Intensity is untouched. Skipped when
           already within return_min.
IDENTITY   critic side: DEVELOP and CONTRAST earn a bonus for moving away from the other
           emotions' motifs, so a new emotion gets its own look.
episodes   every adopted plan (time, goal, direction, quadrant, layers), for plots and for
           later reflection.

Not built: motif confidence (skip RETURN to a motif held for a small share of its section);
the share is reported as held / samples. Reflection on predicted vs observed outcome needs a
world model that can be wrong (C-neural); the hand-built one never changed a decision (E3 H4).
"""

from dataclasses import dataclass, field

import numpy as np


@dataclass(frozen=True)
class MemoryConfig:
    margin: float = 0.10        # |valence|, |arousal| below this: quadrant unknown (same as the sign rule)
    settle: float = 4.0         # s skipped at section start, while the change settles
    min_section: float = 10.0   # s; shorter sections (false alarms) are not stored
    eps: float = 0.02           # two compositions closer than this (any control) count as the same look
    return_min: float = 0.03    # no RETURN if the composition is already this close to the motif
    blank: bool = False         # ablation "reset": each new section restarts from a blank composition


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
        """Call once per slow tick with B's accepted emotion and the current neutral layer.
        True when a new section starts at this tick."""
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
        """Motif of the most recent earlier section in quadrant q, or None.
        The `blank` ablation always returns the blank composition."""
        if self.cfg.blank:
            return np.zeros(5)
        for s in reversed(self.sections):
            if s.quadrant == q:
                return s.motif
        return None

    def other_motifs(self, q) -> tuple:
        """Latest motif of every other quadrant: what IDENTITY keeps the current composition
        away from."""
        latest = {}
        for s in self.sections:
            if s.quadrant != q:
                latest[s.quadrant] = s.motif
        return tuple(latest.values())

    def remember(self, **episode) -> None:
        self.episodes.append(episode)
