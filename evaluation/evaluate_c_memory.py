"""Evaluation E4: C-5 (episodic memory: RETURN + IDENTITY) on performances where the emotion returns.

    python -m evaluation.evaluate_c_memory --split train          # choosing / checking (training songs)
    python -m evaluation.evaluate_c_memory --split heldout        # confirmation, run once (val + test songs)

why A new test set. Memory acts only when an emotion comes back after a different one. A steady clip
has one emotion: there C-memory is identical to C-layers (checked on training clips), so its guard
rails are those confirmed in E3b. E4 therefore uses longer performances:
  aba      constructed playlists A1 -> B -> A2 (3 clean clips, A1 and A2 from different songs, B from
           a third song; 10 per ordered quadrant pair = 120 per split; seeded). The minimal case of an
           emotion that returns.
  natural  EMOPIA's own runs of consecutive clips of one song in which a quadrant returns after a
           different one (19 in training songs, 4 in held-out songs). Reported only (few).
Same simulated Part I as E1-E3 (2 Hz, noise sd 0.1). Seeds 4000+ (aba), 5000+ (natural).

CONDITIONS
  B v1, C-layers (C-4.1), C-memory (C-5 = C-4.1 + RETURN + IDENTITY), and its ablations:
  C-return-only (no IDENTITY), C-identity-only (never RETURN), C-reset (every new emotion goes back to a
  blank composition: recall without memory, but every emotion then looks the same).

metrics. Sections = stretches with one true quadrant; each is measured from 6 s after its start (the
first from 5 s) to its end (the last to 0.5 s before the end).
  recall_off    mean distance between the agent's composition (neutral layer, section mean) in
                sections of the same emotion            (lower = a returning emotion is recognised)
  distinct_off  the same between sections of different emotions      (higher = emotions look distinct)
  identity      distinct_off - recall_off   (> 0: same emotion looks more alike than different ones)
  recall_vis / distinct_vis   the same on the 5 controls actually sent (what the viewer sees; B's
                mapping already makes emotions look different, the agent adds a composition on top)
  guard rails   readable (frames in the section windows), readable_after (4-10 s after each emotion
                change), music r speed / density (fast parts), palette jitter, as in E3
  vendi         diversity of the whole performance (5 controls every 0.5 s)
  returns       RETURN plans per performance; motif_share = share of its section the stored motif was
                on screen (diagnostic for "weak motifs", see conditionC_design.md)

hypotheses and margins, fixed before the held-out run (notes/thesis_findings.md F55)
  H5 (primary) emotional identity, aba: identity C-memory > C-layers (lower end of the CI > 0).
  H6 guard rails, NON-INFERIORITY C-memory vs B v1 on aba: readable 1.0 pp; readable_after 2.0 pp;
     music r speed / density 0.02; palette jitter +0.001.
  Reported, not tested: recall / distinct separately, visual-level versions, Vendi, the ablations,
  returns, motif share, the natural runs.
Paired bootstrap (10,000 resamples, seed 0). Per-run results: runs/c5_<split>_<date>.csv.
"""

import argparse
import csv
import math
import multiprocessing
import os
import random
import statistics
from datetime import datetime

import numpy as np

from controllers.agentic.agent import (C_IDENTITY_ONLY, C_MEMORY, C_RESET, C_RETURN_ONLY)
from controllers.agentic.decoder import CONTROLS, decode_action, readable
from controllers.agentic.planner import neutral_part
from evaluation.evaluate_c import CONFIGS, FPS, HERE, boot_ci, fast, run, vendi
from evaluation.evaluate_emopia import frames_of
from sources.emopia import EmopiaSource, load_clips, official_split

CONFIGS.update({"C-memory": C_MEMORY, "C-return-only": C_RETURN_ONLY,
                "C-identity-only": C_IDENTITY_ONLY, "C-reset": C_RESET})
CONDITIONS = ("B v1", "C-layers", "C-memory", "C-return-only", "C-identity-only", "C-reset")
SPLITS = {"heldout": ("val", "test"), "train": ("train",)}


def aba_playlists(split, per_pair=10, seed=0):
    """A1 -> B -> A2 from clean clips of `split`: A1, B, A2 from three different songs."""
    clips, songs = load_clips(), official_split()
    ok = [c for c in clips.values() if not c.conflict and songs.get(c.song) in SPLITS[split]]
    by_q = {q: sorted((c for c in ok if c.quadrant == q), key=lambda c: c.id) for q in "1234"}
    rng = random.Random(seed)
    out = []
    for qa in "1234":
        for qb in "1234":
            if qa == qb:
                continue
            for _ in range(per_pair):
                a1 = rng.choice(by_q[qa])
                b = rng.choice([c for c in by_q[qb] if c.song != a1.song])
                a2 = rng.choice([c for c in by_q[qa] if c.song not in (a1.song, b.song)])
                out.append([a1.id, b.id, a2.id])
    return out


def natural_runs(split):
    """Consecutive clean clips of one song in which a quadrant returns after a different one."""
    clips, songs = load_clips(), official_split()
    by_song = {}
    for c in clips.values():
        by_song.setdefault(c.song, []).append(c)
    out = []
    for song in sorted(by_song):
        if songs.get(song) not in SPLITS[split]:
            continue
        cs = sorted(by_song[song], key=lambda c: c.seg)
        runs = [[cs[0]]]
        for a, b in zip(cs, cs[1:]):
            if b.seg == a.seg + 1 and not a.conflict and not b.conflict:
                runs[-1].append(b)
            else:
                runs.append([b])
        for r in runs:
            r = [c for c in r if not c.conflict]
            q = [c.quadrant for c in r]
            if any(q[i] == q[j] and any(q[k] != q[i] for k in range(i + 1, j))
                   for i in range(len(q)) for j in range(i + 2, len(q))):
                out.append([c.id for c in r])
    return out


def sections(frames, truth):
    """Split a run into emotion sections and pick the frames to measure.

    Measured frames are taken every 0.5 s, from 5 s in the first section and 6 s after each change
    otherwise (the controllers have settled), to the section end (0.5 s before the run end).
    Sections with fewer than 6 measured frames (3 s) are dropped.

    Returns:
        ([(quadrant as (v > 0, a > 0), frame indices)], times of the emotion changes).
    """
    t = np.array([f.t for f in frames])
    q = [(v > 0, a > 0) for v, a in truth]
    starts = [0] + [j for j in range(1, len(q)) if q[j] != q[j - 1]]
    ends = starts[1:] + [len(q)]
    out = []
    for k, (s, e) in enumerate(zip(starts, ends)):
        lo = 5.0 if k == 0 else t[s] + 6.0
        hi = t[e - 1] - 0.5 if e == len(q) else t[e - 1]
        idx = [j for j in range(s, e, FPS // 2) if lo <= t[j] <= hi]
        if len(idx) >= 6:                                   # at least 3 s measured
            out.append((q[s], idx))
    return out, [t[s] for s in starts[1:]]


def recall_distinct(means, quads):
    same, diff = [], []
    for i in range(len(means)):
        for j in range(i + 1, len(means)):
            (same if quads[i] == quads[j] else diff).append(float(np.linalg.norm(means[i] - means[j])))
    return (statistics.mean(same) if same else math.nan), (statistics.mean(diff) if diff else math.nan)


def run_long(job):
    """All conditions on one long playlist (A-B-A or a natural run) with identical input.

    Per condition: recall and distinct distances between section means of the neutral offset layer
    (off) and of the visible controls (vis); identity = distinct_off minus recall_off, above 0 when
    the same emotion looks more alike than different ones; readability in the sections and 4 to
    10 s after each change; music correlation, palette jitter, Vendi, offset size; with memory,
    the number of RETURN plans and the mean share of its section each motif was on screen.

    Returns:
        One metrics row per condition.
    """
    kind, playlist, seed, conditions = job
    src = EmopiaSource(playlist, seed=seed)
    frames, truth, ideals = frames_of(src)
    secs, changes = sections(frames, truth)
    t = np.array([f.t for f in frames])
    quads = [q for q, _ in secs]
    keep = [j for j in range(len(t)) if 5 <= t[j] <= t[-1] - 0.5]
    out = []
    for name in conditions:
        ctrl, sent, offs = run(frames, name)
        vis = np.array([[getattr(s, c) for c in CONTROLS] for s in sent])
        beta = getattr(getattr(getattr(ctrl, "config", None), "planner", None), "intensity_beta", 0.0)
        neu = np.array([neutral_part(o, beta) for o in offs])   # F64: the controller's own layer split
        m = {}
        for key, x in (("off", neu), ("vis", vis)):
            r, d = recall_distinct([x[idx].mean(0) for _, idx in secs], quads)
            m[f"recall_{key}"], m[f"distinct_{key}"] = r, d
        m["identity"] = m["distinct_off"] - m["recall_off"]
        dec = lambda j: readable(decode_action(sent[j], frames[j].loudness, frames[j].onset), truth[j], 0.25)
        m["readable"] = statistics.mean(dec(j) for _, idx in secs for j in idx)
        after = [j for b in changes for j in range(len(t)) if b + 4 <= t[j] <= b + 10]
        m["readable_after"] = statistics.mean(dec(j) for j in after) if after else math.nan
        for key, ch in (("music_r_spd", "speed"), ("music_r_den", "density")):
            m[key] = float(np.corrcoef(fast([getattr(x, ch) for x in sent])[keep],
                                       fast([getattr(x, ch) for x in ideals])[keep])[0, 1])
        m["jitter"] = float(np.std(fast([x.palette for x in sent])[keep]))
        m["vendi"] = vendi(vis[keep[::FPS // 2]])
        m["off_size"] = float(np.linalg.norm(offs[keep], axis=1).mean())
        mem = getattr(ctrl, "memory", None)
        if mem is not None and ctrl.config.use_memory:
            m["returns"] = sum(1 for d in ctrl.decisions if d.get("plan", "").startswith("RETURN"))
            shares = [s.held / len(s.samples) for s in mem.sections if s.samples]
            m["motif_share"] = statistics.mean(shares) if shares else math.nan
        out.append({"condition": name, "set": kind, "run": "+".join(playlist), "seed": seed, **m})
    return out


def main():
    """Run E4 on one split (--split, training by default; held-out once for the confirmation),
    write runs/c5_<split>_<date>.csv and print the per-kind tables and the A-B-A hypothesis tests.
    """
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=tuple(SPLITS), default="train")
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    args = ap.parse_args()

    aba = aba_playlists(args.split)
    nat = natural_runs(args.split)
    if args.quick:
        aba, nat = aba[::10], nat[:2]
    jobs = ([("aba", p, 4000 + i, CONDITIONS) for i, p in enumerate(aba)]
            + [("natural", p, 5000 + i, CONDITIONS) for i, p in enumerate(nat)])
    jobs.sort(key=lambda j: -len(j[1]))                       # longest first: better load balance
    print(f"{args.split}: {len(aba)} A-B-A playlists + {len(nat)} natural runs, {len(CONDITIONS)} conditions, "
          f"{args.workers} workers.", flush=True)

    rows, t0 = [], datetime.now()
    with multiprocessing.get_context("spawn").Pool(args.workers) as pool:
        for n, res in enumerate(pool.imap_unordered(run_long, jobs), 1):
            rows += res
            if n % 25 == 0 or n == len(jobs):
                print(f"  {n:5d}/{len(jobs)} runs  ({(datetime.now() - t0).seconds} s)", flush=True)

    out = HERE / "runs" / f"c5_{args.split}_{datetime.now():%Y%m%d_%H%M}{'_quick' if args.quick else ''}.csv"
    rows.sort(key=lambda r: (r["set"], r["seed"], CONDITIONS.index(r["condition"])))
    keys = sorted({k for r in rows for k in r} - {"condition", "set", "run", "seed"})
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["condition", "set", "run", "seed", *keys])
        w.writeheader()
        w.writerows(rows)
    print(f"Per-run results: {out.relative_to(HERE)}")

    def values(cond, kind, key):
        return [r[key] for r in rows if r["condition"] == cond and r["set"] == kind and key in r
                and not (isinstance(r[key], float) and math.isnan(r[key]))]

    def mean(cond, kind, key):
        v = values(cond, kind, key)
        return statistics.mean(v) if v else math.nan

    def paired(a, b, kind, key):
        by = {}
        for r in rows:
            if r["set"] == kind and key in r and r["condition"] in (a, b) and not (
                    isinstance(r[key], float) and math.isnan(r[key])):
                by.setdefault((r["run"], r["seed"]), {})[r["condition"]] = r[key]
        return [v[a] - v[b] for v in by.values() if len(v) == 2]

    cols = [("recall_off", "recall"), ("distinct_off", "distinct"), ("identity", "identity"),
            ("recall_vis", "recall vis"), ("distinct_vis", "distinct vis"), ("vendi", "diversity"),
            ("readable", "readable"), ("readable_after", "read. after"), ("music_r_den", "music r den"),
            ("jitter", "jitter pal"), ("returns", "returns"), ("motif_share", "motif share")]
    for kind, n in (("aba", len(aba)), ("natural", len(nat))):
        if not n:
            continue
        print(f"\n{kind.upper()} ({n}): mean over performances")
        print(f"{'':16s}" + "".join(f"{c[1]:>13s}" for c in cols))
        for cond in CONDITIONS:
            print(f"{cond:16s}" + "".join(f"{mean(cond, kind, c[0]):13.4f}" for c in cols))
        same_closer = [r["identity"] > 0 for r in rows if r["set"] == kind and r["condition"] == "C-memory"
                       and not math.isnan(r["identity"])]
        if same_closer:
            print(f"  C-memory: same emotion closer than different emotions in {statistics.mean(same_closer):.0%} "
                  f"of the performances (C-layers: "
                  f"{statistics.mean([r['identity'] > 0 for r in rows if r['set'] == kind and r['condition'] == 'C-layers']):.0%})")

    rng = np.random.default_rng(0)
    print("\nHYPOTHESES on A-B-A (paired bootstrap 95% CI of the mean difference)")
    d = paired("C-memory", "C-layers", "aba", "identity")
    lo, hi = boot_ci(d, rng)
    print(f"  H5 identity C-memory - C-layers: {statistics.mean(d):+.4f} [{lo:+.4f}, {hi:+.4f}]  "
          f"-> {'SUPPORTED' if lo > 0 else 'NOT supported'}")
    print("  H6 non-inferiority C-memory vs B v1 (margin):")
    for key, margin, higher_better in (("readable", 0.01, True), ("readable_after", 0.02, True),
                                       ("music_r_spd", 0.02, True), ("music_r_den", 0.02, True),
                                       ("jitter", 0.001, False)):
        d = paired("C-memory", "B v1", "aba", key)
        lo, hi = boot_ci(d, rng)
        ok = lo > -margin if higher_better else hi < margin
        print(f"     {key:15s} {statistics.mean(d):+.4f} [{lo:+.4f}, {hi:+.4f}]  margin {margin}  "
              f"-> {'NON-INFERIOR' if ok else 'NOT shown'}")
    print("  Reported: C-memory - C-layers")
    for key in ("recall_off", "distinct_off", "recall_vis", "distinct_vis", "vendi", "readable"):
        d = paired("C-memory", "C-layers", "aba", key)
        lo, hi = boot_ci(d, rng)
        print(f"     {key:15s} {statistics.mean(d):+.4f} [{lo:+.4f}, {hi:+.4f}]")
    print("  Reported: ablations, identity minus C-memory's")
    for cond in ("C-return-only", "C-identity-only", "C-reset"):
        d = paired(cond, "C-memory", "aba", "identity")
        lo, hi = boot_ci(d, rng)
        print(f"     {cond:15s} {statistics.mean(d):+.4f} [{lo:+.4f}, {hi:+.4f}]")


if __name__ == "__main__":
    main()
