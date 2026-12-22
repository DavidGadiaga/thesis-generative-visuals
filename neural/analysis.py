"""C-neural, step 4: reading the cross-validation (the out-of-fold predictions saved by neural.cv).

Every row has predictions made by networks that never saw it (one per seed). From them:
    1. error per row: for every row and quality, the mean squared error divided by the variance of that
       quality over all rows (0 perfect, about 1 no better than the average); the seeds are averaged
    2. ranking: the mean of the per-row errors of each network, and its R2 over all instants together
    3. pairwise tests against the best network, row by row (the row is the unit: its instants are not
       independent): Wilcoxon signed-rank test on the paired per-row differences, a 95% bootstrap interval
       over rows for the mean difference, and the share of rows where the best network is better
    4. error by kind of row (random, A, B v1, C v1, C-multi v1)
    5. figures: measured and predicted qualities over the first 120 s of one row of every kind
       (runs/neural_results/figures/)
Why rows and not instants, why paired: see the research dossier, section 4.5.

    python -m neural.analysis                  # tables
    python -m neural.analysis --plots          # and the figures
    python -m neural.analysis --tuned          # the same for the tuned networks (neural.tune)
    python -m neural.analysis --chosen         # per candidate, default or tuned (neural.select_settings): F68
Needs scipy (pip install scipy) for the Wilcoxon test.
"""

import argparse
import json
from collections import defaultdict

import numpy as np

from neural.cv import CV, CV_TUNED
from neural.dataset import HERE, KINDS, load_rows

FIGURES = HERE / "runs" / "neural_results" / "figures"
N_BOOT, BOOT_SEED = 10_000, 0
SPAN = 1200                                                    # instants shown in a figure: the first 120 s of the row


def load_oof(folder=CV) -> tuple:
    """{model: list of P per seed}, Y, ids (row of every instant), names. Same instants in the same order for all."""
    preds, Y, ids, names = defaultdict(list), None, None, None
    for f in sorted(folder.glob("*.npz")):
        z = np.load(f)
        model = f.stem.split("_seed")[0]
        if Y is None:
            Y, ids = z["Y"], z["ids"]
        assert (z["ids"] == ids).all(), f"{f.name}: instants in a different order"
        preds[model].append(z["P"])
    names = json.loads((folder / "linear_window.json").read_text())["names"]
    return dict(preds), Y, ids, names


def load_chosen() -> tuple:
    """load_oof of neural.cv, with every candidate whose tuned settings won on the stop rows taken from
    cv_tuned instead (neural.select_settings). Those are renamed with a trailing * so the tables show it.
    """
    from neural.select_settings import CHOICE
    preds, Y, ids, names = load_oof(CV)
    tuned, _, tuned_ids, _ = load_oof(CV_TUNED)
    assert (tuned_ids == ids).all(), "cv and cv_tuned: instants in a different order"
    for model, c in json.loads(CHOICE.read_text()).items():
        if c["choice"] == "tuned":
            del preds[model]
            preds[model + "*"] = tuned[model]
    return preds, Y, ids, names


def row_errors(P: np.ndarray, Y: np.ndarray, ids: np.ndarray, scale: np.ndarray) -> tuple:
    """(row ids, rows x qualities): mean squared error of each row and quality, divided by scale (per quality)."""
    rows = np.unique(ids)
    E = np.empty((len(rows), Y.shape[1]))
    for i, r in enumerate(rows):
        m = ids == r
        E[i] = ((P[m] - Y[m]) ** 2).mean(0) / scale
    return rows, E


def bootstrap_mean(d: np.ndarray, rng: np.random.Generator) -> tuple:
    """95% interval of the mean of d (one value per row), resampling rows with replacement."""
    means = d[rng.integers(0, len(d), size=(N_BOOT, len(d)))].mean(1)
    return np.percentile(means, 2.5), np.percentile(means, 97.5)


def compare(Ea: np.ndarray, Eb: np.ndarray, rng: np.random.Generator) -> dict:
    """Network a against network b on the same rows: per-row errors (mean over qualities), paired."""
    from scipy.stats import mannwhitneyu, wilcoxon
    a, b = Ea.mean(1), Eb.mean(1)
    d = b - a                                                  # one difference per row
    lo, hi = bootstrap_mean(d, rng)
    p = wilcoxon(a, b).pvalue
    a_better = (d > 0).mean()
    return {"diff": d.mean(), "lo": lo, "hi": hi, "p": p, "a_better": a_better}


def main() -> None:
    """Read the out-of-fold predictions and print the ranking, the paired per-row tests against
    the best model and the error by kind of row; --plots also draws one row of every kind,
    --tuned reads cv_tuned instead of cv, --chosen the settings chosen per candidate.
    """
    ap = argparse.ArgumentParser()
    ap.add_argument("--plots", action="store_true")
    which = ap.add_mutually_exclusive_group()
    which.add_argument("--tuned", action="store_true", help="the results of neural.tune instead of neural.cv")
    which.add_argument("--chosen", action="store_true", help="per candidate, as chosen by neural.select_settings")
    args = ap.parse_args()
    if args.chosen:
        preds, Y, ids, names = load_chosen()
        print("* tuned settings (lower stop error); the others default")
    else:
        preds, Y, ids, names = load_oof(CV_TUNED if args.tuned else CV)
    scale = Y.var(0)                                           # variance of each quality over all rows
    rng = np.random.default_rng(BOOT_SEED)

    errors, r2_all = {}, {}
    for model, Ps in preds.items():
        per_seed = [row_errors(P, Y, ids, scale) for P in Ps]
        rows = per_seed[0][0]
        errors[model] = np.mean([E for _, E in per_seed], axis=0)     # rows x qualities, mean over the seeds
        r2_all[model] = np.mean([1 - ((P - Y) ** 2).mean(0) / scale for P in Ps], axis=0)
    order = sorted(errors, key=lambda m: errors[m].mean())
    best = order[0]
    print(f"{len(rows)} rows, {len(Y)} instants; seeds per network: "
          + ", ".join(f"{m} {len(preds[m])}" for m in order))
    print(f"\n{'R2, all instants':18s}" + "".join(f"{n[:9]:>10s}" for n in names) + f"{'mean':>8s}{'row err':>9s}")
    for m in order:
        print(f"{m:18s}" + "".join(f"{x:10.2f}" for x in r2_all[m]) + f"{r2_all[m].mean():8.3f}"
              + f"{errors[m].mean():9.3f}")

    print(f"\n{best} against each other network, on the {len(rows)} rows (error: mean over the 9 qualities)")
    print(f"{'':18s}{'difference':>11s}{'95% interval':>20s}{'Wilcoxon p':>12s}{'rows better':>13s}")
    for m in order[1:]:
        c = compare(errors[best], errors[m], rng)
        interval = f"[{c['lo']:.3f}, {c['hi']:.3f}]"
        print(f"{m:18s}{c['diff']:11.3f}{interval:>20s}{c['p']:12.2g}{c['a_better']:13.0%}")

    kind_of = {r["id"]: r["controller"] for r in load_rows()[0]}
    kinds = np.array([kind_of[r] for r in rows])
    print(f"\nerror per row by kind (mean over qualities; lower is better)")
    print(f"{'':18s}" + "".join(f"{k:>12s}" for k in KINDS))
    for m in order:
        print(f"{m:18s}" + "".join(f"{errors[m][kinds == k].mean():12.3f}" for k in KINDS))

    if args.plots:
        suffix = "_tuned" if args.tuned else "_chosen" if args.chosen else ""
        plot_rows(preds, Y, ids, names, [best, "linear_window"], kind_of, suffix)


def plot_rows(preds: dict, Y: np.ndarray, ids: np.ndarray, names: list, models: list, kind_of: dict,
              tag: str = "") -> None:
    """Measured and predicted qualities over time, on one row of every kind."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    FIGURES.mkdir(parents=True, exist_ok=True)
    picks = {}
    for r in np.unique(ids):
        picks.setdefault(kind_of[r], r)                        # the first row of every kind
    for kind, r in picks.items():
        m = np.flatnonzero(ids == r)[:SPAN]                    # the first SPAN instants of the row
        t = np.arange(len(m)) / 10                             # seconds (10 instants a second)
        fig, axes = plt.subplots(len(names), 1, figsize=(11, 1.5 * len(names)), sharex=True)
        for q, ax in enumerate(axes):
            ax.plot(t, Y[m, q], color="black", lw=1.2, label="measured")
            for model in models:
                ax.plot(t, np.mean([P[m, q] for P in preds[model]], axis=0), lw=1, label=model)
            ax.set_ylabel(names[q], rotation=0, ha="right", fontsize=8)
            ax.tick_params(labelsize=7)
        axes[0].legend(fontsize=7, loc="upper right", ncol=3)
        axes[-1].set_xlabel("seconds")
        fig.suptitle(f"row {r} ({kind}): measured and predicted (out-of-fold)", fontsize=10)
        fig.tight_layout()
        path = FIGURES / f"row_{r}{tag}.png"
        fig.savefig(path, dpi=120)
        plt.close(fig)
        print(f"saved {path}")


if __name__ == "__main__":
    main()
