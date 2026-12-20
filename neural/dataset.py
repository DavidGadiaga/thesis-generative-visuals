"""C-neural, step 4: the data for the model: a window of past controls -> the qualities now.

Each instant t of a row becomes one example:
    input   the last W instants of the five moving controls, oldest first      W x 5
    target  the nine qualities at instant t (normalized: mean 0, std 1)          9
The split is by ROWS, not by instants: two neighbouring instants are almost identical, so an instant in
training would give away its neighbour in validation. Each kind (A, B v1, C v1, C-multi v1, random) gives the
same share of its rows to validation. The final test (the F67 renders) is not here.

    python -m neural.dataset          # summary: rows, split, windows for a few W
"""

import random
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent.parent
DATA = HERE / "runs" / "neural_data"
FPS = 10                                        # instants a second
KINDS = ("A", "B v1", "C v1", "C-multi v1", "random")
VAL_SHARE, SPLIT_SEED = 0.2, 4


def blank(name: str):
    raise NotImplementedError(f"buco {name} da riempire")     # TEMPORANEO: sparisce quando riempi i buchi


def load_rows() -> tuple:
    """([{'id', 'controller', 'x': T x 5 controls, 'q': T x 9 qualities}, ...], the 9 quality names)."""
    rows, names = [], None
    for f in sorted(DATA.glob("*_qualities.npz")):
        z = np.load(f)
        rows.append({"id": f.name.split("_")[0], "controller": str(z["controller"]),
                     "x": z["x"][:, :5].astype(np.float32), "q": z["q"].astype(np.float32)})
        names = [str(n) for n in z["qualities"]]
    return rows, names


def split_rows(rows: list, share: float = VAL_SHARE, seed: int = SPLIT_SEED) -> tuple:
    """(train rows, validation rows): the same share of each kind goes to validation."""
    rng = random.Random(seed)
    train, val = [], []
    for kind in KINDS:
        group = [r for r in rows if r["controller"] == kind]
        rng.shuffle(group)
        n_val = round(len(group) * share)
        # [A] Come dividi questo gruppo di righe?
        #     (a) intere righe:  le prime n_val righe in validazione, le altre in training
        #             val += group[:n_val]
        #             train += group[n_val:]
        #     (b) dentro ogni riga:  l'80% iniziale degli istanti in training, il 20% finale in validazione
        #             (si spezza ogni riga in due pezzi e ogni pezzo va da una parte)
        blank("A")
    return train, val


def windows(rows: list, W: int) -> tuple:
    """X: N x W x 5 (the last W instants of controls, oldest first), Y: N x 9 (the qualities at the last one)."""
    Xs, Ys = [], []
    for r in rows:
        x, q = r["x"], r["q"]
        for t in range(len(q)):
            if t < W - 1 or np.isnan(q[t]).any():      # not enough past yet, or a quality not defined yet
                continue
            # [B] Quale finestra di controlli dà la previsione all'istante t?
            #     (a) il passato fino a t compreso:   x[t - W + 1 : t + 1]
            #     (b) da t in avanti:                 x[t : t + W]
            window = blank("B")
            Xs.append(window)
            Ys.append(q[t])
    return np.stack(Xs), np.stack(Ys)


def norm_stats(Y_train: np.ndarray, *Y_others) -> tuple:
    """(mean, std) of each quality, used to bring every quality to mean 0 and std 1."""
    # [C] Media e deviazione si calcolano su quali dati?
    #     (a) solo il training:      return Y_train.mean(0), Y_train.std(0)
    #     (b) tutti i dati insieme:  Y_all = np.concatenate([Y_train, *Y_others])
    #                                return Y_all.mean(0), Y_all.std(0)
    return blank("C")


def get_data(W: int) -> dict:
    """Everything the training needs, for a window of W instants."""
    rows, names = load_rows()
    train, val = split_rows(rows)
    Xtr, Ytr = windows(train, W)
    Xva, Yva = windows(val, W)
    mu, sd = norm_stats(Ytr, Yva)
    return {"Xtr": Xtr, "Ytr": (Ytr - mu) / sd, "Xva": Xva, "Yva": (Yva - mu) / sd, "mu": mu, "sd": sd,
            "names": names, "train_ids": [r["id"] for r in train], "val_ids": [r["id"] for r in val]}


def main() -> None:
    rows, names = load_rows()
    train, val = split_rows(rows)
    assert not {r["id"] for r in train} & {r["id"] for r in val}, "a row is in both sets"
    print(f"{len(rows)} rows: {len(train)} train, {len(val)} validation")
    for kind in KINDS:
        print(f"  {kind:11s} train {sum(r['controller'] == kind for r in train):2d}  "
              f"val {sum(r['controller'] == kind for r in val):2d}")
    print(f"qualities: {', '.join(names)}")
    for W in (20, 50, 100):
        Xtr, Ytr = windows(train, W)
        Xva, Yva = windows(val, W)
        print(f"  W = {W:3d} ({W / FPS:.0f} s): train X {Xtr.shape}, validation X {Xva.shape}")


if __name__ == "__main__":
    main()
