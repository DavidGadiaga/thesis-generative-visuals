"""Sensitivity of C v1 (C_MEMORY) to its engineering numbers: one at a time, training songs only.

    python -m evaluation.sensitivity_c              # 42 variants + C v1 on training songs (~30-45 min)
    python -m evaluation.sensitivity_c --quick      # every 10th input, to check that it works

why. Most of C's numbers are engineering choices (weights, durations, amplitudes, thresholds). An
examiner may ask "why 0.5?". This screening answers: do the conclusions depend on these choices?
Each number is moved to a lower and a higher value (about x0.5 and x1.5, or 0 = "that term off"),
all others stay at C v1's values. Like B's one-at-a-time screening (F30), but for C.
It is a robustness report, not a tuning step: C v1 stays as it is unless a claim already fails at the
default (it does not: E3b, E4). Held-out songs are not used.

inputs (training songs, same seeds as E3 / E4)
  steady   every 2nd clean training clip (414), seeds 2000+ as in E3
  aba      the 120 training playlists A1 -> B -> A2 of E4, seeds 4000+
claims checked for every variant (paired bootstrap 95% CI, 10,000 resamples)
  S-read   steady readable not worse than B v1 by more than 1 pp      (E3b H2b)
  S-div    steady diversity (Vendi) higher than C-beat                  (E3b H1b)
  A-id     A-B-A identity > 0: same emotion closer than different ones  (E4, C-memory's own level)
  A-read   A-B-A readable not worse than B v1 by more than 1 pp         (E4 H6)
  music    music r speed / density not worse than B v1 by more than 0.02, steady clips
Output: runs/sensitivity_c_<date>.csv (one row per variant x claim) + the table below.
"""

import argparse
import csv
import math
import multiprocessing
import os
import statistics
from dataclasses import replace
from datetime import datetime

import numpy as np

from controllers.agentic.agent import C_MEMORY
from evaluation.evaluate_c import CONFIGS, HERE, boot_ci, run_one
from evaluation.evaluate_c_memory import aba_playlists, run_long
from sources.emopia import load_clips, official_split

DEFAULT = "C v1 (default)"


def changed(cfg, path, value):
    """C v1 with one number changed. path = 'field' or 'part.field' (part = planner, critic, memory);
    'budget' = the intensity budget, which sets three numbers together (BUILD / RELEASE steps,
    the critic's radius for them and the arousal change that counts as a full BUILD)."""
    if path == "budget":
        return replace(cfg, planner=replace(cfg.planner, build_steps=(value / 2, value)),
                       critic=replace(cfg.critic, radius_intensity=value, desired_arousal=value))
    part, _, field = path.rpartition(".")
    if not part:
        return replace(cfg, **{field: value})
    return replace(cfg, **{part: replace(getattr(cfg, part), **{field: value})})


# (group, name, path, low, high); C v1's value in the trailing comment
SWEEP = [
    ("development", "amplitudes", "planner.amplitudes", (0.03, 0.06), (0.09, 0.18)),   # (0.06, 0.12)
    ("development", "move time", "planner.move_time", 2.0, 6.0),                      # 4 s
    ("development", "dwell", "planner.dwell", 1.5, 6.0),                              # 3 s
    ("development", "settle", "planner.settle", 2.0, 6.0),                            # 4 s
    ("development", "commit margin", "planner.commit_margin", 0.05, 0.30),            # 0.15
    ("development", "max offset", "planner.max_offset", 0.15, 0.25),                  # 0.20
    ("critic", "w beat", "critic.w_beat", 0.0, 0.6),                                  # 0.3
    ("critic", "w balance", "critic.w_balance", 0.0, 1.0),                            # 0.5
    ("critic", "w effort", "critic.w_effort", 0.0, 0.4),                              # 0.2
    ("critic", "w reversal", "critic.w_reversal", 0.0, 1.0),                          # 0.5
    ("critic", "radius neutral", "critic.radius_neutral", 0.025, 0.10),               # 0.05
    ("intensity", "trend threshold", "planner.trend_threshold", 0.03, 0.06),          # 0.045 (p80)
    ("intensity", "budget", "budget", 0.05, 0.15),                                    # 0.10 (derived)
    ("memory", "w identity", "critic.w_identity", 0.25, 1.0),                         # 0.5
    ("memory", "identity ref", "critic.identity_ref", 0.10, 0.20),                    # 0.15
    ("memory", "min section", "memory.min_section", 6.0, 15.0),                       # 10 s
    ("memory", "motif eps", "memory.eps", 0.01, 0.04),                                # 0.02
    ("memory", "return min", "memory.return_min", 0.015, 0.06),                       # 0.03
    ("timing", "beat wait max", "beat_wait_max", 0.4, 0.8),                           # 0.6 s
    ("timing", "beat min conf", "beat_min_confidence", 0.5, 0.7),                     # 0.6
    ("timing", "replan every", "replan_every", 0.5, 2.0),                             # 1 s
]

VARIANTS = {DEFAULT: ("default", C_MEMORY)}
for group, name, path, low, high in SWEEP:
    VARIANTS[f"{name} low"] = (group, changed(C_MEMORY, path, low))
    VARIANTS[f"{name} high"] = (group, changed(C_MEMORY, path, high))
CONFIGS.update({name: cfg for name, (_, cfg) in VARIANTS.items()})
REFERENCES = ("B v1", "C-beat")
CONDITIONS = REFERENCES + tuple(VARIANTS)


def job(args):
    kind, playlist, seed = args
    if kind == "steady":
        return run_one(("steady", playlist, seed, CONDITIONS))
    return run_long(("aba", playlist, seed, ("B v1",) + tuple(VARIANTS)))



def main():
    """Run C v1 with each engineering number at its low and high value on training songs, write
    runs/sensitivity_c_<date>.csv and print which of the six claims hold in every setting.
    """
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    args = ap.parse_args()

    clips, songs = load_clips(), official_split()
    steady = sorted(c.id for c in clips.values() if not c.conflict)
    jobs = [("steady", [c], 2000 + i) for i, c in enumerate(steady)
            if songs.get(clips[c].song) == "train"][::2]
    jobs += [("aba", p, 4000 + i) for i, p in enumerate(aba_playlists("train"))]
    if args.quick:
        jobs = jobs[::10]
    jobs.sort(key=lambda j: -len(j[1]))                       # long playlists first (load balance)
    n_s = sum(j[0] == "steady" for j in jobs)
    print(f"training songs: {n_s} steady clips + {len(jobs) - n_s} A-B-A playlists, {len(VARIANTS)} variants "
          f"of C v1, {args.workers} workers. Progress every 50 inputs.", flush=True)

    rows, t0 = [], datetime.now()
    with multiprocessing.get_context("spawn").Pool(args.workers) as pool:
        for n, res in enumerate(pool.imap_unordered(job, jobs), 1):
            rows += res
            if n % 50 == 0 or n == len(jobs):
                print(f"  {n:5d}/{len(jobs)} inputs  ({(datetime.now() - t0).seconds} s)", flush=True)
    rows.sort(key=lambda r: (r["set"], r["seed"], r["condition"]))   # fixed order -> same CIs every run

    def paired(a, b, kind, key):
        by = {}
        for r in rows:
            if r["set"] == kind and r["condition"] in (a, b) and key in r and not (
                    isinstance(r[key], float) and math.isnan(r[key])):
                by.setdefault((r["run"], r["seed"]), {})[r["condition"]] = r[key]
        return [v[a] - v[b] for v in by.values() if len(v) == 2]

    rng = np.random.default_rng(0)
    claims = []                                               # (variant, claim, mean, lo, hi, holds)
    for name, (group, _) in VARIANTS.items():
        tests = (("S-read", paired(name, "B v1", "steady", "readable"), -0.01),
                 ("S-div", paired(name, "C-beat", "steady", "vendi"), 0.0),
                 ("A-id", [r["identity"] for r in rows if r["set"] == "aba" and r["condition"] == name
                           and not math.isnan(r["identity"])], 0.0),
                 ("A-read", paired(name, "B v1", "aba", "readable"), -0.01),
                 ("music spd", paired(name, "B v1", "steady", "music_r_spd"), -0.02),
                 ("music den", paired(name, "B v1", "steady", "music_r_den"), -0.02))
        for claim, d, bound in tests:
            lo, hi = boot_ci(d, rng)
            claims.append({"variant": name, "group": group, "claim": claim, "mean": statistics.mean(d),
                           "lo": lo, "hi": hi, "holds": lo > bound})

    out = HERE / "runs" / f"sensitivity_c_{datetime.now():%Y%m%d_%H%M}{'_quick' if args.quick else ''}.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(claims[0]))
        w.writeheader()
        w.writerows(claims)
    print(f"Claims per variant: {out.relative_to(HERE)}")
    
    get = {(c["variant"], c["claim"]): c for c in claims}
    print("\nC v1 SENSITIVITY (training songs): mean [lower end of the 95% CI]; x = claim NOT held")
    head = ("steady readable-B", "steady Vendi-Cbeat", "A-B-A identity", "A-B-A readable-B", "music r-B (worst)")
    print(f"{'':22s}" + "".join(f"{h:>22s}" for h in head) + "   claims")
    for name, (group, _) in VARIANTS.items():
        cells = []
        for claim, scale in (("S-read", 100), ("S-div", 1), ("A-id", 1), ("A-read", 100)):
            c = get[(name, claim)]
            cells.append(f"{c['mean'] * scale:+9.3f} [{c['lo'] * scale:+7.3f}]{' ' if c['holds'] else 'x'}")
        m = min((get[(name, "music spd")], get[(name, "music den")]), key=lambda c: c["lo"])
        held = get[(name, "music spd")]["holds"] and get[(name, "music den")]["holds"]
        cells.append(f"{m['mean']:+9.4f} [{m['lo']:+7.4f}]{' ' if held else 'x'}")
        n_ok = sum(get[(name, c)]["holds"] for c in ("S-read", "S-div", "A-id", "A-read", "music spd", "music den"))
        print(f"{name:22s}" + "".join(f"{c:>22s}" for c in cells) + f"   {n_ok}/6")
    failed = sorted({c["variant"] for c in claims if not c["holds"]})
    print(f"\nAll 6 claims hold in {len(VARIANTS) - len(failed)} of {len(VARIANTS)} settings."
          + (f" Not in: {', '.join(failed)}." if failed else ""))
    print("Units: readable in percentage points, Vendi in effective looks, identity and music r as is.")


if __name__ == "__main__":
    main()