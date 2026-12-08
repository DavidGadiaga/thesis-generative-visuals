"""Emotion decoder: which (valence, arousal) do the visuals express?  (step C-4, piece 1)

A's mapping turns emotion + music into controls. For the five emotion-driven controls it is
linear (as long as nothing is clipped at 0 or 1, which never happens in practice, F43):

    controls = BASE + M @ (v, a) + MUSIC @ (loudness - 0.5, onset)

    M (5 x 2)      valence  arousal
    palette          0.45     0
    deformation     -0.30     0.15
    speed            0        0.30
    density          0        0.15
    turbulence       0        0.10

The numbers are NOT typed here: they are MEASURED from ReactiveController itself (`probe`),
so the decoder always matches A's real formulas, even if the mapping is recalibrated later.

decode     inverts the mapping by least squares: 5 equations, 2 unknowns -> the (v, a) that best
           explains what is on screen, given the music (which the system knows).
NEUTRAL    5 controls but only 2 emotion numbers -> a 3-dimensional space of control changes
           that leave the decoded emotion EXACTLY unchanged (the null space of M transposed).
           We do not guess its directions: for a chosen set of controls, `neutral_direction`
           SOLVES for the exact ratios. Readable names are given afterwards.
PURE       the control change that moves the decoded valence (or arousal) by exactly 1 and the
           other by 0 = what the mapping itself does (a column of M): used for BUILD / RELEASE.
readable   the critic's emotion rule: the decoded emotion must keep B's signs (for every
           dimension clearly away from 0) AND stay within `radius` of B's accepted emotion.
"""

import numpy as np

from core import PerformanceFrame, VisualAction
from controllers.reactive import ReactiveController

CONTROLS = ("palette", "deformation", "speed", "density", "turbulence")   # feedback is fixed


def _controls(v, a, loudness, onset) -> np.ndarray:
    act = ReactiveController().act(PerformanceFrame(t=0.0, valence=v, arousal=a,
                                                    loudness=loudness, onset=onset), VisualAction())
    return np.array([getattr(act, c) for c in CONTROLS])


def probe():
    """Measure BASE, M (emotion columns) and MUSIC (loudness, onset columns) from A's mapping.
    Small probe steps, so nothing is clipped."""
    base = _controls(0.0, 0.0, 0.5, 0.0)
    m = np.column_stack([(_controls(0.5, 0.0, 0.5, 0.0) - base) / 0.5,
                         (_controls(0.0, 0.5, 0.5, 0.0) - base) / 0.5])
    music = np.column_stack([(_controls(0.0, 0.0, 0.75, 0.0) - base) / 0.25,
                             (_controls(0.0, 0.0, 0.5, 0.5) - base) / 0.5])
    return base, m, music


BASE, M, MUSIC = probe()
DECODER = np.linalg.pinv(M)              # (2 x 5) least-squares inverse: (M^T M)^-1 M^T

# PURE directions = the columns of M: the change the mapping itself makes when only valence
# (or only arousal) rises by 1. Decoded, they give exactly (1, 0) and (0, 1), and they are the
# SMALLEST control changes that do so (they lie in the space the decoder reads).
PURE_VALENCE, PURE_AROUSAL = M[:, 0].copy(), M[:, 1].copy()


def decode(controls, loudness: float, onset: float):
    """(valence, arousal) expressed by the five controls, given the current music."""
    c = np.array([controls[name] for name in CONTROLS]) if isinstance(controls, dict) else np.asarray(controls)
    residual = c - BASE - MUSIC @ np.array([loudness - 0.5, onset])
    v, a = DECODER @ residual
    return float(v), float(a)


def decode_action(action: VisualAction, loudness: float, onset: float):
    return decode([getattr(action, c) for c in CONTROLS], loudness, onset)


def neutral_direction(support):
    """The control change, using ONLY the controls in `support`, that leaves the decoded
    emotion exactly unchanged. Solved, not guessed: x is in the null space of M^T restricted
    to those controls. Scaled so the largest change is 1, first listed control positive."""
    idx = [CONTROLS.index(c) for c in support]
    sub = M[idx, :].T                                   # 2 x k: how each control moves (v, a)
    _, s, vt = np.linalg.svd(sub)
    rank = int((s > 1e-12).sum())
    if len(idx) - rank != 1:
        raise ValueError(f"{support}: {len(idx) - rank} neutral directions, expected exactly 1")
    x = np.zeros(len(CONTROLS))
    x[idx] = vt[-1]
    x /= np.abs(x).max()
    if x[idx[0]] < 0:
        x = -x
    return x


# readable names, given AFTER the maths found the ratios
NEUTRAL = {
    "motion_trade":   neutral_direction(("speed", "density")),                  # faster but sparser
    "texture_motion": neutral_direction(("turbulence", "speed")),               # rougher but slower
    "colour_form":    neutral_direction(("palette", "deformation", "density")),  # colour vs form balance
}


def readable(decoded, accepted, radius: float, sign_margin: float = 0.1) -> bool:
    """The critic's emotion rule. For each dimension where B's accepted value is clearly away
    from 0 (|x| >= sign_margin) the decoded value must have the same sign; and the decoded
    emotion must stay within `radius` of the accepted one (Euclidean distance in V/A)."""
    for d, b in zip(decoded, accepted):
        if abs(b) >= sign_margin and d * b <= 0:
            return False
    return float(np.hypot(decoded[0] - accepted[0], decoded[1] - accepted[1])) <= radius