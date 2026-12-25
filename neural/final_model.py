"""C-neural, step 4: the final model, as C will use it (F68 in notes/thesis_findings.md).

The final model of a candidate is the average of the models already trained in the cross-validation: 5 folds
x 3 seeds for a network (from cv or cv_tuned, as neural.select_settings chose), 5 folds for LightGBM. None of
them has seen F67, so the confirmation on F67 is fair, and nothing is retrained. Every fold model predicts in
units normalised with the fit rows of its own fold, so each prediction goes back to original units before the
average. The spread of the members is returned too: it is the uncertainty step 5 needs.

build() gathers once what C needs in runs/neural_results/final/: the normalisation of every fold and, for
LightGBM, its boosters (refitted with seed 0: deterministic, the same models as in the cross-validation).
FinalModel then loads in about a second, without the dataset.

    python -m neural.final_model --build LightGBM SSM TemporalCNN Transformer     # a few minutes, mostly LightGBM
"""

import argparse
import json

import numpy as np
import torch

from neural.classic import fit_lightgbm, summary_features
from neural.cv import CV, CV_TUNED, K, W, fold_data
from neural.dataset import HERE, kfold_rows, load_rows
from neural.select_settings import CANDIDATES, CHOICE
from neural.train import make_model, predict
from neural.tune import SEEDS, split_hp

FINAL = HERE / "runs" / "neural_results" / "final"


def build(names: list) -> None:
    """Write <name>.json (and LightGBM's boosters) in FINAL for every candidate in names."""
    FINAL.mkdir(parents=True, exist_ok=True)
    choice = json.loads(CHOICE.read_text())
    rows, _ = load_rows()
    folds = kfold_rows(rows, K)                             # the same folds as the cross-validation
    data = [fold_data(folds, f) for f in range(K)]
    for name in names:
        tuned = choice[name]["choice"] == "tuned"
        folder = CV_TUNED if tuned else CV
        settings = json.loads((CV_TUNED / f"{name}_seed0.json").read_text())["settings"] if tuned else [{}] * K
        info = {"name": name, "settings": "tuned" if tuned else "default", "W": W,
                "mu": [d["mu"].tolist() for d in data], "sd": [d["sd"].tolist() for d in data], "members": []}
        for f, d in enumerate(data):
            if name == "LightGBM":
                models = []
                fit_lightgbm(d, 0, models=models, **settings[f])
                for q, model in enumerate(models):          # saved with the best iteration only
                    model.booster_.save_model(str(FINAL / f"LightGBM_fold{f}_q{q}.txt"))
                info["members"].append({"fold": f})
            else:
                net_hp = split_hp(settings[f])[0] if tuned else {}
                for seed in SEEDS:
                    info["members"].append({"fold": f, "seed": seed, "hp": net_hp,
                                            "weights": str(folder / f"{name}_seed{seed}_fold{f}.pt")})
        (FINAL / f"{name}.json").write_text(json.dumps(info, indent=1))
        print(f"{name}: {len(info['members'])} members, {info['settings']} settings", flush=True)


class FinalModel:
    """The average of a candidate's fold models, with their spread.

    Args:
        name: a candidate built with build().
        device: "cpu" or "cuda" (LightGBM always runs on the CPU).
        limit: use only the first `limit` members; timing one fold model uses limit=1.
        folds: keep only the members of these folds; neural.interpret scores each fold's members on
            that fold's test rows, which they never saw.
    """

    def __init__(self, name: str, device: str = "cpu", limit: int = None, folds: list = None):
        info = json.loads((FINAL / f"{name}.json").read_text())
        self.name, self.device = name, device
        self.mu, self.sd = np.array(info["mu"], np.float32), np.array(info["sd"], np.float32)   # K x 9 each
        members = [m for m in info["members"] if folds is None or m["fold"] in folds][:limit]
        if name == "LightGBM":
            import lightgbm as lgb
            self.members = [(m["fold"], [lgb.Booster(model_file=str(FINAL / f"LightGBM_fold{m['fold']}_q{q}.txt"))
                                         for q in range(self.mu.shape[1])]) for m in members]
        else:
            self.members = []
            for m in members:
                net = make_model(name, info["W"], **m["hp"]).to(device)
                net.load_state_dict(torch.load(m["weights"], map_location=device, weights_only=True))
                net.eval()
                self.members.append((m["fold"], net))

    def predict(self, X: np.ndarray) -> tuple:
        """Windows N x W x 5 -> (mean N x 9, spread N x 9), both in original units.

        The mean is the prediction; the spread (standard deviation over the members) is high where the
        fold models disagree, which is where the model has seen least data.
        """
        M = self.predict_members(X)
        return M.mean(axis=0), M.std(axis=0)

    def predict_members(self, X: np.ndarray) -> np.ndarray:
        """Windows N x W x 5 -> every member's prediction, members x N x 9, in original units.
        C-neural's critic needs the members one by one: their spread on a difference (plan - hold) is not
        the spread of either prediction."""
        if self.name == "LightGBM":
            F = summary_features(X)                         # computed once, shared by all boosters
            raw = [(f, np.stack([b.predict(F) for b in boosters], axis=1)) for f, boosters in self.members]
        else:
            raw = [(f, predict(net, X, self.device)) for f, net in self.members]
        members = [P * self.sd[f] + self.mu[f] for f, P in raw]     # each fold back to original units first
        return np.stack(members, axis=0)                             # members x N x 9


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", nargs="+", choices=CANDIDATES, required=True)
    args = ap.parse_args()
    build(args.build)


if __name__ == "__main__":
    main()
