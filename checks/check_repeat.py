"""Stage 2, step 0: is a render repeatable? The same clip, controller, input and seed rendered twice
by TouchDesigner (touchdesigner/scripts/setup_playback.py), then compared frame by frame.

    python -m checks.check_repeat            # two renders (about 2-3 min), comparison, movies with audio
    python -m checks.check_repeat --compare  # only compare the two renders already made

Controller C-multi v1.1 (the one that moves the most), so the check is as hard as it gets. The renders
go to Videos/thesis_stage2/check/ (outside OneDrive). Printed: frames and real speed of each render,
then the difference between the two renders at every frame (mean absolute difference per pixel,
0-1 scale), next to how much one render changes in 1 s of music. Same rows -> expected 0.
repeat_1_audio.mp4 and repeat_2_audio.mp4 are the same renders with the piano, to watch.
"""

import argparse

import numpy as np

from blind_tests import stage2 as S

CONDITION = "C-multi v1.1"
CHECK = S.VIDEOS / "check"


def compare() -> None:
    a, b = (S.read_frames(CHECK / f"repeat_{r}.mov") for r in (1, 2))
    n = min(len(a), len(b))
    print(f"\nframes: render 1 {len(a)}, render 2 {len(b)}")
    diff = np.abs(a[:n] - b[:n]).mean(axis=(1, 2, 3))
    f = S.TD_FPS
    second = np.abs(a[f:n] - a[:n - f]).mean(axis=(1, 2, 3))
    print(f"render 1 vs render 2, same frame: mean {diff.mean():.5f}, largest {diff.max():.5f} "
          f"(frame {int(diff.argmax())}), identical frames {int((diff == 0).sum())} of {n}")
    print(f"one render, 1 s apart (reference):  mean {second.mean():.5f}")
    for t in (5, 15, 25):
        if t * f < n:
            print(f"   at {t:2d} s: {diff[t * f]:.5f}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--compare", action="store_true", help="only compare the existing renders")
    args = p.parse_args()
    if not args.compare:
        plan = S.plan()["repeat"]
        clips, seed = plan["clips"], plan["seed"]
        times, stream = S.make_stream(clips, seed, CONDITION)
        stage = S.Stage(S.OSCOut())
        print(f"Clip {clips[0]} ({times[-1]:.0f} s), {CONDITION}, seed {seed}: {len(stream)} frames + "
              f"{S.RESET_FRAMES + S.SETTLE_FRAMES} of reset and settle.")
        for r in (1, 2):
            frames, secs = stage.render(stream, CHECK / f"repeat_{r}.mov", run=r)
            print(f"  render {r}: {frames} frames in {secs:.0f} s ({frames / secs:.1f} fps of computing)")
        for r in (1, 2):
            S.with_audio(CHECK / f"repeat_{r}.mov", S.audio_path(clips), CHECK / f"repeat_{r}_audio.mp4")
        print(f"Movies with audio: {CHECK}")
    compare()


if __name__ == "__main__":
    main()
