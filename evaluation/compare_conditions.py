"""Offline comparison of A, B (draft) and two delay-matched A_strong versions (Evaluation v1).

    python -m evaluation.compare_conditions                                # seeds 0-9, development
    python -m evaluation.compare_conditions --seeds 50 --first-seed 1000   # final holdout, seeds 1000-1049

The 60 s scenarios are simulated frame by frame at 30 fps, no TouchDesigner, every condition
through the same shared smoother. A_strong is A with slower glides on the emotion-driven
controls, bisected so it reaches 50% (A_strong@50) or 90% (A_strong@90) of the noise-free
jump in `sudden` exactly when B does. It answers whether B wins only by being slower.

Channels: palette from valence, speed from arousal, measured after the smoother ("sent").
  response   noise-free step at 20 s in `sudden`, against the ideal target: delay t_d (50%),
             rise t_r (10 to 90%), t90, settling t_s (5% band), overshoot
  stability  noisy `sudden`, each calm window separately: fluct = std of sent inside the window
             (moving); bias = |window mean minus ideal| (holding a wrong level); exTV = total
             variation of sent minus that of the ideal signal
  spikes     paired runs, `spike` vs `spike_none` with the same seed so noise cancels: largest
             extra movement from a 1 s spike over the full ideal response; mean, median, max
             over seeds
  tracking   `buildup` from 10 s: MAE, RMSE, CCC (Lin) of sent vs ideal
  small      `small_steps` (real steps of 0.25 V, 0.3 A): share followed to >= 50% within 5 s,
             and CCC over the run, i.e. the cost of a high threshold
  detection  B only, `spike_none` where nothing changes: false HOLD->TRACK entries per minute
             and share of time in TRACK
References and choices: notes/evaluation_literature.md, Sec. 8 to 10.
"""

import argparse
import time
import statistics
from controllers import B_ROBUST_ALT, B_V1, ReactiveController, StatefulController
from core import Smoother, VisualAction
from core.smoothing import DEFAULT_TAU
from sources import ScenarioSource

FPS = 30
EMOTION_CONTROLS = ("speed", "density", "palette", "deformation")


def simulate(scenario, make_controller, tau=None, seed=0, noise = 0.1):
    """Run one scenario offline. Returns list of (t, frame, true (v, a), sent action)."""
    src = ScenarioSource(scenario, seed=seed, noise=noise)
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
        rows.append((t, frame, src.true_emotion(t), current, dict(getattr(ctrl, "info", {}))))
    return rows


def ideal(true_va, loudness=0.5, onset=0.0):
    from core import PerformanceFrame
    v, a = true_va
    return ReactiveController().act(PerformanceFrame(t=0, valence=v, arousal=a,
                                                     loudness=loudness, onset=onset), VisualAction())


def _std(xs):
    m = sum(xs) / len(xs)
    return (sum((x - m) ** 2 for x in xs) / len(xs)) ** 0.5

def total_variation(values):
    """Total distance travelled by the signal: sum of |change| from frame to frame."""
    return sum(abs(b - a) for a, b in zip(values, values[1:]))

def ccc(x, y):
    """Lin's concordance correlation coefficient: 1 = identical, 0 = no agreement.
    = 2 cov(x, y) / (var x + var y + (mean x - mean y)^2)  (Lin 1989; AVEC 2016)."""
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    vx = sum((a - mx) ** 2 for a in x) / n
    vy = sum((b - my) ** 2 for b in y) / n
    cov = sum((a - mx) * (b - my) for a, b in zip(x, y)) / n
    return 2 * cov / (vx + vy + (mx - my) ** 2)

def step_response(rows, ch, final, t0=20.0, t_end=40.0, band=0.05):
    """Step-response metrics of one channel on a noise-free run (control engineering).

    progress = (sent - before) / (final - before), where `final` is the ideal target:
    0 before the step, 1 when the correct change is complete.
    t_d  delay time: until progress reaches 50%
    t_r  rise time: from 10% to 90%
    t_s  settling time: until progress stays within 1 +/- band (nan = never settled)
    overshoot: how far progress goes beyond 1 (0 = none)
    """
    before = [getattr(r[3], ch) for r in rows if r[0] < t0][-1]
    if abs(final - before) < 1e-9:
        return float("nan"), float("nan"), float("nan"), float("nan")
    step = [(r[0], (getattr(r[3], ch) - before) / (final - before))
            for r in rows if t0 <= r[0] < t_end]

    def first(level):
        return next((t for t, p in step if p >= level), float("nan"))

    t_d = first(0.5) - t0
    t_r = first(0.9) - first(0.1)
    if abs(step[-1][1] - 1) > band:          # still outside the band at the end
        t_s = float("nan")
    else:
        outside = [t for t, p in step if abs(p - 1) > band]
        t_s = (outside[-1] + 1 / FPS - t0) if outside else 0.0
    overshoot = max(0.0, max(p for _, p in step) - 1)
    return t_d, t_r, t_s, overshoot

def time_to(rows, ch, final, level, t0=20.0, t_end=40.0):
    """Seconds after t0 until the sent value covers `level` (0.5 = half, 0.9 = 90%) of the
    change to the ideal value `final`. Use on a noise-free run. nan = never reached."""
    before = [getattr(r[3], ch) for r in rows if r[0] < t0][-1]
    return next((r[0] - t0 for r in rows if t0 <= r[0] < t_end
                 and (getattr(r[3], ch) - before) / (final - before) >= level), float("nan"))

def measure(rows_sudden, rows_spike, rows_buildup, rows_spike_none, rows_small):
    """All Evaluation v1 metrics of one seed, for palette (valence) and speed (arousal).

    Each rows_* is the simulate() output of one scenario with the same seed. Stability uses the
    two calm windows of `sudden` (5 to 19 s, 45 to 59 s), each judged separately; tracking uses
    `buildup` from 10 s; small changes use `small_steps`. Spike leakage is the largest difference
    between `spike` and `spike_none` within 4 s of the spike over the full ideal response, the
    shared seed cancelling the noise. False HOLD->TRACK entries come from `spike_none`, where
    nothing changes (nan for controllers without modes).

    Returns:
        {metric_channel: value}, e.g. fluct_palette, mae_speed, spike_palette, falsepm_valence.
    """
    out = {}
    for ch in ("palette", "speed"):
        # calm phases of `sudden` (same true emotion in both windows), judged per window, so that
        # moving (fluct) and holding a wrong level (bias) are measured separately
        windows = [[r for r in rows_sudden if lo <= r[0] < hi] for lo, hi in ((5, 19), (45, 59))]
        out[f"fluct_{ch}"] = sum(_std([getattr(r[3], ch) for r in w]) for w in windows) / 2
        out[f"bias_{ch}"] = sum(abs(sum(getattr(r[3], ch) - getattr(ideal(r[2]), ch) for r in w) / len(w))
                                for w in windows) / 2
        sent = [getattr(r[3], ch) for r in rows_sudden]
        target = [getattr(ideal(r[2]), ch) for r in rows_sudden]
        out[f"extv_{ch}"] = total_variation(sent) - total_variation(target)
        sent_b = [getattr(r[3], ch) for r in rows_buildup if r[0] >= 10]
        ideal_b = [getattr(ideal(r[2]), ch) for r in rows_buildup if r[0] >= 10]
        d = [a - b for a, b in zip(sent_b, ideal_b)]
        out[f"mae_{ch}"] = sum(abs(x) for x in d) / len(d)
        out[f"rmse_{ch}"] = (sum(x * x for x in d) / len(d)) ** 0.5
        out[f"ccc_{ch}"] = ccc(sent_b, ideal_b)
        # small real changes (`small_steps`): share of the steps followed to >= 50% within 5 s,
        # and CCC over the whole run
        steps = (10, 30, 50) if ch == "palette" else (20, 40, 50)
        hits = 0
        for ts in steps:
            before = getattr(ideal(next(r[2] for r in rows_small if r[0] >= ts - 1)), ch)
            after = getattr(ideal(next(r[2] for r in rows_small if r[0] >= ts + 0.5)), ch)
            hits += any((getattr(r[3], ch) - before) / (after - before) >= 0.5
                        for r in rows_small if ts <= r[0] < ts + 5)
        out[f"smallhit_{ch}"] = hits / len(steps)
        out[f"smallccc_{ch}"] = ccc([getattr(r[3], ch) for r in rows_small],
                                    [getattr(ideal(r[2]), ch) for r in rows_small])
    # spike leakage, paired: same seed with and without the spike -> the noise cancels exactly.
    # leakage = largest extra movement caused by the spike / full ideal response to it
    for ch, t_spike, true_with in (("speed", 15, (0.2, 0.8)), ("palette", 35, (-0.7, 0.0))):
        diff = [abs(getattr(a[3], ch) - getattr(b[3], ch))
                for a, b in zip(rows_spike, rows_spike_none) if t_spike <= a[0] < t_spike + 4]
        full = abs(getattr(ideal(true_with), ch) - getattr(ideal((0.2, 0.0)), ch))
        out[f"spike_{ch}"] = max(diff) / full

    # false alarms (change detection): in spike_none nothing changes, so every HOLD -> TRACK is false.
    # Only B has modes; for A / A_strong the metric does not apply -> nan.
    for dim in ("valence", "arousal"):
        if dim not in rows_spike_none[-1][4]:
            out[f"falsepm_{dim}"] = out[f"falsetrack_{dim}"] = float("nan")
            continue
        modes = [r[4].get(dim, {}).get("mode", "HOLD") for r in rows_spike_none]
        entries = sum(1 for a, b in zip(modes, modes[1:]) if a == "HOLD" and b == "TRACK")
        out[f"falsepm_{dim}"] = entries / (rows_spike_none[-1][0] / 60)
        out[f"falsetrack_{dim}"] = modes.count("TRACK") / len(modes)
    return out


def run_condition(make_controller, tau, seeds, first_seed=0):
    """One condition's metrics: measure() averaged over the noise seeds, plus the median and
    maximum spike leakage and the step response of one noise-free `sudden` run.

    Args:
        make_controller: factory of a fresh controller.
        tau: smoother glide times; None for the defaults, slower ones for A_strong.
        seeds, first_seed: number of noise seeds and the first one (holdout: 1000).
    """
    acc = {}
    per_seed = {}                                            
    for s in range(first_seed, first_seed + seeds):
        m = measure(simulate("sudden", make_controller, tau, s),
                    simulate("spike", make_controller, tau, s),
                    simulate("buildup", make_controller, tau, s),
                    simulate("spike_none", make_controller, tau, s),
                    simulate("small_steps", make_controller, tau, s))
        for k, v in m.items():
            acc[k] = acc.get(k, 0.0) + v / seeds
            per_seed.setdefault(k, []).append(v)              

    for ch in ("palette", "speed"):                           
        acc[f"spikemed_{ch}"] = statistics.median(per_seed[f"spike_{ch}"])
        acc[f"spikemax_{ch}"] = max(per_seed[f"spike_{ch}"])

    # step response: deterministic, so one noise-free run is enough
    clean = simulate("sudden", make_controller, tau, noise=0.0)
    for ch in ("palette", "speed"):
        final = getattr(ideal((-0.7, 0.8)), ch)
        td, tr, ts, ov = step_response(clean, ch, final)
        acc[f"td_{ch}"], acc[f"tr_{ch}"] = td, tr
        acc[f"ts_{ch}"], acc[f"ov_{ch}"] = ts, ov
        acc[f"t90_{ch}"] = time_to(clean, ch, final, 0.9)
    return acc


def tau_for(kv, ka):
    """Glide times of A_strong: A's defaults with the valence controls (palette, deformation) slowed by kv
    and the arousal controls (speed, density) slowed by ka."""
    return {"palette": DEFAULT_TAU["palette"] * kv, "deformation": DEFAULT_TAU["deformation"] * kv,
            "speed": DEFAULT_TAU["speed"] * ka, "density": DEFAULT_TAU["density"] * ka}


def a_strong_factors(level):
    """A_strong = A with slower glides on the emotion-driven controls. The slow-down factors (kv, ka) are
    found by bisection on the noise-free step in `sudden`, so that A_strong reaches `level` (0.5 or 0.9)
    of the jump at exactly B's time (B draft; B v1 and the robust version have the same timing)."""
    clean_b = simulate("sudden", StatefulController, None, noise=0.0)

    def matched_factor(ch, make_tau):
        final = getattr(ideal((-0.7, 0.8)), ch)
        goal = time_to(clean_b, ch, final, level)          # B's time to reach `level`
        lo, hi = 1.0, 40.0                                 # search between x1 and x40
        for _ in range(25):
            mid = (lo + hi) / 2
            t = time_to(simulate("sudden", ReactiveController, make_tau(mid), noise=0.0), ch, final, level)
            if t < goal:
                lo = mid                                   # still faster than B -> slow down more
            else:
                hi = mid                                   # as slow as B (or slower) -> try less
        return hi

    return matched_factor("palette", lambda k: tau_for(k, 1)), matched_factor("speed", lambda k: tau_for(1, k))


def main():
    """Run A, B draft, B v1, the robust B alternative and the delay-matched A_strong versions
    over the noise seeds (--seeds, --first-seed) and print the metric tables.
    """
    p = argparse.ArgumentParser()
    p.add_argument("--seeds", type=int, default=10)
    p.add_argument("--first-seed", type=int, default=0, help="first noise seed (holdout: 1000)")
    args = p.parse_args()

    seeds, first = args.seeds, args.first_seed
    print(f"Running 6 conditions x {seeds} seeds ({first}-{first + seeds - 1}); "
          f"progress below, tables at the end.", flush=True)
    t_all = time.time()

    def run(name, make_controller, tau=None):
        t0 = time.time()
        r = run_condition(make_controller, tau, seeds, first)
        print(f"  {name:24s} done in {time.time() - t0:4.0f} s", flush=True)
        return r

    results = {"A": run("A", ReactiveController),
               "B (draft)": run("B (draft)", StatefulController),
               "B v1 (minimal)": run("B v1 (minimal)", lambda: StatefulController(B_V1)),
               "B robust (alt)": run("B robust (alt)", lambda: StatefulController(B_ROBUST_ALT))}

    for level in (0.5, 0.9):
        kv, ka = a_strong_factors(level)
        name = f"A_strong@{int(level * 100)} x{kv:.1f}/{ka:.1f}"
        results[name] = run(name, ReactiveController, tau_for(kv, ka))

    tables = [
        ("RESPONSE: noise-free step at 20 s in `sudden` (s; over = fraction beyond target)",
         [("td_palette", "td pal"), ("td_speed", "td spd"), ("tr_palette", "tr pal"), ("tr_speed", "tr spd"),
          ("t90_palette", "t90 pal"), ("t90_speed", "t90 spd"),
          ("ts_palette", "ts pal"), ("ts_speed", "ts spd"), ("ov_palette", "over pal"), ("ov_speed", "over spd")]),
        (f"STABILITY: `sudden`, noisy runs, average of {args.seeds} seeds",
         [("fluct_palette", "fluct pal"), ("fluct_speed", "fluct spd"),
          ("bias_palette", "bias pal"), ("bias_speed", "bias spd"),
          ("extv_palette", "exTV pal"), ("extv_speed", "exTV spd")]),
        ("SPIKES (paired runs): share of a 1 s spike that reaches the screen, over seeds",
         [("spike_palette", "mean pal"), ("spike_speed", "mean spd"),
          ("spikemed_palette", "median pal"), ("spikemed_speed", "median spd"),
          ("spikemax_palette", "max pal"), ("spikemax_speed", "max spd")]),
        ("TRACKING: `buildup` from 10 s (rise, hold, slow decline); CCC higher = better",
         [("mae_palette", "MAE pal"), ("mae_speed", "MAE spd"),
          ("rmse_palette", "RMSE pal"), ("rmse_speed", "RMSE spd"),
          ("ccc_palette", "CCC pal"), ("ccc_speed", "CCC spd")]),
        ("SMALL CHANGES: `small_steps` (real steps of 0.25 V / 0.3 A); higher = better",
         [("smallhit_palette", "follow pal"), ("smallhit_speed", "follow spd"),
          ("smallccc_palette", "CCC pal"), ("smallccc_speed", "CCC spd")]),
        ("CHANGE DETECTION (B only): `spike_none`, the true emotion never changes",
         [("falsepm_valence", "false/min V"), ("falsepm_arousal", "false/min A"),
          ("falsetrack_valence", "TRACK fr V"), ("falsetrack_arousal", "TRACK fr A")]),  
    ]
    print(f"\nTotal time {time.time() - t_all:.0f} s")
    for title, cols in tables:
        print("\n" + title)
        print(f"{'condition':24s}" + "".join(f"{c[1]:>12s}" for c in cols))
        for name, r in results.items():
            print(f"{name:24s}" + "".join(f"{r[c[0]]:12.3f}" for c in cols))
    print(f"\nAverages over {seeds} noise seeds ({first}-{first + seeds - 1}). Lower is better, except CCC and 'followed' (higher = better, 1 = perfect).")
    print("A_strong@50 / @90: A with slower glides (x valence / x arousal controls), matched by bisection "
          "to B's noise-free time to 50% / 90% of the jump.")


if __name__ == "__main__":
    main()
