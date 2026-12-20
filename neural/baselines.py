"""C-neural, step 4: the baselines, the simple predictors the model has to beat.

Three predictors of the nine normalised qualities, fitted on the training rows and scored with R2
on the validation rows:
    mean          training average of each quality                 (the floor: R2 about 0)
    linear now    linear in the five controls at instant t          (no memory)
    linear window linear in all W instants of the window            (memory, but only linear)
The gap between linear now and linear window measures how much the artwork's memory matters; the
gap between linear window and the network, how much the non-linear part does.

    python -m neural.baselines            # R2 table for a window of 5 s (W = 50)
"""

import numpy as np

from neural.dataset import FPS, get_data

W = 50                                                      # 5 s of controls


def r2(Y: np.ndarray, P: np.ndarray) -> np.ndarray:
    """R2 of each quality (column): how much of its variation the prediction P explains."""
    return 1 - ((Y - P) ** 2).sum(0) / ((Y - Y.mean(0)) ** 2).sum(0)


def fit_linear(F: np.ndarray, Y: np.ndarray) -> np.ndarray:
    """Least squares with intercept, one column of weights per quality."""
    A = np.hstack([F, np.ones((len(F), 1), F.dtype)])
    w, *_ = np.linalg.lstsq(A, Y, rcond=None)
    return w


def predict_linear(F: np.ndarray, w: np.ndarray) -> np.ndarray:
    return np.hstack([F, np.ones((len(F), 1), F.dtype)]) @ w


def main() -> None:
    d = get_data(W)
    Xtr, Ytr, Xva, Yva, names = d["Xtr"], d["Ytr"], d["Xva"], d["Yva"], d["names"]
    print(f"window {W / FPS:.0f} s: {len(Xtr)} training examples, {len(Xva)} validation examples")
    results = {}

    results["mean"] = r2(Yva, np.tile(Ytr.mean(0), (len(Yva), 1)))


    def now(X):
        return X[:, -1, :]
    w = fit_linear(now(Xtr), Ytr)
    results["linear now"] = r2(Yva, predict_linear(now(Xva), w))
    

    flat = lambda X: X.reshape(len(X), -1)
    w = fit_linear(flat(Xtr), Ytr)
    results["linear window"] = r2(Yva, predict_linear(flat(Xva), w))

    print(f"\n{'R2 (validation)':16s}" + "".join(f"{n[:9]:>10s}" for n in names) + f"{'mean':>10s}")
    for k, v in results.items():
        print(f"{k:16s}" + "".join(f"{x:10.2f}" for x in v) + f"{v.mean():10.2f}")


if __name__ == "__main__":
    main()
