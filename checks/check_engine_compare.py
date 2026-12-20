"""Engine v1 vs engine v2, side by side, on music that changes emotion (9 Dec).

    python checks/check_engine_compare.py

Two training A-B-A playlists of stage 2b, controller C v1, same seed and same music:
  b02  Q1 -> Q3 -> Q1   excited -> calm -> excited (99 s)
  b04  Q4 -> Q1 -> Q4   calm -> excited -> calm   (89 s)
left = engine v1 (the C v1 half of the stage 2 pair video, already rendered), right = engine v2
(rendered now: run touchdesigner/scripts/engine_v2.py in TouchDesigner first). Both cropped to the square around the
sphere, in sync, with the piano. Output: Videos/thesis_stage2/v2/compare_b02.mp4, compare_b04.mp4.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from blind_tests import render_stage2 as R  # noqa: E402
from blind_tests import stage2 as S  # noqa: E402

OUT = S.VIDEOS / "v2"
PIDS = ("b02", "b04")
CELL, LINE = 900, 8


def side_by_side(pair_video: Path, v1_start: float, v2_raw: Path, wav: Path, seconds: float, out: Path) -> None:
    fps = S.TD_FPS
    w, h = S.video_size(v2_raw)
    side = min(w, h)
    x0, y0 = (w - side) // 2, (h - side) // 2
    crop = f"crop={side}:{side}:{x0}:{y0},scale={CELL}:{CELL}:flags=lanczos,format=yuv420p"
    g = (f"[0:v]trim=start={v1_start:.4f}:duration={seconds:.4f},setpts=PTS-STARTPTS,fps={fps},{crop}[l];"
         f"[1:v]setpts=N/({fps}*TB),{crop}[r];"
         f"color=c=0x3a3a3a:s={LINE}x{CELL}:r={fps}:d={seconds:.4f},format=yuv420p[m];"
         f"[l][m][r]hstack=inputs=3:shortest=1[v];"
         f"[2:a]atrim=end={seconds:.4f},asetpts=N/SR/TB,aresample=44100[a]")
    S.run_ffmpeg("-i", pair_video, "-i", v2_raw, "-i", wav, "-filter_complex", g, "-map", "[v]", "-map", "[a]",
                 "-r", f"{fps}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                 "-c:a", "aac", "-b:a", "192k", "-ac", "1", out)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    stage = S.Stage(S.OSCOut())
    pairs = {p["pid"]: p for p in R.pairs()}
    for i, pid in enumerate(PIDS, 1):
        x = pairs[pid]
        _, stream = S.make_stream(x["clips"], x["seed"], "C v1")
        seconds = len(stream) / S.FPS
        v1_start = 0.0 if x["conds"][0] == "C v1" else seconds + 2.0
        raw = OUT / f"compare_{pid}_raw.mov"
        frames, secs = stage.render(stream, raw, run=5000 + i)
        side_by_side(R.OUT / f"{pid}.mp4", v1_start, raw, S.audio_path(x["clips"]), seconds, OUT / f"compare_{pid}.mp4")
        raw.unlink()
        print(f"  compare_{pid}: {seconds:.0f} s, {frames} frames in {secs:.0f} s  (sinistra v1, destra v2)", flush=True)
    print(f"\nVideo in {OUT}")


if __name__ == "__main__":
    main()
