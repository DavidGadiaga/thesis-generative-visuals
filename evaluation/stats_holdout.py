"""Paired statistics on the FINAL holdout (seeds 1000-1049). No tuning: B v1 is frozen (F36, F37).

    python -m evaluation.stats_holdout                                   # per-seed metrics (~4 min) + statistics
    python -m evaluation.stats_holdout runs/holdout_perseed_<date>.csv   # statistics only, from the saved CSV

Why paired: seed 1000 gives EXACTLY the same noise to every condition, so for each seed we take the
difference (B v1 - B draft) and ask "for the same noise, how much did B v1 change the result?".
Why bootstrap: the 50 differences are resampled 10,000 times (with replacement); the middle 95% of the
resampled means is the 95% confidence interval. No normality assumption (spikes are all-or-nothing).
CI entirely below 0 = consistent decrease; entirely above 0 = consistent increase; crosses 0 = no
reliable difference across noise realisations.
Metric set fixed in advance (tied to B's design goals, F37) to avoid testing every number.
Spikes: a failure = paired leakage > 0.33 (the guard rail fixed before the holdout = delay-matched
smoothing's leakage); reported as counts out of 50, plus median / mean / worst.
Comparisons: PRIMARY B v1 vs B draft; SECONDARY B v1 vs A_strong@50 (same delay time).
"""

import csv
import random
import statistics
import sys
import time
from pathlib import Path

from evaluation.compare_conditions import a_strong_factors, measure, simulate, tau_for
from controllers import B_V1, ReactiveController, StatefulController

SEEDS = range(1000, 1050)          # FINAL holdout
BOOT = 10_000                      # bootstrap resamples
SPIKE_FAIL = 0.33                  # failure threshold, fixed before the holdout (F34, F36)

# (metric key, label, higher is better?)  - fixed in advance
METRICS = [
    ("falsepm_valence", "false alarms / min, valence", False),
    ("falsepm_arousal", "false alarms / min, arousal", False),
    ("falsetrack_valence", "time in TRACK, valence", False),
    ("falsetrack_arousal", "time in TRACK, arousal", False),
    ("fluct_palette", "fluctuation, palette", False),
    ("fluct_speed", "fluctuation, speed", False),
    ("bias_palette", "hold bias, palette", False),
    ("bias_speed", "hold bias, speed", False),
    ("ccc_palette", "build-up CCC, palette", True),
    ("ccc_speed", "build-up CCC, speed", True),
    ("smallhit_palette", "small changes followed, palette", True),
    ("smallhit_speed", "small changes followed, speed", True),
    ("smallccc_palette", "small-steps CCC, palette", True),
    ("smallccc_speed", "small-steps CCC, speed", True),
    ("spike_palette", "spike leakage, palette", False),
    ("spike_speed", "spike leakage, speed", False),
]


def per_seed_rows():
    """Every metric for every holdout seed, for B draft, B v1 and A_strong@50."""
    kv, ka = a_strong_factors(0.5)
    conditions = {"B_draft": (StatefulController, None),
                  "B_v1": (lambda: StatefulController(B_V1), None),
                  "A_strong50": (ReactiveController, tau_for(kv, ka))}
    rows = []
    for name, (make, tau) in conditions.items():
        t0 = time.time()
        for s in SEEDS:
            m = measure(simulate("sudden", make, tau, s), simulate("spike", make, tau, s),
                        simulate("buildup", make, tau, s), simulate("spike_none", make, tau, s),
                        simulate("small_steps", make, tau, s))
            rows.append({"condition": name, "seed": s, **m})
        print(f"  {name:11s} {len(SEEDS)} seeds done in {time.time() - t0:4.0f} s", flush=True)
    return rows


def paired(rows, a, b, key):
    """Per-seed differences b - a (same seed = same noise), plus both lists."""
    va = {r["seed"]: r[key] for r in rows if r["condition"] == a}
    vb = {r["seed"]: r[key] for r in rows if r["condition"] == b}
    seeds = sorted(va)
    xa, xb = [va[s] for s in seeds], [vb[s] for s in seeds]
    return xa, xb, [y - x for x, y in zip(xa, xb)]


def bootstrap_ci(diffs, samples):
    means = sorted(sum(diffs[i] for i in idx) / len(idx) for idx in samples)
    return means[int(0.025 * len(means))], means[int(0.975 * len(means)) - 1]


def verdict(lo, hi, higher_better):
    if lo <= 0 <= hi:
        return "no clear difference"
    increased = lo > 0
    return ("better" if increased == higher_better else "WORSE") + (" (up)" if increased else " (down)")


def compare(rows, a, b, title, samples):
    print(f"\n{title}   (difference = {b} - {a}, per seed; 95% bootstrap CI, {BOOT} resamples)")
    print(f"{'metric':34s}{a:>11s}{b:>11s}{'diff':>9s}{'95% CI':>20s}{'change':>9s}   verdict")
    for key, label, higher_better in METRICS:
        xa, xb, d = paired(rows, a, b, key)
        if any(x != x for x in xa + xb):        # nan: metric not defined for this condition
            continue
        ma, mb, md = statistics.mean(xa), statistics.mean(xb), statistics.mean(d)
        lo, hi = bootstrap_ci(d, samples)
        rel = f"{100 * md / ma:+.0f}%" if abs(ma) > 1e-9 else "-"
        print(f"{label:34s}{ma:11.3f}{mb:11.3f}{md:+9.3f}   [{lo:+.3f}, {hi:+.3f}]{rel:>9s}   {verdict(lo, hi, higher_better)}")


def spikes(rows, names, samples):
    print(f"\nSPIKES: failure = paired leakage > {SPIKE_FAIL} (out of {len(SEEDS)} seeds per channel)")
    print(f"{'condition':12s}{'channel':>9s}{'failures':>10s}{'median':>8s}{'mean':>8s}{'worst':>8s}")
    for name in names:
        for ch in ("palette", "speed"):
            v = [r[f"spike_{ch}"] for r in rows if r["condition"] == name]
            print(f"{name:12s}{ch:>9s}{sum(x > SPIKE_FAIL for x in v):7d}/{len(v):<2d}"
                  f"{statistics.median(v):8.3f}{statistics.mean(v):8.3f}{max(v):8.3f}")
    print(f"(A_strong@50 leaks the SAME share in every seed, {SPIKE_FAIL:.2f}-0.35: it sits on the threshold by "
          "construction, so its 'failures' only mean 'always about a third'.)")
    for ch in ("palette", "speed"):
        _, _, d = paired([{**r, "f": float(r[f"spike_{ch}"] > SPIKE_FAIL)} for r in rows], "B_draft", "B_v1", "f")
        lo, hi = bootstrap_ci(d, samples)
        print(f"failure rate B_v1 - B_draft, {ch}: {statistics.mean(d):+.3f}  95% CI [{lo:+.3f}, {hi:+.3f}]"
              f"   {verdict(lo, hi, False)}")


def load(path):
    with open(path, newline="", encoding="utf-8") as f:
        return [{k: (v if k == "condition" else float(v)) for k, v in r.items()} for r in csv.DictReader(f)]


if __name__ == "__main__":
    if len(sys.argv) > 1:
        rows = load(Path(sys.argv[1]))
    else:
        print(f"Per-seed metrics on holdout seeds {SEEDS.start}-{SEEDS.stop - 1} (B draft, B v1, A_strong@50)...",
              flush=True)
        rows = per_seed_rows()
        out = Path("runs") / f"holdout_perseed_{time.strftime('%Y%m%d_%H%M')}.csv"
        with open(out, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
        print("Saved", out)
    n = len({r["seed"] for r in rows})
    rng = random.Random(0)                                   # fixed: same CIs every run
    samples = [[rng.randrange(n) for _ in range(n)] for _ in range(BOOT)]
    compare(rows, "B_draft", "B_v1", "PRIMARY: B v1 vs B draft", samples)
    compare(rows, "A_strong50", "B_v1", "SECONDARY: B v1 vs A_strong@50 (same delay time)", samples)
    spikes(rows, ["B_draft", "B_v1", "A_strong50"], samples)
