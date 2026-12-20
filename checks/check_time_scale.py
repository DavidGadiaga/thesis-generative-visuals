"""Closing the visual engine: at which overall speed should Design 2 run? Renders to watch.

    python -m checks.check_time_scale      # 4 renders (about 5 min), then movies with the piano
    python -m checks.check_time_scale --only Q1:1.0 Q3:1.0 --tag slowtop   # chosen renders, tagged

At the nominal speed of the 22 Oct patch (60 TouchDesigner frames per second of music) the excited
clip looked too fast for the music, the calm one very good (render look, 6 Dec). The 22 Oct patch
itself ran live at about half that speed on this computer (Realtime off, about 30 frames computed per
second). Same clips, B v1, drift 1.0, at 3/4 and 1/2 of the nominal speed: everything slows together
(particle loop, field slide, rotation), the look per frame stays the same, the music is unchanged.
Compare with videos 2 (Q1) and 4 (Q3) of Videos/thesis_stage2/look, which are at full speed.

Renders in Videos/thesis_stage2/speed/:
  1_Q1_Bv1_drift1.0_x0.75, 2_Q1_Bv1_drift1.0_x0.5, 3_Q3_Bv1_drift1.0_x0.75, 4_Q3_Bv1_drift1.0_x0.5
"""

from dataclasses import replace

from blind_tests import stage2 as S

OUT = S.VIDEOS / "speed"
RUNS = ((["Q1_e8NQ2NH0nc8_0"], 0.75), (["Q1_e8NQ2NH0nc8_0"], 0.5),
        (["Q3_9Xg69XrVaYU_1"], 0.75), (["Q3_9Xg69XrVaYU_1"], 0.5))


def main() -> None:
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--only", nargs="*", help="e.g. Q1:1.0 Q3:1.0 (clip quadrant:scale); default: the 4 above")
    p.add_argument("--tag", default="", help="added to the names (e.g. slowtop)")
    args = p.parse_args()
    clip_of = {c[0][:2]: c for c, _ in RUNS}
    runs = [(clip_of[x.split(":")[0]], float(x.split(":")[1])) for x in args.only] if args.only else RUNS
    stage = S.Stage(S.OSCOut())
    for i, (clips, scale) in enumerate(runs, 1):
        times, stream = S.make_stream(clips, 6700, "B v1")
        stream = [replace(x, drift=1.0) for x in stream]
        name = f"{i}_{clips[0][:2]}_Bv1_drift1.0_x{scale}" + (f"_{args.tag}" if args.tag else "")
        raw = OUT / f"{name}_raw.mov"
        frames, secs = stage.render(stream, raw, run=200 + i, scale=scale)
        S.with_audio(raw, S.audio_path(clips), OUT / f"{name}.mp4", scale=scale)
        raw.unlink()
        print(f"  {name}: {frames} frames rendered in {secs:.0f} s")
    print(f"\nGuarda i video in {OUT}")


if __name__ == "__main__":
    main()
