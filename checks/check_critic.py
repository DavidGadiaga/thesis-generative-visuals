"""Check the critic (step C-4, piece 3).

    python -m checks.check_critic

Hand-made situations, so you can see every rule at work (no EMOPIA needed, instant):
1. HARD RULES: plans that must pass and plans that must be rejected, each with its reason.
2. SCORING: all DEVELOP candidates at one moment, ranked - and how the ranking changes when
   one direction has been used a moment ago (balance) or when a trusted beat is known (beat).
"""

import numpy as np

from controllers.agentic.critic import Context, Critic
from controllers.agentic.decoder import CONTROLS, NEUTRAL, PURE_AROUSAL, PURE_VALENCE
from controllers.agentic.plan import ZERO, Plan
from controllers.agentic.world_model import WorldModel
from core import VisualAction

EMOTION = (0.5, -0.5)          # serene: positive valence, low arousal (EMOPIA Q4)
QUIET, LOUD = (0.5, 0.2), (1.0, 0.2)   # (mean loudness, mean onset)


def settled(wm, music, offsets=ZERO):
    """The look after a long time at EMOTION with this music and these offsets."""
    p = Plan("HOLD", "none", 0.0, 0.0, offsets, offsets)
    end = wm.predict(0.0, VisualAction(), EMOTION, music, p).controls[-1]
    end = wm.predict(0.0, VisualAction(**{**VisualAction().as_dict(), **dict(zip(CONTROLS, end.tolist()))}),
                     EMOTION, music, p).controls[-1]
    return VisualAction(**{**VisualAction().as_dict(), **dict(zip(CONTROLS, end.tolist()))})


def judge(critic, wm, plan, music, offsets=ZERO, ctx=None):
    current = settled(wm, music, offsets)
    hold_plan = Plan("HOLD", "none", 0.0, 0.0, offsets, offsets)
    baseline = wm.predict(0.0, current, EMOTION, music)
    hold = wm.predict(0.0, current, EMOTION, music, hold_plan)
    pred = wm.predict(0.0, current, EMOTION, music, plan)
    return critic.judge(plan, pred, hold, baseline, ctx or Context(now=0.0, accepted=EMOTION))


def main():
    wm, critic = WorldModel(), Critic()
    v = lambda x: tuple(float(y) for y in x)

    print("1. HARD RULES   (emotion (+0.5, -0.5) = serene)")
    build15 = v(0.15 * PURE_AROUSAL)          # PURE_AROUSAL * k moves the decoded arousal by exactly k
    build30 = v(0.30 * PURE_AROUSAL)
    cases = [
        ("DEVELOP motion_trade 0.12 in 4 s", Plan("DEVELOP", "motion_trade", 0, 4, ZERO, v(0.12 * NEUTRAL["motion_trade"])), QUIET, ZERO),
        ("DEVELOP colour_form 0.12 in 4 s", Plan("DEVELOP", "colour_form", 0, 4, ZERO, v(0.12 * NEUTRAL["colour_form"])), QUIET, ZERO),
        ("'DEVELOP' along pure valence 0.12 (not neutral)", Plan("DEVELOP", "pure_valence", 0, 4, ZERO, v(0.12 * PURE_VALENCE)), QUIET, ZERO),
        ("BUILD: decoded arousal +0.15", Plan("BUILD", "pure_arousal", 0, 4, ZERO, build15), QUIET, ZERO),
        ("BUILD: decoded arousal +0.40 (too much)", Plan("BUILD", "pure_arousal", 0, 4, ZERO, v(0.40 * PURE_AROUSAL)), QUIET, ZERO),
        ("HOLD while a BUILD of +0.15 is on screen", Plan("HOLD", "none", 0, 0, build15, build15), QUIET, build15),
        ("a 2nd BUILD +0.15 on top of the first (total +0.30)", Plan("BUILD", "pure_arousal", 0, 4, build15, build30), QUIET, build15),
        ("DEVELOP motion_trade -0.30 in 5 s (density UP), loud", Plan("DEVELOP", "motion_trade", 0, 5, ZERO, v(-0.30 * NEUTRAL["motion_trade"])), LOUD, ZERO),
        ("DEVELOP motion_trade +0.30 in 5 s (density DOWN), loud", Plan("DEVELOP", "motion_trade", 0, 5, ZERO, v(0.30 * NEUTRAL["motion_trade"])), LOUD, ZERO),
        ("DEVELOP motion_trade 0.12 in 0.5 s (too fast)", Plan("DEVELOP", "motion_trade", 0, 0.5, ZERO, v(0.12 * NEUTRAL["motion_trade"])), QUIET, ZERO),
        ("TRANSITION: offsets back to 0 in 1.5 s", Plan("TRANSITION", "to_zero", 0, 1.5, v(0.12 * NEUTRAL["colour_form"]), ZERO), QUIET, v(0.12 * NEUTRAL["colour_form"])),
    ]
    for name, plan, music, offsets in cases:
        verdict = judge(critic, wm, plan, music, offsets)
        print(f"   {'PASS  ' if verdict.ok else 'REJECT'} {name:56s} {verdict.reason if not verdict.ok else f'score {verdict.score:.2f}'}")

    print("\n2. SCORING: every DEVELOP candidate at one moment (quiet music, offsets at 0)")
    candidates = [Plan("DEVELOP", name, 0.0, 4.0, ZERO, v(sign * amp * x))
                  for name, x in NEUTRAL.items() for sign in (1, -1) for amp in (0.06, 0.12)]
    for title, ctx in (
            ("a) no beat known, every direction idle for long",
             Context(now=0.0, accepted=EMOTION)),
            ("b) motion_trade was used 2 s ago, texture_motion 8 s ago",
             Context(now=0.0, accepted=EMOTION, idle={"motion_trade": 2.0, "texture_motion": 8.0})),
            ("c) as b), and a trusted beat at 0.40 s: candidates may also start on it",
             Context(now=0.0, accepted=EMOTION, next_beat=0.4, idle={"motion_trade": 2.0, "texture_motion": 8.0}))):
        pool = list(candidates)
        if ctx.next_beat is not None:
            pool += [Plan(p.goal, p.direction, ctx.next_beat, p.duration, p.begin, p.end) for p in candidates]
        ranked = sorted(((judge(critic, wm, p, QUIET, ZERO, ctx), p) for p in pool),
                        key=lambda vp: -vp[0].score)
        print(f"   {title}")
        for verdict, p in ranked[:4]:
            parts = "  ".join(f"{k} {x:.2f}" for k, x in verdict.parts.items())
            sign = "+" if np.asarray(p.end) @ NEUTRAL[p.direction] > 0 else "-"
            amp = np.abs(np.asarray(p.end)).max()
            print(f"      {verdict.score:5.2f}  {p.direction:14s} {sign}{amp:.2f}  start {p.start:.2f}s   [{parts}]")
        rejected = [(v_.reason, p) for v_, p in ranked if not v_.ok]
        print(f"      ({len(pool)} candidates, {len(rejected)} rejected)")


if __name__ == "__main__":
    main()