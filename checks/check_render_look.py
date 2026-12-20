"""After the drift look: the same clips rendered (every frame, true 30 fps) to watch in a video player.

    python -m checks.check_render_look      # 5 renders (about 5-6 min), then movies with the piano

Separates the two causes of the jerky look seen live: the live frame rate of this computer (23-26
fps, frames skipped) and the turbulence pulses that A's mapping gives to every note attack. If the
renders look fluid, it was the frame rate; if they still pulse, it is the mapping's turbulence.
It also shows how much C's development opens and closes the shape compared with B alone.

Renders (not blind, named by what they are) in Videos/thesis_stage2/look/:
  Q1 B v1 drift 0.5, Q1 B v1 drift 1.0, Q1 C-multi v1 drift 1.0, Q3 B v1 drift 1.0, Q3 C-multi v1 drift 1.0
Needs touchdesigner/scripts/setup_playback.py (version 2) in TouchDesigner and pip install imageio-ffmpeg.
"""

from dataclasses import replace

from blind_tests import stage2 as S

LOOK = S.VIDEOS / "look"
RUNS = ((["Q1_e8NQ2NH0nc8_0"], "B v1", 0.5), (["Q1_e8NQ2NH0nc8_0"], "B v1", 1.0),
        (["Q1_e8NQ2NH0nc8_0"], "C-multi v1", 1.0), (["Q3_9Xg69XrVaYU_1"], "B v1", 1.0),
        (["Q3_9Xg69XrVaYU_1"], "C-multi v1", 1.0))


def main() -> None:
    stage = S.Stage(S.OSCOut())
    for i, (clips, cond, drift) in enumerate(RUNS, 1):
        times, stream = S.make_stream(clips, 6700, cond)
        stream = [replace(x, drift=drift) for x in stream]
        name = f"{i}_{clips[0][:2]}_{cond.replace(' ', '')}_drift{drift}"
        raw = LOOK / f"{name}_raw.mov"
        frames, secs = stage.render(stream, raw, run=100 + i)
        S.with_audio(raw, S.audio_path(clips), LOOK / f"{name}.mp4")
        raw.unlink()                                             # Motion JPEG is large: keep the mp4 only
        print(f"  {name}: {frames} frames rendered in {secs:.0f} s")
    print(f"\nGuarda i video in {LOOK}")


if __name__ == "__main__":
    main()
