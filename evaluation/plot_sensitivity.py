"""Plots of the one-at-a-time sensitivity analysis of Condition B (S3).

    python -m evaluation.plot_sensitivity                       # newest runs/sensitivity_oat_*.csv
    python -m evaluation.plot_sensitivity runs/sensitivity_oat_20261102_0045.csv

Writes two PNG figures next to the CSV, in runs/figures/:
  <csv name>_grid_main.png   rows = metrics, columns = the 5 main parameters
  <csv name>_grid_other.png  same for the 7 other parameters
  <csv name>_tradeoff.png    false alarms vs small real changes followed, one panel per main parameter
Each panel is one parameter changed, all others at default (dotted line / ringed point = default).

    python -m evaluation.plot_sensitivity runs/sensitivity_grid_20261102_0122.csv
For a GRID csv (S5/S6): prints the Pareto front (fewest false alarms vs most small real changes
followed) with the guard-rail metrics, marks the knee, and writes <csv name>_pareto.png.
Each metric has the same y-range in both grids, so the size of an effect can be compared
across all 12 parameters (a flat line = the parameter barely matters).
Needs matplotlib (pip install matplotlib).
"""

import csv
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")                     # write files, no window
import matplotlib.pyplot as plt

from dataclasses import asdict
from controllers import BConfig

BCONFIG_DEFAULT = asdict(BConfig())

MAIN = ["confirm", "ramp_fit", "min_threshold", "noise_k", "trend_window"]
OTHER = ["exit_factor", "quiet_exit", "noise_floor", "level_window", "settle_window",
         "calm_before_learning", "noise_rate"]

# (label, function of one CSV row); palette/speed or valence/arousal are averaged where meaningful
METRICS = [
    ("delay time t_d (s)\nlower = faster", lambda r: (r["td_palette"] + r["td_speed"]) / 2),
    ("spike leakage\nlower = better", lambda r: (r["spike_palette"] + r["spike_speed"]) / 2),
    ("false alarms / min\nlower = better", lambda r: (r["falsepm_valence"] + r["falsepm_arousal"]) / 2),
    ("time in TRACK (arousal)\nwhile nothing changes", lambda r: r["falsetrack_arousal"]),
    ("small changes followed\nhigher = better", lambda r: (r["smallhit_palette"] + r["smallhit_speed"]) / 2),
    ("hold bias (palette)\nlower = better", lambda r: r["bias_palette"]),
    ("build-up CCC (speed)\nhigher = better", lambda r: r["ccc_speed"]),
]

INK, INK_2, GRID, SURFACE, SERIES = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb", "#2a78d6"
GRID_POINT = "#b9b8b2"            # recessive grey for the non-optimal settings


def load(path):
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            row = {k: (v if k == "parameter" else float(v)) for k, v in r.items()}
            rows.append(row)
    return rows


def style(ax):
    ax.set_facecolor(SURFACE)
    ax.grid(True, color=GRID, linewidth=0.8)
    ax.tick_params(colors=INK_2, labelsize=8)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)


def y_limits(rows):
    """One y-range per metric from all parameters, so both grids use the same scale."""
    limits = []
    for _, f in METRICS:
        vals = [f(r) for r in rows]
        lo, hi = min(vals), max(vals)
        pad = 0.08 * (hi - lo or 1.0)
        limits.append((lo - pad, hi + pad))
    return limits


def grid(rows, params, title, out):
    """One panel per metric (rows) and parameter (columns): the metric against the swept values,
    default dotted, shared y range per metric so parameters compare directly. Saved to `out`.
    """
    limits = y_limits(rows)
    fig, axes = plt.subplots(len(METRICS), len(params), figsize=(2.5 * len(params) + 1.2, 1.55 * len(METRICS)),
                             sharey="row", squeeze=False, facecolor="white")
    for j, p in enumerate(params):
        sub = sorted([r for r in rows if r["parameter"] == p], key=lambda r: r["value"])
        xs = [r["value"] for r in sub]
        default = sub[0]["default"]
        for i, (label, f) in enumerate(METRICS):
            ax = axes[i][j]
            style(ax)
            ys = [f(r) for r in sub]
            ax.plot(xs, ys, color=SERIES, linewidth=2, marker="o", markersize=5, zorder=3)
            ax.axvline(default, color=INK_2, linestyle=":", linewidth=1.2, zorder=2)
            ax.set_ylim(*limits[i])
            if i == 0:
                ax.set_title(p, fontsize=10, color=INK)
            if j == 0:
                ax.set_ylabel(label, fontsize=8, color=INK)
            if i == len(METRICS) - 1:
                ax.set_xlabel(f"{p} (dotted = default {default:g})", fontsize=8, color=INK_2)
    fig.suptitle(title, fontsize=11, color=INK, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    fig.savefig(out, dpi=150)
    plt.close(fig)


def tradeoff(rows, params, title, out):
    """Per parameter, false alarms per minute against small real changes followed, one point per
    value (the default circled), i.e. B's main trade-off. Saved to `out`.
    """
    fig, axes = plt.subplots(1, len(params), figsize=(3.0 * len(params), 3.4), sharex=True, sharey=True,
                             squeeze=False, facecolor="white")
    fx = METRICS[2][1]          # false alarms / min
    fy = METRICS[4][1]          # small changes followed
    for j, p in enumerate(params):
        ax = axes[0][j]
        style(ax)
        sub = sorted([r for r in rows if r["parameter"] == p], key=lambda r: r["value"])
        xs, ys = [fx(r) for r in sub], [fy(r) for r in sub]
        ax.plot(xs, ys, color=SERIES, linewidth=2, marker="o", markersize=5, zorder=3)
        groups = {}                                      # points at the same place share one label
        for r, x, y in zip(sub, xs, ys):
            groups.setdefault((round(x, 6), round(y, 6)), []).append(r)
        for (x, y), rs in groups.items():
            has_default = any(abs(r["value"] - r["default"]) < 1e-9 for r in rs)
            if has_default:
                ax.plot(x, y, marker="o", markersize=11, markerfacecolor="none",
                        markeredgecolor=INK, markeredgewidth=1.5, zorder=4)
            ax.annotate(", ".join(f"{r['value']:g}" for r in rs), (x, y), textcoords="offset points",
                        xytext=(6, 5), fontsize=7, color=INK if has_default else INK_2)
        ax.set_title(p, fontsize=10, color=INK)
        ax.set_xlabel("false alarms / min  (better: left)", fontsize=8, color=INK_2)
        if j == 0:
            ax.set_ylabel("small real changes followed\n(better: up)", fontsize=8, color=INK)
    fig.suptitle(title, fontsize=11, color=INK, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    fig.savefig(out, dpi=150)
    plt.close(fig)


def summary(r):
    """The two objectives and the guard rails of one grid setting."""
    return {"false": (r["falsepm_valence"] + r["falsepm_arousal"]) / 2,
            "small": (r["smallhit_palette"] + r["smallhit_speed"]) / 2,
            "spike": (r["spike_palette"] + r["spike_speed"]) / 2,
            "spikemax": max(r["spikemax_palette"], r["spikemax_speed"]),
            "ccc": min(r["ccc_palette"], r["ccc_speed"]),
            "bias": r["bias_palette"], "track": r["falsetrack_arousal"]}


def pareto_and_knee(points):
    """points: list of (row, summary). Pareto front = settings no other setting beats on both
    fewer false alarms and more small changes followed. Knee = front point farthest from the straight
    line joining the two ends of the front (axes scaled 0-1): where the trade-off bends most."""
    def beaten(a, b):
        return (b["false"] <= a["false"] and b["small"] >= a["small"]
                and (b["false"] < a["false"] or b["small"] > a["small"]))
    front = sorted([p for p in points if not any(beaten(p[1], q[1]) for q in points)],
                   key=lambda p: p[1]["false"])
    xs, ys = [p[1]["false"] for p in front], [p[1]["small"] for p in front]
    sx, sy = (max(xs) - min(xs)) or 1, (max(ys) - min(ys)) or 1
    norm = [((x - min(xs)) / sx, (y - min(ys)) / sy) for x, y in zip(xs, ys)]
    (x0, y0), (x1, y1) = norm[0], norm[-1]
    length = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5 or 1
    dist = [abs((y1 - y0) * x - (x1 - x0) * y + x1 * y0 - y1 * x0) / length for x, y in norm]
    return front, front[dist.index(max(dist))]


def grid_report(rows, path):
    """Report of a grid sweep (S5): print the Pareto front with its knee and the default, and
    plot all settings with the front to figures/<csv name>_pareto.png beside the csv.
    """
    names = [k for k in ("trend_window", "noise_k", "min_threshold", "ramp_fit", "confirm") if k in rows[0]]
    points = [(r, summary(r)) for r in rows]
    front, knee = pareto_and_knee(points)
    default = BCONFIG_DEFAULT
    is_default = lambda r: all(abs(r[n] - default[n]) < 1e-9 for n in names)
    head = "".join(f"{n[:9]:>10s}" for n in names)
    print(f"\nPARETO FRONT of {len(rows)} settings ({path.name}); * = knee")
    print(f"  {head} | {'false/m':>8s}{'small':>7s} | {'spike':>6s}{'spk max':>8s}{'CCC min':>8s}{'bias':>6s}{'TRACK':>7s}")
    shown = front + [p for p in points if is_default(p[0]) and p not in front]
    for r, m in shown:
        tag = "*" if r is knee[0] else ("d" if is_default(r) else " ")
        print(f"{tag} " + "".join(f"{r[n]:10g}" for n in names)
              + f" | {m['false']:8.2f}{m['small']:7.2f} | {m['spike']:6.3f}{m['spikemax']:8.2f}"
              + f"{m['ccc']:8.3f}{m['bias']:6.3f}{m['track']:7.3f}")
    print("d = current default B (not on the front if it is listed after the front)")

    fig, ax = plt.subplots(figsize=(7.5, 5.2), facecolor="white")
    style(ax)
    ax.scatter([m["false"] for _, m in points], [m["small"] for _, m in points], s=28,
               color=GRID_POINT, zorder=2, label="all settings")
    ax.plot([m["false"] for _, m in front], [m["small"] for _, m in front], color=SERIES, linewidth=2,
            marker="o", markersize=6, zorder=3, label="Pareto front")
    labels = {}                                   # coinciding front points share one label
    for r, m in front:
        labels.setdefault((round(m["false"], 6), round(m["small"], 6)), []).append(" ".join(f"{r[n]:g}" for n in names))
    for (x, y), texts in labels.items():
        ax.annotate("\n".join(texts), (x, y), textcoords="offset points", xytext=(6, -10 * len(texts)),
                    fontsize=7, color=INK_2)
    for r, m in points:
        if is_default(r):
            ax.plot(m["false"], m["small"], marker="o", markersize=12, markerfacecolor="none",
                    markeredgecolor=INK, markeredgewidth=1.5, zorder=4)
            ax.annotate("current default", (m["false"], m["small"]), textcoords="offset points",
                        xytext=(8, 6), fontsize=8, color=INK)
    km = knee[1]
    ax.plot(km["false"], km["small"], marker="*", markersize=16, color=INK, zorder=5, linestyle="none")
    ax.annotate("knee", (km["false"], km["small"]), textcoords="offset points", xytext=(8, 6), fontsize=8, color=INK)
    ax.set_xlabel("false alarms / min when nothing changes  (better: left)", fontsize=9, color=INK)
    ax.set_ylabel("small real changes followed  (better: up)", fontsize=9, color=INK)
    ax.set_title(f"Condition B: {len(rows)} combinations of " + ", ".join(names) +
                 "\nlabels = " + " / ".join(names), fontsize=9, color=INK, loc="left")
    ax.legend(fontsize=8, frameon=False, loc="lower right")
    fig.tight_layout()
    out = path.parent / "figures" / f"{path.stem}_pareto.png"
    out.parent.mkdir(exist_ok=True)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    print("Saved", out)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        path = Path(sys.argv[1])
    else:
        path = max(Path("runs").glob("sensitivity_oat_*.csv"), key=lambda q: q.stat().st_mtime)
    rows = load(path)
    if "parameter" not in rows[0]:            # a GRID csv (S5): Pareto front + knee
        grid_report(rows, path)
        sys.exit()
    out_dir = path.parent / "figures"
    out_dir.mkdir(exist_ok=True)
    note = f"one parameter changed at a time, others at default; tuning seeds ({path.name})"
    grid(rows, MAIN, f"Condition B sensitivity: main parameters - {note}", out_dir / f"{path.stem}_grid_main.png")
    grid(rows, OTHER, f"Condition B sensitivity: other parameters - {note}", out_dir / f"{path.stem}_grid_other.png")
    tradeoff(rows, MAIN, "Trade-off: false alarms vs small real changes followed (ringed = default)",
             out_dir / f"{path.stem}_tradeoff.png")
    print("Saved in", out_dir)
