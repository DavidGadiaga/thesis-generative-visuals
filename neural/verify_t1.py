"""C-neural, step 5: test T1 of F69, the model on the controls C-neural itself chooses (training songs).

A planner picks the plans its model scores best, so it tends to pick the plans where the model errs in its
favour. T1 checks whether that happens, on the 16 training clips run with C-neural and rendered
(neural.render_night --set t1, measured by neural.measure_dataset --set t1). Fixed in F69:
    (a) the final model's per-row error on these renders, as in neural.analysis (mean squared error of each
        quality over the row divided by the dataset's variance, mean over the nine qualities), is not higher
        than on the controllers' rows of the cross-validation, 0.284, by more than 0.05
    (b) over the accepted DEVELOP and CONTRAST moves, the correlation between the predicted and the measured
        change over the move is above 0. Change over a move, fixed before reading any T1 data: the mean of
        the 0.5 s before the move starts and the mean of the 0.5 s after it ends, their difference for each
        of the 7 critic qualities in units of sigma_q, the largest of the seven. The same for the prediction
        (the final model on the controls actually sent) and for the measure (the rendered frames).
If T1 fails, C-neural is not frozen for the held-out run (F69).

    python -m neural.verify_t1
"""

import json

import numpy as np

from controllers.agentic.perceptual import CRITIC_QUALITIES, IDX, SIGMA
from neural.analysis import row_errors
from neural.cv import CV, W
from neural.dataset import HERE, windows
from neural.final_model import FinalModel

T1 = HERE / "runs" / "neural_t1"
REFERENCE, MARGIN = 0.284, 0.05               # F69: controllers' rows of the cross-validation, out of fold
HALF = 5                                      # 0.5 s at 10 instants a second
DEVELOPMENT = ("DEVELOP", "CONTRAST")


def move_change(series: np.ndarray, t: np.ndarray, start: float, end: float, sigma: np.ndarray) -> float:
    """Change over one move, as fixed in F69 T1 (b).

    Args:
        series: instants x 7, the critic qualities (predicted or measured), one row per instant.
        t: (instants,) the time of each row, s from the start of the clip.
        start, end: the move's start and end, s.
        sigma: (7,) the image's own variation of each quality.

    Returns:
        The largest |mean after the end - mean before the start| / sigma over the seven qualities.
    """
    rows_before = series[(t > start - 0.5) & (t <= start)]
    rows_after = series[(t >= end) & (t < end + 0.5)]
    mean_before = rows_before.mean(axis=0)
    mean_after = rows_after.mean(axis=0)
    change = np.abs(mean_after - mean_before) / sigma
    return float(change.max())


def verdict(error: float, corr: float) -> str:
    """PASSES only if both criteria hold; otherwise FAILS, naming the criterion that failed."""
    pass_a = error <= REFERENCE + MARGIN
    pass_b = corr > 0                            # a nan (too few moves) counts as not shown
    if pass_a and pass_b:
        return "PASSES"
    if not pass_a and not pass_b:
        return "FAILS (a) and (b)"
    if not pass_a:
        return "FAILS (a)"
    return "FAILS (b)"


def main() -> None:
    zs = [np.load(CV / f"TemporalCNN_seed{s}.npz") for s in (0, 1, 2)]
    scale = zs[0]["Y"].var(0)                 # the dataset's variance, as in neural.analysis
    model, sigma = FinalModel("TemporalCNN", "cpu"), SIGMA["TemporalCNN"]
    plan = json.load(open(HERE / "runs" / "neural_t1_plan.json", encoding="utf-8"))
    P_all, Y_all, ids, predicted, measured = [], [], [], [], []
    for row in plan:
        z = np.load(T1 / f"{row['id']}_qualities.npz")
        r = {"x": z["x"][:, :5].astype(np.float32), "q": z["q"].astype(np.float32)}
        X, Y = windows([r], W)
        P = model.predict(X)[0]
        P_all.append(P), Y_all.append(Y), ids.extend([row["id"]] * len(Y))
        # the instants that have a prediction: 5 s of past and every quality defined (as neural.dataset)
        t = np.array([k for k in range(len(r["q"])) if k >= W - 1 and not np.isnan(r["q"][k]).any()]) / 10.0
        moves_file = T1 / f"{row['id']}_moves.json"
        for m in json.load(open(moves_file)) if moves_file.exists() else []:
            start, end = m["start"], m["start"] + m["duration"]
            if m["goal"] not in DEVELOPMENT or start - 0.5 < t[0] or end + 0.5 > t[-1]:
                continue                      # a move too close to either end of the clip has no 0.5 s around it
            predicted.append(move_change(P[:, IDX], t, start, end, sigma))
            measured.append(move_change(Y[:, IDX], t, start, end, sigma))
    P, Y, ids = np.concatenate(P_all), np.concatenate(Y_all), np.array(ids)
    rows, E = row_errors(P, Y, ids, scale)
    error = float(E.mean())
    predicted, measured = np.array(predicted), np.array(measured)
    corr = float(np.corrcoef(predicted, measured)[0, 1]) if len(predicted) > 2 else float("nan")

    print(f"T1: {len(rows)} renders of C-neural on training clips, {len(Y)} instants, {len(predicted)} moves")
    print(f"(a) per-row error {error:.3f} (reference {REFERENCE}, limit {REFERENCE + MARGIN:.3f}); "
          f"per quality R2: " + ", ".join(f"{q} {1 - ((P[:, i] - Y[:, i]) ** 2).mean() / Y[:, i].var():.2f}"
                                          for q, i in zip(CRITIC_QUALITIES, IDX)))
    print(f"(b) change over the moves, predicted / measured (in sigma): mean {predicted.mean():.2f} / "
          f"{measured.mean():.2f}; correlation {corr:.2f}")
    print(f"T1 {verdict(error, corr)}")


if __name__ == "__main__":
    main()
