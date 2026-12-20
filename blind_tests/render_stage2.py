"""Stage 2 (F65): render every version and assemble the blind pairs.

    python -m blind_tests.render_stage2            # everything (about 2 h; resumes where it stopped)
    python -m blind_tests.render_stage2 --check    # list what is done / missing, render nothing

The plan is stage2.plan() (seed 65, training songs only, no song used twice). For every pair both
versions are rendered by TouchDesigner on the final engine (touchdesigner/scripts/setup_playback.py + touchdesigner/scripts/speed_top.py:
cook rate 60, Realtime off, nominal speed, drift 1.0, speed top at 3/4) and assembled as one video:
first version with the piano, 2 s of black, second version with the same piano. A catch pair (the
same condition twice) is rendered once and shown twice: two renders of the same rows are identical
(checks/check_repeat.py).

Output (Videos/thesis_stage2/stage2/): a01.mp4 ... a20.mp4 (stage 2a, blocks 1-2), b01.mp4 ... b04.mp4
(stage 2b, block 3), named only by position. The truth (which condition is first) is in
runs/stage2_plan.csv: the observer does not open it before the end of the test. The raw Motion JPEG
renders are deleted once their pair is made.
"""

import argparse
import csv
import time
from datetime import timedelta

from blind_tests import stage2 as S

OUT = S.VIDEOS / "stage2"
RAW = OUT / "raw"
PLAN = S.HERE / "runs" / "stage2_plan.csv"


def pairs() -> list:
    """The test order: 2a pairs in the plan's (shuffled) order, 10 per block; then the 2b pairs."""
    p = S.plan()
    out = []
    for i, x in enumerate(p["2a"], 1):
        out.append({**x, "pid": f"a{i:02d}", "block": 1 if i <= 10 else 2})
    for i, x in enumerate(p["2b"], 1):
        out.append({**x, "pid": f"b{i:02d}", "block": 3})
    return out


def write_plan(ps) -> None:
    PLAN.parent.mkdir(exist_ok=True)
    with open(PLAN, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["pid", "block", "stage", "comparison", "first", "second", "clips", "seed"])
        w.writeheader()
        for x in ps:
            w.writerow({"pid": x["pid"], "block": x["block"], "stage": x["stage"], "comparison": x["comparison"],
                        "first": x["conds"][0], "second": x["conds"][1], "clips": "+".join(x["clips"]),
                        "seed": x["seed"]})


def main() -> None:
    """Render every missing blind pair: both versions recorded by TouchDesigner (a catch pair is
    rendered once and shown twice), joined with the piano, black and silence by make_pair; raw
    movies are deleted after. The answer key goes to PLAN first. --check only reports progress.
    """
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="only list what is done and what is missing")
    args = ap.parse_args()
    ps = pairs()
    todo = [x for x in ps if not (OUT / f"{x['pid']}.mp4").exists()]
    print(f"{len(ps)} pairs, {len(ps) - len(todo)} done, {len(todo)} to make.")
    if args.check or not todo:
        return
    write_plan(ps)
    stage = S.Stage(S.OSCOut())
    t0 = time.time()
    for n, x in enumerate(todo, 1):
        times, first = S.make_stream(x["clips"], x["seed"], x["conds"][0])
        seconds = len(S.rows_of(first)) - S.RESET_FRAMES - S.SETTLE_FRAMES
        seconds /= S.TD_FPS * S.TIME_SCALE
        raws = [RAW / f"{x['pid']}_1.mov", RAW / f"{x['pid']}_2.mov"]
        same = x["conds"][0] == x["conds"][1]
        streams = [first] if same else [first, S.make_stream(x["clips"], x["seed"], x["conds"][1])[1]]
        for k, (stream, raw) in enumerate(zip(streams, raws)):
            stage.render(stream, raw, run=1000 + 2 * ps.index(x) + k)
        second = raws[0] if same else raws[1]
        S.make_pair(raws[0], second, S.audio_path(x["clips"]), seconds, OUT / f"{x['pid']}.mp4")
        for raw in raws:
            if raw.exists():
                raw.unlink()
        done = time.time() - t0
        left = done / n * (len(todo) - n)
        print(f"  {x['pid']} ({seconds:.0f} s of music{', catch: rendered once' if same else ''}) "
              f"- {n}/{len(todo)}, {timedelta(seconds=int(done))} so far, about {timedelta(seconds=int(left))} left",
              flush=True)
    print(f"\nAll pairs ready in {OUT}. Answer key in {PLAN.name}: do not open it before the end of the test.")


if __name__ == "__main__":
    main()
