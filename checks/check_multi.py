"""Check C-multi v1: who can compensate whom, one negotiation, the team's diary, joint neutrality.

    python -m checks.check_multi        # ~15 s

1. WHO CAN CANCEL WHOM. For a small move of each control, the emotion it would show (decoder) and the
   smallest COMPLEMENT that cancels it: one partner when one can, both only if needed.
2. ONE NEGOTIATION. COLOUR's palette +0.06: its complement, and the decoded emotion of the joint move.
3. THE TEAM'S DIARY on the check_plan clip (86 s, one emotion): every award (lead + partners) and
   broadcast, then the messages: requests, accepts, declines (with their reasons), awards, defers.
4. JOINT NEUTRALITY. Every awarded DEVELOP / CONTRAST must leave the decoded emotion unchanged (~1e-16):
   the colour / form moves are only possible because someone compensates.
5. NO NEGOTIATION (ablation): the same clip, each agent alone inside its private budget - how big the
   moves can be without partners.
"""

from collections import Counter

import numpy as np

from controllers.agentic.decoder import CONTROLS, DECODER
from controllers.agentic.team import (AGENTS, C_MULTI, C_MULTI_NO_NEGOTIATION, IDX, TeamController,
                                      complements, unit)
from checks.check_plan import DIARY_CLIP, run
from evaluation.evaluate_emopia import frames_of
from sources.emopia import EmopiaSource


def show(change):
    return ", ".join(f"{c} {x:+.3f}" for c, x in zip(CONTROLS, change) if abs(x) > 1e-9)


def main():
    print("1. WHO CAN CANCEL WHOM (a +0.10 move of each control)")
    for agent in AGENTS:
        for i in IDX[agent]:
            move = 0.10 * unit(CONTROLS[i])
            shift = DECODER @ move
            others = tuple(n for n in AGENTS if n != agent)
            opts = complements(shift, others, 1e-6)
            how = "  |  ".join(f"{'+'.join(p)}: {show(c)}" for p, c in opts) or "nobody"
            print(f"   {agent:7s} {CONTROLS[i]:12s} shows (v {shift[0]:+.3f}, a {shift[1]:+.3f}) -> {how}")

    print("\n2. ONE NEGOTIATION: COLOUR wants palette +0.06")
    own = 0.06 * unit("palette")
    partners, comp = complements(DECODER @ own, ("FORM", "MOTION"), 1e-6)[0]
    joint = own + comp
    print(f"   alone it would show (v {(DECODER @ own)[0]:+.3f}, a {(DECODER @ own)[1]:+.3f})")
    print(f"   REQUEST to {'+'.join(partners)}: {show(comp)}")
    print(f"   joint move {show(joint)} shows {np.abs(DECODER @ joint).max():.1e} -> emotion kept")

    src = EmopiaSource([DIARY_CLIP], seed=2000)
    frames, _, _ = frames_of(src)
    team, _, _ = run(frames, lambda: TeamController(C_MULTI))
    print(f"\n3. THE TEAM'S DIARY on {DIARY_CLIP} (86 s, one emotion)")
    for d in team.decisions:
        print(f"   {d['t']:5.1f} s  {d['plan'].split(' in ')[0]}")
    kinds = Counter(m[3] for m in team.messages)
    print("   messages: " + ", ".join(f"{k} {kinds[k]}" for k in ("REQUEST", "ACCEPT", "DECLINE", "NO AGREEMENT",
                                                                  "AWARD", "DEFER")))
    reasons = Counter(m[4].split(": ")[1] for m in team.messages if m[3] == "DECLINE")
    print("   declines: " + ", ".join(f"{r} {n}" for r, n in reasons.most_common()))
    leads = Counter(d["plan"].split(" by ")[1].split(" ")[0] for d in team.decisions if d["action"] == "award")
    print("   awards led by: " + ", ".join(f"{a} {leads[a]}" for a in AGENTS))

    print("\n4. JOINT NEUTRALITY of every awarded DEVELOP / CONTRAST (decoded emotion of the joint change)")
    creative = [w for w in team.awards if w["goal"] in ("DEVELOP", "CONTRAST")]
    worst = max(float(np.abs(DECODER @ w["change"]).max()) for w in creative)
    partnered = sum(bool(w["partners"]) for w in creative)
    print(f"   {len(creative)} joint moves ({partnered} with a complement), largest decoded change {worst:.1e} -> "
          f"{'OK' if worst < 1e-9 else 'CHECK!'}")

    alone, _, _ = run(frames, lambda: TeamController(C_MULTI_NO_NEGOTIATION))
    print("\n5. NO NEGOTIATION (ablation) on the same clip: the first moves")
    for d in alone.decisions[1:7]:
        print(f"   {d['t']:5.1f} s  {d['plan'].split(' in ')[0]}")
    for who in AGENTS:
        sizes = {}
        for label, ctrl in (("with negotiation", team), ("alone", alone)):
            own = [float(np.abs(w["change"][IDX[who]]).max()) for w in ctrl.awards
                   if w["lead"] == who and w["goal"] in ("DEVELOP", "CONTRAST")]
            sizes[label] = np.mean(own) if own else 0.0
        print(f"   {who:7s} average size of its own creative moves: with negotiation {sizes['with negotiation']:.3f}, "
              f"alone {sizes['alone']:.3f}")


if __name__ == "__main__":
    main()