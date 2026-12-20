"""C-neural, step 3: the render night. Plays every row of runs/neural_plan.json in TouchDesigner.

For each row:
    the final video exists           -> skip (done; a stopped night resumes here)
    random row                       -> make_random_stream(seed, seconds)
    controller row                   -> stage2.make_stream(playlist, seed, controller)
    TouchDesigner plays the sequence and records the raw Motion JPEG movie (stage2.Stage.render, as F65/F67)
    the controls are saved           -> runs/neural_data/<id>_controls.npz (30 values a second)
    the raw movie is compressed      -> Videos/thesis_stage2/neural/<id>.mp4 (central square, 720 px, H.264, crf 18)
    the raw movie is deleted         (about 1 GB every 2 minutes)

The recording starts with the first value of the sequence (reset and settle are not recorded), so the video
and the saved controls are aligned: frame k of the video (60 a second) is at k / 60 s.
The 9 qualities are measured later, by a separate script, so they can be measured again if a measure changes.

    python -m neural.render_night --check      # what is done / missing, render nothing
    python -m neural.render_night --limit 2    # a test: only the first 2 missing rows
    python -m neural.render_night              # the night (TouchDesigner open, as for F67)
"""

import argparse
import json
import time
from datetime import timedelta

import numpy as np

from blind_tests import stage2 as S
from neural.random_streams import make_random_stream

PLAN = S.HERE / "runs" / "neural_plan.json"
DATA = S.HERE / "runs" / "neural_data"           # controls (small, in the project)
OUT = S.VIDEOS / "neural"                         # videos (large, outside OneDrive)
RAW = OUT / "raw"
SIDE = 720                                        # pixels of the kept square video (the full central square)


def final_video(row) -> object:
    return OUT / f"{row['id']}.mp4"


def make_sequence(row) -> tuple:
    """(times, sent) for one row of the plan."""
    if row["kind"] == "random":
        return make_random_stream(row["seed"], row["seconds"])
    return S.make_stream(row["playlist"], row["seed"], row["controller"])


def save_controls(row, times, sent) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    values = np.array([[getattr(a, c) for c in S.CONTROLS] for a in sent], dtype=np.float32)
    np.savez(DATA / f"{row['id']}_controls.npz", t=np.array(times, dtype=np.float32), x=values,
             names=np.array(S.CONTROLS), kind=row["kind"], controller=row.get("controller", "random"))


def compress(raw, out) -> None:
    """Central square, SIDE px, H.264, 60 frames a second. Written under a temporary name and renamed at the
    end: a half-written file never looks like a finished row."""
    w, h = S.video_size(raw)
    side = min(w, h)
    x0, y0 = (w - side) // 2, (h - side) // 2
    part = out.with_suffix(".part.mp4")
    S.run_ffmpeg("-i", raw, "-vf", f"setpts=N/({S.TD_FPS}*TB),crop={side}:{side}:{x0}:{y0},"
                 f"scale={SIDE}:{SIDE}:flags=lanczos", "-r", S.TD_FPS, "-an", "-c:v", "libx264",
                 "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", part)
    part.replace(out)


def main() -> None:
    """Render every row of the plan whose final video is missing.

    Per row: build the control sequence, let TouchDesigner record the raw movie, save the controls,
    compress to the final square H.264 and delete the raw file. --check only reports progress,
    --limit renders a few rows as a test.
    """
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="list done / missing, render nothing")
    ap.add_argument("--limit", type=int, default=0, help="render at most this many rows (a test)")
    a = ap.parse_args()
    plan = json.load(open(PLAN, encoding="utf-8"))
    todo = [r for r in plan if not final_video(r).exists()]
    hours = sum(2 * (r["seconds"] + 11) for r in todo) / 3600
    print(f"{len(plan)} rows, {len(plan) - len(todo)} done, {len(todo)} to do (about {hours:.1f} h)")
    if a.check or not todo:
        return
    if a.limit:
        todo = todo[:a.limit]
    RAW.mkdir(parents=True, exist_ok=True)
    stage = S.Stage(S.OSCOut())
    t0 = time.time()
    for n, row in enumerate(todo, 1):
        times, sent = make_sequence(row)
        raw = RAW / f"{row['id']}.mov"
        stage.render(sent, raw, run=9000 + plan.index(row))
        save_controls(row, times, sent)
        compress(raw, final_video(row))
        raw.unlink()
        left = (time.time() - t0) / n * (len(todo) - n)
        print(f"  {row['id']} {row.get('controller', 'random'):10s} {row['seconds']:5.0f} s  - {n}/{len(todo)}, "
              f"about {timedelta(seconds=int(left))} left", flush=True)
    print(f"done: videos in {OUT}, controls in {DATA}")


if __name__ == "__main__":
    main()
