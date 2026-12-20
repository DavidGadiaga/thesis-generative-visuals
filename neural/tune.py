"""C-neural, step 4: tuning the hyperparameters, the same budget for every candidate, nested in the 5 folds.

Why: with the default settings, a network may lose only because its settings suit it less (GRU and LSTM stopped
after 15-19 epochs in version 1). Each candidate gets the same number of trials (TRIALS) to find its settings.

Nested: for every fold, a separate search (an Optuna study) sees only the training rows of that fold. Each
trial trains on the fit windows and is scored by its best error on the stop rows; the test rows of the fold
are not seen by the search. The best settings of the fold are then used to train the final models of that
fold (seeds 0, 1, 2, on all the fit windows), which are scored on its test rows, as in neural.cv.
To save time, during the search the fit windows are thinned to one every TUNE_STEP (neighbours are near
copies), training lasts at most TUNE_EPOCHS epochs, and Optuna stops a trial early when after a few epochs
it is worse than the median of the previous trials at the same epoch (MedianPruner).

Searched (log scale for the quantities that act by factors):
    every network   learning rate 1e-4 - 3e-3, weight decay 1e-5 - 1e-2, dropout 0 - 0.4, and its sizes:
    MLP hidden 64 / 128 / 256; TemporalCNN channels 16 / 32 / 64 and head 32 / 64 / 128; GRU and LSTM hidden
    32 / 64 / 128; Transformer width 16 / 32 / 64 and layers 1 / 2 / 3; SSM channels 32 / 64 / 96 and lags
    per channel 8 / 16 / 32
    LightGBM        learning rate 0.03 - 0.2, leaves 15 - 255, minimum examples per leaf 10 - 300, share of
                    features per tree 0.5 - 1
MiniRocket already chooses its only setting (the ridge strength) on the stop rows; the linear window has none.
Both are copied unchanged into the folder of the tuned results, so that the tables compare everything.

Saved in runs/neural_results/cv_tuned/ (same files as neural.cv, plus the chosen settings of every fold);
the searches in runs/neural_results/tuning.db (resumable: a stopped run continues where it was).

    pip install optuna
    python -m neural.tune                                   # all networks, then LightGBM (several hours)
    python -m neural.tune --models LightGBM                 # only LightGBM (CPU: can run next to the networks)
    python -m neural.cv --summary --tuned                   # the table
    python -m neural.analysis --tuned                       # the per-row tests
"""

import argparse
import json
import shutil
import time

import numpy as np
import torch

from neural.baselines import r2
from neural.classic import fit_lightgbm
from neural.cv import CV, CV_TUNED, K, W, fold_data
from neural.dataset import HERE, kfold_rows, load_rows
from neural.train import MODELS, make_model, predict, train_model

DB = HERE / "runs" / "neural_results" / "tuning.db"
TRIALS, TUNE_STEP, TUNE_EPOCHS = 15, 2, 60
SEEDS = (0, 1, 2)


def suggest(trial, name: str) -> dict:
    """The settings of one trial: what Optuna proposes for this candidate."""
    if name == "LightGBM":
        return {"learning_rate": trial.suggest_float("learning_rate", 0.03, 0.2, log=True),
                "num_leaves": trial.suggest_int("num_leaves", 15, 255, log=True),
                "min_child_samples": trial.suggest_int("min_child_samples", 10, 300, log=True),
                "colsample_bytree": trial.suggest_float("colsample_bytree", 0.5, 1.0)}
    # [A] Il learning rate va da 0.0001 a 0.003. Come lo fai scegliere a Optuna?
    #     (a) in scala logaritmica: tanto spazio tra 0.0001 e 0.001 quanto tra 0.001 e 0.003 (per fattori):
    #             trial.suggest_float("lr", 1e-4, 3e-3, log=True)
    #     (b) in scala normale: ogni numero dell'intervallo con la stessa probabilita':
    #             trial.suggest_float("lr", 1e-4, 3e-3)
    hp = {"lr": trial.suggest_float("lr", 1e-4, 3e-3, log=True),
          "weight_decay": trial.suggest_float("weight_decay", 1e-5, 1e-2, log=True),
          "dropout": trial.suggest_float("dropout", 0.0, 0.4)}
    sizes = {"MLP": {"hidden": [64, 128, 256]},
             "TemporalCNN": {"channels": [16, 32, 64], "hidden": [32, 64, 128]},
             "GRU": {"hidden": [32, 64, 128]}, "LSTM": {"hidden": [32, 64, 128]},
             "Transformer": {"d": [16, 32, 64], "layers": [1, 2, 3]},
             "SSM": {"channels": [32, 64, 96], "states": [8, 16, 32]}}[name]
    for key, values in sizes.items():
        hp[key] = trial.suggest_categorical(key, values)
    return hp


def split_hp(hp: dict) -> tuple:
    """(network sizes and dropout for make_model, learning rate, weight decay)."""
    net = {k: v for k, v in hp.items() if k not in ("lr", "weight_decay")}
    return net, hp["lr"], hp["weight_decay"]


def objective(trial, name: str, d: dict, device: str) -> float:
    """One trial: train with the proposed settings, return the error on the stop rows."""
    import optuna
    hp = suggest(trial, name)
    if name == "LightGBM":
        P, _ = fit_lightgbm(d, seed=0, predict_on="Xstop", **hp)
        return float(((P - d["Ystop"]) ** 2).mean())
    net_hp, lr, wd = split_hp(hp)
    torch.manual_seed(0)
    net = make_model(name, W, **net_hp)

    def report(epoch: int, fit_loss: float, stop_loss: float) -> None:
        # [B] Dopo ogni epoca si dice a Optuna come va il trial, e lui interrompe i trial che vanno peggio
        #     della mediana dei trial precedenti alla stessa epoca. Quale errore gli dai?
        #     (a) quello sulle righe stop:      trial.report(stop_loss, epoch)
        #     (b) quello sulle righe fit:       trial.report(fit_loss, epoch)
        trial.report(stop_loss, epoch)
        if trial.should_prune():
            raise optuna.TrialPruned()

    net, history, best_epoch = train_model(net, d["Xfit"][::TUNE_STEP], d["Yfit"][::TUNE_STEP], d["Xstop"],
                                           d["Ystop"], device, lr=lr, weight_decay=wd, seed=0, verbose=False,
                                           max_epochs=TUNE_EPOCHS, report=report)
    # [C] Il voto del trial, quello che Optuna cerca di rendere piu' basso possibile:
    #     (a) il miglior errore sulle righe stop:      return min(h["stop"] for h in history)
    #     (b) l'errore sulle righe di test del fold:   return float(((predict(net, d["Xte"], device) - d["Yte"]) ** 2).mean())
    return min(h["stop"] for h in history)


def tune_fold(name: str, f: int, d: dict, device: str) -> dict:
    """The search of fold f (resumed if it was stopped); returns the best settings."""
    import optuna
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    study = optuna.create_study(study_name=f"{name}_fold{f}", storage=f"sqlite:///{DB.as_posix()}",
                                load_if_exists=True, direction="minimize",
                                sampler=optuna.samplers.TPESampler(seed=f),
                                pruner=optuna.pruners.MedianPruner(n_startup_trials=5, n_warmup_steps=5))
    done = sum(t.state.name in ("COMPLETE", "PRUNED") for t in study.trials)
    if done < TRIALS:
        t0 = time.time()
        study.optimize(lambda trial: objective(trial, name, d, device), n_trials=TRIALS - done)
        print(f"  {name} fold {f}: {TRIALS} trials ({(time.time() - t0) / 60:.0f} min), best stop error "
              f"{study.best_value:.4f}: {study.best_params}", flush=True)
    return study.best_params


def run(name: str, folds: list, names: list, device: str) -> None:
    """Search in every fold, then the final models of every fold with the best settings, saved as in cv."""
    seeds = (0,) if name == "LightGBM" else SEEDS
    if all((CV_TUNED / f"{name}_seed{s}.json").exists() for s in seeds):
        print(f"{name}: already done")
        return
    best = {}
    data = {}
    for f in range(K):
        data[f] = fold_data(folds, f)
        best[f] = tune_fold(name, f, data[f], device)
    for seed in seeds:
        out = f"{name}_seed{seed}"
        if (CV_TUNED / f"{out}.json").exists():
            continue
        P, Y, ids, fold, scores, minutes = [], [], [], [], [], []
        for f in range(K):
            d, t0 = data[f], time.time()
            if name == "LightGBM":
                p, _ = fit_lightgbm(d, seed, **best[f])
            else:
                net_hp, lr, wd = split_hp(best[f])
                torch.manual_seed(seed)
                net = make_model(name, W, **net_hp)
                net, _, _ = train_model(net, d["Xfit"], d["Yfit"], d["Xstop"], d["Ystop"], device, lr=lr,
                                        weight_decay=wd, seed=seed, verbose=False)
                p = predict(net, d["Xte"], device)
                torch.save(net.state_dict(), CV_TUNED / f"{out}_fold{f}.pt")
            scores.append(r2(d["Yte"], p).tolist())
            minutes.append((time.time() - t0) / 60)
            P.append(p * d["sd"] + d["mu"])
            Y.append(d["Yte_raw"])
            ids += d["ids"]
            fold += [f] * len(p)
            print(f"{out} fold {f}: R2 mean {np.mean(scores[-1]):.3f}, {minutes[-1]:.1f} min", flush=True)
        save_to = CV_TUNED / out
        np.savez(f"{save_to}.npz", P=np.concatenate(P), Y=np.concatenate(Y), ids=np.array(ids), fold=np.array(fold))
        save_to.with_suffix(".json").write_text(json.dumps(
            {"model": name, "seed": seed, "W": W, "names": names, "r2": scores, "minutes": minutes,
             "settings": [best[f] for f in range(K)], "trials": TRIALS}, indent=1))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=list(MODELS) + ["LightGBM"], choices=list(MODELS) + ["LightGBM"])
    args = ap.parse_args()
    CV_TUNED.mkdir(parents=True, exist_ok=True)
    for f in list(CV.glob("linear_window.*")) + list(CV.glob("MiniRocket_seed*.*")):
        if not (CV_TUNED / f.name).exists():
            shutil.copy(f, CV_TUNED / f.name)               # untuned candidates, for the same tables
    device = "cuda" if torch.cuda.is_available() else "cpu"
    rows, names = load_rows()
    folds = kfold_rows(rows, K)                             # the same folds as neural.cv
    print(f"{TRIALS} trials per candidate and fold, on {device}")
    for name in args.models:
        run(name, folds, names, device)


if __name__ == "__main__":
    main()
