"""Jump test: how quickly does a sudden emotional change become visible?
 
Alternates between a CALM and an INTENSE preset, jumping instantly between
them, so you can judge how long the visuals take to show the change.
 
    python jump_test.py            # 10 s per state, 3 rounds
    python jump_test.py 8 4        # 8 s per state, 4 rounds
 
For each jump, count how many seconds pass before the image looks clearly
different:  under 1 s = great,  1-3 s = fine,  over 3 s = too slow.
 
Controls that are not connected in TouchDesigner yet are simply ignored there.
"""
 
import sys
import time
 
from core import VisualAction
from renderers import OSCRenderer
 
CALM = VisualAction(density=0.4, speed=0.0, turbulence=0.0, palette=0.15,
                    deformation=0.2, feedback=0.8)
INTENSE = VisualAction(density=0.8, speed=1.0, turbulence=1.0, palette=0.9,
                       deformation=0.9, feedback=0.2)
 
 
def main() -> None:
    seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 10.0
    rounds = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    renderer = OSCRenderer()
    for r in range(1, rounds + 1):
        for name, preset in (("CALM", CALM), ("INTENSE", INTENSE)):
            renderer.send(preset, t=0.0)
            print(f"round {r}: JUMP -> {name}   (count the seconds until it looks different)")
            time.sleep(seconds)
    renderer.send(VisualAction(), t=0.0)
    print("Back to neutral (all 0.5).")
 
 
if __name__ == "__main__":
    main()
 