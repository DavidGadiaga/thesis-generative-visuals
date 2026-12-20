"""Step C-3: does beat timing put C's visual changes ON the music, and what does it cost?

    python check_beat_timing.py          # ~1-2 min with all CPU cores

B v1 and C-beat (= C-null + beat timing) on the same EMOPIA runs (same music, same noise):
  all 246 transitions (natural + same_song + cross_song, as in Evaluation E1)
  every 5th clean steady clip (204), where every change B starts is a false alarm

1. START ON A NOTE. The moment a visual change starts = the first frame after the clip boundary
   where the emotion shown to the mapping changes (B: B's accepted value; C: C's shown value).
   It counts as "on the music" if a real attack falls within +-70 ms. Chance = the same test
   for a random moment within +-0.5 s of the start (same local note density).
2. COST. Extra delay of C's start compared with B's start (same transition), and the E1 metrics
   (t50, IAE10 on transitions; calm and music following on steady clips).
Paired bootstrap (10,000 resamples, seed 0) for the differences.
"""

import argparse
import math
import multiprocessing
import os
import random
import statistics
from bisect import bisect_left

import numpy as np

from controllers import B_V1, StatefulController
from controllers.agentic.agent import C_BEAT, CreativeAgentController
from controllers.agentic.beat import TOLERANCE
from core import Smoother, VisualAction
from evaluation.evaluate_emopia import cross_song_pairs, frames_of, steady_metrics, transition_metrics
from sources.emopia import EmopiaSource, load_clips, official_split, transition_pairs


def make_b():
    return StatefulController(B_V1)


def make_c_beat():
    return CreativeAgentController(C_BEAT)


CONDITIONS = {"B v1": make_b, "C-beat": make_c_beat}


def drive(frames, make):
    """Like evaluate_emopia.drive, but also records the emotion shown to the mapping."""
    ctrl = make()
    ctrl.reset()
    smoother = Smoother()
    current = VisualAction()
    sent, modes, shown = [], [], []
    for f in frames:
        current = smoother(ctrl.act(f, current), f.t)
        sent.append(current)
        info = ctrl.info
        modes.append((info["valence"]["mode"], info["arousal"]["mode"]))
        shown.append(info["agent"]["shown"] if "agent" in info
                     else (info["valence"]["effective"], info["arousal"]["effective"]))
    return sent, modes, shown


def on_note(attacks, t):
    i = bisect_left(attacks, t - TOLERANCE)
    return bool(i < len(attacks) and attacks[i] <= t + TOLERANCE)


def starts(frames, shown, k, after):
    """Times (from `after` on) at which the shown value of dimension k starts to change."""
    out = []
    for i in range(1, len(frames)):
        if frames[i].t >= after and shown[i][k] != shown[i - 1][k] and shown[i - 1][k] == shown[max(0, i - 2)][k]:
            out.append(frames[i].t)
    return out


def run_one(job):
    """B v1 and C-beat on one job (kind, playlist, seed) with identical input.

    Steady clips: the E1 steady metrics plus every change start (all false alarms here) and how
    many fall on a note, against the chance level with starts jittered by up to 0.5 s.
    Transitions: the E1 transition metrics plus, per dimension that changes, the delay of the
    first start after the boundary (within 10 s), whether it is on a note, and its chance level.

    Returns:
        One metrics row per condition.
    """
    kind, playlist, seed = job
    src = EmopiaSource(playlist, seed=seed)
    frames, truth, ideals = frames_of(src)
    rng = random.Random(seed)
    out = []
    for cname, make in CONDITIONS.items():
        sent, modes, shown = drive(frames, make)
        if kind == "steady":
            m = steady_metrics(frames, ideals, sent, modes)
            events = [(t, on_note(src.attacks, t), on_note(src.attacks, t + rng.uniform(-0.5, 0.5)))
                      for k in (0, 1) for t in starts(frames, shown, k, 0.0)]
            m["false_starts"] = len(events)
            m["false_on_note"] = sum(e[1] for e in events)
            m["false_chance"] = sum(e[2] for e in events)
        else:
            m = transition_metrics(src, frames, truth, sent)
            b = src.boundaries[0]
            before, after = src.true_emotion(b - 1e-6), src.true_emotion(b)
            for k, dim in ((0, "V"), (1, "A")):
                if before[k] == after[k]:
                    continue
                s = [t for t in starts(frames, shown, k, b) if t < b + 10]
                if s:
                    m[f"start_{dim}"] = s[0] - b
                    m[f"on_note_{dim}"] = float(on_note(src.attacks, s[0]))
                    m[f"chance_{dim}"] = float(on_note(src.attacks, s[0] + rng.uniform(-0.5, 0.5)))
        out.append({"condition": cname, "set": kind, "run": "+".join(playlist), **m})
    return out


def paired(rows, kind, key):
    """Per-run differences C-beat - B v1 for one metric."""
    by = {}
    for r in rows:
        if r["set"] in kind and key in r and not (isinstance(r[key], float) and math.isnan(r[key])):
            by.setdefault(r["run"], {})[r["condition"]] = r[key]
    return [v["C-beat"] - v["B v1"] for v in by.values() if len(v) == 2]


def boot(d, rng):
    d = np.asarray(d, dtype=float)
    means = np.sort(d[rng.integers(0, len(d), size=(10_000, len(d)))].mean(axis=1))
    return float(means[250]), float(means[9749])


def main():
    """Run every job in parallel (--workers) and print the three sections of the module docstring:
    starts on a note, the delay cost, and the timing of false alarms.
    """
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    args = ap.parse_args()

    steady = sorted(c.id for c in load_clips().values() if not c.conflict)[::5]
    trans = {**transition_pairs(), "cross_song": cross_song_pairs()}
    jobs = [("steady", [c], 2000 + i) for i, c in enumerate(steady)]
    j = 0
    for kind, pairs in trans.items():
        for p in pairs:
            jobs.append((kind, list(p), 3000 + j))
            j += 1
    print(f"{len(steady)} steady clips + {len(jobs) - len(steady)} transitions, B v1 vs C-beat, "
          f"{args.workers} workers", flush=True)

    rows = []
    with multiprocessing.get_context("spawn").Pool(args.workers) as pool:
        for res in pool.imap(run_one, jobs, chunksize=4):
            rows += res

    T = set(trans)
    rng = np.random.default_rng(0)
    split, clips = official_split(), load_clips()
    held_out = {r["run"] for r in rows if split[clips[r["run"].split("+")[0]].song] != "train"}

    def mean(cond, kind, key):
        v = [r[key] for r in rows if r["condition"] == cond and r["set"] in kind and key in r
             and not (isinstance(r[key], float) and math.isnan(r[key]))]
        return statistics.mean(v) if v else math.nan

    print("\n1. START ON A NOTE (+-70 ms) - transitions, first start after the boundary")
    print(f"{'':10s}{'on note V':>11s}{'chance V':>10s}{'on note A':>11s}{'chance A':>10s}")
    for c in CONDITIONS:
        print(f"{c:10s}{mean(c, T, 'on_note_V'):11.1%}{mean(c, T, 'chance_V'):10.1%}"
              f"{mean(c, T, 'on_note_A'):11.1%}{mean(c, T, 'chance_A'):10.1%}")
    for dim in ("V", "A"):
        d = paired(rows, T, f"on_note_{dim}")
        lo, hi = boot(d, rng)
        print(f"   C-beat - B v1, on note {dim}: {statistics.mean(d):+.1%}  [{lo:+.1%}, {hi:+.1%}]  n={len(d)}")
    # the beat-tracker settings were chosen on training songs: the val/test songs are the honest check
    for c in CONDITIONS:
        v = [r[k] for r in rows if r["condition"] == c and r["set"] in T and r["run"] in held_out
             for k in ("on_note_V", "on_note_A") if k in r]
        ch = [r[k] for r in rows if r["condition"] == c and r["set"] in T and r["run"] in held_out
              for k in ("chance_V", "chance_A") if k in r]
        print(f"   val/test songs only, {c:7s}: on note {statistics.mean(v):.1%}  chance {statistics.mean(ch):.1%}  n={len(v)}")

    print("\n2. COST - extra delay of the start (C-beat - B v1, same transition)")
    for dim in ("V", "A"):
        d = paired(rows, T, f"start_{dim}")
        print(f"   {dim}: mean {1000 * statistics.mean(d):+.0f} ms, median {1000 * statistics.median(d):+.0f} ms, "
              f"max {1000 * max(d):+.0f} ms, changes delayed {sum(x > 1e-9 for x in d)}/{len(d)}")

    print("\n   E1 metrics (mean over runs)        B v1     C-beat   C-B [95% CI]")
    for kind, key, label in ((T, "t50_pal", "t50 palette (s)"), (T, "t50_spd", "t50 speed (s)"),
                             (T, "iae10_pal", "IAE10 palette"), (T, "iae10_spd", "IAE10 speed"),
                             ({"steady"}, "fluct_pal", "steady fluct palette"),
                             ({"steady"}, "ccc_spd", "steady CCC speed"),
                             ({"steady"}, "ccc_den", "steady CCC density"),
                             ({"steady"}, "false_V", "false TRACK/min V"),
                             ({"steady"}, "false_A", "false TRACK/min A")):
        d = paired(rows, kind, key)
        lo, hi = boot(d, rng)
        print(f"   {label:30s}{mean('B v1', kind, key):9.3f}{mean('C-beat', kind, key):9.3f}"
              f"   {statistics.mean(d):+.3f} [{lo:+.3f}, {hi:+.3f}]")

    print("\n3. FALSE ALARMS on steady clips: their starts are timed too")
    for c in CONDITIONS:
        n = sum(r.get("false_starts", 0) for r in rows if r["condition"] == c)
        hit = sum(r.get("false_on_note", 0) for r in rows if r["condition"] == c)
        ch = sum(r.get("false_chance", 0) for r in rows if r["condition"] == c)
        print(f"   {c:8s} {n} starts, on a note {hit / n:.1%} (chance {ch / n:.1%})")


if __name__ == "__main__":
    main()