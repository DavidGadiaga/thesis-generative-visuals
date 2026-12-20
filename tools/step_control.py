"""Slow test: hold one control at fixed values so you have time to look.

Instead of sweeping smoothly in 6 s, the control jumps to 0, 0.5 and 1
and stays at each value for a while (default 10 s). The other controls
stay at 0.5 unless you fix them with name=value.

    python -m tools.step_control density                 # 0 -> 0.5 -> 1, 10 s each
    python -m tools.step_control density 15              # 15 s each
    python -m tools.step_control density 10 0 1          # only the values 0 and 1
    python -m tools.step_control speed 10 feedback=0     # test speed with no trails

To set a control once and leave it there:  python -m tools.set_control density 0.8
"""

import sys
import time

from core import VisualAction, ACTION_NAMES
from renderers import OSCRenderer


def main() -> None:
    if len(sys.argv) < 2 or sys.argv[1] not in ACTION_NAMES:
        sys.exit(f"Usage: python -m tools.step_control <control> [seconds] [values...] [other=value ...]\n"
                 f"Controls: {list(ACTION_NAMES)}")
    name = sys.argv[1]
    rest = sys.argv[2:]

    # name=value tokens fix the other controls; plain numbers are seconds, then values
    fixed = {}
    numbers = []
    for token in rest:
        if "=" in token:
            key, val = token.split("=", 1)
            if key not in ACTION_NAMES:
                sys.exit(f"Unknown control '{key}'. Choose from {list(ACTION_NAMES)}")
            fixed[key] = float(val)
        else:
            numbers.append(float(token))
    seconds = numbers[0] if numbers else 10.0
    values = numbers[1:] or [0.0, 0.5, 1.0]

    renderer = OSCRenderer()
    if fixed:
        print("Fixed: " + ", ".join(f"{k}={v:.2f}" for k, v in fixed.items()))
    for value in values:
        renderer.send(VisualAction(**{**fixed, name: value}), t=0.0)
        print(f"{name} = {value:.2f}   (look now, {seconds:.0f} s)")
        time.sleep(seconds)

    renderer.send(VisualAction(), t=0.0)
    print("Back to neutral (all 0.5).")


if __name__ == "__main__":
    main()