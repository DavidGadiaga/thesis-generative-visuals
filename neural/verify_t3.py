"""C-neural, step 5: test T3 of F69, the primary hypothesis H12 (held-out songs, run ONCE).

Do C-neural's development moves change the rendered image more than C v1's? 24 held-out steady clips, each
run with C v1 and with C-neural on the same input (neural.render_sets, t3), rendered and measured
(neural.render_night --set t3, neural.measure_dataset --set t3). Fixed in F69:
    for each accepted DEVELOP or CONTRAST move, the measured change over the move, as in T1: the mean of the
    0.5 s before it starts and of the 0.5 s after it ends, their difference for each of the 7 critic
    qualities in units of sigma_q, the largest of the seven; one mean per clip and condition
    H12: C-neural - C v1 > 0, the 95% bootstrap interval over the clips (paired, 10,000 resamples, seed 0)
    above 0
A clip where one of the two conditions has no measurable development move has no pair: it is left out and
counted. Reported next to H12: moves per clip and the share of moves above one sigma_q; offset size and path
come from T2 (evaluation/evaluate_c_neural.py --split heldout).

    python -m neural.verify_t3
"""

import json
from collections import defaultdict

import numpy as np

from controllers.agentic.perceptual import IDX, SIGMA
from evaluation.evaluate_c import boot_ci
from neural.dataset import HERE
from neural.verify_t1 import DEVELOPMENT, move_change

T3 = HERE / "runs" / "neural_t3"
CONDITIONS = ("C v1", "C-neural")


def measured_qualities(row: dict) -> tuple:
    """(qualities, times) of one T3 render: the 7 critic qualities at the instants where all are defined."""
    q = np.load(T3 / f"{row['id']}_qualities.npz")["q"][:, IDX].astype(float)
    t = np.arange(len(q)) / 10.0
    ok = ~np.isnan(q).any(axis=1)
    return q[ok], t[ok]


def development_moves(row: dict) -> list:
    """The accepted DEVELOP and CONTRAST moves of one T3 render that can be measured: 0.5 s of defined qualities
    before the start and after the end (none in the first 5 s, where evolution is not defined yet)."""
    _, t = measured_qualities(row)
    moves_file = T3 / f"{row['id']}_moves.json"
    moves = json.load(open(moves_file)) if moves_file.exists() else []
    return [m for m in moves if m["goal"] in DEVELOPMENT
            and m["start"] - 0.5 >= t[0] and m["start"] + m["duration"] + 0.5 <= t[-1]]


def clip_changes(row: dict, sigma: np.ndarray) -> list:
    """Measured change of every measurable development move of one render, in sigma_q."""
    q, t = measured_qualities(row)
    return [move_change(q, t, m["start"], m["start"] + m["duration"], sigma) for m in development_moves(row)]


def paired_differences(means: dict) -> tuple:
    """C-neural - C v1, one value per clip that has both.

    Args:
        means: clip -> {condition: mean change of its development moves}; a condition with no measurable
            move is missing from the inner dict.

    Returns:
        (list of differences, number of clips left out).
    """
    diffs, missing = [], 0
    for by_condition in means.values():
        if "C-neural" in by_condition and "C v1" in by_condition:
            diffs.append(by_condition["C-neural"] - by_condition["C v1"])
        else:
            missing += 1
    return diffs, missing


def h12(lo: float) -> str:
    """The verdict of H12 from the lower end of the 95% interval."""
    return "SUPPORTED" if lo > 0 else "NOT supported"


def main() -> None:
    sigma = SIGMA["TemporalCNN"]
    plan = json.load(open(HERE / "runs" / "neural_t3_plan.json", encoding="utf-8"))
    changes = defaultdict(dict)                              # clip -> condition -> changes of its moves
    for row in plan:
        changes[row["playlist"][0]][row["controller"]] = clip_changes(row, sigma)
    means = {c: {k: float(np.mean(v)) for k, v in d.items() if v} for c, d in changes.items()}

    print(f"T3: {len(changes)} held-out clips, C v1 and C-neural on the same input")
    for cond in CONDITIONS:
        allv = np.array([x for d in changes.values() for x in d.get(cond, [])])
        if not len(allv):
            print(f"  {cond:9s} no measurable development move")
            continue
        print(f"  {cond:9s} {len(allv):3d} development moves ({len(allv) / len(changes):.1f} per clip), "
              f"measured change mean {allv.mean():.2f} sigma, median {np.median(allv):.2f}, "
              f"above 1 sigma {np.mean(allv >= 1):.0%}")
    diffs, missing = paired_differences(means)
    if len(diffs) < 2:
        print(f"H12 cannot be tested: {len(diffs)} clips with moves in both conditions ({missing} left out)")
        return
    lo, hi = boot_ci(diffs, np.random.default_rng(0))
    print(f"H12 (primary) C-neural - C v1: {np.mean(diffs):+.3f} [{lo:+.3f}, {hi:+.3f}] over {len(diffs)} clips "
          f"({missing} left out); C-neural larger in {np.mean(np.array(diffs) > 0):.0%} -> {h12(lo)}")


if __name__ == "__main__":
    main()
