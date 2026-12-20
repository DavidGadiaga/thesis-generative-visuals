"""Engine v2 check (9 Dec): renders on the revised engine (touchdesigner/scripts/engine_v2.py run in TouchDesigner first).

    python checks/check_engine_v2.py             # look clips + motion clips (about 10-15 min)
    python checks/check_engine_v2.py --motion    # only the constant-speed motion clips

LOOK (Videos/thesis_stage2/v2/look_*.mp4; B v1, drift 1.0, seed 6700 as the earlier looks, piano):
  Q1_e8NQ2NH0nc8_0  excited             v1: speed/1_Q1_Bv1_drift1.0_x1.0_slowtop.mp4
  Q3_9Xg69XrVaYU_1  calm                v1: speed/2_Q3_Bv1_drift1.0_x1.0_slowtop.mp4
  Q3_JNzqL24ZcZ8_1  calm and quiet (speed 0.225 most of the time)   v1: first half of stage2/a02.mp4
MOTION (v2/motion_speed*.mp4, no audio): every control 0.5 except speed, drift 1.0, 12 s, speed 0.18,
  0.225, 0.25, 0.30, 0.50: how much the image still moves at the slow end (measured on the frames).
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from blind_tests import stage2 as S  # noqa: E402

OUT = S.VIDEOS / "v2"
LOOK = ("Q1_e8NQ2NH0nc8_0", "Q3_9Xg69XrVaYU_1", "Q3_JNzqL24ZcZ8_1")
MOTION = (0.18, 0.225, 0.25, 0.30, 0.50)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--motion", action="store_true", help="only the motion clips")
    args = p.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    stage = S.Stage(S.OSCOut())
    n = 0
    if not args.motion:
        for clip in LOOK:
            n += 1
            _, stream = S.make_stream([clip], 6700, "B v1")
            raw = OUT / f"look_{clip[:2]}_{clip[3:9]}_raw.mov"
            frames, secs = stage.render(stream, raw, run=300 + n)
            S.with_audio(raw, S.audio_path([clip]), OUT / f"look_{clip}.mp4")
            raw.unlink()
            print(f"  look {clip}: {frames} frames in {secs:.0f} s", flush=True)
    for sp in MOTION:
        n += 1
        stream = [S.VisualAction(speed=sp, turbulence=0.5, drift=1.0)] * int(12 * S.FPS)
        raw = OUT / f"motion_speed{sp:.3f}_raw.mov"
        frames, secs = stage.render(stream, raw, run=300 + n)
        S.to_mp4(raw, OUT / f"motion_speed{sp:.3f}.mp4")
        raw.unlink()
        print(f"  motion speed {sp:.3f}: {frames} frames in {secs:.0f} s", flush=True)
    print(f"\nVideo in {OUT}")


if __name__ == "__main__":
    main()
