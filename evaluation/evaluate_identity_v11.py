"""F61: does C-multi v1.1 really lower identity? A larger training-only A-B-A test, v1 vs v1.1.

    python -m evaluation.evaluate_identity_v11           # 1,200 new training playlists (~15-20 min with 21 workers)
    python -m evaluation.evaluate_identity_v11 --quick   # every 10th playlist, to check that it works

Why: F60's Q5 could not show non-inferiority (identity v1.1 - v1 -0.008 [-0.027, +0.011]) because 120
playlists were too few (CI half-width ~0.019 > margin 0.01). Before any mechanism is tested, establish
whether there is a drop at all. No change to either controller.

playlists: 1,200 new A1 -> B -> A2 playlists from clean training clips (100 per ordered quadrant pair,
playlist seed 1; the 120 of E4 / E5 / F60 are left out); simulated Part I seeds 6000+.
dependence: playlists reuse songs (each training song appears in about 11 playlists), so they are not
independent. The CI uses a song-sharing robust variance: any two playlists that share a song may be
correlated (their cross products are kept, as in cluster-robust variances for dyadic data), playlists
sharing no song are independent; normal 95% CI. The naive playlist bootstrap is printed only to show
how much the dependence matters. (A song-level "pigeonhole" bootstrap was planned first: with three
songs per playlist its product weights inflate the playlist noise ~8x, CI 2.7x the naive one on the
quick run: far too conservative; replaced before the full run.)
Pre-specified (notes/thesis_findings.md F61, before the full run) for identity v1.1 - v1 (robust 95% CI):
  REAL DROP      upper end < 0                 -> test the mechanisms, one at a time (Arm A: budget
                                                  rule; then Arm B: MOTION leadership)
  NO PROBLEM     whole CI inside [-0.01, +0.01] -> stop
  INCONCLUSIVE   otherwise                      -> stop; report as not established
  Reported: recall and distinct differences (same method); share of playlists in which the same
  emotion is closer than different ones. Per-run results: runs/c6c_identity_train_<date>.csv.
"""

import argparse
import csv
import multiprocessing
import os
import statistics
from datetime import datetime

import numpy as np

from evaluation.evaluate_c_multi import E, EM          # registers C-multi (and C v1)
from controllers.agentic.team import C_MULTI_V11
from sources.emopia import load_clips

E.CONFIGS["C-multi v1.1"] = C_MULTI_V11
CONDS = ("C-multi", "C-multi v1.1")
KEYS = ("identity", "recall_off", "distinct_off")


def job(args):
    playlist, seed = args
    return EM.run_long(("aba", playlist, seed, CONDS))


def song_robust(d, songs):
    """Mean of d and its 95% CI with a song-sharing robust variance: any two playlists that share a
    song may be correlated (their cross products are kept), playlists sharing no song are treated as
    independent. Var = e' S e / n^2, e = d - mean, S[i, j] = 1 if playlists i and j share a song."""
    d = np.asarray(d, dtype=float)
    names = sorted({s for trio in songs for s in trio})
    col = {s: k for k, s in enumerate(names)}
    a = np.zeros((len(d), len(names)))
    for i, trio in enumerate(songs):
        a[i, [col[s] for s in trio]] = 1.0
    share = ((a @ a.T) > 0).astype(float)
    e = d - d.mean()
    se = float(np.sqrt(max(e @ share @ e, 0.0))) / len(d)
    return float(d.mean()), float(d.mean() - 1.96 * se), float(d.mean() + 1.96 * se), se



def main():
    """Run the F61 identity test on training songs, write runs/c6c_identity_train_<date>.csv and
    print v1.1 minus v1 with the song-sharing robust interval and the pre-specified verdict.
    """
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    args = ap.parse_args()

    clips = load_clips()
    used = {tuple(p) for p in EM.aba_playlists("train")}            # E4 / E5 / F60: left out
    playlists = [p for p in EM.aba_playlists("train", per_pair=100, seed=1) if tuple(p) not in used]
    jobs = [(p, 6000 + i) for i, p in enumerate(playlists)]
    if args.quick:
        jobs = jobs[::10]
    print(f"train: {len(jobs)} new A-B-A playlists ({len(playlists)} built, the 120 of E4 / E5 left out), "
          f"{args.workers} workers. Progress every 100.", flush=True)

    rows, t0 = [], datetime.now()
    with multiprocessing.get_context("spawn").Pool(args.workers) as pool:
        for n, res in enumerate(pool.imap_unordered(job, jobs), 1):
            rows += res
            if n % 100 == 0 or n == len(jobs):
                print(f"  {n:5d}/{len(jobs)} playlists  ({(datetime.now() - t0).seconds} s)", flush=True)
    rows.sort(key=lambda r: (r["seed"], r["condition"]))            # fixed order -> same CIs every run
    for r in rows:
        r["songs"] = "+".join(clips[c].song for c in r["run"].split("+"))

    out = E.HERE / "runs" / f"c6c_identity_train_{datetime.now():%Y%m%d_%H%M}{'_quick' if args.quick else ''}.csv"
    keys = sorted({k for r in rows for k in r} - {"condition", "set", "run", "seed", "songs"})
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["condition", "set", "run", "seed", "songs", *keys])
        w.writeheader()
        w.writerows(rows)
    print(f"Per-run results: {out.relative_to(E.HERE)}")

    by = {}
    for r in rows:
        by.setdefault(r["seed"], {})[r["condition"]] = r
    pairs = [v for v in by.values() if len(v) == 2 and all(np.isfinite(v[c][k]) for c in CONDS for k in KEYS)]
    songs = [v["C-multi"]["songs"].split("+") for v in pairs]
    n_songs = len({s for trio in songs for s in trio})
    print(f"\n{len(pairs)} playlists, {n_songs} training songs (each in {3 * len(pairs) / n_songs:.1f} playlists "
          f"on average)")
    print(f"{'':14s}{'identity':>10s}{'recall':>10s}{'distinct':>10s}{'same closer':>13s}")
    for cond in CONDS:
        vals = [statistics.mean(v[cond][k] for v in pairs) for k in KEYS]
        closer = statistics.mean(v[cond]["identity"] > 0 for v in pairs)
        print(f"{cond:14s}" + "".join(f"{x:10.4f}" for x in vals) + f"{100 * closer:12.1f}%")

    rng = np.random.default_rng(0)
    print(f"\nv1.1 - v1 (95% CI: song-sharing robust | naive playlist bootstrap, for comparison)")
    result = None
    for k in KEYS:
        d = [v["C-multi v1.1"][k] - v["C-multi"][k] for v in pairs]
        m, lo, hi, se = song_robust(d, songs)
        nlo, nhi = E.boot_ci(d, rng)
        print(f"  {k:13s} {m:+.4f}  [{lo:+.4f}, {hi:+.4f}]  |  [{nlo:+.4f}, {nhi:+.4f}]   "
              f"(SE robust / naive {se / (statistics.stdev(d) / len(d) ** 0.5):.2f})")
        if k == "identity":
            result = (lo, hi)
    lo, hi = result
    if hi < 0:
        verdict = "REAL DROP -> test the mechanisms, one at a time (Arm A budget rule, then Arm B leadership)"
    elif lo >= -0.01 and hi <= 0.01:
        verdict = "NO PROBLEM (inside +-0.01) -> stop"
    else:
        verdict = "INCONCLUSIVE -> stop; report as not established"
    print(f"\nPRE-SPECIFIED (F61): identity v1.1 - v1, robust CI [{lo:+.4f}, {hi:+.4f}] -> {verdict}")


if __name__ == "__main__":
    main()