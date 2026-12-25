"""Smoke test of C-neural (F69, before the training run): does it run, how long does a decision take, and
how differently from C v1 does it choose its development moves?

Two training steady clips (seed 691, not the clips of T1), each run with C v1 and C-neural exactly as the
evaluations run a controller (EMOPIA frames, simulated emotion, the shared Smoother). Not a test of F69:
the numbers only check that the code behaves; they are not used to change anything but bugs.

    python -m checks.check_c_neural
"""

import random
import time
from collections import Counter

import numpy as np

from blind_tests.stage2 import make
from core import Smoother, VisualAction
from evaluation.evaluate_emopia import frames_of
from sources.emopia import EmopiaSource, load_clips, official_split

SEED, QUADRANTS = 691, ("1", "3")


def pick_clips() -> list:
    clips, songs = load_clips(), official_split()
    rng = random.Random(SEED)
    out = []
    for q in QUADRANTS:
        pool = sorted(c.id for c in clips.values() if not c.conflict and songs.get(c.song) == "train"
                      and c.quadrant == q and 25 <= c.duration <= 45)
        out.append(rng.choice(pool))
    return out


def run(clip: str, name: str):
    """(controller after the run, seconds of wall time, number of frames)."""
    frames, _, _ = frames_of(EmopiaSource([clip], seed=SEED))
    ctrl = make(name)
    ctrl.reset()
    smoother, current = Smoother(), VisualAction()
    t0 = time.perf_counter()
    for f in frames:
        current = smoother(ctrl.act(f, current), f.t)
    return ctrl, time.perf_counter() - t0, len(frames)


def main() -> None:
    for clip in pick_clips():
        print(f"\n{clip}")
        moves = {}
        for name in ("C v1", "C-neural"):
            ctrl, seconds, n = run(clip, name)
            ticks = len(ctrl.beat_log)
            adopted = [d for d in ctrl.decisions if d["plan"]]
            goals = Counter(d["plan"].split()[0] for d in adopted)
            development = [d["plan"].split() for d in adopted]
            moves[name] = Counter(p[1] for p in development if p[0] in ("DEVELOP", "CONTRAST"))
            per_tick = 1000 * seconds / max(ticks, 1)
            print(f"  {name:9s} {seconds:6.1f} s for {n} frames, {ticks} decisions ({per_tick:.0f} ms per "
                  f"decision incl. the frames between); adopted: {dict(goals)}")
            actions = Counter(d["action"].split(" (")[0] for d in ctrl.decisions)
            unsafe = Counter(d["action"].split("(", 1)[1].rstrip(")").split(":")[0]
                             for d in ctrl.decisions if "unsafe" in d["action"])
            fallback = sum("fallback" in d["plan"] for d in ctrl.decisions)
            print(f"            actions: {dict(actions)}; unsafe because of: {dict(unsafe)}; fallbacks: {fallback}")
            critic = ctrl._critic
            if hasattr(critic, "visible"):
                v = np.array([x for _, x in critic.visible])
                print(f"            development plans judged on the image: {len(v)}, V median {np.median(v):.2f}, "
                      f"V >= 1: {np.mean(v >= 1):.0%}; rejected by the image limits: {dict(critic.image_rejected)}")
        print(f"  development directions adopted, C v1: {dict(moves['C v1'])}")
        print(f"                                C-neural: {dict(moves['C-neural'])}")


if __name__ == "__main__":
    main()
