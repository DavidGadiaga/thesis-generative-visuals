"""Check the emotion decoder (step C-4, piece 1).

    python check_decoder.py

1. The mapping numbers MEASURED from A (must equal A's formulas).
2. Round trip: random emotion + music -> A's mapping -> decoder -> the same emotion back?
3. The emotion-neutral directions SOLVED from the matrix: exact ratios, decoded change = 0,
   and together they span the whole 3-dimensional neutral space.
4. Baseline for the evaluation: how readable is the emotion on the OUTPUT of A and B
   (after the shared smoother) on 51 EMOPIA clips? (C will have to keep this.)
"""

import random
import statistics

import numpy as np

from controllers import B_V1, ReactiveController, StatefulController
from controllers.agentic.decoder import (BASE, CONTROLS, DECODER, M, MUSIC, NEUTRAL, PURE_AROUSAL,
                                         PURE_VALENCE, decode, decode_action, readable, _controls)
from evaluation.evaluate_emopia import drive, frames_of
from sources.emopia import EmopiaSource, load_clips

np.set_printoptions(precision=3, suppress=True)


def main():
    print("1. MAPPING MEASURED FROM A (rows: " + ", ".join(CONTROLS) + ")")
    print("   base          ", BASE)
    print("   valence column", M[:, 0])
    print("   arousal column", M[:, 1])
    print("   loudness col. ", MUSIC[:, 0], " (per unit of loudness - 0.5)")
    print("   onset column  ", MUSIC[:, 1])

    rng = random.Random(0)
    worst, n = 0.0, 0
    for _ in range(10_000):
        v, a = rng.uniform(-0.8, 0.8), rng.uniform(-0.8, 0.8)
        loud, ons = rng.random(), rng.random()
        c = _controls(v, a, loud, ons)
        if (c <= 0).any() or (c >= 1).any():       # clipped: the mapping is not linear there
            continue
        dv, da = decode(c, loud, ons)
        worst, n = max(worst, abs(dv - v), abs(da - a)), n + 1
    print(f"\n2. ROUND TRIP on {n} random points: largest error {worst:.1e}")

    print("\n3. EMOTION-NEUTRAL DIRECTIONS (solved), decoded change, and in words")
    words = {"motion_trade": "faster but sparser", "texture_motion": "rougher but slower",
             "colour_form": "brighter colour + more deformation + less density"}
    for name, x in NEUTRAL.items():
        parts = ", ".join(f"{c} {x[i]:+.3f}" for i, c in enumerate(CONTROLS) if abs(x[i]) > 1e-12)
        print(f"   {name:15s} {parts:55s} decoded {DECODER @ x}   ({words[name]})")
    rank = np.linalg.matrix_rank(np.column_stack(list(NEUTRAL.values())))
    print(f"   together they span {rank} of the 3 neutral dimensions")
    print(f"   pure valence {PURE_VALENCE} -> decoded {DECODER @ PURE_VALENCE}")
    print(f"   pure arousal {PURE_AROUSAL} -> decoded {DECODER @ PURE_AROUSAL}")

    clips = sorted(c.id for c in load_clips().values() if not c.conflict)[::20]
    print(f"\n4. READABILITY OF THE OUTPUT (after the smoother), {len(clips)} EMOPIA clips, from 5 s on")
    for name, make in (("A", ReactiveController), ("B v1", lambda: StatefulController(B_V1))):
        dist, same_quadrant, ok = [], [], []
        for i, cid in enumerate(clips):
            src = EmopiaSource([cid], seed=2000 + i)
            frames, truth, _ = frames_of(src)
            sent, _ = drive(frames, make, None)
            for f, tv, s in zip(frames, truth, sent):
                if f.t < 5:
                    continue
                d = decode_action(s, f.loudness, f.onset)
                dist.append(float(np.hypot(d[0] - tv[0], d[1] - tv[1])))
                same_quadrant.append(d[0] * tv[0] > 0 and d[1] * tv[1] > 0)
                ok.append(readable(d, tv, radius=0.25))
        print(f"   {name:5s} distance to the true emotion: median {statistics.median(dist):.3f}, "
              f"95% {statistics.quantiles(dist, n=20)[18]:.3f};  same quadrant {statistics.mean(same_quadrant):.1%};"
              f"  readable (radius 0.25) {statistics.mean(ok):.1%}")


if __name__ == "__main__":
    main()