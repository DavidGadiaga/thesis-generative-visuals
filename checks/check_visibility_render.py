"""F66: are the moves that were not visible in F62-F64 visible on the final visual engine?

    python -m checks.check_visibility_render --render    # makes the trial videos (about 15-20 min)
    python -m checks.check_visibility_render             # the blind test (about 10 min)
    python -m checks.check_visibility_render --summary runs/visibility_f66_*.csv

F62, F63 and the F64 blind test ran on a 30 fps engine (half the per-frame motion of the original
patch). On the final engine (cook rate 60, Realtime off, rendered at nominal speed, speed top slowed,
cache fix) what was visible is taken to stay visible; this re-checks only what was not: intensity
(BUILD / RELEASE of the frozen C v1, k = 0.05 and 0.10), density alone, palette alone, speed alone
(0.06). Same moves, same shape (4 s smoothstep), same starting looks (A's look for the four
quadrants), same drift 0, same answers, scoring, verdicts and validity rule as check_visibility.py
(F62 / F63). Each move twice (two starting looks, opposite signs), 3 catch trials, random order,
seed 66.

Every trial is a rendered video of 20 s (the look already settled; the move starts at a random time
between 4 and 8 s), named only by its number (Videos/thesis_stage2/f66/t01.mp4 ...). The truth is in
runs/f66_plan.csv: do not open it before the end. The test plays the videos one by one, full screen
with VLC if it is installed (otherwise in the default player: close it when the video ends), then asks
the usual questions.
"""

import argparse
import csv
import glob
import os
import random
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

import numpy as np

from blind_tests import stage2 as S
from checks import check_visibility as V
from core import Smoother

SEED = 66
WEAK = ("intensity_0.05", "intensity_0.10", "single_density", "single_palette", "single_speed")
OUT = S.VIDEOS / "f66"
PLAN = S.HERE / "runs" / "f66_plan.csv"
SETTLE = 900                                   # 15 s at 60 fps: every starting look has settled


def plan() -> list:
    items = {k: v for k, v in V.build_items().items() if k in WEAK}
    blocks = V.make_plan(items, reps=2, catch_share=0.25, seed=SEED)
    trials = [t for b in blocks for t in b]
    random.Random(SEED).shuffle(trials)
    for i, t in enumerate(trials, 1):
        t["n"] = i
    return trials, items


def trial_stream(trial: dict, items: dict) -> list:
    """20 s at 30 fps: the starting look, the move (4 s smoothstep) at the onset, then held;
    through the shared Smoother as in the live test."""
    look = V.base_look(*V.QUADRANTS[trial["base"]])                  # drift 0 (V.drift)
    change = np.zeros(len(V.CONTROLS)) if trial["item"] == "catch" else trial["sign"] * items[trial["item"]][1]
    end = V.shifted(look, change)
    smoother = Smoother()
    smoother.state, smoother.last_t = look, 0.0
    out = []
    for j in range(int(V.OBSERVE * S.FPS)):
        t = j / S.FPS
        u = (t - trial["onset"]) / V.MOVE_TIME
        target = look if u <= 0 else look.blend(end, V.smoothstep(u))
        out.append(smoother(target, t))
    return out


def render() -> None:
    trials, items = plan()
    OUT.mkdir(parents=True, exist_ok=True)
    with open(PLAN, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["n", "base", "item", "sign", "onset"])
        w.writeheader()
        w.writerows({k: t[k] for k in ("n", "base", "item", "sign", "onset")} for t in trials)
    stage = S.Stage(S.OSCOut())
    for t in trials:
        mp4 = OUT / f"t{t['n']:02d}.mp4"
        if mp4.exists():
            continue
        raw = OUT / f"t{t['n']:02d}_raw.mov"
        frames, secs = stage.render(trial_stream(t, items), raw, run=600 + t["n"], settle_frames=SETTLE)
        S.to_mp4(raw, mp4)
        raw.unlink()
        print(f"  t{t['n']:02d}: {frames} frames in {secs:.0f} s")
    print(f"\nVideos ready: {OUT}  (answer key in {PLAN.name}: do not open it)")


def player():
    for exe in (shutil.which("vlc"), r"C:\Program Files\VideoLAN\VLC\vlc.exe",
                r"C:\Program Files (x86)\VideoLAN\VLC\vlc.exe"):
        if exe and Path(exe).exists():
            return lambda f: subprocess.run([exe, "--fullscreen", "--play-and-exit", "--no-video-title-show",
                                             "--no-osd", str(f)])
    def default(f):
        os.startfile(str(f))
        input("  (the video opens in the player: close it at the end and press Enter) ")
    return default


def test(auto: bool) -> None:
    """Play the rendered trials in the fixed order and record the answers.

    Requires every trial video (made by --render); --auto answers at random for a mechanics test.
    Each answer row holds the trial, the true change of the controls and the answer, written to
    runs/visibility_f66_<date>.csv after every trial; the summary is check_visibility's.
    """
    trials, items = plan()
    missing = [t["n"] for t in trials if not (OUT / f"t{t['n']:02d}.mp4").exists()]
    if missing and not auto:
        raise SystemExit(f"Missing videos {missing}: first run  python -m checks.check_visibility_render --render")
    play = (lambda f: None) if auto else player()
    rng = random.Random(0) if auto else None
    out = S.HERE / "runs" / f"visibility_f66_{datetime.now():%Y%m%d_%H%M%S}.csv"
    print(__doc__.split("\n\n")[1])
    print(f"\n{len(trials)} trials. Answers in {out.name} (do not open {PLAN.name} before the end).")
    if not auto:
        input("Press Enter for the first trial... ")
    rows = []
    try:
        with open(out, "w", newline="", encoding="utf-8") as f:
            writer = None
            for t in trials:
                print(f"\nTrial {t['n']}/{len(trials)}: WATCH (20 s)")
                play(OUT / f"t{t['n']:02d}.mp4")
                group, change = (("catch", np.zeros(len(V.CONTROLS))) if t["item"] == "catch"
                                 else (items[t["item"]][0], t["sign"] * items[t["item"]][1]))
                seen = V.ask("  Did anything change?  s yes  f maybe  n no  (q quit) > ", V.SEEN, rng)
                what = "" if seen == "n" else V.ask(f"  What? one or more letters: {V.WHAT_HELP} > ",
                                                     V.WHAT, rng, several=True)
                named = {V.WHAT[ch] for ch in what}
                row = {"time": datetime.now().isoformat(timespec="seconds"), "seed": SEED, "n": t["n"],
                       "base": t["base"], "item": t["item"], "sign": t["sign"], "onset": t["onset"],
                       "group": group, "seen": seen, "score": V.SEEN[seen], "what": "+".join(sorted(named)),
                       "what_ok": "" if group == "catch" or not named else int(bool(named & V.main_controls(change)))}
                row.update({f"d_{c}": round(float(x), 4) + 0.0 for c, x in zip(V.CONTROLS, change)})
                if writer is None:
                    writer = csv.DictWriter(f, fieldnames=list(row))
                    writer.writeheader()
                writer.writerow(row)
                f.flush()
                rows.append(row)
    except KeyboardInterrupt:
        print("\nTest stopped: finished trials are saved.")
    V.summarize(rows)
    print(f"\nResults: {out}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--render", action="store_true", help="make the trial videos")
    p.add_argument("--summary", nargs="+", metavar="CSV", help="only the summary of these runs")
    p.add_argument("--auto", action="store_true", help="random answers, no videos (test only)")
    args = p.parse_args()
    if args.summary:
        files = [f for pattern in args.summary for f in sorted(glob.glob(pattern))]
        V.summarize([r for f in files for r in csv.DictReader(open(f, newline="", encoding="utf-8"))])
    elif args.render:
        render()
    else:
        test(args.auto)


if __name__ == "__main__":
    main()
