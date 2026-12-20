"""F64 blind test: is the intensity layer (BUILD / RELEASE) visible on Design 2, for each beta?

Same protocol as check_visibility.py (F62 / F63): A's look for the four emotion quadrants, the move
played live over OSC with C's 4 s smooth shape, drift 0, catch trials, same answers and same
scoring. Only the moves change: BUILD or RELEASE along PURE_AROUSAL + beta * texture_motion
(F64), decoded arousal k = 0.05 and 0.10, for every beta of the F64 grid (beta 0 = as frozen,
the reference). Each move is played once on each of the four starting looks (two BUILD, two RELEASE).

    python -m checks.check_visibility_intensity                  # whole test, 4 blocks (about 35 min)
    python -m checks.check_visibility_intensity --block 2        # only block 2 (same plan: the seed fixes it)
    python -m checks.check_visibility_intensity --summary runs/visibility_intensity_*.csv
    python -m checks.check_visibility_intensity --dry --auto --speedup 100   # test without TouchDesigner

Pre-registered (notes/thesis_findings.md F64): a beta is VISIBLE if both of its steps (k = 0.05 and
0.10) reach a mean score >= 0.75 in a valid session (false alarms <= 0.25). Reported for every beta;
the F64 decision also needs the engineering guard rails.
The truth (which beta, which step, which sign) is written only to the CSV in runs/: open it at the end.
"""

import argparse
import csv
import glob
import random
from datetime import datetime
from pathlib import Path

import numpy as np

from checks import check_visibility as V
from controllers.agentic.planner import intensity_direction
from core import VisualAction

SEED = 64                                   # new seed: new signs, order and onsets
BETAS = (0.0, 0.5, 0.8, 1.0, 1.2)           # the F64 grid
STEPS = V.BUILD                             # (0.05, 0.10): decoded arousal of BUILD / RELEASE
REPS = 4                                    # once per starting look
CATCH_SHARE = 0.2                           # as F62 / F63


def build_items() -> dict:
    """name -> (group, change of the 5 controls for sign +, i.e. BUILD). Group = the beta."""
    return {f"b{b:.1f}_k{k:.2f}": (f"b{b:.1f}", k * intensity_direction(b)) for b in BETAS for k in STEPS}


def f64_verdict(rows: list) -> None:
    """Pre-registered F64 rule, per beta."""
    rows = [r for r in rows if r.get("seen")]
    catch = [float(r["score"]) for r in rows if r["item"] == "catch"]
    valid = bool(catch) and float(np.mean(catch)) <= 0.25
    print(f"\n=== F64: per beta (VISIBLE = both steps >= 0.75, valid session) ===")
    for b in BETAS:
        scores = []
        for k in STEPS:
            rs = [float(r["score"]) for r in rows if r["item"] == f"b{b:.1f}_k{k:.2f}"]
            scores.append(float(np.mean(rs)) if rs else float("nan"))
        ok = valid and all(s >= 0.75 for s in scores)
        done = all(not np.isnan(s) for s in scores)
        state = ("VISIBLE" if ok else "not visible") if done else "incomplete"
        print(f"  beta {b:.1f}: k 0.05 -> {scores[0]:.2f}   k 0.10 -> {scores[1]:.2f}   {state}")
    if not valid:
        print("  (session not valid or no catch trials: no beta can be VISIBLE)")


def main() -> None:
    """Same runner as check_visibility.main for the F64 moves: live blocks or --summary, answers
    written to runs/ after every trial, scored with the F64 rule per beta.
    """
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--block", type=int, choices=(1, 2, 3, 4), help="run only this block")
    p.add_argument("--summary", nargs="+", metavar="CSV", help="only print the summary of these runs")
    p.add_argument("--dry", action="store_true", help="do not send OSC (test without TouchDesigner)")
    p.add_argument("--auto", action="store_true", help="random answers (test only)")
    p.add_argument("--speedup", type=float, default=1.0, help="run faster than real time (test only)")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=7000)
    args = p.parse_args()

    if args.summary:
        files = [f for pattern in args.summary for f in sorted(glob.glob(pattern))]
        rows = [r for f in files for r in csv.DictReader(open(f, newline="", encoding="utf-8"))]
        print(f"File: {len(files)}")
        V.summarize(rows)
        f64_verdict(rows)
        return

    if args.dry:
        class DryRenderer:
            def send(self, action, t):
                pass
        renderer = DryRenderer()
    else:
        from renderers import OSCRenderer                 # needs python-osc, only for live runs
        renderer = OSCRenderer(args.host, args.port)

    items = build_items()
    blocks = V.make_plan(items, reps=REPS, catch_share=CATCH_SHARE, seed=SEED)
    chosen = [args.block] if args.block else [1, 2, 3, 4]
    total = sum(len(blocks[b - 1]) for b in chosen)
    auto = random.Random(0) if args.auto else None
    player = V.Player(renderer, args.speedup)

    out = Path("runs") / (f"visibility_intensity_s{SEED}_{datetime.now():%Y%m%d_%H%M%S}_"
                          f"{'b%d' % args.block if args.block else 'all'}.csv")
    out.parent.mkdir(exist_ok=True)
    print(__doc__.split("\n\n")[0])
    print(f"\nTrials: {total} in {len(chosen)} blocks. Answers saved to {out} (do not open it before the end).")
    if auto is None:
        input("TouchDesigner full screen, then press Enter to start... ")

    rows, n = [], 0
    try:
        with open(out, "w", newline="", encoding="utf-8") as f:
            writer = None
            for b in chosen:
                block = blocks[b - 1]
                look = V.base_look(*V.QUADRANTS[block[0]["base"]])
                follow = V.follow_time(look.deformation)
                print(f"\n=== Block {b}: new starting look, let it settle ===")
                player.hold(look, max(20.0, 4 * follow))        # long settle after the change of base
                for i, trial in enumerate(block, 1):
                    n += 1
                    row = V.run_trial(player, trial, items, look, max(8.0, 2.5 * follow),
                                      f"Trial {n}/{total}", auto)
                    row.update(seed=SEED, block=b, trial_in_block=i)
                    if writer is None:
                        writer = csv.DictWriter(f, fieldnames=list(row))
                        writer.writeheader()
                    writer.writerow(row)
                    f.flush()                                    # nothing lost if stopped
                    rows.append(row)
                if b != chosen[-1] and auto is None:
                    input("\nEnd of block. Pause: press Enter to continue (Ctrl+C to stop)... ")
    except KeyboardInterrupt:
        print("\nTest stopped: finished trials are saved.")
    finally:
        player.move(player.smoother.state, VisualAction(), 1.0)  # back to neutral (all 0.5)
    V.summarize(rows)
    f64_verdict(rows)
    print(f"\nResults: {out}\nSummary of several sessions:  "
          f"python -m checks.check_visibility_intensity --summary runs/visibility_intensity_*.csv")


if __name__ == "__main__":
    main()
