"""Check the hand-built world model (step C-4, piece 2).

    python check_world_model.py

1. Is it the real system? A plan is run (a) through the REAL loop (mapping + Smoother at 30 fps)
   and (b) through the world model: with steps of 1/30 s they must agree exactly; with the
   cheaper 0.1 s steps the agent will use, only by a tiny amount.
2. What does a DEVELOP plan look like? Amplitude 0.12 over 4 s, two directions:
   motion_trade (speed and density have the SAME glide time -> the decoded emotion stays exactly
   put) and colour_form (palette, deformation and density glide with DIFFERENT glide times -> a
   small transient change of the decoded emotion while it moves, back to exact at the end).
3. How wrong is it on real music? On EMOPIA, at moments inside clips, B's next 5 s are
   predicted (emotion persistent, music = last second's average) and compared with what B
   actually sent: error after 1, 3, 5 s per control. This is the baseline of the
   "plan prediction error" metric.
"""

import statistics

import numpy as np

from controllers import B_V1, StatefulController
from controllers.agentic.decoder import CONTROLS, NEUTRAL
from controllers.agentic.plan import Plan
from controllers.agentic.world_model import WorldModel
from controllers.reactive import ReactiveController
from core import PerformanceFrame, Smoother, VisualAction
from evaluation.evaluate_emopia import frames_of
from sources.emopia import EmopiaSource, load_clips

np.set_printoptions(precision=3, suppress=True)


def real_loop(plan, emotion, music, seconds=5.0, fps=30):
    """The real system: A's mapping + plan offsets + Smoother, frame by frame."""
    mapping, smoother = ReactiveController(), Smoother()
    current = VisualAction()
    out = []
    for i in range(1, int(seconds * fps) + 1):
        t = i / fps
        base = mapping.act(PerformanceFrame(t=t, valence=emotion[0], arousal=emotion[1],
                                            loudness=music[0], onset=music[1]), current)
        off = plan.offsets_dict(t)
        target = VisualAction(**{k: getattr(base, k) + off.get(k, 0.0) for k in base.as_dict()}).clipped()
        current = smoother(target, t)
        out.append([getattr(current, c) for c in CONTROLS])
    return np.array(out)


def main():
    emotion, music = (0.5, -0.5), (0.6, 0.2)
    plan = Plan("DEVELOP", "motion_trade", start=0.5, duration=4.0, end=tuple(0.12 * NEUTRAL["motion_trade"]))
    real = real_loop(plan, emotion, music)
    exact = WorldModel(step=1 / 30).predict(0.0, VisualAction(), emotion, music, plan).controls
    cheap = WorldModel(step=0.1).predict(0.0, VisualAction(), emotion, music, plan).controls
    print("1. WORLD MODEL vs REAL LOOP (same plan, 5 s, starting from the neutral look)")
    print(f"   step 1/30 s: largest difference {np.abs(exact - real).max():.1e}")
    print(f"   step 0.1 s : largest difference {np.abs(cheap - real[2::3]).max():.1e}  (agent's setting)")

    print("\n2. TWO DEVELOP PLANS, starting from the settled look (emotion (+0.5, -0.5))")
    wm = WorldModel()
    settled = wm.predict(0.0, VisualAction(), emotion, music).controls[-1]
    start = VisualAction(**{**VisualAction().as_dict(), **dict(zip(CONTROLS, settled.tolist()))})
    for name in ("motion_trade", "colour_form"):
        p = Plan("DEVELOP", name, start=0.0, duration=4.0, end=tuple(0.12 * NEUTRAL[name]))
        pred = wm.predict(0.0, start, emotion, music, p)
        print(f"   {p.describe()}")
        for k in (0, 9, 19, 29, 39, 49):
            row = ", ".join(f"{c} {x:.3f}" for c, x in zip(CONTROLS, pred.controls[k]))
            print(f"     t={pred.times[k]:.1f}s  {row}   decoded ({pred.decoded[k, 0]:+.3f}, {pred.decoded[k, 1]:+.3f})")
        print(f"     largest decoded distance from the emotion along the plan: {pred.max_distance(emotion):.4f};"
              f"  fastest change {pred.max_rate():.3f} per s")

    clips = sorted(c.id for c in load_clips().values() if not c.conflict)[::25]
    print(f"\n3. PREDICTION ERROR ON REAL MUSIC (B v1, {len(clips)} EMOPIA clips, predictions at 10 s and 20 s)")
    errors = {h: {c: [] for c in CONTROLS} for h in (1, 3, 5)}
    for i, cid in enumerate(clips):
        src = EmopiaSource([cid], seed=2000 + i)
        frames, _, _ = frames_of(src)
        ctrl, smoother, current = StatefulController(B_V1), Smoother(), VisualAction()
        sent, shown = [], []
        for f in frames:
            current = smoother(ctrl.act(f, current), f.t)
            sent.append(current)
            shown.append((ctrl.info["valence"]["effective"], ctrl.info["arousal"]["effective"]))
        for t0 in (10.0, 20.0):
            i0 = int(t0 * 30)
            if i0 + 150 >= len(frames):
                continue
            last = frames[i0 - 29:i0 + 1]
            music = (statistics.mean(f.loudness for f in last), statistics.mean(f.onset for f in last))
            pred = wm.predict(frames[i0].t, sent[i0], shown[i0], music)
            for h in (1, 3, 5):
                actual = sent[i0 + 30 * h]
                for j, c in enumerate(CONTROLS):
                    errors[h][c].append(abs(pred.controls[10 * h - 1, j] - getattr(actual, c)))
    n = len(errors[1]["palette"])
    print(f"   {n} predictions; mean |predicted - actual|:")
    print("   " + " " * 9 + "".join(f"{c:>13s}" for c in CONTROLS))
    for h in (1, 3, 5):
        print(f"   after {h} s" + "".join(f"{statistics.mean(errors[h][c]):13.3f}" for c in CONTROLS))


if __name__ == "__main__":
    main()