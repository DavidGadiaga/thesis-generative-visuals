"""C-neural, step 4: the time constants the SSM learned, against the engine's own lags (section 11.10).

The SSM is the one candidate built like the engine: each layer is a bank of first-order lags (neural/model.py,
DiagonalSSM), the learned counterpart of TouchDesigner's Lag CHOP, and its time constants start spread evenly
on a log scale from 0.1 s to 10 s. After training, the question is where the weight went: how much of each
layer's response passes through lags of which length. The engine itself has turbulence through a Lag of 0.5 s
rising and 1.5 s falling, the palette through the shader at once, and particle inertia of about a second.

Weight of one lag: |C * B|, its gain for a steady input. In the first layer every channel is a mix of the five
controls (the embedding), so the weight a control puts on a lag is |embedding of that control into the
channel| x |C * B|: a rough reading (the mixing and the second layer come after), reported as such. The direct
path (D, no lag) counts as its own band. Averaged over the 15 fold models of the tuned SSM (not the chosen
model: the analysis is about what this architecture learned).

    python -m neural.ssm_lags
"""

import numpy as np
import torch

from neural.final_model import FinalModel

CONTROLS = ("density", "speed", "turbulence", "palette", "deformation")
EDGES = (0.3, 0.7, 2.0, 5.0)                                  # s; the engine's lags are 0.5 s and 1.5 s
BANDS = ("direct", "< 0.3 s", "0.3-0.7", "0.7-2", "2-5", "> 5 s")


def lag_weights(layer) -> tuple:
    """(time constants, weights), channels x states each, of one DiagonalSSM layer."""
    tau = layer.time_constants().numpy()
    # [A] the weight of each lag, |C * B| (channels x states), as a numpy array: layer.C and layer.B are
    #     parameters, so take .detach() before .numpy()
    raise NotImplementedError("[A]")


def shares(tau: np.ndarray, w: np.ndarray, direct: np.ndarray) -> np.ndarray:
    """Share of the total weight in each band: the direct path first, then the lags by time constant."""
    band = np.digitize(tau, EDGES)                            # 0 .. len(EDGES)
    out = np.array([direct.sum()] + [w[band == b].sum() for b in range(len(EDGES) + 1)])
    return out / out.sum()


def weighted_median(tau: np.ndarray, w: np.ndarray) -> float:
    """The time constant below which half of the lags' weight lies."""
    order = np.argsort(tau, axis=None)
    cum = np.cumsum(w.ravel()[order])
    return float(tau.ravel()[order][np.searchsorted(cum, cum[-1] / 2)])


def main() -> None:
    model = FinalModel("SSM", "cpu")
    per_control = {c: [] for c in CONTROLS}
    medians = {c: [] for c in CONTROLS}
    second = []
    for _, net in model.members:
        E = net.embed.weight.abs().detach().numpy()          # channels x 5: how much each control feeds a channel
        first = net.ssms[0]
        tau, w = lag_weights(first)
        D = first.D.abs().detach().numpy()
        for k, control in enumerate(CONTROLS):
            # [B] the weight control k puts on each lag of the first layer: its embedding into the channel,
            #     E[:, k] (one value per channel), times w (channels x states); [:, None] lines the shapes up
            wk = None
            per_control[control].append(shares(tau, wk, E[:, k] * D))
            medians[control].append(weighted_median(tau, wk))
        tau2, w2 = lag_weights(net.ssms[1])
        second.append(shares(tau2, w2, net.ssms[1].D.abs().detach().numpy()))

    tau0 = torch.logspace(-1, 1, 16).numpy()                 # the starting time constants of every channel
    start, start_median = shares(tau0, np.ones(16), np.zeros(1)), weighted_median(tau0, np.ones(16))
    print(f"SSM (tuned), {len(model.members)} fold models; share of the weight by time constant")
    print(f"{'':16s}" + "".join(f"{b:>10s}" for b in BANDS) + f"{'median':>9s}")
    print(f"{'at the start':16s}" + "".join(f"{x:10.2f}" for x in start) + f"{start_median:9.2f}")
    for control in CONTROLS:
        s = np.mean(per_control[control], axis=0)
        print(f"{'1st, ' + control:16s}" + "".join(f"{x:10.2f}" for x in s) + f"{np.median(medians[control]):9.2f}")
    print(f"{'2nd layer':16s}" + "".join(f"{x:10.2f}" for x in np.mean(second, axis=0)))


if __name__ == "__main__":
    main()
