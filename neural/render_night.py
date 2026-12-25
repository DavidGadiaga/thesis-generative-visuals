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
    python -m neural.render_night --f67        # the 32 versions of F67 instead, for the confirmation of F68
    python -m neural.render_night --set t1     # another set of neural.render_sets (here F69 T1)

--set NAME renders a set of neural.render_sets (--f67 is --set f67) with the same pipeline, into its own folders,
so that it never mixes with the training data: runs/neural_<set>/ (controls, then qualities) and
Videos/thesis_stage2/neural_<set>/. The plan used is written to runs/neural_<set>_plan.json, which
neural.measure_dataset --set reads. For a controller row the adopted plans are saved too
(runs/neural_<set>/<id>_moves.json: goal, start and duration of every move), for the tests on the moves.
"""

import argparse
import json
import re
import time
from datetime import timedelta

import numpy as np

from blind_tests import stage2 as S
from neural.random_streams import make_random_stream
from neural.render_sets import SETS

PLAN = S.HERE / "runs" / "neural_plan.json"
DATA = S.HERE / "runs" / "neural_data"           # controls (small, in the project)
OUT = S.VIDEOS / "neural"                         # videos (large, outside OneDrive)
RAW = OUT / "raw"
SIDE = 720                                        # pixels of the kept square video (the full central square)
MOVE = re.compile(r"in ([\d.]+) s from ([\d.]+) s")      # Plan.describe(): "... in 3.0 s from 23.40 s"


def final_video(row) -> object:
    return OUT / f"{row['id']}.mp4"


def make_sequence(row) -> tuple:
    """(times, sent, moves) for one row of the plan; moves: the adopted plans of a controller, else []."""
    if row["kind"] == "random":
        return (*make_random_stream(row["seed"], row["seconds"]), [])
    keep = []
    times, sent = S.make_stream(row["playlist"], row["seed"], row["controller"], keep=keep)
    moves = []
    for d in getattr(keep[0], "decisions", []):
        m = MOVE.search(d.get("plan") or "")
        if m:
            moves.append({"goal": d["plan"].split()[0], "decided": d["t"], "start": float(m.group(2)),
                          "duration": float(m.group(1))})
    return times, sent, moves


def save_controls(row, times, sent) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    values = np.array([[getattr(a, c) for c in S.CONTROLS] for a in sent], dtype=np.float32)
    np.savez(DATA / f"{row['id']}_controls.npz", t=np.array(times, dtype=np.float32), x=values,
             names=np.array(S.CONTROLS), kind=row["kind"], controller=row.get("controller", "random"))


def readable_size(raw, tries: int = 40) -> tuple:
    """(width, height) once ffmpeg can read the movie. render() returns as soon as the file is not empty, but
    TouchDesigner may still be closing it (the index is written last): F67 g08_W failed once that way."""
    for _ in range(tries):
        try:
            return S.video_size(raw)
        except RuntimeError:
            time.sleep(0.5)
    return S.video_size(raw)                      # still unreadable after 20 s: let its error through


def compress(raw, out) -> None:
    """Central square, SIDE px, H.264, 60 frames a second. Written under a temporary name and renamed at the
    end: a half-written file never looks like a finished row."""
    w, h = readable_size(raw)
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
    ap.add_argument("--set", choices=tuple(SETS), help="a set of neural.render_sets, into its own folders")
    ap.add_argument("--f67", action="store_true", help="the same as --set f67")
    a = ap.parse_args()
    name = "f67" if a.f67 else a.set
    global DATA, OUT, RAW
    first_run = 9000
    if name:
        rows_of_set, first_run = SETS[name]
        DATA, OUT = S.HERE / "runs" / f"neural_{name}", S.VIDEOS / f"neural_{name}"
        RAW = OUT / "raw"
        plan = rows_of_set()
        (S.HERE / "runs" / f"neural_{name}_plan.json").write_text(json.dumps(plan, indent=1), encoding="utf-8")
    else:
        plan = json.load(open(PLAN, encoding="utf-8"))
    todo = [r for r in plan if not final_video(r).exists()]
    hours = sum(2 * ((r["seconds"] or 30) + 11) for r in todo) / 3600     # F67 clips: about 30 s each
    print(f"{len(plan)} rows, {len(plan) - len(todo)} done, {len(todo)} to do (about {hours:.1f} h)")
    if a.check or not todo:
        return
    if a.limit:
        todo = todo[:a.limit]
    RAW.mkdir(parents=True, exist_ok=True)
    stage = S.Stage(S.OSCOut())
    t0 = time.time()
    for n, row in enumerate(todo, 1):
        times, sent, moves = make_sequence(row)
        raw = RAW / f"{row['id']}.mov"
        stage.render(sent, raw, run=first_run + plan.index(row))
        row["seconds"] = row["seconds"] or round(float(times[-1] - times[0]))
        save_controls(row, times, sent)
        if moves:
            (DATA / f"{row['id']}_moves.json").write_text(json.dumps(moves, indent=1), encoding="utf-8")
        compress(raw, final_video(row))
        raw.unlink()
        left = (time.time() - t0) / n * (len(todo) - n)
        print(f"  {row['id']} {row.get('controller', 'random'):10s} {row['seconds']:5.0f} s  - {n}/{len(todo)}, "
              f"about {timedelta(seconds=int(left))} left", flush=True)
    print(f"done: videos in {OUT}, controls in {DATA}")


if __name__ == "__main__":
    main()
