"""C-neural, step 4: what the chosen model has learned (section 11.10 of the thesis).

Two checks on the final TemporalCNN, done out of fold: the 3 models of each fold predict only that fold's test
rows, which they never saw, and the 5 folds are pooled. Training data only: F67 is not touched.

1. Importance of each control. One control at a time is shuffled between windows (whole windows, so its own
   shape in time stays intact but no longer belongs to the rest) and the drop in R2 of every quality is
   measured: 5 controls x 9 qualities. Read on the random rows, where the controls move independently by
   construction; on the controllers' rows the controls move together and the drops share credit.
2. Memory curve. Everything older than k seconds is replaced by the value k seconds ago (the controls held
   still), for k from 0.5 s to the full 5 s, and R2 is measured again. Where the curve flattens, older past no
   longer matters. Compared with what the engine is known to do: turbulence passes a Lag of 0.5 s rising and
   1.5 s falling, the palette acts through the shader at once.

    python -m neural.interpret              # a few minutes; --cpu while TouchDesigner is rendering
"""

import argparse
import json

import numpy as np
import torch

from neural.baselines import r2
from neural.cv import CV, K, W, fold_data
from neural.dataset import FPS, kfold_rows, load_rows
from neural.final_model import FinalModel

MODEL = "TemporalCNN"                                     # chosen by the F68 rule
OUT = CV.parent / "interpret.json"
CONTROLS = ("density", "speed", "turbulence", "palette", "deformation")
REPEATS, SEED = 3, 0                                      # shuffles per control, averaged
KEEP_SECONDS = (0.5, 1, 2, 3, 4, 5)


def shuffled(X: np.ndarray, c: int, rng: np.random.Generator) -> np.ndarray:
    """X with control c of every window taken from another, random window."""
    copy = X.copy()                                      # X is reused by every other test
    copy[:, :, c] = X[rng.permutation(len(X)), :, c]
    return copy


def held_before(X: np.ndarray, n: int) -> np.ndarray:
    """X with every instant older than the last n replaced by the value n instants ago."""
    copy = X.copy()
    copy[:, :W - n, :] = copy[:, W - n:W - n + 1, :]     # a slice, not an index: keeps the time axis to spread
    return copy


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cpu", action="store_true", help="leave the GPU to TouchDesigner")
    args = ap.parse_args()
    device = "cuda" if torch.cuda.is_available() and not args.cpu else "cpu"
    rows, names = load_rows()
    kind_of = {r["id"]: r["controller"] for r in rows}
    folds = kfold_rows(rows, K)
    rng = np.random.default_rng(SEED)
    data, models = [], []
    for f in range(K):
        d = fold_data(folds, f)
        data.append((d["Xte"], d["Yte_raw"], np.array([kind_of[i] for i in d["ids"]])))
        models.append(FinalModel(MODEL, device, folds=[f]))
    Y = np.concatenate([y for _, y, _ in data])
    random_rows = np.concatenate([k for _, _, k in data]) == "random"

    def score(change) -> tuple:
        """R2 per quality (all rows, random rows, controllers' rows) after change(X) in every fold."""
        P = np.concatenate([m.predict(change(X))[0] for (X, _, _), m in zip(data, models)])
        return r2(Y, P), r2(Y[random_rows], P[random_rows]), r2(Y[~random_rows], P[~random_rows])

    base = score(lambda X: X)
    print(f"{MODEL}, out of fold, {len(Y)} instants on {device}; R2 mean {base[0].mean():.3f}")
    head = f"{'':13s}" + "".join(f"{n[:9]:>10s}" for n in names)
    result = {"model": MODEL, "qualities": names, "base": [b.tolist() for b in base], "importance": {},
              "memory": {}}

    print(f"\n1. Drop in R2 when one control is shuffled (random rows | controllers' rows)\n{head}")
    for c, control in enumerate(CONTROLS):
        drops = np.mean([[b - s for b, s in zip(base, score(lambda X: shuffled(X, c, rng)))]
                         for _ in range(REPEATS)], axis=0)                       # 3 x 9: all, random, controllers
        result["importance"][control] = drops.tolist()
        print(f"{control:13s}" + "".join(f"{x:10.2f}" for x in drops[1]))
        print(f"{'':13s}" + "".join(f"{x:10.2f}" for x in drops[2]))

    print(f"\n2. R2 when only the last k seconds are kept (older instants held), all rows\n{head}")
    for k in KEEP_SECONDS:
        n = int(round(k * FPS))
        r = score(lambda X: held_before(X, n))[0]
        result["memory"][str(k)] = r.tolist()
        print(f"last {k:>3} s    " + "".join(f"{x:10.2f}" for x in r))

    OUT.write_text(json.dumps(result, indent=1))
    print(f"\nsaved {OUT}")


if __name__ == "__main__":
    main()
