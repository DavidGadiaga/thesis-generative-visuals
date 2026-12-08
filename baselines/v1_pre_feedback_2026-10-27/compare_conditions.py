"""Offline comparison of A, A + stronger smoothing, and B (draft) on the test scenarios.

    python compare_conditions.py            # 10 noise seeds, prints a table
    python compare_conditions.py --seeds 3

No TouchDesigner and no waiting: the 60 s scenarios are simulated frame by
frame (30 fps) in a fraction of a second. Every condition goes through the
same shared smoother; "A_strong" is A with SLOWER smoothing on the emotion-
driven controls, tuned so its delay at the real change in `sudden` matches
B's. That control condition answers: is B better only because it is slower?

Measures (on the two clearest emotion channels: palette <- valence,
speed <- arousal; "sent" = after the shared smoother):
  jitter     std of the sent value in stable parts of `sudden` (lower = calmer)
  delay      s until the sent value covers 90% of the real jump at 20 s in `sudden`
  spike      share of a 1 s spike that reaches the screen in `spike` (0 = ignored, 1 = fully)
  track err  mean |sent - ideal| during `buildup`, where ideal = A's mapping of the
             TRUE emotion with no noise and no delay (lower = follows the real trend better)
"""

import argparse

from controllers import ReactiveController, StatefulController
from core import Smoother, VisualAction
from core.smoothing import DEFAULT_TAU
from sources import ScenarioSource

FPS = 30
EMOTION_CONTROLS = ("speed", "density", "palette", "deformation")


def simulate(scenario, make_controller, tau=None, seed=0):
    """Run one scenario offline. Returns list of (t, frame, true (v, a), sent action)."""
    src = ScenarioSource(scenario, seed=seed)
    ctrl = make_controller()
    ctrl.reset()
    smoother = Smoother(tau)
    current = VisualAction()
    rows = []
    for i in range(int(src.duration * FPS) + 1):
        t = i / FPS
        frame = src.read(t)
        target = ctrl.act(frame, current)
        current = smoother(target, t)
        rows.append((t, frame, src.true_emotion(t), current))
    return rows


def ideal(true_va, loudness=0.5, onset=0.0):
    from core import PerformanceFrame
    v, a = true_va
    return ReactiveController().act(PerformanceFrame(t=0, valence=v, arousal=a,
                                                     loudness=loudness, onset=onset), VisualAction())


def _std(xs):
    m = sum(xs) / len(xs)
    return (sum((x - m) ** 2 for x in xs) / len(xs)) ** 0.5


def measure(rows_sudden, rows_spike, rows_buildup):
    out = {}
    for ch in ("palette", "speed"):
        stable = [getattr(r[3], ch) for r in rows_sudden if 5 <= r[0] < 19 or 45 <= r[0] < 59]
        out[f"jitter_{ch}"] = _std(stable)
        before = sum(getattr(r[3], ch) for r in rows_sudden if 17 <= r[0] < 20) / 90
        after = getattr(ideal((-0.7, 0.8)), ch)          # ideal value of the outburst
        thr = before + 0.9 * (after - before)
        t90 = next((r[0] for r in rows_sudden if r[0] >= 20 and
                    ((after > before and getattr(r[3], ch) >= thr) or
                     (after < before and getattr(r[3], ch) <= thr))), 40.0)
        out[f"delay_{ch}"] = t90 - 20
        err = [abs(getattr(r[3], ch) - getattr(ideal(r[2]), ch)) for r in rows_buildup if r[0] >= 10]
        out[f"trackerr_{ch}"] = sum(err) / len(err)
    # spike leakage: arousal spike 15-16 s -> speed ; valence spike 35-36 s -> palette
    base_s = sum(r[3].speed for r in rows_spike if 10 <= r[0] < 15) / (5 * FPS)
    peak_s = max(r[3].speed for r in rows_spike if 15 <= r[0] < 19)
    out["spike_speed"] = (peak_s - base_s) / (0.30 * 0.8)
    base_p = sum(r[3].palette for r in rows_spike if 30 <= r[0] < 35) / (5 * FPS)
    low_p = min(r[3].palette for r in rows_spike if 35 <= r[0] < 39)
    out["spike_palette"] = (base_p - low_p) / (0.45 * 0.9)
    return out


def run_condition(make_controller, tau, seeds):
    acc = {}
    for s in range(seeds):
        m = measure(simulate("sudden", make_controller, tau, s),
                    simulate("spike", make_controller, tau, s),
                    simulate("buildup", make_controller, tau, s))
        for k, v in m.items():
            acc[k] = acc.get(k, 0.0) + v / seeds
    return acc


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--seeds", type=int, default=10)
    args = p.parse_args()

    results = {"A": run_condition(ReactiveController, None, args.seeds),
               "B (draft)": run_condition(StatefulController, None, args.seeds)}

    # A_strong: slow down A's emotion-driven glides until its delay at the real change in
    # `sudden` matches B's, separately for the valence channel (palette, deformation) and the
    # arousal channel (speed, density). Same delay as B -> any remaining difference is not lag.
    b = results["B (draft)"]
    grid = [1 + 0.25 * i for i in range(41)]          # x1 ... x11 the default glide times

    def tau_for(kv, ka):
        return {"palette": DEFAULT_TAU["palette"] * kv, "deformation": DEFAULT_TAU["deformation"] * kv,
                "speed": DEFAULT_TAU["speed"] * ka, "density": DEFAULT_TAU["density"] * ka}

    def closest(key, make_tau):
        best = None
        for k in grid:
            d = run_condition(ReactiveController, make_tau(k), 3)[key]
            if best is None or abs(d - b[key]) < abs(best[1] - b[key]):
                best = (k, d)
            if d > b[key]:
                break
        return best[0]

    kv = closest("delay_palette", lambda k: tau_for(k, 1))
    ka = closest("delay_speed", lambda k: tau_for(1, k))
    results[f"A_strong (x{kv:g} / x{ka:g})"] = run_condition(ReactiveController, tau_for(kv, ka), args.seeds)

    cols = [("jitter_palette", "jitter pal"), ("jitter_speed", "jitter spd"),
            ("delay_palette", "delay pal s"), ("delay_speed", "delay spd s"),
            ("spike_palette", "spike pal"), ("spike_speed", "spike spd"),
            ("trackerr_palette", "track pal"), ("trackerr_speed", "track spd")]
    print(f"{'condition':24s}" + "".join(f"{c[1]:>12s}" for c in cols))
    for name, r in results.items():
        print(f"{name:24s}" + "".join(f"{r[c[0]]:12.3f}" for c in cols))
    print(f"\nAverages over {args.seeds} noise seeds. Lower is better in every column "
          f"(spike: share of the spike that reaches the screen).")
    print("A_strong (xV / xA): A with its valence glides (palette, deformation) and arousal glides "
          "(speed, density) slowed by those factors, so its delay matches B's.")


if __name__ == "__main__":
    main()
