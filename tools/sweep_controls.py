"""Step 2 test: move one visual control at a time and watch TouchDesigner.

Every control goes 0 -> 1 -> 0 over a few seconds while the others stay
at 0.5. Watch the image and note for each control:

  - Can I see it change clearly?
  - Does it look different from the other controls?
  - Is the range useful (nothing too extreme at 0 or 1)?

Run (with TouchDesigner open and listening on port 7000):

    python -m tools.sweep_controls              # all six controls
    python -m tools.sweep_controls turbulence   # only one
"""

import math
import sys
import time

from core import VisualAction, ACTION_NAMES
from renderers import OSCRenderer

FPS = 30
SECONDS_PER_CONTROL = 6.0


def sweep(renderer: OSCRenderer, name: str) -> None:
    print(f"\n>>> {name}: 0 -> 1 -> 0 over {SECONDS_PER_CONTROL:.0f} s")
    frames = int(SECONDS_PER_CONTROL * FPS)
    for i in range(frames + 1):
        phase = i / frames                                 # 0 ... 1
        value = 0.5 - 0.5 * math.cos(2 * math.pi * phase)  # 0 -> 1 -> 0, smooth
        action = VisualAction(**{name: value})             # others keep 0.5
        renderer.send(action, t=i / FPS)
        if i % FPS == 0:
            print(f"    {name} = {value:.2f}")
        time.sleep(1 / FPS)


def main() -> None:
    names = sys.argv[1:] or list(ACTION_NAMES)
    unknown = [n for n in names if n not in ACTION_NAMES]
    if unknown:
        sys.exit(f"Unknown control(s): {unknown}. Choose from {list(ACTION_NAMES)}")

    renderer = OSCRenderer()
    renderer.send(VisualAction(), t=0.0)   # start from the neutral state
    time.sleep(1.0)
    for name in names:
        sweep(renderer, name)
    renderer.send(VisualAction(), t=0.0)   # back to neutral at the end
    print("\nDone.")


if __name__ == "__main__":
    main()
