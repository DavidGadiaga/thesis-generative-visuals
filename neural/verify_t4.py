"""C-neural, step 5: test T4 of F69, hypothesis H13 by eye (blind, held-out songs, run ONCE).

T3 measured that C-neural's development moves change the rendered image more than C v1's; T4 asks whether the eye
sees it. 12 moves of each controller, drawn from the moves T3 measured, plus 6 catch trials (the same moment without
the move), each rendered alone as a 14 s video. In a trial the controls are held at their values of the moment the
move starts (the look of the shown emotion and the music-driven part), so that only the move changes them; the
engine keeps its own motion (drift 1). The move starts at 4 s and takes its planned time. Question and scoring as
F62 / F66 ("did anything change?": s 1, f 0.5, n 0); valid if at most 1 of the 6 catch trials is scored above 0.
H13: mean score of C-neural's moves - C v1's > 0, the 95% bootstrap interval above 0.

    python -m neural.verify_t4 --render     # draws the trials and renders them (TouchDesigner open, about 25 min)
    python -m neural.verify_t4              # the blind test (about 10 min)
    python -m neural.verify_t4 --auto       # random answers, no videos (test of the mechanics only)
    python -m neural.verify_t4 --summary runs/visibility_t4_*.csv

Every trial is named only by its number (Videos/thesis_stage2/t4/t01.mp4 ...). The answer key is runs/t4_plan.json:
do not open it before the end.
"""

import argparse
import csv
import glob
import json
import random
from dataclasses import asdict, replace
from datetime import datetime

import numpy as np

from blind_tests import stage2 as S
from checks import check_visibility as V
from checks.check_visibility_render import player
from controllers.agentic import agent
from controllers.agentic.decoder import CONTROLS
from controllers.agentic.plan import Plan
from core import Smoother, VisualAction
from neural import verify_t3 as V3
from neural.render_night import readable_size

SEED = 69
PER_CONDITION, CATCH_PER_CONDITION = 12, 3
OBSERVE, ONSET = 14.0, 4.0                     # s watched; the move starts here
SETTLE = 900                                   # 15 s at 60 fps before recording, as F66
FIRST_RUN = 9800                               # TouchDesigner run numbers (T3 used 9700-9747)
BOOT = 10_000
OUT = S.VIDEOS / "t4"
PLAN = S.HERE / "runs" / "t4_plan.json"


def replay(row: dict) -> tuple:
    """Run one T3 row again, frame by frame as stage2.make_stream, keeping what T4 needs.

    Returns:
        (times, sent, mapped, plans), one entry per frame (30 a second): the controls sent, the mapping's action
        before the plan's offsets (the look of the shown emotion and the music-driven part), the running plan.
    """
    frames, _, _ = S.frames_of(S.EmopiaSource(row["playlist"], seed=row["seed"]))
    ctrl = S.make(row["controller"])
    ctrl.reset()
    original, last = agent.with_offsets, {}

    def keep_action(action, offsets):
        last["action"] = action
        return original(action, offsets)

    agent.with_offsets = keep_action           # act() ends with with_offsets(mapping's action, offsets)
    try:
        smoother, current, sent, mapped, plans = Smoother(), VisualAction(), [], [], []
        for f in frames:
            current = smoother(ctrl.act(f, current), f.t)
            sent.append(replace(current, drift=S.ENGINE_DRIFT))
            mapped.append(last["action"])
            plans.append(ctrl.plan)
    finally:
        agent.with_offsets = original
    return np.array([f.t for f in frames]), sent, mapped, plans


def replay_gap(row: dict, sent: list) -> float:
    """Largest difference between the replayed controls and those saved by the T3 render (0 if it replays)."""
    saved = np.load(V3.T3 / f"{row['id']}_controls.npz")["x"]
    x = np.array([[getattr(a, c) for c in S.CONTROLS] for a in sent], dtype=np.float32)
    return float(np.abs(x - saved).max()) if x.shape == saved.shape else float("inf")


def moment(move: dict, times, mapped, plans) -> dict:
    """What a trial needs from the run at the start of one move: the mapping's action at that frame and the
    move's own plan (begin and end offsets, start, duration)."""
    k = min(int(np.searchsorted(times, move["start"])), len(times) - 1)
    plan = next((p for p in plans if p.goal == move["goal"] and abs(p.start - move["start"]) < 0.006), None)
    if plan is None:
        raise RuntimeError(f"no {move['goal']} plan from {move['start']} s in the replayed run")
    return {"goal": plan.goal, "direction": plan.direction, "start": plan.start, "duration": plan.duration,
            "begin": list(plan.begin), "end": list(plan.end), "mapped": asdict(mapped[k])}


def draw() -> list:
    """The 30 trials of T4 in their playing order, each with what is needed to render it."""
    t3_plan = json.load(open(S.HERE / "runs" / "neural_t3_plan.json", encoding="utf-8"))
    pool = {cond: [(row, m) for row in t3_plan if row["controller"] == cond for m in V3.development_moves(row)]
            for cond in V3.CONDITIONS}
    rng = random.Random(SEED)
    drawn = []                                 # (condition, row, move, catch) in playing order
    for cond in V3.CONDITIONS:
        sampled = rng.sample(pool[cond], PER_CONDITION)
        drawn.extend((cond, row, move, False) for row, move in sampled)
        catch_sampled = rng.sample(sampled, CATCH_PER_CONDITION)
        drawn.extend((cond, row, move, True) for row, move in catch_sampled)
    rng.shuffle(drawn)

    runs, gaps, trials = {}, [], []
    for n, (cond, row, move, catch) in enumerate(drawn, 1):
        if row["id"] not in runs:
            times, sent, mapped, plans = replay(row)
            gaps.append(replay_gap(row, sent))
            runs[row["id"]] = (times, mapped, plans)
        trials.append({"n": n, "condition": cond, "row": row["id"], "catch": int(catch),
                       **moment(move, *runs[row["id"]])})
    print(f"{len(runs)} T3 runs replayed, largest difference from the saved controls {max(gaps):.1e}")
    if max(gaps) > 1e-4:
        raise SystemExit("a T3 run does not replay as rendered: nothing drawn")
    return trials


def trial_stream(trial: dict) -> list:
    """14 s at 30 frames a second: the held look, the move from 4 s (none in a catch trial), then held there;
    through the shared Smoother as in the runs, starting settled on the held look."""
    plan = Plan(trial["goal"], trial["direction"], trial["start"], trial["duration"],
                tuple(trial["begin"]), tuple(trial["end"]))
    held = VisualAction(**trial["mapped"])
    smoother = Smoother()
    smoother.state, smoother.last_t = agent.with_offsets(held, plan.offsets_dict(plan.start)), 0.0
    out = []
    for j in range(int(OBSERVE * S.FPS)):
        t = j / S.FPS
        # the plan's own time; a catch trial stays at the plan's start, so nothing moves
        offsets = plan.offsets_dict(plan.start + (t - ONSET) * (1 - trial["catch"]))
        out.append(replace(smoother(agent.with_offsets(held, offsets), t), drift=S.ENGINE_DRIFT))
    return out


def render() -> None:
    if not PLAN.exists():
        PLAN.write_text(json.dumps(draw(), indent=1), encoding="utf-8")
    trials = json.load(open(PLAN, encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    stage = S.Stage(S.OSCOut())
    for t in trials:
        mp4 = OUT / f"t{t['n']:02d}.mp4"
        if mp4.exists():
            continue
        raw = OUT / f"t{t['n']:02d}_raw.mov"
        stage.render(trial_stream(t), raw, run=FIRST_RUN + t["n"], settle_frames=SETTLE)
        readable_size(raw)                     # TouchDesigner may still be closing the movie
        S.to_mp4(raw, mp4)
        raw.unlink()
        print(f"  t{t['n']:02d} rendered", flush=True)
    print(f"\nVideos ready: {OUT}  (answer key in {PLAN.name}: do not open it)")


def h13(c_v1: np.ndarray, c_neural: np.ndarray) -> tuple:
    """Mean score C-neural - C v1 and its 95% bootstrap interval. The trials are different moves, not pairs, so
    each condition is resampled on its own. Returns (difference, low, high)."""
    rng = np.random.default_rng(0)
    boot_diffs = (rng.choice(c_neural, size=(BOOT, len(c_neural))).mean(axis=1)
                  - rng.choice(c_v1, size=(BOOT, len(c_v1))).mean(axis=1))
    low, high = np.percentile(boot_diffs, [2.5, 97.5])
    return float(c_neural.mean() - c_v1.mean()), float(low), float(high)


def summarize(rows: list) -> None:
    rows = [r for r in rows if r.get("seen")]
    catch = [r for r in rows if int(r["catch"])]
    false_alarms = sum(float(r["score"]) > 0 for r in catch)
    valid = false_alarms <= 1
    print(f"\nCatch trials: {false_alarms} / {len(catch)} scored above 0 -> session "
          f"{'VALID' if valid else 'NOT valid'}")
    scores = {}
    for cond in V3.CONDITIONS:
        mine = [r for r in rows if r["condition"] == cond and not int(r["catch"])]
        scores[cond] = np.array([float(r["score"]) for r in mine])
        named = [int(r["what_ok"]) for r in mine if r["what_ok"] != ""]
        print(f"  {cond:9s} {len(mine):2d} moves, mean score {scores[cond].mean():.2f}, seen (s) "
              f"{np.mean([r['seen'] == 's' for r in mine]):.0%}, control named {sum(named)} / {len(named)}")
    diff, lo, hi = h13(scores["C v1"], scores["C-neural"])
    verdict = "SUPPORTED" if valid and lo > 0 else ("NOT supported" if valid else "not tested (session not valid)")
    print(f"H13 C-neural - C v1: {diff:+.2f} [{lo:+.2f}, {hi:+.2f}] -> {verdict}")


def test(auto: bool) -> None:
    """Play the trials in the fixed order and record the answers (runs/visibility_t4_<date>.csv, written after
    every trial); --auto answers at random without videos, for a test of the mechanics."""
    trials = json.load(open(PLAN, encoding="utf-8"))
    missing = [t["n"] for t in trials if not (OUT / f"t{t['n']:02d}.mp4").exists()]
    if missing and not auto:
        raise SystemExit(f"Missing videos {missing}: first run  python -m neural.verify_t4 --render")
    play = (lambda f: None) if auto else player()
    rng = random.Random(0) if auto else None
    out = S.HERE / "runs" / f"visibility_t4_{datetime.now():%Y%m%d_%H%M%S}.csv"
    print(f"{len(trials)} trials of {OBSERVE:.0f} s. Answers in {out.name} (do not open {PLAN.name} before the end).")
    if not auto:
        input("Press Enter for the first trial... ")
    rows = []
    try:
        with open(out, "w", newline="", encoding="utf-8") as f:
            writer = None
            for t in trials:
                print(f"\nTrial {t['n']}/{len(trials)}: WATCH ({OBSERVE:.0f} s)")
                play(OUT / f"t{t['n']:02d}.mp4")
                change = np.zeros(len(CONTROLS)) if t["catch"] else np.subtract(t["end"], t["begin"])
                seen = V.ask("  Did anything change?  s yes  f maybe  n no  (q quit) > ", V.SEEN, rng)
                what = "" if seen == "n" else V.ask(f"  What? one or more letters: {V.WHAT_HELP} > ",
                                                     V.WHAT, rng, several=True)
                named = {V.WHAT[ch] for ch in what}
                row = {"time": datetime.now().isoformat(timespec="seconds"), "seed": SEED, "n": t["n"],
                       "condition": t["condition"], "row": t["row"], "catch": t["catch"], "goal": t["goal"],
                       "seen": seen, "score": V.SEEN[seen], "what": "+".join(sorted(named)),
                       "what_ok": "" if t["catch"] or not named else int(bool(named & V.main_controls(change)))}
                row.update({f"d_{c}": round(float(x), 4) + 0.0 for c, x in zip(CONTROLS, change)})
                if writer is None:
                    writer = csv.DictWriter(f, fieldnames=list(row))
                    writer.writeheader()
                writer.writerow(row)
                f.flush()
                rows.append(row)
    except KeyboardInterrupt:
        print("\nTest stopped: finished trials are saved.")
    summarize(rows)
    print(f"\nResults: {out}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--render", action="store_true", help="draw the trials and render them")
    p.add_argument("--auto", action="store_true", help="random answers, no videos (test only)")
    p.add_argument("--summary", nargs="+", metavar="CSV", help="only the summary of these answer files")
    args = p.parse_args()
    if args.summary:
        files = [f for pattern in args.summary for f in sorted(glob.glob(pattern))]
        summarize([r for f in files for r in csv.DictReader(open(f, newline="", encoding="utf-8"))])
    elif args.render:
        render()
    else:
        test(args.auto)


if __name__ == "__main__":
    main()
