"""The critic: is a predicted plan acceptable, and how good is it? (step C-4, piece 3)

The critic ignores a plan's intention and judges only its predicted consequences. Per
decision it gets three predictions of the next 5 s:
    baseline  all offsets at 0, i.e. B's own look
    hold      current offsets kept, i.e. do nothing new
    plan      the candidate
plan vs hold isolates what this plan changes; plan vs baseline is where the offsets have
taken the visuals in total. Comparing predictions from the same moment cancels everything
the plan does not cause: the smoother still settling, the music, the mapping.

Hard rules (one broken means rejected, with the reason):
  emotion  not for TRANSITION, which removes the visible offsets so the decoded emotion
           becomes B's again.
           own move: decoded emotion within radius_neutral of hold for HOLD, DEVELOP and
           CONTRAST (they keep the emotion), within radius_intensity for BUILD, RELEASE and
           RESOLVE (they may shift it slightly).
           total: within radius_intensity of baseline, so successive plans cannot drift.
           signs: kept wherever B's accepted value is clearly away from 0.
           Checked at every predicted step, since glides differ per control.
  limits   no control pushed outside [limit_low, limit_high] beyond where baseline already
           is. The 0.05 margin covers the music wobble the world model does not predict
           (0.03 to 0.06, check_world_model.py).
  speed    no offset faster than max_rate per second (smoothstep peak). Not for TRANSITION:
           it coincides with B's emotion change, which moves the controls far faster anyway
           (palette moves 0.45 within about a second).

Soft score, parts in [0, 1], for plans that passed:
  goal     realised goal. DEVELOP, CONTRAST: visible change (plan vs hold at the end, capped
           at desired_change). BUILD: decoded arousal gained (capped at desired_arousal).
           RELEASE "to_zero" (C-4, E3): share of the current offsets removed. RELEASE
           "arousal_down" (C-4.1): decoded arousal lost, mirror of BUILD. RESOLVE: share of
           the intensity layer removed. HOLD and TRANSITION are their own definition: 1.
  beat     1 if the plan starts on a trusted predicted beat.
  balance  favours the direction idle longest (idle / idle_ref, capped at 1).
  effort   size of the move (norm of end minus begin): small cost, mostly a tie breaker.
  reversal 1 if the plan turns back against the move still executing.
  identity C-5 with memory, DEVELOP and CONTRAST only: distance of the final neutral layer
           from the nearest motif of another emotion over identity_ref, capped at 1.
  score = w_goal*goal + w_beat*beat + w_balance*balance - w_effort*effort - w_reversal*reversal
          + w_identity*identity
All numbers are engineering starting values in CriticConfig.
"""

from dataclasses import dataclass, field

import numpy as np

from .decoder import CONTROLS, DECODER
from .planner import neutral_part

NEUTRAL_GOALS = ("HOLD", "DEVELOP", "CONTRAST", "RETURN")   # RETURN (C-5) moves only the neutral layer


@dataclass(frozen=True)
class CriticConfig:
    radius_neutral: float = 0.05       # max decoded-emotion change of a neutral move (V/A units)
    radius_intensity: float = 0.20     # max change of BUILD / RELEASE, and max total shift
    sign_margin: float = 0.10          # signs are checked only where |accepted| >= this
    limit_low: float = 0.05
    limit_high: float = 0.95
    max_rate: float = 0.10             # per second, any offset
    desired_change: float = 0.10       # visible change that counts as a full DEVELOP / CONTRAST
    desired_arousal: float = 0.15      # decoded arousal gain that counts as a full BUILD
    idle_ref: float = 20.0             # s idle after which a direction gets the full balance bonus
    w_goal: float = 1.0
    w_beat: float = 0.3
    w_balance: float = 0.5
    w_effort: float = 0.2
    w_reversal: float = 0.5
    w_identity: float = 0.0            # C-5: bonus for a composition unlike the other emotions' motifs
    identity_ref: float = 0.15         # distance from the nearest other motif that earns the full bonus


@dataclass(frozen=True)
class Context:
    """What the critic needs besides the predictions."""
    now: float
    accepted: tuple                    # B's accepted (v, a)
    next_beat: float | None = None     # trusted predicted beat time, or None
    idle: dict = field(default_factory=dict)   # direction -> seconds since it was last used
    current_plan: object = None        # the plan being executed now (for the reversal test)
    avoid: tuple = ()                  # C-5: motifs of the other emotions, from episodic memory
    beta: float = 0.0                  # F64: intensity direction of the agent (for neutral_part)


@dataclass(frozen=True)
class Verdict:
    ok: bool
    score: float
    reason: str
    parts: dict


def _shift(a, b) -> np.ndarray:
    """Distance between two decoded-emotion trajectories, step by step."""
    return np.hypot(a[:, 0] - b[:, 0], a[:, 1] - b[:, 1])


def _reject(reason: str) -> Verdict:
    return Verdict(False, float("-inf"), reason, {})


class Critic:

    def __init__(self, config: CriticConfig | None = None):
        self.cfg = config or CriticConfig()

    def judge(self, plan, pred, hold, baseline, ctx: Context) -> Verdict:
        """Accept or reject a candidate from its predicted consequences, then score it.

        Hard rules, the first broken one rejects with its reason:
          emotion  (not for TRANSITION) decoded emotion along the plan within radius_neutral of hold
                   for HOLD, DEVELOP, CONTRAST, RETURN, or radius_intensity for BUILD, RELEASE,
                   RESOLVE; within radius_intensity of baseline; B's clear signs kept.
          limits   no control pushed past [limit_low, limit_high] further than baseline already is.
          speed    (not for TRANSITION) no offset faster than max_rate per s.
        A valid plan is scored on goal realisation, starting on the trusted beat, balance (idle time
        of its direction), effort, reversal of the running move and, with memory, identity.

        Args:
            plan: the candidate.
            pred: world-model prediction with the plan.
            hold: prediction keeping the current offsets; isolates what this plan changes.
            baseline: prediction with zero offsets, B's own look; bounds the total drift.
            ctx: accepted emotion, trusted beat, idle times, running plan, other motifs, beta.

        Returns:
            Verdict(ok, score, reason, parts); a rejection has ok False and score -inf.
        """
        c = self.cfg

        # hard rules
        if plan.goal != "TRANSITION":
            radius = c.radius_neutral if plan.goal in NEUTRAL_GOALS else c.radius_intensity
            own = _shift(pred.decoded, hold.decoded).max()
            if own > radius + 1e-9:
                return _reject(f"emotion: own move {own:.3f} > {radius}")
            total = _shift(pred.decoded, baseline.decoded).max()
            if total > c.radius_intensity + 1e-9:
                return _reject(f"emotion: total shift {total:.3f} > {c.radius_intensity}")
            for k, b in enumerate(ctx.accepted):
                if abs(b) >= c.sign_margin and (pred.decoded[:, k] * b <= 0).any():
                    return _reject(f"emotion: {'valence' if k == 0 else 'arousal'} changes sign")
        over = (np.maximum(pred.controls - c.limit_high, 0) - np.maximum(baseline.controls - c.limit_high, 0)
                + np.maximum(c.limit_low - pred.controls, 0) - np.maximum(c.limit_low - baseline.controls, 0))
        if over.max() > 1e-9:
            j = int(np.unravel_index(over.argmax(), over.shape)[1])
            return _reject(f"limits: {CONTROLS[j]} pushed past {c.limit_low}-{c.limit_high}")
        if plan.goal != "TRANSITION":
            offsets = np.array([plan.offsets_at(ctx.now)] + [plan.offsets_at(t) for t in pred.times])
            rate = float(np.abs(np.diff(offsets, axis=0)).max() / pred.step)
            if rate > c.max_rate + 1e-9:
                return _reject(f"speed: {rate:.3f}/s > {c.max_rate}/s")

        # soft score
        begin, end = np.asarray(plan.begin), np.asarray(plan.end)
        if plan.goal in ("DEVELOP", "CONTRAST"):
            goal = min(1.0, float(np.linalg.norm(pred.controls[-1] - hold.controls[-1])) / c.desired_change)
        elif plan.goal == "BUILD":
            gain = float(pred.decoded[-1, 1] - hold.decoded[-1, 1])
            goal = max(0.0, min(1.0, gain / c.desired_arousal))
        elif plan.goal == "RELEASE" and plan.direction == "arousal_down":   # C-4.1: mirror of BUILD
            loss = float(hold.decoded[-1, 1] - pred.decoded[-1, 1])
            goal = max(0.0, min(1.0, loss / c.desired_arousal))
        elif plan.goal == "RELEASE":                                          # C-4 (E3): "to_zero"
            size = float(np.linalg.norm(begin))
            goal = 1.0 if size < 1e-9 else max(0.0, 1.0 - float(np.linalg.norm(end)) / size)
        elif plan.goal == "RESOLVE":
            size = float(np.hypot(*(DECODER @ begin)))
            goal = 1.0 if size < 1e-9 else max(0.0, 1.0 - float(np.hypot(*(DECODER @ end))) / size)
        else:                                                   # HOLD, TRANSITION
            goal = 1.0
        beat = 1.0 if ctx.next_beat is not None and abs(plan.start - ctx.next_beat) < 1e-6 else 0.0
        balance = min(1.0, ctx.idle.get(plan.direction, c.idle_ref) / c.idle_ref)
        effort = float(np.linalg.norm(end - begin))
        reversal = 0.0
        cur = ctx.current_plan
        if cur is not None and ctx.now < cur.start + cur.duration:
            remaining = np.asarray(cur.end) - cur.offsets_at(ctx.now)
            if float(remaining @ (end - begin)) < -1e-12:
                reversal = 1.0
        identity = 0.0
        if c.w_identity and ctx.avoid and plan.goal in ("DEVELOP", "CONTRAST"):
            n = neutral_part(end, ctx.beta)
            identity = min(1.0, min(float(np.linalg.norm(n - m)) for m in ctx.avoid) / c.identity_ref)
        parts = {"goal": goal, "beat": beat, "balance": balance, "effort": effort, "reversal": reversal,
                 "identity": identity}
        score = (c.w_goal * goal + c.w_beat * beat + c.w_balance * balance
                 - c.w_effort * effort - c.w_reversal * reversal + c.w_identity * identity)
        return Verdict(True, score, "ok", parts)


class RandomChoiceCritic:
    """Ablation "no critic": every plan passes with a seeded random score, so the agent picks a
    random candidate. Shows what judging adds over choosing blindly among the same candidates."""

    def __init__(self, seed: int = 0):
        import random
        self._rng = random.Random(seed)

    def judge(self, plan, pred, hold, baseline, ctx) -> Verdict:
        return Verdict(True, self._rng.random(), "no critic", {})