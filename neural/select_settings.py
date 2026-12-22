"""C-neural, step 4: default or tuned settings, per candidate (F68 addendum in notes/thesis_findings.md).

The tuned settings are not automatically the better ones: the search trained on half the fit windows for at
most 60 epochs, which favours settings that learn fast, and the tuned MLP lost to the default one. So every
tuned candidate keeps the settings with the lower error on the stop rows after full training. The test rows
are not looked at here; that is what keeps the choice rule of F68 honest.

Stop error: mean squared error on the normalised qualities of the stop rows of a fold, then the mean over the
5 folds and the seeds. Networks: the fold weights saved by neural.cv and neural.tune predict the stop rows
again (neural.cv.fold_data is deterministic, so they are the same rows they were stopped on). LightGBM keeps
no models, so both settings are refitted with seed 0 in every fold. A tie keeps the default settings.
Known bias, accepted in the addendum: the tuned settings were picked on these same stop rows.

Saved in runs/neural_results/settings_choice.json, read by neural.analysis --chosen.

    python -m neural.select_settings                    # a few minutes, mostly LightGBM
    python -m neural.select_settings --models SSM       # one candidate; the others already saved are kept
    python -m neural.analysis --chosen                  # the choice rule of F68 on the chosen settings
"""

import argparse
import json

import numpy as np
import torch

from neural.classic import fit_lightgbm
from neural.cv import CV, CV_TUNED, K, W, fold_data
from neural.dataset import HERE, kfold_rows, load_rows
from neural.train import MODELS, make_model, predict
from neural.tune import SEEDS, split_hp

CHOICE = HERE / "runs" / "neural_results" / "settings_choice.json"
CANDIDATES = (*MODELS, "LightGBM")                  # MiniRocket and the linear window were not tuned


def mse(P: np.ndarray, Y: np.ndarray) -> float:
    return float(((P - Y) ** 2).mean())


def network_stop_error(name: str, seed: int, f: int, d: dict, folder, settings: dict, device: str) -> float:
    """Stop error of one saved fold model.

    A .pt file holds only the weights, not the shape of the network, so the network is rebuilt first with
    the sizes it was trained with; loading weights into a different shape fails.

    Args:
        folder: CV or CV_TUNED, where <name>_seed<seed>_fold<f>.pt was saved.
        settings: {} for the default run, else the tuned settings of fold f. Learning rate and weight
            decay are dropped: they shaped the training, not the network.
    """
    net_hp = split_hp(settings)[0] if settings else {}
    net = make_model(name, W, **net_hp).to(device)
    path = folder / f"{name}_seed{seed}_fold{f}.pt"
    net.load_state_dict(torch.load(path, map_location=device, weights_only=True))   # tensors only; any device
    P = predict(net, d["Xstop"], device)
    return mse(P, d["Ystop"])


def lightgbm_stop_error(d: dict, settings: dict) -> float:
    """Stop error of LightGBM refitted with seed 0 on fold d; settings {} means LGB_DEFAULT."""
    P, _ = fit_lightgbm(d, 0, predict_on="Xstop", **settings)     # same fit as neural.classic, scored on the stop rows
    return mse(P, d["Ystop"])


def choose(default: float, tuned: float) -> str:
    """'tuned' or 'default' from the two mean stop errors; a tie keeps the default."""
    if tuned < default:                                            # strict: a tie keeps the default
        return "tuned"
    return "default"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=list(CANDIDATES), choices=CANDIDATES)
    args = ap.parse_args()
    device = "cuda" if torch.cuda.is_available() else "cpu"
    rows, _ = load_rows()
    folds = kfold_rows(rows, K)                     # the same folds as neural.cv and neural.tune
    data = [fold_data(folds, f) for f in range(K)]
    result = json.loads(CHOICE.read_text()) if CHOICE.exists() else {}

    print(f"{'stop error':14s}{'default':>9s}{'tuned':>9s}{'tuned lower':>13s}   choice")
    for name in args.models:
        settings = json.loads((CV_TUNED / f"{name}_seed0.json").read_text())["settings"]   # per fold, all seeds
        errors = {"default": [], "tuned": []}     # one value per fold and seed, same order in both
        if name == "LightGBM":
            for f, d in enumerate(data):
                errors["default"].append(lightgbm_stop_error(d, {}))
                errors["tuned"].append(lightgbm_stop_error(d, settings[f]))
        else:
            for seed in SEEDS:
                for f, d in enumerate(data):
                    errors["default"].append(network_stop_error(name, seed, f, d, CV, {}, device))
                    errors["tuned"].append(network_stop_error(name, seed, f, d, CV_TUNED, settings[f], device))
        mean = {k: float(np.mean(v)) for k, v in errors.items()}
        wins = f"{sum(t < o for o, t in zip(errors['default'], errors['tuned']))}/{len(errors['tuned'])}"
        result[name] = {**mean, "choice": choose(mean["default"], mean["tuned"]), "per_fold_and_seed": errors}
        print(f"{name:14s}{mean['default']:9.4f}{mean['tuned']:9.4f}{wins:>13s}"
              f"   {result[name]['choice']}", flush=True)

    CHOICE.write_text(json.dumps(result, indent=1))
    print(f"\nsaved {CHOICE.relative_to(HERE)}; next: python -m neural.analysis --chosen")


if __name__ == "__main__":
    main()
