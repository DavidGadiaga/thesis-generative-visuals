"""C-neural step 4: training one network on one split of the rows (version 1).

Rows serve three disjoint roles:
    fit     windows the network learns from
    stop    error after every epoch picks when to stop and which weights to keep; drawn from
            the training rows, never from validation
    test    the 22 validation rows of neural.dataset, used once at the end for R2 per quality
Quality normalisation (mean, std) comes from the fit rows only.

Early stopping restores the best weights after PATIENCE epochs without improvement.
Settings (research dossier, sections 7.2 to 7.5): AdamW (lr 1e-3, weight decay 1e-4), cosine
schedule over at most 100 epochs, batch 512, patience 10, gradient clipping at norm 1.0.
Results go to runs/neural_results/.

    python -m neural.train --model TemporalCNN        # also MLP, GRU, LSTM, Transformer, SSM
    python -m neural.train --model GRU --lr 1e-4 --seed 1
"""

import argparse
import copy
import json
import time

import numpy as np
import torch
from torch import nn

from neural import model as M
from neural.baselines import fit_linear, predict_linear, r2
from neural.dataset import HERE, load_rows, norm_stats, split_rows, windows

RESULTS = HERE / "runs" / "neural_results"
STOP_SHARE, STOP_SEED = 0.15, 5                 # share of the training rows used to decide when to stop
BATCH, MAX_EPOCHS, PATIENCE, CLIP = 512, 100, 10, 1.0
MODELS = ("MLP", "TemporalCNN", "GRU", "LSTM", "Transformer", "SSM")


def make_model(name: str, W: int, **hp) -> nn.Module:
    """A new network with random weights, from its name; hp: its sizes and dropout (the defaults if empty)."""
    makers = {"MLP": lambda: M.MLP(W, **hp), "TemporalCNN": lambda: M.TemporalCNN(**hp),
              "GRU": lambda: M.Recurrent("gru", **hp), "LSTM": lambda: M.Recurrent("lstm", **hp),
              "Transformer": lambda: M.Transformer(W, **hp), "SSM": lambda: M.SSM(**hp)}
    return makers[name]()


def predict(model: nn.Module, X: np.ndarray, device: str, batch: int = 4096) -> np.ndarray:
    """Predictions for all windows X in batches, in eval mode."""
    model.eval()
    out = []
    with torch.no_grad():                                   # no gradients needed: faster, less memory
        for i in range(0, len(X), batch):
            out.append(model(torch.from_numpy(X[i:i + batch]).to(device)).cpu().numpy())
    return np.concatenate(out)


def train_model(model: nn.Module, Xfit, Yfit, Xstop, Ystop, device: str, lr: float = 1e-3,
                weight_decay: float = 1e-4, seed: int = 0, verbose: bool = True,
                max_epochs: int = MAX_EPOCHS, report=None) -> tuple:
    """Train one network with early stopping on separate rows.

    Each epoch shuffles the fit windows (all kept on the device), runs AdamW on the MSE in batches
    of BATCH with gradients clipped at CLIP, and steps a cosine schedule from lr to 0 over
    max_epochs. The stop error after each epoch decides when to stop (PATIENCE epochs without
    improvement) and which weights to keep.

    Args:
        Xfit, Yfit: fit windows N x W x 5 and normalised targets N x 9, float32.
        Xstop, Ystop: stop windows and targets, never trained on.
        seed: fixes dropout masks and batch order; initial weights come from the caller.
        max_epochs: also the length of the cosine schedule, so a shorter run decays faster.
        report: optional report(epoch, fit_loss, stop_loss) after every epoch; tuning uses it to
            prune hopeless trials by raising.

    Returns:
        (model with the best stop-error weights, per-epoch history dicts, best epoch index).
    """
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    model.to(device)
    Xf = torch.from_numpy(Xfit).to(device)                  # all fit windows on the GPU at once (about 80 MB)
    Yf = torch.from_numpy(Yfit).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=weight_decay)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=max_epochs)   # lr: from lr to 0 in max_epochs
    loss_fn = nn.MSELoss()
    best = {"loss": float("inf"), "epoch": -1, "state": None}
    history = []

    for epoch in range(max_epochs):
        t0 = time.time()
        model.train()
        order = torch.from_numpy(rng.permutation(len(Xf))).to(device)
        fit_loss, clipped = 0.0, 0
        for i in range(0, len(order), BATCH):
            idx = order[i:i + BATCH]
            loss = loss_fn(model(Xf[idx]), Yf[idx])
            opt.zero_grad()
            loss.backward()
            norm = nn.utils.clip_grad_norm_(model.parameters(), CLIP)
            opt.step()
            fit_loss += loss.item() * len(idx)
            clipped += int(norm > CLIP)
        sched.step()

        stop_loss = float(((predict(model, Xstop, device) - Ystop) ** 2).mean())
        improved = stop_loss < best["loss"]
        if improved:
            best = {"loss": stop_loss, "epoch": epoch, "state": copy.deepcopy(model.state_dict())}
        history.append({"epoch": epoch, "fit": fit_loss / len(Xf), "stop": stop_loss,
                        "lr": opt.param_groups[0]["lr"], "clipped": clipped, "seconds": time.time() - t0})
        h = history[-1]
        if verbose:
            print(f"epoch {epoch:3d}  fit {h['fit']:.4f}  stop {stop_loss:.4f}  lr {h['lr']:.5f}  "
                  f"clipped {clipped:3d}  {h['seconds']:5.1f} s {'*' if improved else ''}", flush=True)
        if report is not None:
            report(epoch, h["fit"], stop_loss)
        if epoch - best["epoch"] >= PATIENCE:
            if verbose:
                print(f"no improvement for {PATIENCE} epochs: stop, best epoch {best['epoch']}")
            break

    model.load_state_dict(best["state"])
    return model, history, best["epoch"]


def main() -> None:
    """Train one network on the v1 split from the command line (--model, --W, --lr, --seed).

    Prints R2 per quality next to the baselines and saves the result and the weights to
    runs/neural_results/v1_*.
    """
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="TemporalCNN", choices=MODELS)
    ap.add_argument("--W", type=int, default=50)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    device = "cuda" if torch.cuda.is_available() else "cpu"

    rows, names = load_rows()
    train, test = split_rows(rows)                          # the usual split: 93 training rows, 22 test rows
    fit, stop = split_rows(train, share=STOP_SHARE, seed=STOP_SEED)
    Xfit, Yfit = windows(fit, args.W)
    Xstop, Ystop = windows(stop, args.W)
    Xte, Yte = windows(test, args.W)
    mu, sd = norm_stats(Yfit)
    Yfit, Ystop, Yte = [((Y - mu) / sd).astype(np.float32) for Y in (Yfit, Ystop, Yte)]
    print(f"{args.model}, W = {args.W}, on {device}: rows fit {len(fit)} / stop {len(stop)} / test {len(test)}, "
          f"windows {len(Xfit)} / {len(Xstop)} / {len(Xte)}")

    torch.manual_seed(args.seed)                            # the same starting weights for the same seed
    net = make_model(args.model, args.W)
    t0 = time.time()
    net, history, best_epoch = train_model(net, Xfit, Yfit, Xstop, Ystop, device, lr=args.lr, seed=args.seed)
    minutes = (time.time() - t0) / 60

    scores = {args.model: r2(Yte, predict(net, Xte, device))}
    flat = lambda X: X.reshape(len(X), -1)                  # the linear baseline, on the same fit rows
    scores["linear window"] = r2(Yte, predict_linear(flat(Xte), fit_linear(flat(Xfit), Yfit)))
    print(f"\n{'R2 (test rows)':16s}" + "".join(f"{n[:9]:>10s}" for n in names) + f"{'mean':>10s}")
    for k, v in scores.items():
        print(f"{k:16s}" + "".join(f"{x:10.2f}" for x in v) + f"{v.mean():10.2f}")
    print(f"\n{minutes:.1f} min, best epoch {best_epoch}")

    RESULTS.mkdir(parents=True, exist_ok=True)
    name = f"v1_{args.model}_W{args.W}_lr{args.lr:g}_seed{args.seed}"
    torch.save(net.state_dict(), RESULTS / f"{name}.pt")
    out = {"model": args.model, "W": args.W, "lr": args.lr, "seed": args.seed, "device": device,
           "weights": sum(p.numel() for p in net.parameters()), "best_epoch": best_epoch, "minutes": minutes,
           "r2": dict(zip(names, map(float, scores[args.model]))),
           "r2_linear_window": dict(zip(names, map(float, scores["linear window"]))),
           "settings": {"batch": BATCH, "max_epochs": MAX_EPOCHS, "patience": PATIENCE, "clip": CLIP,
                        "weight_decay": 1e-4, "stop_share": STOP_SHARE, "stop_seed": STOP_SEED},
           "rows": {"fit": [r["id"] for r in fit], "stop": [r["id"] for r in stop], "test": [r["id"] for r in test]},
           "history": history}
    (RESULTS / f"{name}.json").write_text(json.dumps(out, indent=1))
    print(f"saved {RESULTS / name}.json and .pt")


if __name__ == "__main__":
    main()
