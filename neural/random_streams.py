"""C-neural, step 3: random control sequences for the dataset.

Why. The world model must predict what the viewer sees for ANY plan that C may try, not only for the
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


# ---------------------------------------------------------------- 1. targets (TO WRITE)
def targets(rng: random.Random, seconds: float) -> list:
    """The targets of one sequence: a list with one dict {control: value in [0, 1]} per frame, for the
    five MOVING controls.

    TODO. Idea: each control HOLDS a value for a while, then JUMPS to a new one. The jumps are not a
    problem: the Smoother turns them into glides, exactly as it does for the controllers.

    Decisions (a suggested start in brackets; change them if you think otherwise):
      - how long a value is held: random between HOLD_MIN and HOLD_MAX seconds   [1 and 6]
      - where the new value comes from                                         [uniform in 0..1]
      - the five controls change together, or each on its own clock?            [each on its own]

    Steps:
      n = int(seconds * FPS) frames.
      For each control keep two things: its current `value` and the frame `next_change` at which it
      jumps. At frame i, for each control: if i >= next_change, draw a new value and a new hold
      (hold in seconds * FPS = hold in frames). Then append {control: value, ...} for frame i.

    Use only `rng` (rng.random(), rng.uniform(a, b)), never the global `random`: the same seed must
    give the same sequence, so that a render can be redone.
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
    n = int(seconds * FPS)                               # quanti fotogrammi
    value = {c: 0.5 for c in MOVING}                     # valore attuale di ogni controllo
    next_change = {c: 0 for c in MOVING}                 # quando suona il suo timer (0 = subito)
    out = []                                             # la lista delle foto
    for i in range(n):                                   # per ogni fotogramma
        for c in MOVING:                                 #   per ogni controllo
            if i >= next_change[c]:                      #     il timer è suonato?
                value[c] = rng.uniform(0.0, 1.0)         #       nuovo valore
                hold = int(rng.uniform(HOLD_MIN, HOLD_MAX) * FPS)  # nuova durata, da secondi a fotogrammi
                next_change[c] = i + hold                #       quando suonerà di nuovo
        out.append({c: value[c] for c in MOVING})        #   la foto di questo fotogramma
    return out
    

# ---------------------------------------------------------------- 2. smoothing (written)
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


# ---------------------------------------------------------------- 3. coverage (TO WRITE)
def coverage(sent: list, bins: int = 5, min_frames: int = 30) -> dict:
    """How well sequences cover the space: for every PAIR of moving controls (10 pairs), the share of
    the bins x bins cells of the square [0, 1] x [0, 1] that the sequence visits for at least
    `min_frames` frames (1 s). Returns {("density", "speed"): 0.84, ...}.

    Why pairs: one control at a time can look fully covered while some combinations never happen
    (for example high speed never together with low density). Those are the gaps the model would have
    to guess.

    TODO. Steps:
      x = np.array([[getattr(a, c) for c in MOVING] for a in sent])     # frames x 5
      for each pair (i, j) with i < j (itertools.combinations helps):
          counts, _, _ = np.histogram2d(x[:, i], x[:, j], bins=bins, range=[[0, 1], [0, 1]])
          share = fraction of cells with counts >= min_frames
    """
    x = np.array([[getattr(a, c) for c in MOVING] for a in sent])        # tabella: fotogrammi x 5 controlli
    out = {}
    for i, j in itertools.combinations(range(len(MOVING)), 2):            # le 10 coppie di controlli
        counts, _, _ = np.histogram2d(x[:, i], x[:, j], bins=bins,
                                      range=[[0, 1], [0, 1]])              # la scacchiera 5x5
        out[(MOVING[i], MOVING[j])] = float((counts >= min_frames).mean())  # frazione di caselle visitate
    return out



# ---------------------------------------------------------------- example (written)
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
        for bins in (5, 10):                                  # scacchiera 5x5 e una più severa 10x10
            cov = coverage(sent, bins=bins)
            print(f"  N {N:2d}  bins {bins:2d}  mean {np.mean(list(cov.values())):.2f}  worst {min(cov.values()):.2f}")
