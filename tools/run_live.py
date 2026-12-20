"""Play a scenario live into TouchDesigner through a controller.

    python -m tools.run_live sudden              # controller A, sends to TouchDesigner
    python -m tools.run_live music               # scripted music, emotion fixed at 0
    python -m tools.run_live gradual --fps 30
    python -m tools.run_live stable --dry        # no OSC, just print and log
    python -m tools.run_live sudden --no-smooth  # ablation: controller output sent raw

Every frame (default 30 per second):
    source -> controller (target) -> shared smoother -> six controls -> TouchDesigner (OSC)

Once per second it prints the emotion and the six controls that are sent.
Every frame is also written to a CSV file in the `runs` folder:
    t, valence, arousal, loudness, onset,
    the six controls sent (after smoothing),
    raw_<control>: the six controls the controller asked for (before smoothing).
With --no-smooth the two sets are equal and the file name ends in _nosmooth.
At the end the controls go back to neutral (all 0.5).
"""

import argparse
import csv
import time
from datetime import datetime
from pathlib import Path

from core import VisualAction, ACTION_NAMES, Smoother
from controllers import CONTROLLERS
from sources import ScenarioSource, SCENARIOS


def main() -> None:
    """Play one scripted scenario live through a controller at --fps, in wall-clock time.

    Each frame reads the source at the real elapsed time, lets the controller act, smooths
    (unless --no-smooth), sends over OSC (unless --dry) and logs the sent and the raw controller
    output to runs/<date>_<scenario>_<controller>.csv. The frame clock is absolute
    (start + i * dt), so slow frames do not accumulate drift. Ctrl+C stops; the end sends the
    neutral state.
    """
    p = argparse.ArgumentParser()
    p.add_argument("scenario", choices=list(SCENARIOS))
    p.add_argument("--controller", default="A", choices=list(CONTROLLERS))
    p.add_argument("--fps", type=float, default=30.0)
    p.add_argument("--dry", action="store_true", help="do not send OSC")
    p.add_argument("--no-smooth", action="store_true",
                   help="ablation: send the controller's raw output, no shared smoothing")
    args = p.parse_args()

    source = ScenarioSource(args.scenario)
    controller = CONTROLLERS[args.controller]()
    controller.reset()
    smoother = None if args.no_smooth else Smoother()
    renderer = None
    if not args.dry:
        from renderers import OSCRenderer
        renderer = OSCRenderer()

    runs = Path(__file__).resolve().parent.parent / "runs"
    runs.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    suffix = "_nosmooth" if args.no_smooth else ""
    log_path = runs / f"{stamp}_{args.scenario}_{controller.name}{suffix}.csv"

    print(f"{args.scenario} with {controller.name}: {source.scenario.description}")
    print(f"Smoothing: {'OFF (ablation)' if args.no_smooth else 'on (shared)'}")
    print(f"Logging to {log_path.name}. Ctrl+C to stop.\n")
    print("   t      V      A |  " + "  ".join(f"{n[:5]:>5}" for n in ACTION_NAMES))

    current = VisualAction()                     # Z_0: neutral visual state
    frame_dt = 1.0 / args.fps
    start = time.perf_counter()
    next_print = 0.0
    with open(log_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["t", "valence", "arousal", "loudness", "onset",
                         *ACTION_NAMES, *(f"raw_{n}" for n in ACTION_NAMES)])
        try:
            i = 0
            while True:
                t = time.perf_counter() - start
                if t > source.duration:
                    break
                frame = source.read(t)
                target = controller.act(frame, current)
                current = smoother(target, t) if smoother else target
                if renderer:
                    renderer.send(current, t)
                writer.writerow([f"{t:.3f}", f"{frame.valence:.3f}", f"{frame.arousal:.3f}",
                                 f"{frame.loudness:.3f}", f"{frame.onset:.3f}",
                                 *(f"{x:.3f}" for x in current.as_dict().values()),
                                 *(f"{x:.3f}" for x in target.as_dict().values())])
                if t >= next_print:
                    vals = "  ".join(f"{x:5.2f}" for x in current.as_dict().values())
                    print(f"{t:4.0f}s  {frame.valence:+.2f}  {frame.arousal:+.2f} |  {vals}")
                    next_print += 1.0
                i += 1
                sleep = start + i * frame_dt - time.perf_counter()
                if sleep > 0:
                    time.sleep(sleep)
        except KeyboardInterrupt:
            print("\nStopped.")
    if renderer:
        renderer.send(VisualAction(), t=0.0)
        renderer.close()
    print("Back to neutral (all 0.5).")


if __name__ == "__main__":
    main()
