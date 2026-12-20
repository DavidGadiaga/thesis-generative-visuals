"""C-neural, step 3: random control sequences for the dataset.

Why. The world model must predict what the viewer sees for any plan that C may try, not only for the
combinations the four controllers already use. Half of the dataset is the controllers' own outputs on
training clips (realistic); the other half is these random but smooth sequences (coverage).

What a sequence is. A list of VisualAction, one per controller frame (30 per second): the same thing
stage2.make_stream returns for a controller, so stage2.Stage.render can play it unchanged. Five controls
move (density, speed, turbulence, palette, deformation). Feedback stays at 0.5 and drift at the engine's
baseline 1.0, as in every condition.

How it is built.
  1. targets(): for every frame, the value each control is heading to (it holds, then jumps).
  2. the Smoother (core/smoothing.py, the same one used after A, B and C) turns the jumps into glides.
  3. coverage(): checks that the sequences visit the whole space of the controls.

    python -m neural.random_streams          # one example sequence (120 s): what it covers
"""

import random
from dataclasses import replace

import numpy as np

from core.smoothing import Smoother
from core.types import VisualAction
import itertools

FPS = 30.0                                                    # controller frames per second
MOVING = ("density", "speed", "turbulence", "palette", "deformation")
DRIFT = 1.0                                                   # engine baseline (stage2.ENGINE_DRIFT)
HOLD_MIN, HOLD_MAX = 1.0, 6.0                                 # seconds a value is held


def targets(rng: random.Random, seconds: float) -> list:
    """Targets of one sequence: one dict {control: value in [0, 1]} per frame for the five moving controls.

    Each control holds a uniform random value for HOLD_MIN to HOLD_MAX s on its own clock, then jumps; the
    Smoother turns the jumps into glides, as for the controllers. Only `rng` is used, so a seed reproduces
    the sequence and a render can be redone.
    """

    """
    n = numero di fotogrammi = seconds * FPS
    per ogni controllo: valore = qualsiasi, prossimo_salto = 0
    lista = vuota
    per ogni fotogramma i da 0 a n-1:
        per ogni controllo c:
            se i >= prossimo_salto[c]:
                valore[c] = a caso tra 0 e 1
                durata = a caso tra HOLD_MIN e HOLD_MAX secondi, in fotogrammi
                prossimo_salto[c] = i + durata
        aggiungi alla lista la foto {c: valore[c] per ogni c}
    restituisci la lista
    """
    n = int(seconds * FPS)
    value = {c: 0.5 for c in MOVING}
    next_change = {c: 0 for c in MOVING}                 # frame of each control's next jump; 0 = at once
    out = []
    for i in range(n):
        for c in MOVING:
            if i >= next_change[c]:
                value[c] = rng.uniform(0.0, 1.0)
                hold = int(rng.uniform(HOLD_MIN, HOLD_MAX) * FPS)
                next_change[c] = i + hold
        out.append({c: value[c] for c in MOVING})
    return out
    

def make_random_stream(seed: int, seconds: float) -> tuple:
    """(times, sent actions), the same shape as stage2.make_stream: ready for stage2.Stage.render.

    Each target dict becomes a VisualAction (feedback and drift keep their defaults), goes through the
    Smoother, and drift is then set to the engine baseline, as make_stream does for the controllers.
    """
    rng = random.Random(seed)
    smoother, times, sent = Smoother(), [], []
    for i, goal in enumerate(targets(rng, seconds)):
        t = i / FPS
        action = smoother(VisualAction(**goal), t)
        sent.append(replace(action, drift=DRIFT))
        times.append(t)
    return times, sent


def coverage(sent: list, bins: int = 5, min_frames: int = 30) -> dict:
    """Share of the bins x bins cells of [0, 1]^2 visited for at least `min_frames` frames (1 s), for each of
    the 10 pairs of moving controls: {("density", "speed"): 0.84, ...}.

    Pairs, because single controls can look fully covered while some combinations never occur (high speed
    with low density); those are the gaps the model would have to guess.
    """
    x = np.array([[getattr(a, c) for c in MOVING] for a in sent])        # frames x 5
    out = {}
    for i, j in itertools.combinations(range(len(MOVING)), 2):
        counts, _, _ = np.histogram2d(x[:, i], x[:, j], bins=bins,
                                      range=[[0, 1], [0, 1]])
        out[(MOVING[i], MOVING[j])] = float((counts >= min_frames).mean())
    return out



def summary(sent: list) -> None:
    """One line per control: min, mean, max and a 10-bin histogram drawn with characters."""
    x = np.array([[getattr(a, c) for c in MOVING] for a in sent])
    marks = " .:-=+*#%@"
    for k, c in enumerate(MOVING):
        h, _ = np.histogram(x[:, k], bins=10, range=(0, 1))
        bar = "".join(marks[min(9, int(9 * v / max(h.max(), 1) + 0.999))] if v else " " for v in h)
        print(f"  {c:12s} min {x[:, k].min():.2f}  mean {x[:, k].mean():.2f}  max {x[:, k].max():.2f}  |{bar}|")


def main() -> None:
    times, sent = make_random_stream(seed=0, seconds=120)
    print(f"{len(sent)} frames, {times[-1]:.1f} s")
    summary(sent)
    cov = coverage(sent)
    for pair, share in sorted(cov.items(), key=lambda kv: kv[1]):
        print(f"  {pair[0]:12s} x {pair[1]:12s} {share:.2f}")
    print(f"mean pair coverage {np.mean(list(cov.values())):.2f}")


if __name__ == "__main__":
    main()
    print("\ncoverage of N sequences together (120 s each)")
    for N in (1, 5, 10, 20):
        sent = []
        for seed in range(N):
            _, s = make_random_stream(seed, 120)
            sent += s
        for bins in (5, 10):                                  # the 5x5 grid and a stricter 10x10
            cov = coverage(sent, bins=bins)
            print(f"  N {N:2d}  bins {bins:2d}  mean {np.mean(list(cov.values())):.2f}  worst {min(cov.values()):.2f}")
