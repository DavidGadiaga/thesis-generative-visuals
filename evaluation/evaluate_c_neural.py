"""Evaluation E6 (F69, test T2): C-neural (plans judged on the predicted image) vs C v1, at control level.

    python -m evaluation.evaluate_c_neural --split train --quick  # every 10th input, to check that it works
    python -m evaluation.evaluate_c_neural --split train          # training songs (first)
    python -m evaluation.evaluate_c_neural --split heldout        # confirmation, run once (val + test songs)

Same inputs, seeds and metric code as E5 (evaluate_c_multi.py): every clean steady clip of the split (seeds
2000+) and the 120 A-B-A playlists (seeds 4000+). Conditions: C v1 (C_MEMORY) and C-neural
(controllers/agentic/perceptual.py: C v1 with the perceptual critic of F69). C-neural runs on the CPU, one
thread per worker, the final model loaded once per worker.

H11 (F69), non-inferiority of C-neural against C v1 with the margins of E5: steady readable 1 pp, music r
speed / density 0.02, palette jitter +0.001; A-B-A readable 1 pp, readable after a change 2 pp. Paired
bootstrap, 10,000 resamples, seed 0. Reported, not tested: Vendi, identity, offset size and path, effort,
moves per minute by goal, the image test (plans rejected by the image limits, visible change V of the
development plans judged). Per-run results: runs/c7_<split>_<date>.csv.
"""

import argparse
import csv
import math
import multiprocessing
import os
import statistics
from collections import Counter
from datetime import datetime

import numpy as np

from evaluation import evaluate_c as E
from evaluation import evaluate_c_memory as EM
from controllers.agentic.agent import C_MEMORY
from sources.emopia import load_clips, official_split

E.CONFIGS.update({"C v1": C_MEMORY})
CONDITIONS = ("C v1", "C-neural")
SPLITS = {"heldout": ("val", "test"), "train": ("train",)}
GOALS = ("DEVELOP", "CONTRAST", "BUILD", "RELEASE", "RESOLVE", "RETURN")

_last = {}                                   # the controller of the last run of each condition


def _make(name):
    if name == "C-neural":                   # imported here, in the worker: it loads PyTorch and the model
        from controllers.agentic.perceptual import CNeuralController
        return CNeuralController()
    return _plain_make(name)


def _run_and_keep(frames, name):
    ctrl, sent, offs = _plain_run(frames, name)
    _last[name] = (ctrl, frames[-1].t / 60)
    return ctrl, sent, offs


_plain_make, _plain_run = E.make, E.run
E.make = _make                               # the E3 / E4 metric code, unchanged, now knows C-neural
E.run = EM.run = _run_and_keep


def agent_stats(ctrl, minutes) -> dict:
    """Moves adopted per minute by goal and, for C-neural, the image test."""
    adopted = Counter(d["plan"].split()[0] for d in ctrl.decisions if d["plan"])
    out = {f"{g.lower()}_min": adopted[g] / minutes for g in GOALS}
    critic = ctrl._critic
    if hasattr(critic, "visible"):
        v = [x for _, x in critic.visible]
        out["image_rejected_min"] = sum(critic.image_rejected.values()) / minutes
        out["visible_judged_min"] = len(v) / minutes
        if v:
            out["visible_median"] = float(np.median(v))
            out["visible_full"] = float(np.mean(np.array(v) >= 1))
    return out


def _init_worker():
    import torch
    torch.set_num_threads(1)                 # one thread per worker: the workers already fill the CPU


def job(args):
    kind, playlist, seed = args
    if kind == "steady":
        rows = E.run_one(("steady", playlist, seed, CONDITIONS))
    else:
        rows = EM.run_long(("aba", playlist, seed, CONDITIONS))
    for r in rows:
        r.update(agent_stats(*_last[r["condition"]]))
    return rows


def main():
    """Run E6 on one split, write the per-run CSV, print the tables and test H11."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=tuple(SPLITS), default="train")
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    args = ap.parse_args()

    clips, songs = load_clips(), official_split()
    steady = sorted(c.id for c in clips.values() if not c.conflict)
    jobs = [("steady", [c], 2000 + i) for i, c in enumerate(steady) if songs.get(clips[c].song) in SPLITS[args.split]]
    jobs += [("aba", p, 4000 + i) for i, p in enumerate(EM.aba_playlists(args.split))]
    if args.quick:
        jobs = jobs[::10]
    jobs.sort(key=lambda j: -len(j[1]))
    n_s = sum(j[0] == "steady" for j in jobs)
    print(f"{args.split}: {n_s} steady clips + {len(jobs) - n_s} A-B-A playlists, {args.workers} workers. "
          f"Progress every 50 inputs.", flush=True)

    rows, t0 = [], datetime.now()
    with multiprocessing.get_context("spawn").Pool(args.workers, initializer=_init_worker) as pool:
        for n, res in enumerate(pool.imap_unordered(job, jobs), 1):
            rows += res
            if n % 50 == 0 or n == len(jobs):
                print(f"  {n:5d}/{len(jobs)} inputs  ({(datetime.now() - t0).seconds} s)", flush=True)
    rows.sort(key=lambda r: (r["set"], r["seed"], r["condition"]))   # fixed order -> same intervals every run

    out = E.HERE / "runs" / f"c7_{args.split}_{datetime.now():%Y%m%d_%H%M}{'_quick' if args.quick else ''}.csv"
    keys = sorted({k for r in rows for k in r} - {"condition", "set", "run", "seed"})
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["condition", "set", "run", "seed", *keys])
        w.writeheader()
        w.writerows(rows)
    print(f"Per-run results: {out.relative_to(E.HERE)}")

    def usable(r, key):
        return key in r and not (isinstance(r[key], float) and math.isnan(r[key]))

    def mean(cond, kind, key):
        v = [r[key] for r in rows if r["condition"] == cond and r["set"] == kind and usable(r, key)]
        return statistics.mean(v) if v else math.nan

    def paired(a, b, kind, key):
        by = {}
        for r in rows:
            if r["set"] == kind and r["condition"] in (a, b) and usable(r, key):
                by.setdefault((r["run"], r["seed"]), {})[r["condition"]] = r[key]
        return [v[a] - v[b] for v in by.values() if len(v) == 2]

    def table(title, kind, cols, width=12):
        print(f"\n{title}")
        print(f"{'':10s}" + "".join(f"{c[1]:>{width}s}" for c in cols))
        for cond in CONDITIONS:
            print(f"{cond:10s}" + "".join(f"{mean(cond, kind, c[0]):{width}.4f}" for c in cols))

    table(f"STEADY ({n_s} clips): mean over clips", "steady",
          [("vendi", "diversity"), ("readable", "readable"), ("music_r_spd", "music r spd"),
           ("music_r_den", "music r den"), ("jitter", "jitter pal"), ("effort", "effort/min"),
           ("off_size", "offset size"), ("off_path", "offset path"), ("energy_r", "energy r")])
    table(f"A-B-A ({len(jobs) - n_s} playlists): mean over playlists", "aba",
          [("identity", "identity"), ("recall_off", "recall"), ("distinct_off", "distinct"),
           ("vendi", "diversity"), ("readable", "readable"), ("readable_after", "read. after")])
    table("MOVES PER MINUTE AND THE IMAGE TEST (steady)", "steady",
          [(f"{g.lower()}_min", g.lower()) for g in GOALS]
          + [("image_rejected_min", "img rej/min"), ("visible_median", "V median"), ("visible_full", "V >= 1")])

    rng = np.random.default_rng(0)

    def ci(d):
        lo, hi = E.boot_ci(d, rng)
        return statistics.mean(d), lo, hi

    print("\nH11 non-inferiority C-neural vs C v1 (paired bootstrap 95% CI, margin)")
    for kind, key, margin, higher in (("steady", "readable", 0.01, True), ("steady", "music_r_spd", 0.02, True),
                                      ("steady", "music_r_den", 0.02, True), ("steady", "jitter", 0.001, False),
                                      ("aba", "readable", 0.01, True), ("aba", "readable_after", 0.02, True)):
        m, lo, hi = ci(paired("C-neural", "C v1", kind, key))
        ok = lo > -margin if higher else hi < margin
        print(f"    {kind:6s} {key:15s} {m:+.4f} [{lo:+.4f}, {hi:+.4f}]  margin {margin}  "
              f"-> {'NON-INFERIOR' if ok else 'NOT shown'}")
    print("  Reported: C-neural - C v1")
    for kind, key in (("steady", "vendi"), ("aba", "identity"), ("steady", "off_size"), ("steady", "off_path"),
                      ("steady", "effort"), ("steady", "develop_min"), ("steady", "contrast_min")):
        m, lo, hi = ci(paired("C-neural", "C v1", kind, key))
        print(f"    {kind:6s} {key:15s} {m:+.4f} [{lo:+.4f}, {hi:+.4f}]")


if __name__ == "__main__":
    main()
