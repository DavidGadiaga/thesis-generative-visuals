"""Look at an EMOPIA playlist before using it: what the controllers will receive.

    python -m tools.show_emopia                       # first natural (back-to-back) transition
    python -m tools.show_emopia --kind same_song --index 3
    python -m tools.show_emopia --clips Q4_1Qc15G0ZHIg_0 Q1_1Qc15G0ZHIg_1
    python -m tools.show_emopia --list                # how many pairs of each kind

Four panels, dashed line = clip boundary (the labelled emotion may change there):
  valence, arousal   true emotion (our quadrant encoding) and the noisy 2 Hz "Part I" input
  loudness           mean velocity of the last 1 s, scaled with the training-song percentiles
  onset              the onset envelope (each attack = pulse fading in 0.3 s)
The figure is saved in runs/figures/.
"""

import argparse
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt

from sources.emopia import EmopiaSource, transition_pairs

FPS = 30
HERE = Path(__file__).resolve().parent.parent
QUADRANT_NAME = {"1": "Q1 happy/excited", "2": "Q2 tense/angry",
                 "3": "Q3 sad/calm", "4": "Q4 serene/relaxed"}


def main():
    """Build the chosen playlist (--kind and --index, or --clips), draw the four input panels of
    the module docstring and save the figure to runs/figures/; --list only counts the pairs.
    """
    ap = argparse.ArgumentParser()
    ap.add_argument("--kind", choices=["natural", "same_song"], default="natural")
    ap.add_argument("--index", type=int, default=0)
    ap.add_argument("--clips", nargs="+", help="explicit playlist of clip IDs")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--no-show", action="store_true", help="only save the figure")
    args = ap.parse_args()

    pairs = transition_pairs()
    if args.list:
        for kind, v in pairs.items():
            print(f"{kind}: {len(v)} pairs")
            for i, (a, b) in enumerate(v[:10]):
                print(f"   {i:3d}  {a}  ->  {b}")
        return
    playlist = args.clips or list(pairs[args.kind][args.index])

    src = EmopiaSource(playlist, seed=args.seed)
    ts = [i / FPS for i in range(int(src.duration * FPS) + 1)]
    frames = [src.read(t) for t in ts]
    truth = [src.true_emotion(t) for t in ts]

    fig, ax = plt.subplots(4, 1, figsize=(11, 8), sharex=True)
    ax[0].plot(ts, [v for v, _ in truth], color="black", lw=2, label="true (quadrant encoding)")
    ax[0].step(ts, [f.valence for f in frames], where="post", color="#3E78B2", lw=1,
               label="input to the controller (2 Hz + noise)")
    ax[1].plot(ts, [a for _, a in truth], color="black", lw=2)
    ax[1].step(ts, [f.arousal for f in frames], where="post", color="#C0573A", lw=1)
    ax[2].plot(ts, [f.loudness for f in frames], color="#2F8F7F", lw=1)
    ax[3].plot(ts, [f.onset for f in frames], color="#8E6CC9", lw=0.6)
    for a, name, lim in zip(ax, ["valence", "arousal", "loudness", "onset"],
                            [(-1, 1), (-1, 1), (0, 1), (0, 1)]):
        a.set_ylabel(name)
        a.set_ylim(lim[0] - 0.05, lim[1] + 0.05)
        for b in src.boundaries:
            a.axvline(b, color="grey", ls="--", lw=1)
    ax[0].legend(loc="best", fontsize=8)
    ax[3].set_xlabel("time (s)")

    # clip names above the first panel
    for off, c in zip(src.offsets, src.clips):
        ax[0].text(off + 0.5, 1.12, f"{c.id}  ({QUADRANT_NAME[c.quadrant]})", fontsize=8,
                   transform=ax[0].get_xaxis_transform(), va="bottom")
    fig.suptitle(f"EMOPIA playlist, seed {args.seed}: {len(src.attacks)} attacks, "
                 f"{len(src.note_times)} notes, {src.duration:.0f} s", y=0.995)
    fig.tight_layout()

    out = HERE / "runs" / "figures" / f"emopia_{'__'.join(playlist)}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=130)
    print(f"saved {out.relative_to(HERE)}")
    if not args.no_show and matplotlib.get_backend().lower() != "agg":
        plt.show()


if __name__ == "__main__":
    main()
