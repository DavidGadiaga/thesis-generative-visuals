"""Follow-up (F60): C-multi v1.1 (shared intensity layer) vs C-multi v1, on training songs only.

    python -m evaluation.evaluate_c_multi_v11           # every training input (steady clips + A-B-A playlists)
    python -m evaluation.evaluate_c_multi_v11 --quick   # every 10th input, to check that it works

A follow-up engineering improvement, not a confirmation: v1.1 was designed after E5 from training
results, so it is evaluated on training songs only. The held-out songs confirmed C-multi v1 (F59) and
are not used here.

question: does separating the temporary music-driven intensity from the specialists' creative plans
restore the response to the music's BUILD / RELEASE requests, without losing what v1 gained (variety,
guard rails, identity, the negotiation)?

inputs: E5's training inputs and seeds (steady clips 2000+, A-B-A playlists 4000+).
conditions: B v1, C v1, C-multi (v1, frozen), C-multi v1.1. Metrics: E3 / E4 / E5 code, unchanged, plus
  answered   share of the music's requests answered: an episode = consecutive seconds in which the
             loudness trend asks for the same BUILD / RELEASE (outside transitions and the settle time);
             answered if a matching move starts during it.
PRE-SPECIFIED (notes/thesis_findings.md F60, before this run):
  Q1 (primary) energy coupling: steady energy_r v1.1 > v1 (lower end of the 95% CI > 0)
  Q2 response: steady answered v1.1 > v1
  Q3 variety kept: steady Vendi v1.1 - v1 > -1.0 (about 10% of v1's gain over C v1)
  Q4 guard rails: non-inferiority v1.1 vs B v1 with E5's margins (H8)
  Q5 identity kept: A-B-A identity v1.1 - v1 > -0.01, and identity of v1.1 > 0
  Reported: v1.1 - C v1 on readable and energy coupling; intensity time; BUILD / RELEASE / RESOLVE per
  minute; offset size; the negotiation (v1.1 vs v1).
Paired bootstrap (10,000 resamples, seed 0). Per-run results: runs/c6b_train_<date>.csv.
"""

import argparse
import csv
import math
import multiprocessing
import os
import statistics
from datetime import datetime

import numpy as np

from evaluation import evaluate_c_multi as M                 # registers C v1 / C-multi and keeps each run's controller
from evaluation.evaluate_c_multi import E, EM
from controllers.agentic.agent import CreativeAgentController
from controllers.agentic.team import C_MULTI_V11, TeamController
from sources.emopia import load_clips, official_split

E.CONFIGS["C-multi v1.1"] = C_MULTI_V11
CONDS = ("B v1", "C v1", "C-multi", "C-multi v1.1")
TEAM = ("C-multi", "C-multi v1.1")



def music_request(ctrl, now):
    """BUILD / RELEASE if the loudness trend asks for it this second (outside transitions and settle)."""
    pc = ctrl.config.planner
    waiting = ctrl._commit_v.release_at is not None or ctrl._commit_a.release_at is not None
    if waiting or ctrl.last_change > ctrl.prev_tick or now - ctrl.last_change < pc.settle:
        return None
    plans = [ag.plan for ag in ctrl.team.values()] + [ctrl.iplan] if isinstance(ctrl, TeamController) else [ctrl.plan]
    if any(p.goal == "TRANSITION" and now < p.start + p.duration for p in plans):
        return None
    trend = ctrl._loudness_trend()
    return "BUILD" if trend > pc.trend_threshold else "RELEASE" if trend < -pc.trend_threshold else None


def listening(tick):
    """Wrap a slow tick: note every request of the music and whether a matching move started."""
    def wrapped(self, now, v, a, current):
        goal = music_request(self, now) if self.config.planning else None
        n = len(self.decisions)
        tick(self, now, v, a, current)
        if goal is not None:
            started = any(d["plan"].startswith(goal) for d in self.decisions[n:])
            self.__dict__.setdefault("requests", []).append((now, goal, started))
    return wrapped


if not hasattr(TeamController, "_plain_tick"):    # once per process (workers re-import this file)
    TeamController._plain_tick = TeamController._slow_tick
    TeamController._slow_tick = listening(TeamController._plain_tick)
    CreativeAgentController._plain_tick = CreativeAgentController._slow_tick
    CreativeAgentController._slow_tick = listening(CreativeAgentController._plain_tick)


def response(ctrl, minutes) -> dict:
    """Episodes = consecutive seconds with the same request; answered = a matching move started."""
    if not isinstance(ctrl, CreativeAgentController):
        return {}
    episodes, prev = [], None
    for t, goal, started in getattr(ctrl, "requests", []):
        if prev is None or goal != prev[1] or t - prev[0] > 1.5:
            episodes.append(started)
        else:
            episodes[-1] = episodes[-1] or started
        prev = (t, goal)
    out = {"requests_min": len(episodes) / minutes}
    if episodes:
        out["answered"] = statistics.mean(episodes)
    return out


def job(args):
    kind, playlist, seed = args
    rows = E.run_one((kind, playlist, seed, CONDS)) if kind == "steady" else EM.run_long((kind, playlist, seed, CONDS))
    for r in rows:
        ctrl, minutes = M._last[r["condition"]]
        if r["condition"] in TEAM:
            r.update(M.team_stats(ctrl, minutes))
        r.update(response(ctrl, minutes))
    return rows



def main():
    """Run the F60 follow-up on training songs, write runs/c6b_train_<date>.csv and print the
    tables and the pre-specified checks.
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
    print(f"train: {n_s} steady clips + {len(jobs) - n_s} A-B-A playlists, {args.workers} workers. "
          f"Progress every 100 inputs.", flush=True)

    rows, t0 = [], datetime.now()
    with multiprocessing.get_context("spawn").Pool(args.workers) as pool:
        for n, res in enumerate(pool.imap_unordered(job, jobs), 1):
            rows += res
            if n % 100 == 0 or n == len(jobs):
                print(f"  {n:5d}/{len(jobs)} inputs  ({(datetime.now() - t0).seconds} s)", flush=True)
    rows.sort(key=lambda r: (r["set"], r["seed"], r["condition"]))   # fixed order -> same CIs every run

    out = E.HERE / "runs" / f"c6b_train_{datetime.now():%Y%m%d_%H%M}{'_quick' if args.quick else ''}.csv"
    keys = sorted({k for r in rows for k in r} - {"condition", "set", "run", "seed"})
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["condition", "set", "run", "seed", *keys])
        w.writeheader()
        w.writerows(rows)
    print(f"Per-run results: {out.relative_to(E.HERE)}")

    def ok(r, key):
        return key in r and not (isinstance(r[key], float) and math.isnan(r[key]))

    def mean(cond, kind, key):
        v = [r[key] for r in rows if r["condition"] == cond and r["set"] == kind and ok(r, key)]
        return statistics.mean(v) if v else math.nan

    def paired(a, b, kind, key):
        by = {}
        for r in rows:
            if r["set"] == kind and r["condition"] in (a, b) and ok(r, key):
                by.setdefault((r["run"], r["seed"]), {})[r["condition"]] = r[key]
        return [v[a] - v[b] for v in by.values() if len(v) == 2]

    def table(title, conds, kind, cols, width=12):
        print(f"\n{title}")
        print(f"{'':14s}" + "".join(f"{c[1]:>{width}s}" for c in cols))
        for cond in conds:
            print(f"{cond:14s}" + "".join(f"{mean(cond, kind, c[0]):{width}.4f}" for c in cols))

    table(f"STEADY ({n_s} clips): mean over clips", CONDS, "steady",
          [("vendi", "diversity"), ("readable", "readable"), ("music_r_spd", "music r spd"),
           ("music_r_den", "music r den"), ("jitter", "jitter pal"), ("energy_r", "energy r"),
           ("answered", "answered"), ("intensity_time", "intens time"), ("off_size", "offset size")])
    table("STEADY: the intensity layer, per minute", CONDS[1:], "steady",
          [("requests_min", "requests"), ("build_min", "BUILD"), ("release_min", "RELEASE"),
           ("resolve_min", "RESOLVE"), ("start_on_note", "on a note")])
    table(f"A-B-A ({len(jobs) - n_s} playlists): mean over playlists", CONDS, "aba",
          [("identity", "identity"), ("recall_off", "recall"), ("distinct_off", "distinct"),
           ("vendi", "diversity"), ("readable", "readable"), ("readable_after", "read. after"),
           ("music_r_den", "music r den"), ("jitter", "jitter pal"), ("answered", "answered")])
    table("THE TEAM'S NEGOTIATION (steady clips, per minute / share of creative moves)", TEAM, "steady",
          [("request_min", "requests"), ("accept_min", "accepts"), ("decline_busy_min", "decl busy"),
           ("award_min", "awards"), ("defer_min", "defers"), ("complement_share", "complement"),
           ("lead_colour", "lead COLOUR"), ("lead_form", "lead FORM"), ("lead_motion", "lead MOTION")])

    
    rng = np.random.default_rng(0)

    def ci(d):
        lo, hi = E.boot_ci(d, rng)
        return statistics.mean(d), lo, hi

    def verdict(yes):
        return "SUPPORTED" if yes else "NOT supported"

    print("\nPRE-SPECIFIED (F60; paired bootstrap 95% CI; training songs only)")
    m, lo, hi = ci(paired("C-multi v1.1", "C-multi", "steady", "energy_r"))
    print(f"  Q1 energy r v1.1 - v1 (steady):    {m:+.4f} [{lo:+.4f}, {hi:+.4f}] -> {verdict(lo > 0)}")
    m, lo, hi = ci(paired("C-multi v1.1", "C-multi", "steady", "answered"))
    print(f"  Q2 answered v1.1 - v1 (steady):    {m:+.4f} [{lo:+.4f}, {hi:+.4f}] -> {verdict(lo > 0)}")
    m, lo, hi = ci(paired("C-multi v1.1", "C-multi", "steady", "vendi"))
    print(f"  Q3 Vendi v1.1 - v1 (steady):       {m:+.3f} [{lo:+.3f}, {hi:+.3f}]  margin -1.0 -> {verdict(lo > -1.0)}")
    print("  Q4 non-inferiority v1.1 vs B v1 (margin):")
    for kind, key, margin, higher in (("steady", "readable", 0.01, True), ("steady", "music_r_spd", 0.02, True),
                                      ("steady", "music_r_den", 0.02, True), ("steady", "jitter", 0.001, False),
                                      ("aba", "readable", 0.01, True), ("aba", "readable_after", 0.02, True)):
        m, lo, hi = ci(paired("C-multi v1.1", "B v1", kind, key))
        good = lo > -margin if higher else hi < margin
        print(f"      {kind:6s} {key:15s} {m:+.4f} [{lo:+.4f}, {hi:+.4f}]  margin {margin}  "
              f"-> {'NON-INFERIOR' if good else 'NOT shown'}")
    m, lo, hi = ci(paired("C-multi v1.1", "C-multi", "aba", "identity"))
    m2, lo2, hi2 = ci([r["identity"] for r in rows if r["condition"] == "C-multi v1.1" and r["set"] == "aba"])
    print(f"  Q5 identity v1.1 - v1 (A-B-A):     {m:+.4f} [{lo:+.4f}, {hi:+.4f}]  margin -0.01; "
          f"identity v1.1 {m2:+.4f} [{lo2:+.4f}, {hi2:+.4f}] -> {verdict(lo > -0.01 and lo2 > 0)}")
    print("  Reported")
    for a, b, kind, key in (("C-multi v1.1", "C v1", "steady", "readable"), ("C-multi v1.1", "C v1", "steady", "energy_r"),
                            ("C-multi v1.1", "C-multi", "steady", "readable"),
                            ("C-multi v1.1", "C-multi", "steady", "intensity_time"),
                            ("C-multi v1.1", "C-multi", "steady", "off_size"),
                            ("C-multi v1.1", "C-multi", "steady", "start_on_note"),
                            ("C-multi v1.1", "C-multi", "steady", "award_min"),
                            ("C-multi v1.1", "C-multi", "steady", "complement_share"),
                            ("C-multi v1.1", "C-multi", "aba", "answered")):
        m, lo, hi = ci(paired(a, b, kind, key))
        print(f"      {a} - {b:8s} {kind:6s} {key:15s} {m:+.4f} [{lo:+.4f}, {hi:+.4f}]")


if __name__ == "__main__":
    main()