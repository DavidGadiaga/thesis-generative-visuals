"""Send the neutral visual state (all controls at 0.5) once.

Run this right after building the TouchDesigner network, so the OSC In
CHOP has all six channels before any expression tries to read them.
"""

from core import VisualAction
from renderers import OSCRenderer

OSCRenderer().send(VisualAction(), t=0.0)
print("Sent: all six controls = 0.5")
