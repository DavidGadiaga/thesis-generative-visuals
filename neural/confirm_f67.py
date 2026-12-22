"""C-neural, step 4: confirmation of the chosen model on F67 (F68 in notes/thesis_findings.md).

F67 is music the model never saw: 8 clips, each rendered with A, B v1, C v1 and C-multi v1 (32 versions,
neural.render_night --f67, measured by neural.measure_dataset --f67). The criteria were written before the
cross-validation was read and are applied here once:
    unit        the clip (8): its four versions share the music, so they are not independent. Error of a
                version as in the cross-validation (mean squared error of each quality divided by the variance
                of that quality in the dataset, then the mean over the nine), averaged over the clip's versions
    PRIMARY     the final model has a lower error than the linear window: the 95% bootstrap interval over the
                8 clips (10,000 resamples, seed 0) of (linear error - model error) lies above 0
    SECONDARY   transfer to new music: the final model's mean R2 on F67 is not lower than its mean R2 on the
                controllers' rows of the cross-validation by more than 0.10
    verdict     CONFIRMED if both hold, PARTLY CONFIRMED if only the primary holds, NOT CONFIRMED otherwise
    critic      the qualities C's critic may use: R2 >= 0.30 both on the controllers' rows and on F67
The final model is the average of the 15 TemporalCNN fold models; the linear window the average of its 5 fold
fits. Neither has seen F67. Also reported, not pre-registered: whether the spread of the 15 members is larger
where the error is larger, which step 5 will rely on.

    python -m neural.confirm_f67
"""

import glob
import json
from pathlib import Path

import numpy as np
import torch

from neural.analysis import BOOT_SEED, bootstrap_mean, load_oof
from neural.baselines import fit_linear, predict_linear, r2
from neural.cv import CV, K, W, fold_data
from neural.dataset import HERE, kfold_rows, load_rows, windows
from neural.final_model import FinalModel

MODEL = "TemporalCNN"
F67 = HERE / "runs" / "neural_f67"
OUT = CV.parent / "confirm_f67.json"
MARGIN_TRANSFER, CRITIC_R2 = 0.10, 0.30


def f67_versions() -> list:
    """The 32 versions as rows: {'id', 'clip', 'controller', 'x': T x 5, 'q': T x 9}."""
    rows = []
    for f in sorted(glob.glob(str(F67 / "*_qualities.npz"))):
        z = np.load(f)
        vid = Path(f).name.replace("_qualities.npz", "")
        rows.append({"id": vid, "clip": vid.split("_")[1], "controller": str(z["controller"]),
                     "x": z["x"][:, :5].astype(np.float32), "q": z["q"].astype(np.float32)})
    return rows


def linear_window() -> list:
    """The 5 fold fits of the linear window, refitted as in neural.cv (deterministic): (weights, mu, sd)."""
    rows, _ = load_rows()
    folds = kfold_rows(rows, K)
    fits = []
    for f in range(K):
        d = fold_data(folds, f)
        X = np.concatenate([d["Xfit"], d["Xstop"]]).reshape(-1, W * 5)
        Y = np.concatenate([d["Yfit"], d["Ystop"]])
        fits.append((fit_linear(X, Y), d["mu"], d["sd"]))
    return fits


def version_error(P: np.ndarray, Y: np.ndarray, scale: np.ndarray) -> float:
    """Error of one version: as in the cross-validation, one number."""
    error = np.mean(np.mean((P - Y) ** 2, axis=0) / scale)
    return float(error)


def verdict(lo: float, transfer_drop: float) -> str:
    """CONFIRMED, PARTLY CONFIRMED or NOT CONFIRMED from the lower limit of the primary interval and the
    drop of mean R2 from the controllers' rows to F67."""
    if lo > 0 and transfer_drop <= MARGIN_TRANSFER:
        return "CONFIRMED"
    if lo > 0:
        return "PARTLY CONFIRMED"
    return "NOT CONFIRMED"


def critic_qualities(names: list, r2_controllers: np.ndarray, r2_f67: np.ndarray) -> list:
    """The names of the qualities C's critic may use."""
    return [n for n, a, b in zip(names, r2_controllers, r2_f67) if a >= CRITIC_R2 and b >= CRITIC_R2]


def main() -> None:
    device = "cuda" if torch.cuda.is_available() else "cpu"
    preds, Ycv, ids, names = load_oof(CV)
    scale = Ycv.var(0)                                      # the dataset's variance, as in neural.analysis
    kind_of = {r["id"]: r["controller"] for r in load_rows()[0]}
    ctrl = np.array([kind_of[i] != "random" for i in ids])
    r2_controllers = r2(Ycv[ctrl], np.mean(preds[MODEL], axis=0)[ctrl])   # seeds averaged, as the final model

    model, fits = FinalModel(MODEL, device), linear_window()
    versions = f67_versions()
    err = {"model": {}, "linear": {}}
    Yall, Pall, Lall, Sall = [], [], [], []
    for v in versions:
        X, Y = windows([v], W)                              # instants with 5 s of past, as in the dataset
        P, spread = model.predict(X)
        L = np.mean([predict_linear(X.reshape(-1, W * 5), w) * sd + mu for w, mu, sd in fits], axis=0)
        err["model"][v["id"]], err["linear"][v["id"]] = version_error(P, Y, scale), version_error(L, Y, scale)
        Yall.append(Y), Pall.append(P), Lall.append(L), Sall.append(spread)
    Y, P, L, S = (np.concatenate(a) for a in (Yall, Pall, Lall, Sall))

    clips = sorted({v["clip"] for v in versions})
    per_clip = {m: np.array([np.mean([e for k, e in err[m].items() if f"_{c}_" in k]) for c in clips])
                for m in err}
    gain = per_clip["linear"] - per_clip["model"]           # one value per clip, > 0: the model is better
    lo, hi = bootstrap_mean(gain, np.random.default_rng(BOOT_SEED))
    r2_f67, r2_lin = r2(Y, P), r2(Y, L)
    drop = r2_controllers.mean() - r2_f67.mean()

    print(f"F67: {len(versions)} versions, {len(clips)} clips, {len(Y)} instants; final {MODEL} ({device})")
    print(f"\nerror per clip (mean of its 4 versions)   " + " ".join(f"{c:>6s}" for c in clips))
    for m in ("model", "linear"):
        print(f"  {m:39s}" + " ".join(f"{e:6.3f}" for e in per_clip[m]))
    print(f"\nPRIMARY   linear - model: mean {gain.mean():.3f}, 95% interval [{lo:.3f}, {hi:.3f}] over the clips; "
          f"model better in {(gain > 0).sum()} of {len(clips)} clips")
    print(f"SECONDARY mean R2: controllers' rows of the CV {r2_controllers.mean():.3f}, F67 {r2_f67.mean():.3f}, "
          f"drop {drop:.3f} (margin {MARGIN_TRANSFER})")
    print(f"VERDICT   {verdict(lo, drop)}")

    print(f"\n{'R2':24s}" + "".join(f"{n[:9]:>10s}" for n in names) + f"{'mean':>8s}")
    for label, r in (("controllers' rows (CV)", r2_controllers), (f"F67, {MODEL}", r2_f67), ("F67, linear", r2_lin)):
        print(f"{label:24s}" + "".join(f"{x:10.2f}" for x in r) + f"{r.mean():8.3f}")
    critic = critic_qualities(names, r2_controllers, r2_f67)
    print(f"\nqualities the critic may use (R2 >= {CRITIC_R2} on both): {', '.join(critic)}")

    by_ctrl = {}
    for v in versions:
        by_ctrl.setdefault(v["controller"], []).append(err["model"][v["id"]])
    print("error by controller (model): " + ", ".join(f"{c} {np.mean(e):.3f}" for c, e in sorted(by_ctrl.items())))
    corr = [np.corrcoef(S[:, q], np.abs(P[:, q] - Y[:, q]))[0, 1] for q in range(len(names))]
    print("not pre-registered, spread vs |error| (correlation per quality): "
          + ", ".join(f"{n} {c:.2f}" for n, c in zip(names, corr)))

    OUT.write_text(json.dumps({
        "model": MODEL, "clips": clips, "per_clip": {m: e.tolist() for m, e in per_clip.items()},
        "primary": [float(gain.mean()), float(lo), float(hi)], "r2_controllers": r2_controllers.tolist(),
        "r2_f67": r2_f67.tolist(), "r2_f67_linear": r2_lin.tolist(), "drop": float(drop),
        "verdict": verdict(lo, drop), "critic": critic, "spread_error_corr": [float(c) for c in corr]}, indent=1))
    print(f"\nsaved {OUT}")


if __name__ == "__main__":
    main()
