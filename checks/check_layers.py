"""Check C-4.1: the two layers (neutral creative + temporary intensity), BUILD / RELEASE, RESOLVE.

    python -m checks.check_layers        # ~10 s

1. THE SPLIT IS EXACT. Offsets built from known pieces (neutral moves + a BUILD) are split back by
   the decoder: neutral layer = o - M (D o), intensity layer = M (D o). Must give back the pieces
   (errors ~1e-16) and the decoded intensity must equal the BUILD step.
2. THE GOAL RULE. With `layered` on, RESOLVE appears only when the music is neither rising nor
   falling AND an intensity layer is left; changes, settling, BUILD and RELEASE keep priority.
   With `layered` off (C-4 as in E3) nothing changes.
3. RELEASE is the MIRROR of BUILD (intensity layer down, neutral layer untouched; with `layered`
   off it still removes half / all of the offsets, as in E3), and RESOLVE removes ONLY the
   intensity layer, whatever its sign: its end offsets = the neutral layer, unchanged.
4. THE AGENT'S DIARY with C_LAYERS on the same clip as check_plan.py (a training song), with the
   size of both layers at every decision: BUILD raises the intensity layer, RESOLVE brings it back
   to 0 once the music stops rising, the neutral layer (DEVELOP / CONTRAST) is never touched by it.
"""

import numpy as np

from controllers.agentic.agent import C_LAYERS, C_PLAN, CreativeAgentController
from controllers.agentic.decoder import DECODER, NEUTRAL, PURE_AROUSAL
from controllers.agentic.planner import (PlannerConfig, candidates, choose_goal, intensity_part,
                                         intensity_size, neutral_part)
from checks.check_plan import DIARY_CLIP, run
from evaluation.evaluate_emopia import frames_of
from sources.emopia import EmopiaSource

FPS = 30


def main():
    print("1. THE SPLIT IS EXACT (neutral moves + BUILD, then split back by the decoder)")
    rng = np.random.default_rng(0)
    worst_n = worst_i = worst_k = 0.0
    for _ in range(1000):
        neutral = sum(rng.uniform(-0.12, 0.12) * x for x in NEUTRAL.values())
        k = rng.uniform(0, 0.10)
        o = neutral + k * PURE_AROUSAL
        worst_n = max(worst_n, np.abs(neutral_part(o) - neutral).max())
        worst_i = max(worst_i, np.abs(intensity_part(o) - k * PURE_AROUSAL).max())
        worst_k = max(worst_k, abs(intensity_size(o) - k))
    print(f"   1000 random cases: neutral layer error {worst_n:.1e}, intensity layer error {worst_i:.1e}, "
          f"decoded intensity vs BUILD step {worst_k:.1e}")
    print(f"   -> {'OK' if max(worst_n, worst_i, worst_k) < 1e-12 else 'CHECK!'}")

    print("\n2. THE GOAL RULE (now = 20 s, last change at 0 s, threshold 0.045 /s)")
    on, off = C_LAYERS.planner, PlannerConfig()          # C-4.1 numbers vs C-4 (E3)
    cases = [("emotion changing", True, 0.0, 0.08), ("music rising", False, 0.06, 0.08),
             ("music falling", False, -0.06, 0.08), ("music steady, intensity 0.08", False, 0.0, 0.08),
             ("music steady, intensity 0.01", False, 0.0, 0.01)]
    print(f"   {'situation':32s}{'layered on':>12s}{'layered off (E3)':>18s}")
    for name, changing, trend, inten in cases:
        g_on = choose_goal(on, 20.0, changing, 0.0, trend, "DEVELOP", inten)
        g_off = choose_goal(off, 20.0, changing, 0.0, trend, "DEVELOP", inten)
        print(f"   {name:32s}{g_on:>12s}{g_off:>18s}")
    print(f"   settling (2 s after a change): {choose_goal(on, 2.0, False, 0.0, 0.0, 'DEVELOP', 0.08)}")

    print("\n3. RELEASE mirrors BUILD; RESOLVE removes ONLY the intensity layer (either sign)")
    neutral = 0.12 * NEUTRAL["motion_trade"] - 0.06 * NEUTRAL["colour_form"]
    print(f"   neutral layer (a composition)  {np.round(neutral, 3)}")
    worst = 0.0
    for goal in ("BUILD", "RELEASE"):
        for p in candidates(on, goal, 20.0, neutral, [20.0], None):
            e = np.asarray(p.end)
            kept = np.abs(neutral_part(e) - neutral).max()
            worst = max(worst, kept)
            print(f"   {goal:8s}{p.describe().split(' [')[1].split(']')[0]:62s} decoded arousal "
                  f"{(DECODER @ e)[1]:+.3f}  neutral kept {kept:.1e}")
    for k in (0.10, -0.10):
        o = neutral + k * PURE_AROUSAL
        end = np.asarray(candidates(on, "RESOLVE", 20.0, o, [20.0], None)[0].end)
        kept = np.abs(end - neutral).max()
        worst = max(worst, kept, intensity_size(end))
        print(f"   RESOLVE from intensity {k:+.2f}: end intensity {intensity_size(end):.1e}, neutral kept {kept:.1e}")
    print(f"   -> {'OK' if worst < 1e-12 else 'CHECK!'}")
    old = candidates(off, "RELEASE", 20.0, neutral + 0.10 * PURE_AROUSAL, [20.0], None)
    print(f"   layered off (E3): RELEASE = {', '.join(p.reason for p in old)} (composition included)")

    print(f"\n4. THE AGENT'S DIARY with C_LAYERS on {DIARY_CLIP} (layer sizes at the decision)")
    src = EmopiaSource([DIARY_CLIP], seed=2000)
    frames, _, _ = frames_of(src)
    agent, _, offs = run(frames, lambda: CreativeAgentController(C_LAYERS))
    for d in agent.decisions:
        if d["action"] == "no valid plan":
            continue
        j = min(len(offs) - 1, int(round(d["t"] * FPS)))
        o = offs[j]
        print(f"   {d['t']:5.1f} s  {d['plan'].split(' in ')[0]:88s}  "
              f"intensity {intensity_size(o):.3f}  neutral {np.linalg.norm(neutral_part(o)):.3f}")
    _, _, offs_plan = run(frames, lambda: CreativeAgentController(C_PLAN))
    size = lambda arr: np.array([intensity_size(x) for x in arr])
    print(f"\n   share of the clip with an intensity layer > 0.05:  C-plan (E3) "
          f"{np.mean(size(offs_plan) > 0.05):.0%}  ->  C-layers {np.mean(size(offs) > 0.05):.0%}")
    print(f"   largest intensity: C-plan {size(offs_plan).max():.3f}  ->  C-layers {size(offs).max():.3f}")


if __name__ == "__main__":
    main()