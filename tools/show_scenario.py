"""Look at a scenario before using it: prints valence and arousal once per second.

    python -m tools.show_scenario sudden
    python -m tools.show_scenario gradual --clean      # without the estimator noise

No TouchDesigner needed. Each line shows where the emotion is on a -1 ... +1 bar:

    V  -0.62  [------*---|----------]
"""

import argparse

from sources import ScenarioSource, SCENARIOS


def bar(x: float, width: int = 21) -> str:
    """-1 at the left end, 0 at the middle '|', +1 at the right end."""
    cells = ["-"] * width
    cells[width // 2] = "|"
    pos = round((x + 1) / 2 * (width - 1))
    cells[max(0, min(width - 1, pos))] = "*"
    return "[" + "".join(cells) + "]"


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("scenario", choices=list(SCENARIOS))
    p.add_argument("--clean", action="store_true", help="no noise (the scripted truth)")
    p.add_argument("--every", type=float, default=1.0, help="seconds between lines")
    args = p.parse_args()

    source = ScenarioSource(args.scenario, noise=0.0 if args.clean else 0.1)
    print(f"{args.scenario}: {source.scenario.description}")
    print("valence: negative ... positive    arousal: calm ... intense\n")

    t = 0.0
    while t <= source.duration + 1e-9:
        f = source.read(t)
        print(f"t={t:4.0f}s   V {f.valence:+.2f} {bar(f.valence)}   A {f.arousal:+.2f} {bar(f.arousal)}")
        t += args.every


if __name__ == "__main__":
    main()
