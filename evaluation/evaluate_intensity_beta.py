"""F64: a visible intensity direction, PURE_AROUSAL + beta * texture_motion, on training songs only.

    python -m evaluation.evaluate_intensity_beta           # every training input (steady clips + A-B-A playlists)
    python -m evaluation.evaluate_intensity_beta --quick   # every 10th input, to check that it works

An engineering follow-up after the visual analysis (F62, F63), not a confirmation: it is evaluated on
training songs only. The held-out songs are not used.

question: BUILD / RELEASE move along PURE_AROUSAL, which on screen is almost only speed and density
(F63: hard to see). Adding the neutral texture_motion direction (D of it = 0, so the decoded emotion
of every move is unchanged) puts the temporary intensity on turbulence too. Which is the smallest beta
that keeps every guard rail of the frozen controllers?

  w(beta) = PURE_AROUSAL + beta * texture_motion       (beta 0 = C v1 / C-multi v1.1 as frozen)
  layer split (oblique, frozen decoder D):  intensity = [PURE_VALENCE, w(beta)] (D o),  composition = o - intensity

inputs: E5's training inputs and seeds (steady clips 2000+, A-B-A playlists 4000+), as F60.
conditions: B v1; C v1 at every beta of BETAS; C-multi v1.1 (frozen, beta 0); C-multi v1.2 at every
  beta. v1.2 = v1.1 + the composition must stay in range BY itself (not only with the layer), so the
  intensity layer can always be removed: with a larger layer the specialists could fill the room left
  by a RELEASE and the layer then got stuck (quick check, before this run). v1.2 b=0 - v1.1 = the
  effect of that rule alone (reported). C-multi v1 is not affected (its MOTION agent keeps its own
  arousal move) and is not run.
extra metrics (C conditions)
  sat            share of frames in which the controller's target has a control clipped at 0 or 1
  max_rate       largest change of any offset per second in the run (a jump would show here)
  turb_temp_p95  95th percentile of the turbulence moved by the temporary layer (what F64 is for)
  resolve_left   largest temporary offset while a finished RESOLVE is the plan in force (0 expected)
  motif_dec      largest decoded emotion in a remembered motif (0 expected: memory stays neutral)
  comp_over_s    seconds in which the composition (offsets - temporary layer) is outside the range
                 (max_offset): the temporary layer could not be removed without leaving the range
PRE-SPECIFIED (notes/thesis_findings.md F64, before this run). For each beta > 0 and each controller X
(C v1, C-multi v1.2), paired bootstrap 95% CI:
  G1 non-inferiority X(beta) vs B v1 with E5's margins (H8)
  G2 response kept: X(beta) - X(0) steady energy_r and answered, lower end > -0.05
  G3 variety kept:  X(beta) - X(0) steady Vendi, lower end > -1.0
  G4 identity kept: X(beta) - X(0) A-B-A identity, lower end > -0.01, and identity of X(beta) > 0
  G5 no new saturation: X(beta) - X(0) sat (steady and A-B-A), upper end < 0.01
  G6 no faster change: max_rate over all runs <= max(0.15 /s, the same controller at beta 0)
     (0.15 = from -max_offset to +max_offset in move_time, smoothstep peak 1.5 x)
  G7 exact layers: resolve_left and motif_dec < 1e-9 in every run, and comp_over_s summed over the
     runs not above the same controller at beta 0
  A beta PASSES the engineering guard rails if G1-G7 hold for both controllers. The chosen beta is
  the smallest one that passes them and the blind intensity-only test (separate script, F64); if none
  does, F64 fails and the intensity direction is not changed.
Paired bootstrap (10,000 resamples, seed 0). Per-run results: runs/f64_train_<date>.csv.
"""

import argparse
import csv
import glob
import math
import multiprocessing
import os
import statistics
from dataclasses import replace
from datetime import datetime

import numpy as np

from evaluation import evaluate_c_multi_v11 as V             # C v1 / C-multi v1.1, answered, the team's negotiation
from evaluation.evaluate_c_multi_v11 import E, EM, M
from controllers.agentic.agent import C_MEMORY, CreativeAgentController
from controllers.agentic.decoder import CONTROLS, DECODER
from controllers.agentic.planner import intensity_part
from controllers.agentic.team import C_MULTI_V11, C_MULTI_V12, TeamController
from sources.emopia import load_clips, official_split

BETAS = (0.0, 0.5, 0.8, 1.0, 1.2)
CTRLS = {"C v1": C_MEMORY, "C-multi v1.2": C_MULTI_V12}
TURB = CONTROLS.index("turbulence")


def cond(ctrl_name, beta):
    return f"{ctrl_name} b={beta:.1f}"


for _name, _cfg in CTRLS.items():
    for _b in BETAS:
        E.CONFIGS[cond(_name, _b)] = replace(_cfg, planner=replace(_cfg.planner, intensity_beta=_b))
E.CONFIGS["C-multi v1.1"] = C_MULTI_V11      # frozen (F60)
CONDS = ("B v1", *(cond("C v1", b) for b in BETAS), "C-multi v1.1", *(cond("C-multi v1.2", b) for b in BETAS))
MAX_RATE = 1.5 * 2 * C_MEMORY.planner.max_offset / C_MEMORY.planner.move_time    # 0.15 /s

_kept = {}                                   # what F64 measures, for the last run of each condition


def _run_and_record(frames, name):
    """E.run (same loop, same result) that also keeps the temporary layer, the plan in force and the
    clipped frames of every run."""
    ctrl = E.make(name)
    ctrl.reset()
    smoother, current, sent, offsets = E.Smoother(), E.VisualAction(), [], []
    agent = isinstance(ctrl, CreativeAgentController) and ctrl.config.planning
    layer = agent and isinstance(ctrl, TeamController) and ctrl.config.intensity_layer
    beta = ctrl.config.planner.intensity_beta if agent else 0.0
    temp, resolved, clipped = [], [], []
    for f in frames:
        target = ctrl.act(f, current)
        current = smoother(target, f.t)
        sent.append(current)
        off = ctrl.info.get("agent", {}).get("offsets", {})
        o = [off.get(c, 0.0) for c in CONTROLS]
        offsets.append(o)
        x = np.array([getattr(target, c) for c in CONTROLS])
        clipped.append((bool((x <= 0.0).any() or (x >= 1.0).any()), bool(x[TURB] <= 0.0 or x[TURB] >= 1.0)))
        if agent:
            plan = ctrl.iplan if layer else ctrl.plan             # the plan that owns the intensity
            temp.append(plan.offsets_at(f.t) if layer else intensity_part(o, beta))
            resolved.append(plan.goal == "RESOLVE" and f.t >= plan.start + plan.duration)
    offsets = np.array(offsets)
    M._last[name] = (ctrl, frames[-1].t / 60)
    _kept[name] = {"t": np.array([f.t for f in frames]), "offs": offsets, "clipped": np.array(clipped),
                   "temp": np.array(temp) if agent else None, "resolved": np.array(resolved, dtype=bool)}
    return ctrl, sent, offsets


E.run = EM.run = _run_and_record             # the E3 / E4 metric code, unchanged, calls this


def f64_stats(ctrl, k) -> dict:
    t = k["t"]
    keep = (t >= 5) & (t <= t[-1] - 0.5)
    out = {"sat": float(k["clipped"][keep, 0].mean()), "sat_turb": float(k["clipped"][keep, 1].mean())}
    rate = np.abs(np.diff(k["offs"], axis=0)).max(axis=1) / np.diff(t)
    out["max_rate"] = float(rate[keep[1:]].max())
    if k["temp"] is not None:
        temp = k["temp"]
        out["turb_temp_p95"] = float(np.percentile(np.abs(temp[keep, TURB]), 95))
        out["resolve_left"] = float(np.abs(temp[k["resolved"]]).max()) if k["resolved"].any() else 0.0
        motifs = [s.motif for s in ctrl.memory.sections if s.motif is not None] if ctrl.config.use_memory else []
        out["motif_dec"] = max((float(np.abs(DECODER @ np.asarray(m)).max()) for m in motifs), default=0.0)
        comp = k["offs"] - temp                                   # the composition
        over = np.abs(comp).max(axis=1) > ctrl.config.planner.max_offset + 1e-9
        out["comp_over_s"] = float(over[keep].sum() / E.FPS)
    return out


def job(args):
    kind, playlist, seed = args
    rows = E.run_one((kind, playlist, seed, CONDS)) if kind == "steady" else EM.run_long((kind, playlist, seed, CONDS))
    for r in rows:
        ctrl, minutes = M._last[r["condition"]]
        if r["condition"].startswith("C-multi"):
            r.update(M.team_stats(ctrl, minutes))
        r.update(V.response(ctrl, minutes))
        r.update(f64_stats(ctrl, _kept[r["condition"]]))
    return rows


def same_as_f60(rows):
    """beta 0 (C v1), the frozen C-multi v1.1 and B v1 must reproduce the F60 run on the same inputs."""
    files = sorted(glob.glob(str(E.HERE / "runs" / "c6b_train_*.csv")))
    full = [f for f in files if not f.endswith("_quick.csv")]
    if not files:
        print("\nF60 reproduction: no runs/c6b_train_*.csv found, not compared")
        return
    path = (full or files)[-1]
    with open(path, newline="", encoding="utf-8") as f:
        old = {(r["condition"], r["set"], r["run"], r["seed"]): r for r in csv.DictReader(f)}
    same = {"B v1": "B v1", cond("C v1", 0.0): "C v1", "C-multi v1.1": "C-multi v1.1"}
    worst, n = {}, 0
    for r in rows:
        o = old.get((same.get(r["condition"]), r["set"], r["run"], str(r["seed"])))
        if o is None:
            continue
        n += 1
        for key, v in r.items():
            if key in o and o[key] not in ("", "nan") and isinstance(v, float) and not math.isnan(v):
                d = abs(v - float(o[key]))
                if d > 1e-9:
                    w = worst.setdefault(key, [0.0, 0])
                    w[0], w[1] = max(w[0], d), w[1] + 1
    print(f"\nF60 reproduction ({os.path.basename(path)}, {n} runs in common; differences below 1e-9 "
          f"= floating point of another machine): "
          + ("identical" if not worst else "; ".join(f"{k} up to {w[0]:.1e} in {w[1]} runs" for k, w in worst.items())))


def main():
    """Run the F64 beta grid on training songs, check the F60 reproduction, write
    runs/f64_train_<date>.csv and print the tables, the pre-specified checks per beta and the
    reported differences.
    """
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    args = ap.parse_args()

    clips, songs = load_clips(), official_split()
    steady = sorted(c.id for c in clips.values() if not c.conflict)
    jobs = [("steady", [c], 2000 + i) for i, c in enumerate(steady) if songs.get(clips[c].song) == "train"]
    jobs += [("aba", p, 4000 + i) for i, p in enumerate(EM.aba_playlists("train"))]
    if args.quick:
        jobs = jobs[::10]
    jobs.sort(key=lambda j: -len(j[1]))
    n_s = sum(j[0] == "steady" for j in jobs)
    print(f"train: {n_s} steady clips + {len(jobs) - n_s} A-B-A playlists, {len(CONDS)} conditions, "
          f"{args.workers} workers. Progress every 50 inputs.", flush=True)

    rows, t0 = [], datetime.now()
    with multiprocessing.get_context("spawn").Pool(args.workers) as pool:
        for n, res in enumerate(pool.imap_unordered(job, jobs), 1):
            rows += res
            if n % 50 == 0 or n == len(jobs):
                print(f"  {n:5d}/{len(jobs)} inputs  ({(datetime.now() - t0).seconds} s)", flush=True)
    rows.sort(key=lambda r: (r["set"], r["seed"], CONDS.index(r["condition"])))   # fixed order -> same CIs

    out = E.HERE / "runs" / f"f64_train_{datetime.now():%Y%m%d_%H%M}{'_quick' if args.quick else ''}.csv"
    keys = sorted({k for r in rows for k in r} - {"condition", "set", "run", "seed"})
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["condition", "set", "run", "seed", *keys])
        w.writeheader()
        w.writerows(rows)
    print(f"Per-run results: {out.relative_to(E.HERE)}")
    same_as_f60(rows)

    def ok(r, key):
        return key in r and not (isinstance(r[key], float) and math.isnan(r[key]))

    def values(c, kind, key):
        return [r[key] for r in rows if r["condition"] == c and r["set"] == kind and ok(r, key)]

    def mean(c, kind, key):
        v = values(c, kind, key)
        return statistics.mean(v) if v else math.nan

    def paired(a, b, kind, key):
        by = {}
        for r in rows:
            if r["set"] == kind and r["condition"] in (a, b) and ok(r, key):
                by.setdefault((r["run"], r["seed"]), {})[r["condition"]] = r[key]
        return [v[a] - v[b] for v in by.values() if len(v) == 2]

    def table(title, kind, cols, width=11):
        print(f"\n{title}")
        print(f"{'':20s}" + "".join(f"{c[1]:>{width}s}" for c in cols))
        for c in CONDS:
            print(f"{c:20s}" + "".join(f"{mean(c, kind, k[0]):{width}.4f}" for k in cols))

    table(f"STEADY ({n_s} clips): mean over clips", "steady",
          [("vendi", "diversity"), ("readable", "readable"), ("music_r_spd", "music r sp"),
           ("music_r_den", "music r de"), ("jitter", "jitter pal"), ("energy_r", "energy r"),
           ("answered", "answered"), ("intensity_time", "intens tim"), ("off_size", "off size")])
    table("STEADY: what F64 changes", "steady",
          [("turb_temp_p95", "turb temp"), ("sat", "saturated"), ("sat_turb", "sat turb"),
           ("max_rate", "max rate"), ("comp_over_s", "comp out s"), ("build_min", "BUILD/min"),
           ("release_min", "RELEAS/min"), ("resolve_min", "RESOLV/min")])
    table(f"A-B-A ({len(jobs) - n_s} playlists): mean over playlists", "aba",
          [("identity", "identity"), ("readable", "readable"), ("readable_after", "read after"),
           ("music_r_den", "music r de"), ("jitter", "jitter pal"), ("answered", "answered"),
           ("sat", "saturated"), ("comp_over_s", "comp out s"), ("resolve_left", "resolv lef"),
           ("motif_dec", "motif dec")])

    rng = np.random.default_rng(0)

    def ci(d):
        lo, hi = E.boot_ci(d, rng)
        return statistics.mean(d), lo, hi

    def worst(c, key):
        v = values(c, "steady", key) + values(c, "aba", key)
        return max(v) if v else math.nan

    def total(c, key):
        return sum(values(c, "steady", key) + values(c, "aba", key))

    print("\nPRE-SPECIFIED (F64; paired bootstrap 95% CI; training songs only)")
    passed = {}
    for b in BETAS[1:]:
        passed[b] = True
        for name in CTRLS:
            x, x0 = cond(name, b), cond(name, 0.0)
            res = []
            for kind, key, margin, higher in (("steady", "readable", 0.01, True), ("steady", "music_r_spd", 0.02, True),
                                              ("steady", "music_r_den", 0.02, True), ("steady", "jitter", 0.001, False),
                                              ("aba", "readable", 0.01, True), ("aba", "readable_after", 0.02, True)):
                m, lo, hi = ci(paired(x, "B v1", kind, key))
                res.append(("G1", f"vs B v1 {kind} {key}", m, lo, hi, lo > -margin if higher else hi < margin))
            for key, margin in (("energy_r", -0.05), ("answered", -0.05), ("vendi", -1.0)):
                m, lo, hi = ci(paired(x, x0, "steady", key))
                res.append(("G3" if key == "vendi" else "G2", f"vs b=0 steady {key}", m, lo, hi, lo > margin))
            m, lo, hi = ci(paired(x, x0, "aba", "identity"))
            m2, lo2, hi2 = ci(values(x, "aba", "identity"))
            res.append(("G4", "vs b=0 aba identity", m, lo, hi, lo > -0.01))
            res.append(("G4", "identity itself", m2, lo2, hi2, lo2 > 0))
            for kind in ("steady", "aba"):
                m, lo, hi = ci(paired(x, x0, kind, "sat"))
                res.append(("G5", f"vs b=0 {kind} saturated", m, lo, hi, hi < 0.01))
            limit = max(MAX_RATE, worst(x0, "max_rate"))
            res.append(("G6", f"max rate (limit {limit:.3f})", worst(x, "max_rate"), math.nan, math.nan,
                        worst(x, "max_rate") <= limit + 1e-12))
            for key in ("resolve_left", "motif_dec"):
                res.append(("G7", f"largest {key}", worst(x, key), math.nan, math.nan, worst(x, key) < 1e-9))
            res.append(("G7", f"comp_over_s, all runs (b=0: {total(x0, 'comp_over_s'):.1f})",
                        total(x, "comp_over_s"), math.nan, math.nan, total(x, "comp_over_s") <= total(x0, "comp_over_s") + 1e-9))
            good = all(r[-1] for r in res)
            passed[b] = passed[b] and good
            print(f"\n  {x}: {'PASSES' if good else 'FAILS'}")
            for g, label, m, lo, hi, yes in res:
                band = "" if math.isnan(lo) else f" [{lo:+.4f}, {hi:+.4f}]"
                print(f"    {g} {label:32s} {m:+.4f}{band}  {'ok' if yes else 'NOT ok'}")
    print("\nREPORTED: X(beta) - X(0), steady")
    for name in CTRLS:
        for b in BETAS[1:]:
            parts = []
            for key in ("turb_temp_p95", "readable", "music_r_spd", "off_size", "build_min"):
                m, lo, hi = ci(paired(cond(name, b), cond(name, 0.0), "steady", key))
                parts.append(f"{key} {m:+.4f} [{lo:+.4f}, {hi:+.4f}]")
            print(f"  {cond(name, b):20s} " + ";  ".join(parts))
    print("\nREPORTED: the range rule alone, C-multi v1.2 b=0.0 - C-multi v1.1 (frozen)")
    for kind, key in (("steady", "vendi"), ("steady", "readable"), ("steady", "energy_r"), ("steady", "answered"),
                      ("aba", "identity"), ("aba", "readable"), ("steady", "comp_over_s"), ("aba", "comp_over_s")):
        m, lo, hi = ci(paired(cond("C-multi v1.2", 0.0), "C-multi v1.1", kind, key))
        print(f"  {kind:6s} {key:15s} {m:+.4f} [{lo:+.4f}, {hi:+.4f}]")
    good = [b for b in BETAS[1:] if passed[b]]
    print(f"\nENGINEERING GUARD RAILS passed (both controllers): beta {', '.join(f'{b:.1f}' for b in good) or 'none'}")
    print("The chosen beta = the smallest of these that also passes the blind intensity-only test (F64).")


if __name__ == "__main__":
    main()
