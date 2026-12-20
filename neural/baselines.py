"""C-neural, step 4: the baselines, the simple predictors the model has to beat.

Three predictors of the nine qualities (normalized), each fitted on the training rows and scored on the
validation rows with R2 (the share of the variation of a quality that a predictor explains: 1 perfect,
0 no better than always saying the average, below 0 worse than that):
    mean          always the training average of each quality            (the floor: R2 about 0)
    linear now    a linear formula of the five controls at instant t     (no memory)
    linear window a linear formula of all W instants of the window       (memory, but only linear)
The neural model has to beat all three; the gap between "linear now" and "linear window" says how much the
memory of the artwork matters, the gap between "linear window" and the model how much the non-linear part does.

    python -m neural.baselines            # R2 table for a window of 5 s (W = 50)
"""

import numpy as np

from neural.dataset import FPS, get_data

W = 50                                                      # 5 s of controls


def r2(Y: np.ndarray, P: np.ndarray) -> np.ndarray:
    """R2 of each quality (column): how much of its variation the prediction P explains."""
    # [B] Quale formula dice "quanta parte della variazione viene spiegata"?
    #     (a) 1 - errore della previsione / variazione intorno alla media
    #             return 1 - ((Y - P) ** 2).sum(0) / ((Y - Y.mean(0)) ** 2).sum(0)
    #     (b) l'errore medio della previsione (MSE)
    #             return ((Y - P) ** 2).mean(0)
    return 1 - ((Y - P) ** 2).sum(0) / ((Y - Y.mean(0)) ** 2).sum(0)


def fit_linear(F: np.ndarray, Y: np.ndarray) -> np.ndarray:
    """Least squares: the weights w such that [F, 1] @ w is as close as possible to Y (one column per quality)."""
    A = np.hstack([F, np.ones((len(F), 1), F.dtype)])         # a column of ones: the constant term
    w, *_ = np.linalg.lstsq(A, Y, rcond=None)
    return w


def predict_linear(F: np.ndarray, w: np.ndarray) -> np.ndarray:
    return np.hstack([F, np.ones((len(F), 1), F.dtype)]) @ w


def main() -> None:
    d = get_data(W)
    Xtr, Ytr, Xva, Yva, names = d["Xtr"], d["Ytr"], d["Xva"], d["Yva"], d["names"]
    print(f"window {W / FPS:.0f} s: {len(Xtr)} training examples, {len(Xva)} validation examples")
    results = {}

    # 1. mean: the training average of each quality (0 after the normalization)
    results["mean"] = r2(Yva, np.tile(Ytr.mean(0), (len(Yva), 1)))

    # 2. linear now: only the controls at instant t
    # [A] Quali controlli sono "quelli di adesso" dentro la finestra X (esempi x W x 5, dal più vecchio)?
    #     (a) l'ultimo istante della finestra:   X[:, -1, :]
    #     (b) il primo istante della finestra:   X[:, 0, :]

    def now(X):
        return X[:, -1, :]
    # [C] Su quali esempi si calcolano i pesi della formula (fit), e su quali si misura R2?
    #     (a) pesi sul training, R2 sulla validazione:
    #             w = fit_linear(now(Xtr), Ytr)
    #             results["linear now"] = r2(Yva, predict_linear(now(Xva), w))
    #     (b) pesi e R2 tutti e due sulla validazione:
    #             w = fit_linear(now(Xva), Yva)
    #             results["linear now"] = r2(Yva, predict_linear(now(Xva), w))
    w = fit_linear(now(Xtr), Ytr)
    results["linear now"] = r2(Yva, predict_linear(now(Xva), w))
    

    # 3. linear window: all W instants, flattened to W x 5 numbers (same rule as [C])
    flat = lambda X: X.reshape(len(X), -1)
    w = fit_linear(flat(Xtr), Ytr)
    results["linear window"] = r2(Yva, predict_linear(flat(Xva), w))

    print(f"\n{'R2 (validation)':16s}" + "".join(f"{n[:9]:>10s}" for n in names) + f"{'mean':>10s}")
    for k, v in results.items():
        print(f"{k:16s}" + "".join(f"{x:10.2f}" for x in v) + f"{v.mean():10.2f}")


if __name__ == "__main__":
    main()
