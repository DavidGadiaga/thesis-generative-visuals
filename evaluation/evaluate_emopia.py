"""Evaluation E1: A, B v1, A_strong@50 and A_strong@90 on EMOPIA (real piano MIDI, real labels).

    python -m evaluation.evaluate_emopia                 # main run, level 0.5: 1,019 clips + 246 transitions
    python -m evaluation.evaluate_emopia --level 0.3     # same runs, quadrants encoded as (+-0.3, +-0.3)
    python -m evaluation.evaluate_emopia --level 0.7
    python -m evaluation.evaluate_emopia --quick         # small subset, to check that it works

Runs in parallel on all CPU cores but one (--workers to change); results are identical to a
serial run because every run has its own fixed seed.

Same controllers, same smoother and same simulated Part I (2 Hz, noise sd 0.1) as Evaluation v1.1.
What is new: the MUSIC is real (loudness and onsets from the MIDI) and the emotion follows the
real EMOPIA labels (quadrant -> (+-0.5, +-0.5), our encoding, see F40).

The ideal target now includes the real music: ideal(t) = A's mapping of the true emotion and the
music at t. So a control that moves with the music is not penalised; only errors are.

1. STEADY: every clean clip alone (1,019, label constant). From 5 s on (warm-up excluded):
     palette   fluct = std of the sent value; bias = |mean(sent - ideal)|   (valence only, no music)
     speed, density   MAE and CCC against the ideal (arousal + real loudness)
     B only    false HOLD->TRACK entries per minute and fraction of time in TRACK (whole clip)
2. TRANSITIONS: pairs of clips, the label changes at the boundary. Three sets:
     natural     back-to-back clips of the same song (26)
     same_song   consecutive clips of the same song, the gap between them skipped (100)
     cross_song  clips of different songs, 10 per ordered quadrant pair (120, constructed, seed 0)
   On the channel whose emotion changes (palette if valence changes, speed if arousal changes):
     t50      time after the boundary to reach 50% of the change (progress measured against the
              ideal with the same real music, so only the emotion part counts)
     follow5  share of transitions reaching 50% within 5 s
     IAE10    mean |sent - ideal| in the 10 s after the boundary (lower = followed sooner and closer)
   The label jumps instantly while real music changes gradually (F40); the instant step is the
   only ground truth we have, and it is the same target for every condition.

Seeds never used before: 2000+ for the steady clips, 3000+ for the transitions.
Paired comparisons (same clip, same seed = same noise): bootstrap 95% CI of the mean difference.
Per-run results: runs/emopia_eval_<date>.csv.
"""

import argparse
import csv
import math
import multiprocessing
import os
import random
import statistics
import time
from datetime import datetime
from pathlib import Path

from evaluation.compare_conditions import FPS, a_strong_factors, ccc, ideal, tau_for
from controllers import B_V1, ReactiveController, StatefulController
from core import Smoother, VisualAction
from sources.emopia import SIGNS, EmopiaSource, load_clips, transition_pairs

HERE = Path(__file__).resolve().parent.parent
WARMUP = 5.0          # s excluded at the start of every clip (all controls start at 0.5)
WINDOW = 10.0         # s after a boundary used for t50 and IAE10
FOLLOW = 5.0          # s, "followed" if 50% is reached within this time
BOOT = 10_000


def cross_song_pairs(per_pair=10, seed=0):
    """Constructed transitions: for each ordered quadrant pair (12), `per_pair` random clean clip
    pairs from different songs. Seeded, so the set is fixed."""
    clips = [c for c in load_clips().values() if not c.conflict]
    by_q = {q: sorted((c for c in clips if c.quadrant == q), key=lambda c: c.id) for q in "1234"}
    rng = random.Random(seed)
    pairs = []
    for qa in "1234":
        for qb in "1234":
            if qa == qb:
                continue
            for _ in range(per_pair):
                a = rng.choice(by_q[qa])
                b = rng.choice([c for c in by_q[qb] if c.song != a.song])
                pairs.append((a.id, b.id))
    return pairs


def frames_of(src):
    """Everything the controllers and the metrics need, computed once per run."""
    frames = [src.read(i / FPS) for i in range(int(src.duration * FPS) + 1)]
    truth = [src.true_emotion(f.t) for f in frames]
    ideals = [ideal(tv, f.loudness, f.onset) for tv, f in zip(truth, frames)]
    return frames, truth, ideals


def drive(frames, make_controller, tau):
    """Run one controller through the shared smoother; return sent actions and B's modes."""
    ctrl = make_controller()
    ctrl.reset()
    smoother = Smoother(tau)
    current = VisualAction()
    sent, modes = [], []
    for f in frames:
        current = smoother(ctrl.act(f, current), f.t)
        sent.append(current)
        info = getattr(ctrl, "info", {})
        modes.append(tuple(info.get(d, {}).get("mode") for d in ("valence", "arousal")))
    return sent, modes


def steady_metrics(frames, ideals, sent, modes):
    """Metrics of one steady clip after WARMUP s.

    Palette fluctuation and bias against the ideal mapping (palette carries no music), MAE and CCC
    of speed and density, and B's false HOLD->TRACK entries per minute and share of time in TRACK
    (nan for A and A_strong, which have no modes).
    """
    keep = [i for i, f in enumerate(frames) if f.t >= WARMUP]
    m = {}
    pal = [sent[i].palette for i in keep]
    m["fluct_pal"] = statistics.pstdev(pal)
    m["bias_pal"] = abs(statistics.mean(sent[i].palette - ideals[i].palette for i in keep))
    for ch, short in (("speed", "spd"), ("density", "den")):
        s = [getattr(sent[i], ch) for i in keep]
        g = [getattr(ideals[i], ch) for i in keep]
        m[f"mae_{short}"] = statistics.mean(abs(a - b) for a, b in zip(s, g))
        m[f"ccc_{short}"] = ccc(s, g)
    minutes = frames[-1].t / 60
    for k, dim in enumerate(("V", "A")):
        md = [x[k] for x in modes]
        if md[-1] is None:                       # A and A_strong have no modes
            m[f"false_{dim}"] = m[f"track_{dim}"] = math.nan
            continue
        m[f"false_{dim}"] = sum(a == "HOLD" and b == "TRACK" for a, b in zip(md, md[1:])) / minutes
        m[f"track_{dim}"] = md.count("TRACK") / len(md)
    return m


def transition_metrics(src, frames, truth, sent):
    """t50, follow5, IAE10 on palette (if valence changes) and speed (if arousal changes)."""
    b = src.boundaries[0]
    before = src.true_emotion(b - 1e-6)
    after = src.true_emotion(b)
    m = {}
    for ch, short, k in (("palette", "pal", 0), ("speed", "spd", 1)):
        if before[k] == after[k]:
            continue
        idx = [i for i, f in enumerate(frames) if b <= f.t < b + WINDOW]
        t50 = math.nan
        for i in idx:
            f = frames[i]
            lo = getattr(ideal(before, f.loudness, f.onset), ch)
            hi = getattr(ideal(after, f.loudness, f.onset), ch)
            if (getattr(sent[i], ch) - lo) / (hi - lo) >= 0.5:
                t50 = f.t - b
                break
        m[f"t50_{short}"] = t50
        m[f"follow5_{short}"] = float(not math.isnan(t50) and t50 <= FOLLOW)
        m[f"iae10_{short}"] = statistics.mean(
            abs(getattr(sent[i], ch) - getattr(ideal(after, frames[i].loudness, frames[i].onset), ch))
            for i in idx)
    return m


def _make_b_v1():
    return StatefulController(B_V1)


def make_conditions(factors):
    """factors = ((kv50, ka50), (kv90, ka90)) from a_strong_factors, computed once in main()."""
    (kv50, ka50), (kv90, ka90) = factors
    return {"A": (ReactiveController, None),
            "B v1": (_make_b_v1, None),
            "A_strong@50": (ReactiveController, tau_for(kv50, ka50)),
            "A_strong@90": (ReactiveController, tau_for(kv90, ka90))}


_CONDITIONS, _LEVEL = None, None


def _init_worker(factors, level):
    global _CONDITIONS, _LEVEL
    _CONDITIONS, _LEVEL = make_conditions(factors), level


def run_one(job):
    """One playlist, all conditions on the same frames (same music, same noise)."""
    kind, playlist, seed = job
    src = EmopiaSource(playlist, seed=seed, level=_LEVEL)
    frames, truth, ideals = frames_of(src)
    out = []
    for cname, (make, tau) in _CONDITIONS.items():
        sent, modes = drive(frames, make, tau)
        m = (steady_metrics(frames, ideals, sent, modes) if kind == "steady"
             else transition_metrics(src, frames, truth, sent))
        out.append({"condition": cname, "set": kind, "run": "+".join(playlist), "seed": seed, **m})
    return out


def boot_ci(diffs, rng):
    """Percentile bootstrap of the mean (numpy, so 10,000 resamples of 1,019 runs take < 1 s)."""
    import numpy as np
    d = np.asarray(diffs)
    means = np.sort(d[rng.integers(0, len(d), size=(BOOT, len(d)), dtype=np.int32)].mean(axis=1))
    return float(means[int(0.025 * BOOT)]), float(means[int(0.975 * BOOT) - 1])


def main():
    """Run E1 (--quick, --level for the quadrant encoding, --workers), write the per-run csv to
    runs/ and print the steady and transition tables and the paired B v1 differences.
    """
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="small subset to test the script")
    ap.add_argument("--level", type=float, default=0.5, help="quadrant encoding (+-level, +-level)")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    args = ap.parse_args()
    t_all = time.time()

    factors = (a_strong_factors(0.5), a_strong_factors(0.9))
    conditions = make_conditions(factors)
    for lvl, (kv, ka) in zip((50, 90), factors):
        print(f"A_strong@{lvl} factors: x{kv:.1f} valence controls, x{ka:.1f} arousal controls", flush=True)

    steady = sorted(c.id for c in load_clips().values() if not c.conflict)
    sets = {**transition_pairs(), "cross_song": cross_song_pairs()}
    if args.quick:
        steady = steady[::50]
        sets = {k: v[::max(1, len(v) // 6)] for k, v in sets.items()}
    runs = [("steady", [c], 2000 + i) for i, c in enumerate(steady)]
    j = 0
    for name, pairs in sets.items():
        for p in pairs:
            runs.append((name, list(p), 3000 + j))
            j += 1
    print(f"Level {args.level}: {len(steady)} steady clips + {len(runs) - len(steady)} transitions, "
          f"{len(conditions)} conditions, {args.workers} workers. Progress every 100 runs.", flush=True)

    rows = []
    # "spawn" = how Windows starts processes; used everywhere so behaviour is the same on every OS
    ctx = multiprocessing.get_context("spawn")
    with ctx.Pool(args.workers, initializer=_init_worker, initargs=(factors, args.level)) as pool:
        for n, result in enumerate(pool.imap(run_one, runs, chunksize=4), 1):   # imap keeps the order
            rows += result
            if n % 100 == 0 or n == len(runs):
                print(f"  {n:5d}/{len(runs)} runs  ({time.time() - t_all:4.0f} s)", flush=True)

    out = HERE / "runs" / (f"emopia_eval_L{args.level}_{datetime.now():%Y%m%d_%H%M}"
                           f"{'_quick' if args.quick else ''}.csv")
    keys = sorted({k for r in rows for k in r} - {"condition", "set", "run", "seed"})
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["condition", "set", "run", "seed", *keys])
        w.writeheader()
        w.writerows(rows)

    def avg(cond, kind, key, how=statistics.mean):
        v = [r[key] for r in rows if r["condition"] == cond and r["set"] == kind
             and key in r and not math.isnan(r[key])]
        return how(v) if v else math.nan

    def table(title, kind, cols, how=None):
        print(f"\n{title}")
        print(f"{'condition':14s}" + "".join(f"{c[1]:>11s}" for c in cols))
        for cond in conditions:
            print(f"{cond:14s}" + "".join(
                f"{avg(cond, kind, c[0], (how or {}).get(c[0], statistics.mean)):11.3f}" for c in cols))

    print(f"\nTotal time {time.time() - t_all:.0f} s. Per-run results: {out.relative_to(HERE)}")
    print(f"Quadrant encoding: (+-{args.level}, +-{args.level})")
    table(f"STEADY: {len(steady)} clips alone, label constant, real music (from {WARMUP:.0f} s)", "steady",
          [("fluct_pal", "fluct pal"), ("bias_pal", "bias pal"), ("mae_spd", "MAE spd"),
           ("ccc_spd", "CCC spd"), ("mae_den", "MAE den"), ("ccc_den", "CCC den"),
           ("false_V", "false/min V"), ("false_A", "false/min A"),
           ("track_V", "TRACK fr V"), ("track_A", "TRACK fr A")])
    med = {"t50_pal": statistics.median, "t50_spd": statistics.median}
    for kind, pairs in sets.items():
        n_pal = sum(1 for r in rows if r["condition"] == "A" and r["set"] == kind and "t50_pal" in r)
        n_spd = sum(1 for r in rows if r["condition"] == "A" and r["set"] == kind and "t50_spd" in r)
        table(f"TRANSITIONS {kind}: {len(pairs)} pairs ({n_pal} change valence, {n_spd} change arousal)."
              " t50 = median s", kind,
              [("t50_pal", "t50 pal"), ("follow5_pal", "follow pal"), ("iae10_pal", "IAE10 pal"),
               ("t50_spd", "t50 spd"), ("follow5_spd", "follow spd"), ("iae10_spd", "IAE10 spd")], med)

    # paired differences B v1 - other, over runs (same clip, same seed)
    import numpy as np
    checks = [("steady", "fluct_pal", False), ("steady", "bias_pal", False),
              ("steady", "mae_spd", False), ("steady", "ccc_spd", True),
              ("steady", "mae_den", False), ("steady", "ccc_den", True)]
    for kind in sets:
        checks += [(kind, "iae10_pal", False), (kind, "iae10_spd", False)]
    print("\nPAIRED: B v1 minus the other condition, mean over runs [bootstrap 95% CI]")
    for other in ("A", "A_strong@50", "A_strong@90"):
        rng = np.random.default_rng(0)            # fixed: same CIs every run
        print(f"  vs {other}")
        for kind, key, higher_better in checks:
            mine = {(r["run"], r["seed"]): r[key] for r in rows
                    if r["condition"] == "B v1" and r["set"] == kind and key in r}
            theirs = {(r["run"], r["seed"]): r[key] for r in rows
                      if r["condition"] == other and r["set"] == kind and key in r}
            d = [mine[k] - theirs[k] for k in mine if k in theirs]
            if len(d) < 2:
                continue
            lo, hi = boot_ci(d, rng)
            good = (lo > 0) if higher_better else (hi < 0)
            bad = (hi < 0) if higher_better else (lo > 0)
            tag = "B better" if good else "B worse" if bad else "no clear difference"
            print(f"    {kind:11s} {key:10s} {statistics.mean(d):+8.3f}  [{lo:+.3f}, {hi:+.3f}]  "
                  f"n={len(d):4d}  {tag}")


if __name__ == "__main__":
    main()
