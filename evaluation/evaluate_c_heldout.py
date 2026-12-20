"""Evaluation E3b: confirmation of C-4.1 (C_LAYERS) on held-out songs only.

    python -m evaluation.evaluate_c_heldout --e3 runs/c4_eval_20261105_1908.csv     # the real run (val + test songs)
    python -m evaluation.evaluate_c_heldout --split train --quick                    # mechanics check, training songs

E3 (evaluate_c.py) found C-plan's readability loss; its fix (two layers, RESOLVE, intensity
budget 0.10, symmetric RELEASE; F52, F53) was chosen on training songs, so confirmation must
come from songs that played no part in it: EMOPIA's official val + test songs (64). Run once
on them, after the hypotheses below were written down (F53). --split train only tests the
mechanics without touching held-out songs.

Inputs as in E3: every clip and transition keeps its E3 seed, so B v1, C-beat and C-plan must
reproduce E3's rows exactly; --e3 <csv> checks it (same code, same inputs, same numbers).

CONDITIONS  B v1, C-beat, C-plan (C-4 as evaluated in E3), C-layers (C-4.1)

hypotheses and margins, fixed before the run (notes/thesis_findings.md F53), same margins as E3
  H2b (primary) guard rails, NON-INFERIORITY C-layers vs B v1 (lower end of the 95% CI of
      C - B above -margin): readable (steady) 1.0 pp; music r speed / density 0.02;
      palette jitter +0.001 (upper end); readable after a transition (4-10 s) 2.0 pp.
  H1b development: C-layers has higher diversity (Vendi) than C-beat.
  Reported, not tested: C-layers - C-plan (what the fix changes), intensity layer time, energy
  coupling (energy_r), BUILD, RELEASE and RESOLVE plans per minute, plan starts on a note,
  t50 / IAE10 on transitions.
Metrics exactly as in evaluate_c.py. Per-run results: runs/c4b_<split>_<date>.csv.
"""

import argparse
import csv
import math
import multiprocessing
import os
import statistics
from datetime import datetime

import numpy as np

from evaluation.evaluate_c import HERE, boot_ci, run_one
from evaluation.evaluate_emopia import cross_song_pairs
from sources.emopia import load_clips, official_split, transition_pairs

CONDITIONS = ("B v1", "C-beat", "C-plan", "C-layers")
SPLITS = {"heldout": ("val", "test"), "train": ("train",)}


def jobs_for(split, quick):
    """E3's job list (same order, same seeds), keeping only runs whose clips all come from `split`."""
    clips, songs = load_clips(), official_split()
    allowed = SPLITS[split]
    steady = sorted(c.id for c in clips.values() if not c.conflict)
    jobs = [("steady", [c], 2000 + i, CONDITIONS) for i, c in enumerate(steady)]
    j = 0
    for kind, pairs in {**transition_pairs(), "cross_song": cross_song_pairs()}.items():
        for p in pairs:
            jobs.append((kind, list(p), 3000 + j, CONDITIONS))
            j += 1
    jobs = [x for x in jobs if all(songs.get(clips[c].song) in allowed for c in x[1])]
    return jobs[::10] if quick else jobs


def check_against_e3(rows, path):
    """Same clip + same seed + same condition -> E3's numbers must come back exactly."""
    e3 = {}
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            e3[(r["condition"], r["run"], int(r["seed"]))] = r
    worst, n = 0.0, 0
    for r in rows:
        old = e3.get((r["condition"], r["run"], r["seed"]))
        if old is None:
            continue
        for key in ("readable", "vendi", "jitter", "readable_after", "music_r_spd"):
            if key in r and old.get(key) not in (None, ""):
                worst = max(worst, abs(float(old[key]) - float(r[key])))
                n += 1
    print(f"\nCONSISTENCY with E3 ({path}): {n} values compared, biggest difference {worst:.1e} "
          f"-> {'OK' if n and worst < 1e-9 else 'CHECK!'}")


def main():
    """Run E3b on one split (--split, held-out by default), optionally check it against the E3 csv
    (--e3), write runs/c4b_<split>_<date>.csv and print the tables and the hypothesis tests.
    """
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=tuple(SPLITS), default="heldout")
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--e3", help="E3 per-run csv, to check that B v1 / C-beat / C-plan reproduce it")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    args = ap.parse_args()

    jobs = jobs_for(args.split, args.quick)
    n_steady = sum(j[0] == "steady" for j in jobs)
    print(f"{args.split}: {n_steady} steady clips + {len(jobs) - n_steady} transitions, "
          f"{len(CONDITIONS)} conditions, {args.workers} workers.", flush=True)

    rows, t0 = [], datetime.now()
    with multiprocessing.get_context("spawn").Pool(args.workers) as pool:
        for n, res in enumerate(pool.imap(run_one, jobs, chunksize=2), 1):
            rows += res
            if n % 50 == 0 or n == len(jobs):
                print(f"  {n:5d}/{len(jobs)} runs  ({(datetime.now() - t0).seconds} s)", flush=True)

    out = HERE / "runs" / f"c4b_{args.split}_{datetime.now():%Y%m%d_%H%M}{'_quick' if args.quick else ''}.csv"
    keys = sorted({k for r in rows for k in r} - {"condition", "set", "run", "seed"})
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["condition", "set", "run", "seed", *keys])
        w.writeheader()
        w.writerows(rows)
    print(f"Per-run results: {out.relative_to(HERE)}")
    if args.e3:
        check_against_e3(rows, args.e3)

    S, T = {"steady"}, {r["set"] for r in rows} - {"steady"}

    def values(cond, kinds, key):
        return [r[key] for r in rows if r["condition"] == cond and r["set"] in kinds and key in r
                and not (isinstance(r[key], float) and math.isnan(r[key]))]

    def mean(cond, kinds, key):
        v = values(cond, kinds, key)
        return statistics.mean(v) if v else math.nan

    def paired(a, b, kinds, key):
        by = {}
        for r in rows:
            if r["set"] in kinds and key in r and r["condition"] in (a, b) and not (
                    isinstance(r[key], float) and math.isnan(r[key])):
                by.setdefault((r["run"], r["seed"]), {})[r["condition"]] = r[key]
        return [v[a] - v[b] for v in by.values() if len(v) == 2]

    def table(title, conds, kinds, cols, width, median_keys=()):
        print(f"\n{title}")
        print(f"{'':13s}" + "".join(f"{c[1]:>{width}s}" for c in cols))
        for cond in conds:
            print(f"{cond:13s}" + "".join(
                f"{(statistics.median(values(cond, kinds, c[0])) if c[0] in median_keys else mean(cond, kinds, c[0])):{width}.4f}"
                for c in cols))

    table(f"STEADY ({n_steady} clips): mean over clips", CONDITIONS, S,
          [("vendi", "diversity"), ("readable", "readable"), ("music_r_spd", "music r spd"),
           ("music_r_den", "music r den"), ("jitter", "jitter pal"), ("effort", "effort/min"),
           ("off_size", "offset size"), ("intensity_time", "intens. time")], 13)
    table("AGENT (steady clips): mean over clips", CONDITIONS[2:], S,
          [("plans_min", "plans/min"), ("build_min", "BUILD/min"), ("release_min", "RELEASE/min"),
           ("resolve_min", "RESOLVE/min"),
           ("switch_min", "switches/min"), ("novalid_min", "no valid/min"), ("start_on_note", "start on note"),
           ("start_chance", "chance"), ("energy_r", "energy r")], 14)
    if T:
        table(f"TRANSITIONS ({len(jobs) - n_steady}): mean over runs (t50 = median)", CONDITIONS, T,
              [("t50_pal", "t50 pal"), ("t50_spd", "t50 spd"), ("iae10_pal", "IAE10 pal"),
               ("iae10_spd", "IAE10 spd"), ("readable_after", "readable after")], 15,
              median_keys=("t50_pal", "t50_spd"))

    rng = np.random.default_rng(0)
    print("\nHYPOTHESES (paired bootstrap 95% CI of the mean difference)")
    print("  H2b non-inferiority C-layers vs B v1 (margin):")
    for kinds, key, margin, higher_better in ((S, "readable", 0.01, True), (S, "music_r_spd", 0.02, True),
                                              (S, "music_r_den", 0.02, True), (S, "jitter", 0.001, False),
                                              (T, "readable_after", 0.02, True)):
        d = paired("C-layers", "B v1", kinds, key)
        if len(d) < 2:
            continue
        lo, hi = boot_ci(d, rng)
        ok = lo > -margin if higher_better else hi < margin
        print(f"     {key:15s} {statistics.mean(d):+.4f} [{lo:+.4f}, {hi:+.4f}]  margin {margin}  "
              f"-> {'NON-INFERIOR' if ok else 'NOT shown'}")
    d = paired("C-layers", "C-beat", S, "vendi")
    lo, hi = boot_ci(d, rng)
    print(f"  H1b diversity C-layers - C-beat: {statistics.mean(d):+.3f} [{lo:+.3f}, {hi:+.3f}]  "
          f"-> {'SUPPORTED' if lo > 0 else 'NOT supported'}")
    print("  Reported: C-layers - C-plan (what the fix changes)")
    for kinds, key in ((S, "readable"), (S, "vendi"), (S, "intensity_time"), (S, "energy_r"),
                       (S, "music_r_den"), (T, "readable_after")):
        d = paired("C-layers", "C-plan", kinds, key)
        if len(d) < 2:
            continue
        lo, hi = boot_ci(d, rng)
        print(f"     {key:15s} {statistics.mean(d):+.4f} [{lo:+.4f}, {hi:+.4f}]")
    print("  Reported: C-plan vs B v1 on the same runs (E3's loss, for comparison)")
    d = paired("C-plan", "B v1", S, "readable")
    lo, hi = boot_ci(d, rng)
    print(f"     {'readable':15s} {statistics.mean(d):+.4f} [{lo:+.4f}, {hi:+.4f}]")


if __name__ == "__main__":
    main()
