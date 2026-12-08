"""Goal manager and planner: WHAT to aim for, and the alternative ways to do it.  (C-4, piece 4)

GOAL MANAGER (rules on the observed state, checked every slow tick, in this order):
  TRANSITION  B STARTED accepting a change since the last tick (or the change waits for its
              beat). Only the start counts: if B then tracks for long, the agent plans again
              after `settle` s instead of freezing.
  HOLD        less than `settle` s since the last change: let the new emotion be seen as it is
  BUILD       music energy rising: loudness slope over the last `trend_window` s > trend_threshold
  RELEASE     music energy falling: slope < -trend_threshold
  DEVELOP / CONTRAST   otherwise (stable emotion, stable music); they alternate: after a
              DEVELOP the next move is a CONTRAST of it, and vice versa
  trend_threshold 0.045 / s = the 80th percentile of |slope| on TRAINING songs, so BUILD and
  RELEASE are used only in the ~20% clearest moments (measured, ENGINEERING choice).

PLANNER (candidates for one goal; the critic chooses among them):
  TRANSITION  remove the part of the offsets that the decoder can see (the BUILD / RELEASE part),
              keep the emotion-neutral part (the composition): neutral offsets do not change the
              decoded emotion, so the new emotion is read correctly anyway, and a false alarm of B
              does not wipe the agent's development. In `transition_time` s, on the beat if trusted.
  HOLD        keep the current offsets
  DEVELOP     every emotion-neutral direction x both signs x `amplitudes`
  CONTRAST    undo the last move (x1) or mirror it to the other side (x2)
  BUILD       decoded arousal + each of `build_steps` (PURE_AROUSAL * k)
  RELEASE     remove half, or all, of the current offsets
  Moves take `move_time` s and start now or on the next trusted beat (if within beat_wait_max),
  so the critic can also prefer the musical timing. Candidates that would put any offset
  beyond `max_offset` are not even proposed (how far C may move away from B's look).

TWO LAYERS (C-4.1, after E3: thesis_findings F51-F52). The offsets are the sum of two layers
with different artistic meanings:
  NEUTRAL CREATIVE layer   o - M (D o)   composition: DEVELOP / CONTRAST. Emotion-neutral
                           (D of it is exactly 0), so it may stay for a while.
  TEMPORARY INTENSITY layer   M (D o)    musical energy: BUILD pushes it up (music rising),
                           RELEASE pushes it down (music falling), both along the pure arousal
                           direction. The only part the decoder can see -> it costs readability,
                           so it must disappear when its musical cause disappears.
  The split needs no bookkeeping: the decoder separates the two layers exactly, whatever plans
  produced the offsets (neutral moves lie in the null space of D, BUILD along the columns of M).
  With `layered` on:
  BUILD       intensity layer + each of `build_steps` (unchanged)
  RELEASE     the MIRROR of BUILD: intensity layer - each of `build_steps` (temporarily calmer);
              the neutral layer is NOT touched (in E3, RELEASE removed a share of ALL offsets,
              composition included)
  RESOLVE     the music is neither rising nor falling, but an intensity layer is still there
              (decoded size > resolve_min, either sign): bring ONLY the intensity layer back to 0
              in `move_time` s (on the beat if trusted) = "the energy trend ended, return the
              temporary push to neutral". The neutral layer stays as it is.
  So: DEVELOP / CONTRAST = "what composition am I building?"; BUILD / RELEASE = "what is the
  music's energy doing now?"; RESOLVE = "that trend ended".
  `layered` off = C-4 exactly as evaluated in E3 (intensity stayed until a RELEASE, and RELEASE
  removed half or all of the offsets).

RETURN (C-5, with episodic memory, memory.py): when an emotion comes back and memory holds the motif
of its earlier section, the first move after HOLD brings the NEUTRAL layer back to that motif (the
intensity layer is kept), slowed down so that no offset moves faster than `return_rate` per s.
"""

from dataclasses import dataclass

from functools import lru_cache

import numpy as np

from .decoder import DECODER, M, NEUTRAL, PURE_AROUSAL, PURE_VALENCE
from .plan import Plan


@dataclass(frozen=True)
class PlannerConfig:
    settle: float = 4.0                # s of HOLD after an accepted change
    trend_window: float = 4.0          # s of loudness used for the trend
    trend_threshold: float = 0.045     # loudness units per s (80th pct of |slope|, training songs)
    move_time: float = 4.0             # s a move takes
    transition_time: float = 1.5       # s to remove the visible (non-neutral) part of the offsets
    dwell: float = 3.0                 # s a finished move is held before the next one
    amplitudes: tuple = (0.06, 0.12)   # DEVELOP sizes (largest single-control change)
    build_steps: tuple = (0.08, 0.15)  # BUILD: decoded arousal gain (layered: also RELEASE, as a loss)
    max_offset: float = 0.20           # no offset beyond this, on any control
    commit_margin: float = 0.15        # a new plan must beat the current one by this to replace it
    layered: bool = False              # C-4.1: intensity is a temporary layer, removed by RESOLVE
    resolve_min: float = 0.02          # decoded size of the intensity layer below which it counts as gone
    return_rate: float = 0.09          # C-5: RETURN slows down so no offset moves faster than this per s
    intensity_beta: float = 0.0        # F64: BUILD / RELEASE along PURE_AROUSAL + beta * texture_motion (0 = as frozen)


def choose_goal(cfg: PlannerConfig, now, changing, last_change, trend, last_move_goal,
                intensity: float = 0.0, returning: bool = False) -> str:
    """intensity = decoded size of the current intensity layer (only used when cfg.layered).
    returning = the emotion came back and memory holds its motif (C-5): RETURN first."""
    if changing:
        return "TRANSITION"
    if now - last_change < cfg.settle:
        return "HOLD"
    if returning:
        return "RETURN"                               # first give the emotion its look back
    if trend > cfg.trend_threshold:
        return "BUILD"
    if trend < -cfg.trend_threshold:
        return "RELEASE"
    if cfg.layered and intensity > cfg.resolve_min:
        return "RESOLVE"                              # the musical cause is gone: intensity too
    return "CONTRAST" if last_move_goal == "DEVELOP" else "DEVELOP"


def intensity_direction(beta: float = 0.0) -> np.ndarray:
    """F64: the direction BUILD / RELEASE move along, per unit of decoded arousal: A's arousal recipe
    plus beta x the neutral texture_motion direction. D of texture_motion is 0, so the decoded change
    is the same for every beta; only how it shows on screen changes (beta 0 = C-4.1 as frozen)."""
    return PURE_AROUSAL + beta * NEUTRAL["texture_motion"]


@lru_cache(maxsize=None)
def layer_basis(beta: float = 0.0) -> np.ndarray:
    """F64: the two directions of the intensity layer, [pure valence, intensity direction] (5 x 2).
    D of it is the identity, so B (D o) is what the decoder sees, carried along THESE directions.
    beta 0 gives M exactly."""
    b = np.column_stack((PURE_VALENCE, intensity_direction(beta)))
    b.flags.writeable = False
    return b


def intensity_part(offsets, beta: float = 0.0) -> np.ndarray:
    """TEMPORARY INTENSITY layer: the part of the offsets the decoder can see, B (D o) (B = M at beta 0)."""
    o = np.asarray(offsets, dtype=float)
    return layer_basis(beta) @ (DECODER @ o)


def neutral_part(offsets, beta: float = 0.0) -> np.ndarray:
    """NEUTRAL CREATIVE layer: the offsets minus the intensity layer, o - B (D o).
    D of the result is exactly 0."""
    o = np.asarray(offsets, dtype=float)
    return o - intensity_part(o, beta)


def intensity_size(offsets) -> float:
    """How much emotion the intensity layer shows: |D o| in valence / arousal units."""
    v, a = DECODER @ np.asarray(offsets, dtype=float)
    return float(np.hypot(v, a))


def candidates(cfg: PlannerConfig, goal, now, offsets, starts, last_move, motif=None):
    """All plans proposed for `goal`. offsets = current offsets (array of 5); starts = possible
    start times (now, and the next trusted beat if soon); last_move = (direction, change) or None;
    motif = the remembered composition for RETURN (C-5)."""
    o = np.asarray(offsets, dtype=float)
    beta = cfg.intensity_beta
    w = intensity_direction(beta)
    out = []

    def add(goal_, direction, end, duration, reason):
        end = np.asarray(end, dtype=float)
        if np.abs(end).max() > cfg.max_offset + 1e-9:
            return
        for s in starts:
            out.append(Plan(goal_, direction, s, duration, tuple(o.tolist()), tuple(end.tolist()), reason))

    if goal == "TRANSITION":
        add("TRANSITION", "keep_neutral", neutral_part(o, beta), cfg.transition_time, "emotion is changing")
    elif goal == "HOLD":
        out.append(Plan("HOLD", "none", now, 0.0, tuple(o.tolist()), tuple(o.tolist()), "let the emotion settle"))
    elif goal == "BUILD":
        for k in cfg.build_steps:
            add("BUILD", "pure_arousal", o + k * w, cfg.move_time, f"music rising, arousal +{k}")
    elif goal == "RETURN" and motif is not None:     # C-5: neutral layer back to the motif
        end = np.asarray(motif, dtype=float) + intensity_part(o, beta)
        step = float(np.abs(end - o).max())
        add("RETURN", "motif", end, max(cfg.move_time, 1.5 * step / cfg.return_rate),
            "the emotion came back: its remembered look too")
    elif goal == "RESOLVE":
        add("RESOLVE", "to_neutral", neutral_part(o, beta), cfg.move_time,
            "energy trend ended: intensity layer back to 0, neutral layer kept")
    elif goal == "RELEASE" and cfg.layered:          # C-4.1: mirror of BUILD, neutral layer untouched
        for k in cfg.build_steps:
            add("RELEASE", "arousal_down", o - k * w, cfg.move_time, f"music falling, arousal -{k}")
    elif goal == "RELEASE":                           # C-4 (E3): remove half or all of the offsets
        for f in (0.5, 1.0):
            add("RELEASE", "to_zero", o * (1 - f), cfg.move_time, f"music falling, remove {f:.0%} of offsets")
    else:
        if goal == "CONTRAST" and last_move is not None:
            direction, change = last_move
            for f in (1.0, 2.0):
                add("CONTRAST", direction, o - f * np.asarray(change), cfg.move_time,
                    "undo the last move" if f == 1.0 else "mirror the last move")
        if not out:                                   # DEVELOP (or CONTRAST with nothing to contrast)
            for name, x in NEUTRAL.items():
                for sign in (1, -1):
                    for amp in cfg.amplitudes:
                        add("DEVELOP", name, o + sign * amp * x, cfg.move_time,
                            f"develop {name} {'+' if sign > 0 else '-'}{amp}")
    return out