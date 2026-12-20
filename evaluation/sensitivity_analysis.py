"""Sensitivity analysis of Condition B (Evaluation v1.1 metrics).

S2, one-at-a-time (OAT) sweep: change ONE BConfig parameter, keep the others at default,
and see how responsiveness, stability, spikes, tracking and false alarms change.
    python -m evaluation.sensitivity_analysis            -> runs/sensitivity_oat_<date>_<time>.csv

S5, interaction (grid) sweep: EVERY combination of the values in GRID (other parameters at
default), with more tuning seeds, to see how the important parameters work TOGETHER.
    python -m evaluation.sensitivity_analysis --grid     -> runs/sensitivity_grid_<date>_<time>.csv

Uses TUNING seeds (100, 101, ...), separate from the TEST seeds 0-9 of compare_conditions.py,
so parameters are not chosen on the same noise they are evaluated on.
"""

import argparse
import csv
import itertools
import time
from dataclasses import fields, replace
from pathlib import Path

from evaluation.compare_conditions import run_condition
from controllers import BConfig, StatefulController

TUNING_SEEDS = 5          # how many noise seeds per setting
FIRST_TUNING_SEED = 100   # tuning seeds 100-104; test seeds stay 0-9

COLUMNS = [("td_palette", "td pal"), ("td_speed", "td spd"),
           ("fluct_palette", "fluct pal"), ("fluct_speed", "fluct spd"),
           ("bias_palette", "bias pal"), ("bias_speed", "bias spd"),
           ("spike_palette", "spike pal"), ("spike_speed", "spike spd"),
           ("ccc_palette", "CCC pal"), ("ccc_speed", "CCC spd"),
           ("smallhit_palette", "small pal"), ("smallhit_speed", "small spd"),
           ("falsepm_valence", "false/m V"), ("falsepm_arousal", "false/m A"),
           ("falsetrack_arousal", "TRACK A")]

# values to try for each of B's 12 parameters (the default is always included)
PARAMETERS = {
    "confirm":              [0.5, 1.0, 1.5, 2.0, 3.0],
    "ramp_fit":             [0.0, 0.5, 1.0, 1.5, 2.5],
    "min_threshold":        [0.10, 0.15, 0.20, 0.30, 0.40],
    "noise_k":              [1.5, 2.0, 2.5, 3.0, 4.0],
    "trend_window":         [2.0, 3.0, 4.0, 6.0, 8.0],
    "level_window":         [0.5, 1.0, 1.5, 2.0],
    "quiet_exit":           [0.5, 1.0, 2.0, 3.0],
    "exit_factor":          [0.25, 0.5, 0.75, 1.0],
    "noise_floor":          [0.02, 0.05, 0.10, 0.15],
    "noise_rate":           [0.003, 0.01, 0.03],
    "settle_window":        [1.0, 2.0, 3.0],
    "calm_before_learning": [1.0, 2.0, 4.0, 6.0],
}
# safety check: every BConfig parameter is swept, and no name is misspelled
assert set(PARAMETERS) == {f.name for f in fields(BConfig)}, "PARAMETERS must list all BConfig fields"

# S5: the parameters that mattered in the OAT sweep, every combination (3 x 2 x 3 x 3 = 54)
GRID = {
    "trend_window":  [4.0, 6.0, 8.0],
    "noise_k":       [2.5, 3.0],
    "min_threshold": [0.15, 0.20, 0.25],
    "ramp_fit":      [0.5, 1.0, 1.5],
}
GRID_SEEDS = 20           # more seeds than the OAT sweep: rare events (false alarms, spikes) need them
assert set(GRID) <= {f.name for f in fields(BConfig)}, "GRID names must be BConfig fields"


def sweep(name, values):
    """Run B with BConfig.<name> set to each value (others at default). Returns one dict per value."""
    default = getattr(BConfig(), name)
    print(f"\n{name}  (default {default})")
    print(f"{'value':>10s}" + "".join(f"{h:>10s}" for _, h in COLUMNS))
    rows = []
    for value in values:
        cfg = replace(BConfig(), **{name: value})
        r = run_condition(lambda: StatefulController(cfg), None, TUNING_SEEDS, FIRST_TUNING_SEED)
        print(f"{value:10g}" + "".join(f"{r[k]:10.3f}" for k, _ in COLUMNS))
        rows.append({"parameter": name, "value": value, "default": default, **r})
    return rows


def grid_sweep():
    """S5: run B for every combination of the GRID values (others at default). One dict per combination."""
    names = list(GRID)
    combos = list(itertools.product(*GRID.values()))   # all combinations, e.g. (4.0, 2.5, 0.15, 0.5), ...
    rows, t0 = [], time.time()
    for n, values in enumerate(combos, 1):
        setting = dict(zip(names, values))              # {"trend_window": 4.0, "noise_k": 2.5, ...}
        cfg = replace(BConfig(), **setting)
        r = run_condition(lambda: StatefulController(cfg), None, GRID_SEEDS, FIRST_TUNING_SEED)
        rows.append({**setting, **r})
        left = (time.time() - t0) / n * (len(combos) - n)
        print(f"{n:3d}/{len(combos)}  " + "  ".join(f"{k}={v:g}" for k, v in setting.items())
              + f"   false/m {(r['falsepm_valence'] + r['falsepm_arousal']) / 2:4.2f}"
              + f"   small {(r['smallhit_palette'] + r['smallhit_speed']) / 2:4.2f}"
              + f"   ~{left / 60:.0f} min left")
    return rows


def save_csv(rows, prefix):
    out = Path("runs") / f"{prefix}_{time.strftime('%Y%m%d_%H%M')}.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--grid", action="store_true", help="S5 interaction sweep instead of the OAT sweep")
    args = ap.parse_args()
    t0 = time.time()
    if args.grid:
        all_rows = grid_sweep()
        out = save_csv(all_rows, "sensitivity_grid")
    else:
        all_rows = []
        for name, values in PARAMETERS.items():
            all_rows += sweep(name, values)
        out = save_csv(all_rows, "sensitivity_oat")
    print(f"\n{len(all_rows)} settings in {time.time() - t0:.0f} s. Saved: {out}")