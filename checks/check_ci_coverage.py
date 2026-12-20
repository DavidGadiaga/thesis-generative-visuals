"""Check the F61 confidence interval: does it cover the true mean 95% of the time?

    python -m checks.check_ci_coverage          # 1,000 simulated data sets per row, ~5-10 min
    python -m checks.check_ci_coverage 100      # fewer, to look quickly

On the exact song structure of F61's 1,200 new training playlists, fake differences with a known
true mean:  d_p = mu + u(song A1) + u(song B) + u(song A2) + e_p,  u ~ N(0, tau^2), e ~ N(0, sigma^2).
Total SD 0.096 (the identity difference on the quick run); song share = 3 tau^2 / total variance, from
0 (playlists independent) to 0.40 (strong song dependence); mu = 0 and -0.008.
Methods: naive (independent playlists, normal form of the bootstrap), song-sharing robust (F61's
song_robust), song-level pigeonhole bootstrap (1,000 resamples). Also: how often the robust CI gives
each F61 verdict, and how often its quadratic form was negative (the max(., 0) guard).
"""
import sys

import numpy as np

from evaluation import evaluate_c_memory as EM
from sources.emopia import load_clips

clips = load_clips()
used = {tuple(p) for p in EM.aba_playlists("train")}
playlists = [p for p in EM.aba_playlists("train", per_pair=100, seed=1) if tuple(p) not in used]
songs = [[clips[c].song for c in p] for p in playlists]
names = sorted({s for t in songs for s in t})
col = {s: k for k, s in enumerate(names)}
idx = np.array([[col[s] for s in t] for t in songs])
n, U = len(songs), len(names)
A = np.zeros((n, U))
for i, t in enumerate(idx):
    A[i, t] = 1.0
SHARE = ((A @ A.T) > 0).astype(float)
print(f"{n} playlists, {U} songs, {3 * n / U:.1f} playlists per song, "
      f"{100 * (SHARE.sum() - n) / (n * (n - 1)):.2f}% of playlist pairs share a song")

SD = 0.096
REPS, B = int(sys.argv[1]) if len(sys.argv) > 1 else 1000, 1000
rng = np.random.default_rng(1)


def robust(d):
    e = d - d.mean()
    q = e @ SHARE @ e
    return np.sqrt(max(q, 0.0)) / len(d), q < 0


def pigeonhole(d):
    c = rng.multinomial(U, np.full(U, 1 / U), size=B).astype(float)
    w = c[:, idx[:, 0]] * c[:, idx[:, 1]] * c[:, idx[:, 2]]
    keep = w.sum(1) > 0
    m = np.sort((w[keep] @ d) / w[keep].sum(1))
    return m[int(0.025 * len(m))], m[int(0.975 * len(m)) - 1]


print(f"{REPS} simulated data sets per row; nominal coverage 95%")
print(f"{'song share':>10s} {'mu':>7s} | {'coverage naive':>14s} {'robust':>7s} {'pigeonhole':>10s} | "
      f"{'mean half-width naive / robust / pigeon':>40s} | {'robust: REAL DROP / NO PROBLEM / INCONCL.':>42s} | neg")
for rho in (0.0, 0.05, 0.10, 0.20, 0.40):
    tau, sigma = SD * np.sqrt(rho / 3), SD * np.sqrt(1 - rho)
    for mu in (0.0, -0.008):
        cov, hw, out, neg = np.zeros(3), np.zeros(3), np.zeros(3), 0
        for _ in range(REPS):
            u = rng.normal(0, tau, U)
            d = mu + u[idx].sum(1) + rng.normal(0, sigma, n)
            m = d.mean()
            se_n = d.std(ddof=1) / np.sqrt(n)
            se_r, was_neg = robust(d)
            neg += was_neg
            ci = [(m - 1.96 * se_n, m + 1.96 * se_n), (m - 1.96 * se_r, m + 1.96 * se_r), pigeonhole(d)]
            for k, (lo, hi) in enumerate(ci):
                cov[k] += lo <= mu <= hi
                hw[k] += (hi - lo) / 2
            lo, hi = ci[1]
            out[0 if hi < 0 else 1 if (lo >= -0.01 and hi <= 0.01) else 2] += 1
        cov, hw, out = 100 * cov / REPS, hw / REPS, 100 * out / REPS
        print(f"{rho:10.2f} {mu:+7.3f} | {cov[0]:13.1f}% {cov[1]:6.1f}% {cov[2]:9.1f}% | "
              f"{hw[0]:12.4f} / {hw[1]:.4f} / {hw[2]:.4f}        | "
              f"{out[0]:12.1f}% / {out[1]:6.1f}% / {out[2]:6.1f}%      | {neg}")