"""Set one control to a value and leave it there (the others go to 0.5).

    python -m tools.set_control density 1
    python -m tools.set_control speed 0.2

Useful for looking at one state as long as you want, or while you
change things in TouchDesigner. Run send_neutral.py to reset.
"""

import sys

from core import VisualAction, ACTION_NAMES
from renderers import OSCRenderer

if len(sys.argv) != 3 or sys.argv[1] not in ACTION_NAMES:
    sys.exit(f"Usage: python -m tools.set_control <control> <value 0..1>\n"
             f"Controls: {list(ACTION_NAMES)}")

name, value = sys.argv[1], float(sys.argv[2])
OSCRenderer().send(VisualAction(**{name: value}), t=0.0)
print(f"{name} = {value:.2f}  (others 0.5). It stays like this until you send something else.")
