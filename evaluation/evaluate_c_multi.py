"""Evaluation E5: C-multi (team of specialists with complement negotiation) vs C-single (C v1).

    python -m evaluation.evaluate_c_multi --split train          # training songs (first)
    python -m evaluation.evaluate_c_multi --split heldout        # confirmation, run once (val + test songs)
    python -m evaluation.evaluate_c_multi --split train --quick  # every 10th input, to check that it works

RQ-C2: does a team of specialist agents, coordinating through a shared state, produce more varied yet
coherent development than one central planner?

inputs (same seeds as before)
  steady   every clean clip of the split (seeds 2000+, as E3)            development + guard rails
  aba      the 120 A1 -> B -> A2 playlists of the split (seeds 4000+, E4) structure + guard rails
conditions
  B v1, C-beat, C v1 (= C_MEMORY, the frozen single agent), C-multi (C_MULTI), and the ablation
  C-multi-noneg (no complements: each specialist alone inside a private emotion budget).
  All C conditions: same perception, same budget and hard rules, same memory, same world model.

hypotheses, fixed before the held-out run (notes/thesis_findings.md F58)
  H7  (primary) more varied: steady Vendi C-multi > C v1 (lower end of the 95% CI > 0)
  H8  guard rails, NON-INFERIORITY C-multi vs B v1: steady readable 1 pp, music r speed / density 0.02,
      palette jitter +0.001; A-B-A readable 1 pp, readable after a change 2 pp
  H9  coordination matters: steady Vendi C-multi > C-multi-noneg
  H10 coherent structure kept: A-B-A identity of C-multi > 0 (same emotion closer than different ones)
  Reported, not tested: C-multi - C v1 on identity, recall, distinct, offset size / path, effort,
  energy coupling, starts on a note; the team's negotiation (requests, accepts, declines and why,
  complements with one or two partners, awards by lead, defers).
  Caveat fixed in advance: the team can make bigger joint moves inside the same budget (a complement
  spreads the emotional cost over partners), so offset size and effort are reported next to Vendi.
Paired bootstrap (10,000 resamples, seed 0). Per-run results: runs/c6_<split>_<date>.csv.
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
from controllers.agentic.team import C_MULTI, C_MULTI_NO_NEGOTIATION
from sources.emopia import load_clips, official_split

E.CONFIGS.update({"C v1": C_MEMORY, "C-multi": C_MULTI, "C-multi-noneg": C_MULTI_NO_NEGOTIATION})
STEADY = ("B v1", "C-beat", "C v1", "C-multi", "C-multi-noneg")
ABA = ("B v1", "C v1", "C-multi", "C-multi-noneg")
TEAM = ("C-multi", "C-multi-noneg")
SPLITS = {"heldout": ("val", "test"), "train": ("train",)}

_last = {}                                   # the controller of the last run of each condition


def _run_and_keep(frames, name):
    ctrl, sent, offs = E._plain_run(frames, name)
    _last[name] = (ctrl, frames[-1].t / 60)
    return ctrl, sent, offs


if not hasattr(E, "_plain_run"):             # the E3 / E4 metric code, unchanged, keeps the team for us
    E._plain_run = E.run
    E.run = EM.run = _run_and_keep


def team_stats(ctrl, minutes) -> dict:
    """The team's negotiation, per minute (and shares)."""
    kinds = Counter(m[3] for m in ctrl.messages)
    why = Counter(m[4].split(": ")[1] for m in ctrl.messages if m[3] == "DECLINE")
    creative = [w for w in ctrl.awards if w["goal"] in ("DEVELOP", "CONTRAST")]
    out = {f"{k.lower().replace(' ', '_')}_min": kinds[k] / minutes
           for k in ("REQUEST", "ACCEPT", "DECLINE", "NO AGREEMENT", "AWARD", "DEFER")}
    out.update({"decline_busy_min": why["busy with its own move"] / minutes,
                "decline_undo_min": why["would undo its own last move"] / minutes,
                "decline_range_min": why["would leave its range"] / minutes})
    if creative:
        out["complement_share"] = statistics.mean(bool(w["partners"]) for w in creative)
        out["two_partner_share"] = statistics.mean(len(w["partners"]) == 2 for w in creative)
        for lead in ("COLOUR", "FORM", "MOTION"):
            out[f"lead_{lead.lower()}"] = statistics.mean(w["lead"] == lead for w in creative)
    return out


def job(args):
    kind, playlist, seed = args
    if kind == "steady":
        rows = E.run_one(("steady", playlist, seed, STEADY))
    else:
        rows = EM.run_long(("aba", playlist, seed, ABA))
    for r in rows:
        if r["condition"] in TEAM:
            r.update(team_stats(*_last[r["condition"]]))
    return rows


def main():
    """Run E5 on one split (--split), write runs/c6_<split>_<date>.csv and print the steady,
    A-B-A and negotiation tables and the hypothesis tests.
    """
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
          f"Progress every 100 inputs.", flush=True)

    rows, t0 = [], datetime.now()
    with multiprocessing.get_context("spawn").Pool(args.workers) as pool:
        for n, res in enumerate(pool.imap_unordered(job, jobs), 1):
            rows += res
            if n % 100 == 0 or n == len(jobs):
                print(f"  {n:5d}/{len(jobs)} inputs  ({(datetime.now() - t0).seconds} s)", flush=True)
    rows.sort(key=lambda r: (r["set"], r["seed"], r["condition"]))   # fixed order -> same CIs every run

    out = E.HERE / "runs" / f"c6_{args.split}_{datetime.now():%Y%m%d_%H%M}{'_quick' if args.quick else ''}.csv"
    keys = sorted({k for r in rows for k in r} - {"condition", "set", "run", "seed"})
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["condition", "set", "run", "seed", *keys])
        w.writeheader()
        w.writerows(rows)
    print(f"Per-run results: {out.relative_to(E.HERE)}")

    def values(cond, kind, key):
        return [r[key] for r in rows if r["condition"] == cond and r["set"] == kind and key in r
                and not (isinstance(r[key], float) and math.isnan(r[key]))]

    def mean(cond, kind, key):
        v = values(cond, kind, key)
        return statistics.mean(v) if v else math.nan

    def paired(a, b, kind, key):
        by = {}
        for r in rows:
            if r["set"] == kind and r["condition"] in (a, b) and key in r and not (
                    isinstance(r[key], float) and math.isnan(r[key])):
                by.setdefault((r["run"], r["seed"]), {})[r["condition"]] = r[key]
        return [v[a] - v[b] for v in by.values() if len(v) == 2]

    def table(title, conds, kind, cols, width=13):
        print(f"\n{title}")
        print(f"{'':15s}" + "".join(f"{c[1]:>{width}s}" for c in cols))
        for cond in conds:
            print(f"{cond:15s}" + "".join(f"{mean(cond, kind, c[0]):{width}.4f}" for c in cols))

    table(f"STEADY ({n_s} clips): mean over clips", STEADY, "steady",
          [("vendi", "diversity"), ("readable", "readable"), ("music_r_spd", "music r spd"),
           ("music_r_den", "music r den"), ("jitter", "jitter pal"), ("effort", "effort/min"),
           ("off_size", "offset size"), ("off_path", "offset path"), ("energy_r", "energy r"),
           ("start_on_note", "on a note")])
    table(f"A-B-A ({len(jobs) - n_s} playlists): mean over playlists", ABA, "aba",
          [("identity", "identity"), ("recall_off", "recall"), ("distinct_off", "distinct"),
           ("vendi", "diversity"), ("readable", "readable"), ("readable_after", "read. after"),
           ("music_r_den", "music r den"), ("jitter", "jitter pal"), ("returns", "returns")])
    table("THE TEAM'S NEGOTIATION (steady clips, per minute / share of creative moves)", TEAM, "steady",
          [("request_min", "requests"), ("accept_min", "accepts"), ("decline_busy_min", "decl busy"),
           ("decline_undo_min", "decl undo"), ("decline_range_min", "decl range"), ("award_min", "awards"),
           ("defer_min", "defers"), ("complement_share", "complement"), ("two_partner_share", "2 partners"),
           ("lead_colour", "lead COLOUR"), ("lead_form", "lead FORM"), ("lead_motion", "lead MOTION")], 12)

    rng = np.random.default_rng(0)

    def ci(d):
        lo, hi = E.boot_ci(d, rng)
        return statistics.mean(d), lo, hi

    print("\nHYPOTHESES (paired bootstrap 95% CI)")
    m, lo, hi = ci(paired("C-multi", "C v1", "steady", "vendi"))
    print(f"  H7  Vendi C-multi - C v1 (steady): {m:+.3f} [{lo:+.3f}, {hi:+.3f}] -> {'SUPPORTED' if lo > 0 else 'NOT supported'}")
    print("  H8  non-inferiority C-multi vs B v1 (margin):")
    for kind, key, margin, higher in (("steady", "readable", 0.01, True), ("steady", "music_r_spd", 0.02, True),
                                      ("steady", "music_r_den", 0.02, True), ("steady", "jitter", 0.001, False),
                                      ("aba", "readable", 0.01, True), ("aba", "readable_after", 0.02, True)):
        m, lo, hi = ci(paired("C-multi", "B v1", kind, key))
        ok = lo > -margin if higher else hi < margin
        print(f"      {kind:6s} {key:15s} {m:+.4f} [{lo:+.4f}, {hi:+.4f}]  margin {margin}  "
              f"-> {'NON-INFERIOR' if ok else 'NOT shown'}")
    m, lo, hi = ci(paired("C-multi", "C-multi-noneg", "steady", "vendi"))
    print(f"  H9  Vendi C-multi - C-multi-noneg (steady): {m:+.3f} [{lo:+.3f}, {hi:+.3f}] -> "
          f"{'SUPPORTED' if lo > 0 else 'NOT supported'}")
    m, lo, hi = ci(values("C-multi", "aba", "identity"))
    print(f"  H10 identity of C-multi (A-B-A): {m:+.4f} [{lo:+.4f}, {hi:+.4f}] -> {'SUPPORTED' if lo > 0 else 'NOT supported'}")
    print("  Reported: C-multi - C v1")
    for kind, key in (("aba", "identity"), ("aba", "recall_off"), ("aba", "distinct_off"), ("steady", "readable"),
                      ("steady", "off_size"), ("steady", "off_path"), ("steady", "effort"), ("steady", "energy_r"),
                      ("steady", "start_on_note"), ("aba", "vendi")):
        m, lo, hi = ci(paired("C-multi", "C v1", kind, key))
        print(f"      {kind:6s} {key:15s} {m:+.4f} [{lo:+.4f}, {hi:+.4f}]")


if __name__ == "__main__":
    main()