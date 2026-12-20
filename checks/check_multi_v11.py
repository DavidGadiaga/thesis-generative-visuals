"""Check C-multi v1.1: two layers that add, nothing interrupted, TRANSITION clears intensity, a diary.

    python -m checks.check_multi_v11        # ~30 s

1. TWO LAYERS, 4 times per second on 11 training inputs (9 steady clips + 2 A-B-A playlists):
   creative layer (the agents' plans) emotion-neutral: |D creative| ~ 1e-16
   intensity layer = pure arousal only (C v1's direction): |layer - M D layer| ~ 1e-17
   the memory's neutral part of what is on screen = the creative layer;  |offsets| <= max_offset
2. NOTHING INTERRUPTED: at every intensity move, no agent's plan changes, and how often an agent was in
   the middle of its own move or a complement (in v1 MOTION could not have answered then).
3. TRANSITION: after every broadcast the intensity layer is 0 and the composition did not move.
4. THE DIARY on the check_plan clip: intensity moves (MOTION -> team) between the awarded joint moves.
"""

from collections import Counter

import numpy as np

from controllers.agentic.decoder import DECODER
from controllers.agentic.planner import intensity_part, neutral_part
from controllers.agentic.team import C_MULTI_V11, TeamController
from checks.check_plan import DIARY_CLIP, run
from evaluation.evaluate_c_memory import aba_playlists
from evaluation.evaluate_emopia import frames_of
from sources.emopia import EmopiaSource, load_clips, official_split

seen = {"moves": 0, "changed": 0, "busy": Counter()}
_step = TeamController._intensity_step


def watched_step(self, now, *args):
    """Records what the agents were doing when an intensity move was adopted, and that it changed none."""
    before = {n: ag.plan for n, ag in self.team.items()}
    busy = [("own move" if ag.led else "complement / RETURN") for ag in self.team.values()
            if ag.moving(now) and ag.plan.goal != "TRANSITION"]
    adopted = _step(self, now, *args)
    if adopted:
        seen["moves"] += 1
        seen["changed"] += sum(self.team[n].plan is not p for n, p in before.items())
        seen["busy"][", ".join(sorted(set(busy))) or "nobody moving"] += 1
    return adopted


def main():
    TeamController._intensity_step = watched_step
    clips, songs = load_clips(), official_split()
    steady = sorted(c.id for c in clips.values() if not c.conflict)
    inputs = [([c], 2000 + i) for i, c in enumerate(steady) if songs.get(clips[c].song) == "train"][::100]
    inputs += [(p, 4000 + i) for i, p in enumerate(aba_playlists("train"))][::60]
    worst = Counter()

    def layers(ctrl, t):
        """The plans only change at ticks: after each tick they say what is on screen until the next."""
        creative = sum((ag.plan.offsets_at(t) for ag in ctrl.team.values()), np.zeros(5))
        layer = ctrl.iplan.offsets_at(t)
        worst["creative |D x|"] = max(worst["creative |D x|"], float(np.abs(DECODER @ creative).max()))
        worst["layer off pure arousal"] = max(worst["layer off pure arousal"],
                                              float(np.abs(layer - intensity_part(layer)).max()))
        worst["neutral part - creative"] = max(worst["neutral part - creative"],
                                               float(np.abs(neutral_part(creative + layer) - creative).max()))
        worst["|offsets| max"] = max(worst["|offsets| max"], float(np.abs(creative + layer).max()))

    def sampled():
        ctrl = TeamController(C_MULTI_V11)
        tick = ctrl._slow_tick

        def spy(now, v, a, current):
            tick(now, v, a, current)
            for dt in (0.0, 0.25, 0.5, 0.75):
                layers(ctrl, now + dt)
        ctrl._slow_tick = spy
        return ctrl

    for playlist, seed in inputs:
        frames, *_ = frames_of(EmopiaSource(playlist, seed=seed))
        run(frames, sampled)
    print(f"1. TWO LAYERS ({len(inputs)} training inputs, 4 samples per second; max_offset "
          f"{C_MULTI_V11.planner.max_offset})")
    for k, x in worst.items():
        print(f"   {k:26s} {x:.2e}")

    print(f"\n2. NOTHING INTERRUPTED: {seen['moves']} intensity moves, agents' plans changed by them: "
          f"{seen['changed']}")
    for k, n in seen["busy"].most_common():
        print(f"   while {k:32s} {n:4d}  ({100 * n / seen['moves']:.0f}%)")


    TeamController._intensity_step = _step
    print("\n3. TRANSITION (every broadcast on the diary clip and an A-B-A playlist)")
    bad = 0
    for playlist, seed in (([DIARY_CLIP], 0), (aba_playlists("train")[0], 4000)):
        frames, *_ = frames_of(EmopiaSource(playlist, seed=seed))
        broadcasts = []

        def make(broadcasts=broadcasts):
            ctrl = TeamController(C_MULTI_V11)
            tick = ctrl._slow_tick

            def spy(now, v, a, current):              # after each tick: a new broadcast?
                tick(now, v, a, current)
                if ctrl.iplan.goal == "TRANSITION" and (not broadcasts or broadcasts[-1][0] is not ctrl.iplan):
                    broadcasts.append((ctrl.iplan, [ag.plan for ag in ctrl.team.values()]))
            ctrl._slow_tick = spy
            return ctrl
        run(frames, make)
        for ip, plans in broadcasts:
            after = ip.offsets_at(ip.start + ip.duration)
            moved = max(float(np.abs(np.asarray(p.end) - np.asarray(p.begin)).max()) for p in plans)
            ok = np.abs(after).max() < 1e-12 and moved < 1e-12
            bad += not ok
            print(f"   {ip.start:6.2f} s  intensity {np.abs(np.asarray(ip.begin)).max():.3f} -> "
                  f"{np.abs(after).max():.1e}   composition moved {moved:.1e}   {'ok' if ok else 'WRONG'}")
    print(f"   {'all ok' if not bad else f'{bad} WRONG'}")

    print(f"\n4. THE DIARY ({DIARY_CLIP}, first 60 s): intensity moves between the awarded joint moves")
    frames, *_ = frames_of(EmopiaSource([DIARY_CLIP], seed=0))
    ctrl, *_ = run(frames, lambda: TeamController(C_MULTI_V11))
    kinds = Counter(m[3] for m in ctrl.messages)
    for t, sender, receiver, kind, detail in ctrl.messages:
        if t <= 60 and kind in ("INTENSITY", "AWARD"):
            print(f"   {t:5.1f} s  {sender:9s} -> {receiver:9s} {kind:9s} {detail}")
    print("   whole clip: " + ", ".join(f"{k} {n}" for k, n in sorted(kinds.items())))


if __name__ == "__main__":
    main()    