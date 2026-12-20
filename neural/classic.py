"""C-neural, step 4: two strong baselines that are not deep learning, on the same 5 folds as neural.cv.

    LightGBM     gradient-boosted decision trees (one model per quality) on 70 summary features of the window:
                 for each control, its value now and, over the last 0.5, 1, 2 and 5 s, its mean, its change
                 and its spread, plus its range over the window. Trees handle thresholds well (the smoothsteps
                 of the engine) but know nothing about time beyond these features.
    MiniRocket   about 10,000 fixed random convolution filters (dilated, of many lengths) turn each window into
                 features (the share of positive outputs of each filter); a ridge regression on them predicts
                 the nine qualities. The family that wins the time series regression benchmarks (Tan et al.
                 2021): if the networks do not beat it, the simpler method goes into C.
Both use the stop rows of each fold the way the networks do: LightGBM stops adding trees when the error on
them stops improving, MiniRocket chooses the strength of the ridge on them. The test fold is used once.
Results are saved like the networks' (runs/neural_results/cv/LightGBM_seed0.*, MiniRocket_seed0.*), so that
neural.cv --summary and neural.analysis include them.

    pip install lightgbm "aeon==1.2.0"     # aeon 1.2.0: the last versions keep numpy 1.x
    python -m neural.classic                # both, seed 0 (about 15-30 min on the CPU)
    python -m neural.classic --models LightGBM
"""

import argparse
import time
import warnings

import numpy as np

from neural.baselines import r2
from neural.cv import CV, K, W, fold_data, save
from neural.dataset import kfold_rows, load_rows

SCALES = (5, 10, 20, 50)                        # 0.5, 1, 2, 5 s
ALPHAS = np.logspace(0, 6, 13)                  # ridge strengths tried on the stop rows (1 ... 1,000,000)
TRAIN_STEP = 5                                  # MiniRocket: one fit window every 0.5 s (neighbours are near copies)
CHUNK = 4096


warnings.filterwarnings("ignore", message=".*very little variation.*")   # a control held still for 5 s: expected
warnings.filterwarnings("ignore", message=".*eval_set.*")                # a renamed argument in new LightGBM versions
warnings.filterwarnings("ignore", message=".*Ill-conditioned matrix.*")  # the weakest ridges, not chosen anyway


def summary_features(X: np.ndarray) -> np.ndarray:
    """N x W x 5 windows -> N x 70 features (14 per control)."""
    now = X[:, -1, :]
    feats = [now]
    for s in SCALES:
        last = X[:, -s:, :]                                     # the last s instants
        feats += [last.mean(1), now - X[:, -s, :], last.std(1)]  # mean, change, spread over them
    feats.append(X.max(1) - X.min(1))                           # range over the whole window
    return np.concatenate(feats, axis=1).astype(np.float32)


LGB_DEFAULT = {"n_estimators": 2000, "learning_rate": 0.05, "num_leaves": 31, "subsample": 0.8,
               "subsample_freq": 1, "colsample_bytree": 0.8}


def fit_lightgbm(d: dict, seed: int, predict_on: str = "Xte", **params) -> tuple:
    """(predictions on the windows d[predict_on], mean number of trees); params replace LGB_DEFAULT values."""
    import lightgbm as lgb
    Ffit, Fstop, Fte = (summary_features(d[k]) for k in ("Xfit", "Xstop", predict_on))
    P, trees = np.empty((len(Fte), d["Yfit"].shape[1]), np.float32), []
    for q in range(d["Yfit"].shape[1]):                         # LightGBM predicts one number: one model per quality
        model = lgb.LGBMRegressor(**{**LGB_DEFAULT, **params}, random_state=seed, verbose=-1)
        yfit, ystop = np.ascontiguousarray(d["Yfit"][:, q]), np.ascontiguousarray(d["Ystop"][:, q])
        # [A] LightGBM aggiunge alberi finche' l'errore su un insieme di controllo migliora (early stopping).
        #     Quale insieme?
        #     (a) le righe stop, come per le reti:    eval_set=[(Fstop, ystop)]
        #     (b) le righe di test del fold:          eval_set=[(Fte, np.ascontiguousarray(d["Yte"][:, q]))]
        model.fit(Ffit, yfit, eval_set=[(Fstop, ystop)],
                  callbacks=[lgb.early_stopping(50, verbose=False)])
        P[:, q] = model.predict(Fte)
        trees.append(model.best_iteration_)
    return P, float(np.mean(trees))


def fit_minirocket(d: dict, seed: int) -> tuple:
    """(predictions on the test windows, chosen ridge strength)."""
    from aeon.transformations.collection.convolution_based import MiniRocket
    from sklearn.linear_model import Ridge, RidgeCV
    from sklearn.preprocessing import StandardScaler
    # [B] aeon vuole le finestre come  casi x canali x tempo;  le nostre sono  casi x tempo x canali (N x 50 x 5).
    #     (a) to_aeon = lambda X: np.ascontiguousarray(X.transpose(0, 2, 1))
    #     (b) to_aeon = lambda X: np.ascontiguousarray(X)
    to_aeon = lambda X: np.ascontiguousarray(X.transpose(0, 2, 1))
    rocket = MiniRocket(n_jobs=-1, random_state=seed).fit(to_aeon(d["Xfit"][::TRAIN_STEP]))
    features = lambda X: np.concatenate([rocket.transform(to_aeon(X[i:i + CHUNK])) for i in range(0, len(X), CHUNK)])
    Ffit = features(d["Xfit"][::TRAIN_STEP])
    scaler = StandardScaler().fit(Ffit)
    Ffit = scaler.transform(Ffit)
    Fstop = scaler.transform(features(d["Xstop"][::TRAIN_STEP]))
    Yfit, Ystop = d["Yfit"][::TRAIN_STEP], d["Ystop"][::TRAIN_STEP]
    # [C] Quanto forte deve essere la ridge (alpha)? Si sceglie su dati che il modello non ha visto.
    #     (a) si prova ogni alpha e si misura l'errore sulle righe stop (righe intere, mai viste):
    #             errors = [((Ridge(alpha=a).fit(Ffit, Yfit).predict(Fstop) - Ystop) ** 2).mean() for a in ALPHAS]
    #             alpha = float(ALPHAS[int(np.argmin(errors))])
    #     (b) RidgeCV: lascia fuori un istante alla volta (ma i suoi vicini, quasi uguali, restano dentro):
    #             alpha = float(RidgeCV(alphas=ALPHAS).fit(Ffit, Yfit).alpha_)
    errors = [((Ridge(alpha=a).fit(Ffit, Yfit).predict(Fstop) - Ystop) ** 2).mean() for a in ALPHAS]
    alpha = float(ALPHAS[int(np.argmin(errors))])
    ridge = Ridge(alpha=alpha).fit(Ffit, Yfit)
    P = np.concatenate([ridge.predict(scaler.transform(rocket.transform(to_aeon(d["Xte"][i:i + CHUNK]))))
                        for i in range(0, len(d["Xte"]), CHUNK)])
    return P.astype(np.float32), alpha


METHODS = {"LightGBM": fit_lightgbm, "MiniRocket": fit_minirocket}


def run(method: str, seed: int, folds: list, names: list) -> None:
    name = f"{method}_seed{seed}"
    if (CV / f"{name}.json").exists():
        print(f"{name}: already done")
        return
    P, Y, ids, fold, scores, extra, minutes = [], [], [], [], [], [], []
    for f in range(K):
        t0 = time.time()
        d = fold_data(folds, f)
        p, info = METHODS[method](d, seed)
        scores.append(r2(d["Yte"], p).tolist())
        extra.append(info)
        minutes.append((time.time() - t0) / 60)
        P.append(p * d["sd"] + d["mu"])                         # back to the original units, as for the networks
        Y.append(d["Yte_raw"])
        ids += d["ids"]
        fold += [f] * len(p)
        print(f"{name} fold {f}: R2 mean {np.mean(scores[-1]):.3f}, "
              f"{'trees' if method == 'LightGBM' else 'ridge alpha'} {info:g}, {minutes[-1]:.1f} min", flush=True)
    save(name, P, Y, ids, fold, {"model": method, "seed": seed, "W": W, "names": names, "r2": scores,
                                 "trees" if method == "LightGBM" else "alpha": extra, "minutes": minutes})


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=list(METHODS), choices=list(METHODS))
    ap.add_argument("--seeds", nargs="+", type=int, default=[0])
    args = ap.parse_args()
    CV.mkdir(parents=True, exist_ok=True)
    rows, names = load_rows()
    folds = kfold_rows(rows, K)                                 # the same folds as the networks
    for seed in args.seeds:
        for method in args.models:
            run(method, seed, folds, names)


if __name__ == "__main__":
    main()
