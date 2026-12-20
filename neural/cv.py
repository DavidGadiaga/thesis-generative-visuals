"""C-neural, step 4: cross-validation (version 2): every network, three seeds, five folds of rows.

The 115 rows are dealt into 5 folds of 23 (neural.dataset.kfold_rows: every fold has its share of every kind).
Each fold in turn is the test set; the other four folds are the training rows, and 15% of them (by kind) are kept
apart to decide when to stop, as in version 1. Every row is a test row exactly once, and every network sees the
same folds, so that the networks can be compared row by row. The normalization comes from the fit rows of each
fold; predictions are saved back in the original units, so that the folds can be put together.

For each network and seed: 5 trainings. Saved in runs/neural_results/cv/:
    <model>_seed<s>.npz        out-of-fold predictions: P and Y (instants x 9, original units), the row id and the
                               fold of every instant (each prediction made by a network that never saw that row)
    <model>_seed<s>.json       R2 of every quality in every fold, best epochs, minutes
    <model>_seed<s>_fold<f>.pt the weights of each fold
    linear_window.npz / .json  the linear baseline (whole window), same folds
A network and seed already saved is skipped: the script can be stopped and started again.

    python -m neural.cv                          # all six networks, seeds 0 1 2 (about 2-3 hours on the GPU)
    python -m neural.cv --models SSM GRU --seeds 0
    python -m neural.cv --summary                # the table: mean over folds and seeds, spread over folds and seeds
    python -m neural.cv --summary --tuned        # the same table for the tuned networks (neural.tune)
"""

import argparse
import json
import time

import numpy as np
import torch

from neural.baselines import fit_linear, predict_linear, r2
from neural.dataset import HERE, kfold_rows, load_rows, norm_stats, split_rows, windows
from neural.train import MODELS, STOP_SEED, STOP_SHARE, make_model, predict, train_model

CV = HERE / "runs" / "neural_results" / "cv"
CV_TUNED = HERE / "runs" / "neural_results" / "cv_tuned"       # the same, with hyperparameters from neural.tune
K, SEEDS, W = 5, (0, 1, 2), 50


def fold_data(folds: list, f: int) -> dict:
    """The windows of fold f: fit and stop (from the training rows), test (the rows of fold f), normalized."""
    test = folds[f]
    # [A] Quali sono le righe di training quando il test e' il fold f?
    #     (a) le righe di tutti gli altri fold:   train = [r for g, fold in enumerate(folds) if g != f for r in fold]
    #     (b) le righe di tutti i fold:           train = [r for fold in folds for r in fold]
    train = [r for g, fold in enumerate(folds) if g != f for r in fold]
    fit, stop = split_rows(train, share=STOP_SHARE, seed=STOP_SEED)
    Xfit, Yfit = windows(fit, W)
    Xstop, Ystop = windows(stop, W)
    Xte, Yte, ids = [], [], []
    for r in test:                                          # one row at a time, to know which row each instant is
        X, Y = windows([r], W)
        Xte.append(X)
        Yte.append(Y)
        ids += [r["id"]] * len(Y)
    Xte, Yte = np.concatenate(Xte), np.concatenate(Yte)
    mu, sd = norm_stats(Yfit)
    norm = lambda Y: ((Y - mu) / sd).astype(np.float32)
    return {"Xfit": Xfit, "Yfit": norm(Yfit), "Xstop": Xstop, "Ystop": norm(Ystop), "Xte": Xte, "Yte": norm(Yte),
            "Yte_raw": Yte, "ids": ids, "mu": mu, "sd": sd}


def save(name: str, P: list, Y: list, ids: list, fold: list, info: dict) -> None:
    np.savez(CV / f"{name}.npz", P=np.concatenate(P), Y=np.concatenate(Y), ids=np.array(ids), fold=np.array(fold))
    (CV / f"{name}.json").write_text(json.dumps(info, indent=1))       # written last: its presence means "done"


def run_linear(folds: list, names: list) -> None:
    if (CV / "linear_window.json").exists():
        return
    P, Y, ids, fold, scores = [], [], [], [], []
    flat = lambda X: X.reshape(len(X), -1)
    for f in range(K):
        d = fold_data(folds, f)
        Xtrain = np.concatenate([d["Xfit"], d["Xstop"]])            # a linear fit needs no stop rows: all training rows
        Ytrain = np.concatenate([d["Yfit"], d["Ystop"]])
        p = predict_linear(flat(d["Xte"]), fit_linear(flat(Xtrain), Ytrain))
        scores.append(r2(d["Yte"], p).tolist())
        P.append(p * d["sd"] + d["mu"]), Y.append(d["Yte_raw"]), fold.extend([f] * len(p))
        ids += d["ids"]
    save("linear_window", P, Y, ids, fold, {"model": "linear window", "names": names, "r2": scores})
    print(f"linear window: R2 mean {np.mean(scores):.3f}")


def run_network(model_name: str, seed: int, folds: list, names: list, device: str) -> None:
    name = f"{model_name}_seed{seed}"
    if (CV / f"{name}.json").exists():
        print(f"{name}: already done")
        return
    P, Y, ids, fold, scores, epochs, minutes = [], [], [], [], [], [], []
    for f in range(K):
        d = fold_data(folds, f)
        torch.manual_seed(seed)                             # same starting weights for the same seed in every fold
        net = make_model(model_name, W)
        t0 = time.time()
        net, history, best_epoch = train_model(net, d["Xfit"], d["Yfit"], d["Xstop"], d["Ystop"], device,
                                               seed=seed, verbose=False)
        p = predict(net, d["Xte"], device)
        scores.append(r2(d["Yte"], p).tolist())
        epochs.append(best_epoch)
        minutes.append((time.time() - t0) / 60)
        # [B] La rete predice qualita' normalizzate (y = (q - mu) / sd, calcolate con mu e sd delle righe fit di
        #     questo fold). Per mettere insieme i fold si salvano nelle unita' originali. Come torni indietro?
        #     (a) P.append(p * d["sd"] + d["mu"])
        #     (b) P.append((p - d["mu"]) / d["sd"])
        P.append(p * d["sd"] + d["mu"])
        Y.append(d["Yte_raw"])
        ids += d["ids"]
        fold += [f] * len(p)
        torch.save(net.state_dict(), CV / f"{name}_fold{f}.pt")
        print(f"{name} fold {f}: best epoch {best_epoch:3d}, R2 mean {np.mean(scores[-1]):.3f}, "
              f"{minutes[-1]:.1f} min", flush=True)
    save(name, P, Y, ids, fold, {"model": model_name, "seed": seed, "W": W, "names": names, "r2": scores,
                                 "best_epochs": epochs, "minutes": minutes})


def summary(folder=CV) -> None:
    """Mean R2 of every quality over folds and seeds; spread over folds (which rows) and over seeds (chance)."""
    rows = []
    for f in sorted(folder.glob("*.json")):
        info = json.loads(f.read_text())
        rows.append((info["model"], info.get("seed", 0), np.array(info["r2"]), info["names"]))
    if not rows:
        print("nothing saved yet")
        return
    names = rows[0][3]
    table = {}
    for model, seed, r, _ in rows:
        table.setdefault(model, []).append(r)               # one array folds x qualities per seed
    print(f"{'R2, 5 folds':16s}" + "".join(f"{n[:9]:>10s}" for n in names)
          + f"{'mean':>8s}{'+-fold':>8s}{'+-seed':>8s}{'seeds':>6s}")
    for model, rs in sorted(table.items(), key=lambda kv: -np.mean(kv[1])):
        rs = np.array(rs)                                   # seeds x folds x qualities
        per_q = rs.mean(axis=(0, 1))
        fold_spread = rs.mean(axis=(0, 2)).std()            # how much the mean changes from fold to fold
        seed_spread = rs.mean(axis=(1, 2)).std() if len(rs) > 1 else float("nan")
        print(f"{model:16s}" + "".join(f"{x:10.2f}" for x in per_q)
              + f"{per_q.mean():8.3f}{fold_spread:8.3f}{seed_spread:8.3f}{len(rs):6d}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=list(MODELS), choices=MODELS)
    ap.add_argument("--seeds", nargs="+", type=int, default=list(SEEDS))
    ap.add_argument("--summary", action="store_true")
    ap.add_argument("--tuned", action="store_true", help="with --summary: the results of neural.tune")
    args = ap.parse_args()
    CV.mkdir(parents=True, exist_ok=True)
    if args.summary:
        summary(CV_TUNED if args.tuned else CV)
        return
    device = "cuda" if torch.cuda.is_available() else "cpu"
    rows, names = load_rows()
    folds = kfold_rows(rows, K)                             # the same folds for every network and seed
    print(f"{len(rows)} rows in {K} folds of {[len(f) for f in folds]}, on {device}")
    run_linear(folds, names)
    t0 = time.time()
    for seed in args.seeds:                                 # seed outside: after the first pass, every network
        for model_name in args.models:                      # has one complete result to look at
            run_network(model_name, seed, folds, names, device)
    print(f"\ndone in {(time.time() - t0) / 60:.0f} min\n")
    summary()


if __name__ == "__main__":
    main()
