"""Goal manager and planner: what to aim for, and the alternative ways to do it. (C-4, piece 4)

Goal manager, rules checked every slow tick in this order:
  TRANSITION  B started accepting a change since the last tick, or the change waits for its
              beat. Only the start counts, so a long B track replans after `settle` s instead
              of freezing the agent.
  HOLD        less than `settle` s since the last change: let the new emotion be seen as is.
  BUILD       loudness slope over `trend_window` s above trend_threshold.
  RELEASE     slope below minus trend_threshold.
  DEVELOP, CONTRAST  otherwise; they alternate, each contrasting the previous move.
  trend_threshold 0.045 / s is the 80th percentile of |slope| on training songs, so BUILD and
  RELEASE fire only in the clearest 20% of moments.

Planner, candidates per goal; the critic picks:
  TRANSITION  remove the decodable part of the offsets (BUILD and RELEASE) and keep the
              emotion-neutral composition. Neutral offsets do not move the decoded emotion,
              so the new emotion still reads correctly and a false alarm of B does not wipe
              the development. Takes `transition_time` s, on the beat if trusted.
  HOLD        keep the current offsets.
  DEVELOP     every neutral direction x both signs x `amplitudes`.
  CONTRAST    undo the last move (x1) or mirror it (x2).
  BUILD       decoded arousal + each of `build_steps` along PURE_AROUSAL.
  RELEASE     remove half or all of the current offsets.
  Moves take `move_time` s and start now or on the next trusted beat within beat_wait_max, so
  the critic can prefer musical timing. Candidates beyond `max_offset` (how far C may leave
  B's look) are never proposed.

Two layers (C-4.1, after E3, F51 and F52). Offsets o are the sum of two layers with different
artistic roles:
  neutral creative     o - M (D o)   composition from DEVELOP and CONTRAST. D of it is exactly
                                     0, so it may persist.
  temporary intensity  M (D o)       musical energy: BUILD up, RELEASE down, both along pure
                                     arousal. The only decodable part, so it costs readability
                                     and must vanish with its musical cause.
  No bookkeeping is needed: the decoder separates the layers exactly whatever produced the
  offsets (neutral moves lie in the null space of D, BUILD along the columns of M).
  With `layered` on:
  BUILD       intensity layer + each of `build_steps` (unchanged).
  RELEASE     mirror of BUILD, intensity layer minus each step; the neutral layer is untouched
              (in E3 RELEASE removed a share of all offsets, composition included).
  RESOLVE     music neither rising nor falling but intensity left (decoded size above
              resolve_min, either sign): only the intensity layer returns to 0 in `move_time` s,
              on the beat if trusted.
  DEVELOP and CONTRAST answer what composition is being built; BUILD and RELEASE what the
  music's energy is doing; RESOLVE that the trend ended. `layered` off is C-4 exactly as
  evaluated in E3.

RETURN (C-5, memory.py): when an emotion comes back with a remembered motif, the first move
after HOLD brings the neutral layer back to it, intensity kept, slowed so no offset moves
faster than `return_rate` per s.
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
    transition_time: float = 1.5       # s to remove the decodable part of the offsets
    dwell: float = 3.0                 # s a finished move is held before the next one
    amplitudes: tuple = (0.06, 0.12)   # DEVELOP sizes (largest single-control change)
    build_steps: tuple = (0.08, 0.15)  # decoded arousal gain; layered: also the RELEASE loss
    max_offset: float = 0.20           # no offset beyond this, on any control
    commit_margin: float = 0.15        # a new plan must beat the current one by this to replace it
    layered: bool = False              # C-4.1: intensity is a temporary layer, removed by RESOLVE
    resolve_min: float = 0.02          # decoded intensity below this counts as gone
    return_rate: float = 0.09          # C-5: RETURN speed cap, per s
    intensity_beta: float = 0.0        # F64: BUILD and RELEASE along PURE_AROUSAL + beta * texture_motion; 0 = as frozen


def choose_goal(cfg: PlannerConfig, now, changing, last_change, trend, last_move_goal,
                intensity: float = 0.0, returning: bool = False) -> str:
    """Goal of this slow tick, by fixed priority.

    TRANSITION while a change starts or waits for its beat, HOLD for `settle` s after it, RETURN
    when a remembered motif is armed, BUILD or RELEASE when the loudness trend passes
    +-trend_threshold, RESOLVE (layered agent only) while intensity is left with no trend,
    otherwise DEVELOP and CONTRAST alternating.

    Args:
        changing: a change started since the last tick or waits for its beat.
        last_change: start time of the last accepted change, s.
        trend: loudness slope per s over trend_window.
        last_move_goal: goal of the last creative move, for the alternation.
        intensity: decoded size of the intensity layer; used only when cfg.layered.
        returning: memory holds the motif of a returning emotion (C-5).

    Returns:
        The goal name.
    """
    if changing:
        return "TRANSITION"
    if now - last_change < cfg.settle:
        return "HOLD"
    if returning:
        return "RETURN"                               # give the emotion its look back first
    if trend > cfg.trend_threshold:
        return "BUILD"
    if trend < -cfg.trend_threshold:
        return "RELEASE"
    if cfg.layered and intensity > cfg.resolve_min:
        return "RESOLVE"                              # the musical cause is gone, so the intensity goes too
    return "CONTRAST" if last_move_goal == "DEVELOP" else "DEVELOP"


def intensity_direction(beta: float = 0.0) -> np.ndarray:
    """F64: direction BUILD and RELEASE move along, per unit of decoded arousal: A's arousal recipe
    plus beta x the neutral texture_motion direction. D of texture_motion is 0, so the decoded
    change is the same for every beta and only its look changes (beta 0 = C-4.1 as frozen)."""
    return PURE_AROUSAL + beta * NEUTRAL["texture_motion"]


@lru_cache(maxsize=None)
def layer_basis(beta: float = 0.0) -> np.ndarray:
    """F64: the two intensity directions, [pure valence, intensity direction] (5 x 2).
    D of it is the identity, so B (D o) carries what the decoder sees along these directions;
    beta 0 gives M exactly."""
    b = np.column_stack((PURE_VALENCE, intensity_direction(beta)))
    b.flags.writeable = False
    return b


def intensity_part(offsets, beta: float = 0.0) -> np.ndarray:
    """Temporary intensity layer: the decodable part of the offsets, B (D o) (B = M at beta 0)."""
    o = np.asarray(offsets, dtype=float)
    return layer_basis(beta) @ (DECODER @ o)


def neutral_part(offsets, beta: float = 0.0) -> np.ndarray:
    """Neutral creative layer, o - B (D o); D of the result is exactly 0."""
    o = np.asarray(offsets, dtype=float)
    return o - intensity_part(o, beta)


def intensity_size(offsets) -> float:
    """Emotion shown by the intensity layer: |D o| in valence/arousal units."""
    v, a = DECODER @ np.asarray(offsets, dtype=float)
    return float(np.hypot(v, a))


def candidates(cfg: PlannerConfig, goal, now, offsets, starts, last_move, motif=None):
    """All plans proposed for `goal`, each repeated for every allowed start time.

    Every plan moves the offsets from their current value to an end point; ends beyond max_offset
    on any control are dropped.
        TRANSITION  keep only the neutral layer, in transition_time s
        HOLD        keep the offsets, start now
        BUILD       plus each build_step along the intensity direction
        RETURN      neutral layer to the motif, intensity kept, slowed to return_rate
        RESOLVE     intensity layer to 0, neutral layer kept
        RELEASE     layered: minus each build_step; C-4: remove half or all of the offsets
        CONTRAST    undo (x1) or mirror (x2) the last creative move
        DEVELOP     every neutral direction, both signs, every amplitude; also the CONTRAST
                    fallback when there is no move to contrast

    Args:
        offsets: current offsets of the five controls.
        starts: allowed start times: now, plus the next trusted beat if it comes soon.
        last_move: (direction, change vector) of the last creative move, or None.
        motif: remembered neutral composition for RETURN (C-5).

    Returns:
        List of Plan, possibly empty.
    """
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