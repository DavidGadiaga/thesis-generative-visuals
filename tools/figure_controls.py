"""Figure for section 4.3 of the thesis: each of the five moving controls at 0 and at 1.

For every control and extreme, TouchDesigner renders the look with that control at 0 or 1, the other
controls at 0.5, feedback at 0.5 and drift at 0 (the composition still, so that only the control changes
the image), through the same reset, settle and frame-exact recording as the dataset (blind_tests/stage2).
One frame is kept 5 s into the clip. Speed is movement, which a single frame hardly shows, so for speed a
0.5 s exposure (the mean of 30 frames) is saved as well.

Saved in runs/figures_ch04/: one PNG per control and extreme (<control>_<0|1>.png, 720 px, the central
square), speed_<0|1>_exposure.png, and controls_grid.png (five rows, 0 on the left, 1 on the right, with
small labels) ready for Images/ch04/. The raw movies are deleted after use.

    python -m tools.figure_controls        # TouchDesigner open with the thesis project, as for the renders
"""

from dataclasses import replace

import cv2
import numpy as np

from blind_tests import stage2 as S
from core import VisualAction
from neural.render_night import readable_size

CONTROLS = ("density", "speed", "turbulence", "palette", "deformation")
SECONDS, FRAME_AT, SIDE = 8.0, 300, 720          # 8 s clip; frame 300 = 5 s at 60 frames a second
OUT = S.HERE / "runs" / "figures_ch04"
RAW = S.VIDEOS / "figures_ch04"


def look(control: str, value: float) -> list:
    """The stream TouchDesigner plays: one look held for SECONDS, 30 values a second."""
    still = replace(VisualAction(), feedback=0.5, drift=0.0, **{control: value})
    return [still] * int(SECONDS * S.FPS)


def grab(raw, out, exposure: int = 1) -> None:
    """One frame (or the mean of `exposure` frames ending there) of the raw movie: central square, SIDE px."""
    w, h = readable_size(raw)                    # waits until TouchDesigner has closed the movie
    side = min(w, h)
    mix = f"tmix=frames={exposure}," if exposure > 1 else ""
    S.run_ffmpeg("-i", raw, "-vf", f"{mix}select=eq(n\\,{FRAME_AT}),crop={side}:{side}:{(w - side) // 2}:"
                 f"{(h - side) // 2},scale={SIDE}:{SIDE}:flags=lanczos", "-frames:v", "1", out)


def grid() -> None:
    """Five rows (one per control), 0 on the left and 1 on the right, small labels in the corners."""
    rows = []
    for control in CONTROLS:
        pair = []
        for value in (0, 1):
            img = cv2.imread(str(OUT / f"{control}_{value}.png"))
            cv2.putText(img, f"{control} = {value}", (16, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.0,
                        (230, 230, 230), 2, cv2.LINE_AA)
            pair.append(img)
        rows.append(np.hstack([pair[0], np.full((SIDE, 12, 3), 40, np.uint8), pair[1]]))
    gap = np.full((12, rows[0].shape[1], 3), 40, np.uint8)
    sheet = np.vstack([x for r in rows for x in (r, gap)][:-1])
    cv2.imwrite(str(OUT / "controls_grid.png"), sheet)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    RAW.mkdir(parents=True, exist_ok=True)
    stage = S.Stage(S.OSCOut())
    for n, control in enumerate(CONTROLS):
        for value in (0, 1):
            raw = RAW / f"{control}_{value}.mov"
            stage.render(look(control, value), raw, run=9900 + 2 * n + value)
            grab(raw, OUT / f"{control}_{value}.png")
            if control == "speed":
                grab(raw, OUT / f"speed_{value}_exposure.png", exposure=30)
            raw.unlink()
            print(f"  {control} = {value}", flush=True)
    grid()
    print(f"saved in {OUT}: one PNG per control and extreme, speed exposures, controls_grid.png")


if __name__ == "__main__":
    main()
