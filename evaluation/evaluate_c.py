"""Evaluation E3: Condition C-4 (planning agent) on EMOPIA, with its ablations.

    python -m evaluation.evaluate_c            # all 1,019 steady clips + 246 transitions (~3 min on 21 cores)
    python -m evaluation.evaluate_c --quick    # small subset, to check that it works

Same simulated Part I (2 Hz, noise sd 0.1), same music, same seeds as Evaluation E1 (2000+ steady,
3000+ transitions), so every condition sees exactly the same input in each run.

CONDITIONS
  B v1           the stateful controller (reference)
  C-beat         C with beat timing only (C-3)
  C-plan         C with beat timing + planning (C-4)
  C-no-critic    ablation: plans chosen at random among the same candidates, no safety rules
  C-naive-wm     ablation: the world model assumes the visuals jump to the target (no glide)

hypotheses and margins, fixed before the full run (notes/thesis_findings.md F50)
  H1 development (primary): C-plan has higher diversity (Vendi) than C-beat on steady clips.
  H2 guard rails, NON-INFERIORITY vs B v1 (C-plan may not be worse by more than a margin; the lower
     end of the 95% CI of C - B must stay above -margin):
       readable (steady)            margin 1.0 percentage point
       music r speed / density      margin 0.02
       palette jitter               margin 0.001 (upper end of the CI below +0.001)
       readable after a transition  margin 2.0 percentage points
  H3 the critic matters: C-no-critic is worse than C-plan on the guard rails.
  H4 the world model matters: C-naive-wm predicts the visuals worse (world-model error) than C-plan.
     Expected to be small: the hand-built world model is linear and the glides settle within ~1 s,
     so its predictions rarely change a decision (seen on the --quick run; kept as a reported
     ablation, it motivates a world model that predicts what the viewer sees: C-neural).
  Reported, not tested: t50 / IAE10 on transitions (cost of beat timing, known from F46), control
  effort (total variation per minute), plans and switches per minute, plan starts on a note.

metrics (steady clips, from 5 s to 0.5 s before the end; transitions as in E1)
  vendi        Vendi score (Friedman & Dieng 2023) of the 5 controls every 0.5 s, Gaussian kernel
               sigma 0.05 = effective number of different looks. Never computed by the critic.
  readable     share of frames whose decoded emotion keeps the true quadrant and is within 0.25
  music r      correlation of the fast parts (1 s moving average removed) of sent and ideal speed /
               density (the slow plans are removed by the moving average)
  jitter       std of the fast part of palette (palette carries no music)
  effort       total variation per minute, sum over the 5 controls (all movement, music included)
  offsets      size (mean norm) and path per minute of C's own offsets (deliberate development)
  intensity_time  share of frames whose offsets show a decoded intensity > 0.05 (BUILD / RELEASE layer)
  energy_r     correlation between the signed intensity layer and the loudness slope 4 s earlier
               (does BUILD / RELEASE follow the music's energy?), C conditions with intensity only
  wm error     |what the world model predicted at adoption - what was actually sent|, 1 / 3 / 5 s later
  readable_after  (transitions) share of frames 4-10 s after the boundary that read the new emotion
               (from 4 s: every condition has finished its change by then, so the known delay of
               beat timing is not counted twice; it is reported by t50 / IAE10)
Paired bootstrap (10,000 resamples, seed 0) on the per-run differences. Per-run results:
runs/c4_eval_<date>.csv.
"""

import argparse
import csv
import math
import multiprocessing
import os
import random
import statistics
from bisect import bisect_left
from datetime import datetime
from pathlib import Path

import numpy as np

from controllers import B_V1, StatefulController
from controllers.agentic.agent import (C_BEAT, C_LAYERS, C_PLAN, C_PLAN_NAIVE_WM, C_PLAN_NO_CRITIC,
                                       CreativeAgentController)
from controllers.agentic.beat import TOLERANCE
from controllers.agentic.decoder import CONTROLS, DECODER, decode_action, readable
from core import Smoother, VisualAction
from evaluation.evaluate_emopia import cross_song_pairs, frames_of, transition_metrics
from sources.emopia import EmopiaSource, load_clips, transition_pairs

HERE = Path(__file__).resolve().parent.parent
FPS = 30
BOOT = 10_000
CONDITIONS = ("B v1", "C-beat", "C-plan", "C-no-critic", "C-naive-wm")
CONFIGS = {"C-beat": C_BEAT, "C-plan": C_PLAN, "C-no-critic": C_PLAN_NO_CRITIC, "C-naive-wm": C_PLAN_NAIVE_WM,
           "C-layers": C_LAYERS}            # C-4.1, evaluated in E3b (evaluate_c_heldout.py)

def make(name):
    if name == "B v1":
        return StatefulController(B_V1)
    cfg = CONFIGS[name]
    return getattr(cfg, "controller", CreativeAgentController)(cfg)   # C-multi configs bring their own


def run(frames, name):
    ctrl = make(name)
    ctrl.reset()
    smoother, current, sent, offsets = Smoother(), VisualAction(), [], []
    for f in frames:
        current = smoother(ctrl.act(f, current), f.t)
        sent.append(current)
        off = ctrl.info.get("agent", {}).get("offsets", {})
        offsets.append([off.get(c, 0.0) for c in CONTROLS])
    return ctrl, sent, np.array(offsets)


def fast(x):
    """What is left after a 1 s centred moving average."""
    x = np.asarray(x, dtype=float)
    return x - np.convolve(x, np.ones(FPS + 1) / (FPS + 1), mode="same")


def vendi(x, sigma=0.05):
    d2 = ((x[:, None, :] - x[None, :, :]) ** 2).sum(-1)
    lam = np.linalg.eigvalsh(np.exp(-d2 / (2 * sigma ** 2)) / len(x))
    lam = lam[lam > 1e-12]
    return float(np.exp(-(lam * np.log(lam)).sum()))


def on_note(attacks, t):
    i = bisect_left(attacks, t - TOLERANCE)
    return bool(i < len(attacks) and attacks[i] <= t + TOLERANCE)

def energy_coupling(frames, keep, o, lag=4.0, window=4.0):
    """Does the temporary intensity layer follow the music's energy? Correlation (every 0.5 s) between
    the signed decoded arousal of the offsets and the loudness slope over `window` s ending `lag` s
    earlier (the agent needs ~4 s to see a trend and 4 s to move). NaN without intensity (B, C-beat)."""
    t = np.array([f.t for f in frames])
    loud = np.array([f.loudness for f in frames])
    ia, sl = [], []
    for k in range(0, len(keep), FPS // 2):
        end = keep[k] - int(lag * FPS)
        start = end - int(window * FPS)
        if start < 0:
            continue
        sl.append(np.polyfit(t[start:end + 1], loud[start:end + 1], 1)[0])
        ia.append(float((DECODER @ o[k])[1]))
    if len(ia) < 5 or np.std(ia) < 1e-9 or np.std(sl) < 1e-12:
        return math.nan
    return float(np.corrcoef(ia, sl)[0, 1])

def agent_metrics(ctrl, frames, sent, src, rng, minutes):
    """Behaviour of a planning agent over one run; empty for B and C-beat.

    Per minute: adopted plans, switches, switches because the plan became unsafe, ticks with no
    valid plan, and BUILD, RELEASE, RESOLVE plans. start_on_note is the share of creative plan
    starts that fall on a note attack, start_chance the same with starts jittered by up to 0.5 s
    (the chance level). wm_err_{1,3,5}s is the mean absolute difference between what the world
    model predicted at adoption and what was sent 1, 3 and 5 s later.

    Args:
        ctrl: the controller after the run, with its decisions and predictions.
        frames, sent: the run's input frames and sent actions.
        src: the EmopiaSource, for the attack times.
        rng: seeded, for the chance jitter.
        minutes: run length.
    """
    m = {}
    if not hasattr(ctrl, "decisions") or not ctrl.config.planning:
        return m
    d = ctrl.decisions
    m["plans_min"] = sum(x["action"] != "no valid plan" for x in d) / minutes
    m["switch_min"] = sum(x["action"].startswith("switch") for x in d) / minutes
    m["unsafe_min"] = sum("unsafe" in x["action"] for x in d) / minutes
    m["novalid_min"] = sum(x["action"] == "no valid plan" for x in d) / minutes
    adopted = [x["plan"].split()[0] for x in d if x["action"] != "no valid plan" and x["plan"]]
    m["build_min"] = adopted.count("BUILD") / minutes
    m["release_min"] = adopted.count("RELEASE") / minutes
    m["resolve_min"] = adopted.count("RESOLVE") / minutes
    starts = [float(x["plan"].split(" from ")[1].split(" s")[0]) for x in d
             if x["goal"] in ("DEVELOP", "CONTRAST", "BUILD", "RELEASE", "RESOLVE") and " from " in x["plan"]]
    if starts:
        m["start_on_note"] = statistics.mean(on_note(src.attacks, s) for s in starts)
        m["start_chance"] = statistics.mean(on_note(src.attacks, s + rng.uniform(-0.5, 0.5)) for s in starts)
    t = np.array([f.t for f in frames])
    actual = np.array([[getattr(s, c) for c in CONTROLS] for s in sent])
    for h in (1, 3, 5):
        errs = []
        for times, pred in ctrl.predictions:
            target = times[0] - 0.1 + h                      # h s after the decision
            k = int(round((target - times[0]) / 0.1))
            j = int(np.searchsorted(t, target))
            if 0 <= k < len(times) and j < len(t):
                errs.append(float(np.abs(pred[k] - actual[j]).mean()))
        if errs:
            m[f"wm_err_{h}s"] = statistics.mean(errs)
    return m


def run_one(job):
    """Run every condition on one job with identical input; one metrics row per condition.

    job = (kind, playlist, seed[, conditions]). Steady clips are measured from 5 s to 0.5 s before
    the end: Vendi on the controls every 0.5 s, readability (decoded quadrant within 0.25 of the
    truth), palette jitter, effort, offset size and path, intensity time, energy coupling, music
    correlation of speed and density, agent metrics. Transitions get the E1 transition metrics
    plus readability 4 to 10 s after the boundary.
    """
    kind, playlist, seed, *rest = job
    src = EmopiaSource(playlist, seed=seed)
    frames, truth, ideals = frames_of(src)
    out = []
    for name in (rest[0] if rest else CONDITIONS):
        ctrl, sent, offs = run(frames, name)
        rng = random.Random(seed)
        if kind == "steady":
            keep = [j for j, f in enumerate(frames) if 5 <= f.t <= frames[-1].t - 0.5]
            minutes = len(keep) / FPS / 60
            o = offs[keep]
            states = np.array([[getattr(sent[j], c) for c in CONTROLS] for j in keep[::FPS // 2]])
            m = {"vendi": vendi(states),
                 "readable": statistics.mean(readable(decode_action(sent[j], frames[j].loudness,
                                                                    frames[j].onset), truth[j], 0.25) for j in keep),
                 "jitter": float(np.std(fast([x.palette for x in sent])[keep])),
                 "effort": float(sum(np.abs(np.diff([getattr(sent[j], c) for j in keep])).sum()
                                     for c in CONTROLS) / minutes),
                 "off_size": float(np.linalg.norm(o, axis=1).mean()),
                 "off_path": float(np.abs(np.diff(o, axis=0)).sum() / minutes),
                 "intensity_time": float(np.mean(np.hypot(*(DECODER @ o.T)) > 0.05)),
                 "energy_r": energy_coupling(frames, keep, o)}
            for key, ch in (("music_r_spd", "speed"), ("music_r_den", "density")):
                m[key] = float(np.corrcoef(fast([getattr(x, ch) for x in sent])[keep],
                                           fast([getattr(x, ch) for x in ideals])[keep])[0, 1])
            m.update(agent_metrics(ctrl, frames, sent, src, rng, frames[-1].t / 60))
        else:
            m = transition_metrics(src, frames, truth, sent)
            b = src.boundaries[0]
            after = [j for j, f in enumerate(frames) if b + 4 <= f.t <= b + 10]
            m["readable_after"] = statistics.mean(
                readable(decode_action(sent[j], frames[j].loudness, frames[j].onset), truth[j], 0.25)
                for j in after)
        out.append({"condition": name, "set": kind, "run": "+".join(playlist), "seed": seed, **m})
    return out


def boot_ci(d, rng):
    d = np.asarray(d, dtype=float)
    means = np.sort(d[rng.integers(0, len(d), size=(BOOT, len(d)), dtype=np.int32)].mean(axis=1))
    return float(means[int(0.025 * BOOT)]), float(means[int(0.975 * BOOT) - 1])


def main():
    """Run E3 in parallel (--quick for a subset, --workers), write runs/c4_eval_<date>.csv and
    print the steady, agent and transition tables and the pre-registered hypothesis tests.
    """
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    args = ap.parse_args()

    steady = sorted(c.id for c in load_clips().values() if not c.conflict)
    sets = {**transition_pairs(), "cross_song": cross_song_pairs()}
    if args.quick:
        steady = steady[::50]
        sets = {k: v[::max(1, len(v) // 6)] for k, v in sets.items()}
    jobs = [("steady", [c], 2000 + i) for i, c in enumerate(steady)]
    j = 0
    for kind, pairs in sets.items():
        for p in pairs:
            jobs.append((kind, list(p), 3000 + j))
            j += 1
    print(f"{len(steady)} steady clips + {len(jobs) - len(steady)} transitions, {len(CONDITIONS)} conditions, "
          f"{args.workers} workers. Progress every 100 runs.", flush=True)

    rows, t0 = [], datetime.now()
    with multiprocessing.get_context("spawn").Pool(args.workers) as pool:
        for n, res in enumerate(pool.imap(run_one, jobs, chunksize=4), 1):
            rows += res
            if n % 100 == 0 or n == len(jobs):
                print(f"  {n:5d}/{len(jobs)} runs  ({(datetime.now() - t0).seconds} s)", flush=True)

    out = HERE / "runs" / f"c4_eval_{datetime.now():%Y%m%d_%H%M}{'_quick' if args.quick else ''}.csv"
    keys = sorted({k for r in rows for k in r} - {"condition", "set", "run", "seed"})
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["condition", "set", "run", "seed", *keys])
        w.writeheader()
        w.writerows(rows)
    print(f"Per-run results: {out.relative_to(HERE)}")

    T = set(sets)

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

    S = {"steady"}
    print(f"\nSTEADY ({len(steady)} clips): mean over clips")
    cols = [("vendi", "diversity"), ("readable", "readable"), ("music_r_spd", "music r spd"),
            ("music_r_den", "music r den"), ("jitter", "jitter pal"), ("effort", "effort/min"),
            ("off_size", "offset size"), ("off_path", "offset path")]
    print(f"{'':13s}" + "".join(f"{c[1]:>13s}" for c in cols))
    for cond in CONDITIONS:
        print(f"{cond:13s}" + "".join(f"{mean(cond, S, c[0]):13.4f}" for c in cols))

    print("\nAGENT (steady clips): mean over clips")
    cols = [("plans_min", "plans/min"), ("switch_min", "switches/min"), ("unsafe_min", "unsafe/min"),
            ("novalid_min", "no valid/min"), ("start_on_note", "start on note"), ("start_chance", "chance"),
            ("wm_err_1s", "wm err 1s"), ("wm_err_3s", "wm err 3s"), ("wm_err_5s", "wm err 5s")]
    print(f"{'':13s}" + "".join(f"{c[1]:>14s}" for c in cols))
    for cond in CONDITIONS[2:]:
        print(f"{cond:13s}" + "".join(f"{mean(cond, S, c[0]):14.4f}" for c in cols))

    print(f"\nTRANSITIONS ({len(jobs) - len(steady)}): mean over runs (t50 = median)")
    cols = [("t50_pal", "t50 pal"), ("t50_spd", "t50 spd"), ("iae10_pal", "IAE10 pal"),
            ("iae10_spd", "IAE10 spd"), ("readable_after", "readable after")]
    print(f"{'':13s}" + "".join(f"{c[1]:>15s}" for c in cols))
    for cond in CONDITIONS:
        print(f"{cond:13s}" + "".join(
            f"{(statistics.median(values(cond, T, c[0])) if c[0].startswith('t50') else mean(cond, T, c[0])):15.4f}"
            for c in cols))

    rng = np.random.default_rng(0)
    print("\nHYPOTHESES (paired bootstrap 95% CI of the mean difference)")
    d = paired("C-plan", "C-beat", S, "vendi")
    lo, hi = boot_ci(d, rng)
    print(f"  H1 diversity C-plan - C-beat: {statistics.mean(d):+.3f} [{lo:+.3f}, {hi:+.3f}]  "
          f"-> {'SUPPORTED' if lo > 0 else 'NOT supported'}")
    print("  H2 non-inferiority C-plan vs B v1 (margin):")
    for kinds, key, margin, higher_better in ((S, "readable", 0.01, True), (S, "music_r_spd", 0.02, True),
                                              (S, "music_r_den", 0.02, True), (S, "jitter", 0.001, False),
                                              (T, "readable_after", 0.02, True)):
        d = paired("C-plan", "B v1", kinds, key)
        lo, hi = boot_ci(d, rng)
        ok = lo > -margin if higher_better else hi < margin
        print(f"     {key:15s} {statistics.mean(d):+.4f} [{lo:+.4f}, {hi:+.4f}]  margin {margin}  "
              f"-> {'NON-INFERIOR' if ok else 'NOT shown'}")
    for name, hyp in (("C-no-critic", "H3 critic"), ("C-naive-wm", "H4 world model")):
        print(f"  {hyp}: {name} - C-plan")
        for kinds, key in ((S, "vendi"), (S, "readable"), (S, "jitter"), (S, "music_r_den"),
                           (T, "readable_after"), (S, "wm_err_1s"), (S, "wm_err_3s")):
            d = paired(name, "C-plan", kinds, key)
            if len(d) < 2:
                continue
            lo, hi = boot_ci(d, rng)
            print(f"     {key:15s} {statistics.mean(d):+.4f} [{lo:+.4f}, {hi:+.4f}]")


if __name__ == "__main__":
    main()