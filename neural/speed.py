"""C-neural, step 4: speed of the final models, step 3 of the choice rule of F68.

C asks the model about every candidate plan, so among the best model and the non-inferior ones the fastest
one goes into C. The measure was fixed before any timing (F68, clarification of step 3): time to predict the
same 1,000 real windows with the final model as C runs it (neural.final_model: the average of all fold
models, back in original units), 3 warm-up calls, median of 20 repetitions; networks on CPU and GPU, LightGBM
on CPU, each candidate on its faster device. One fold model is timed too, for the table. Times within 10% of
the fastest are a tie, which goes to the lower per-row error (the order of CANDIDATES below).

    python -m neural.speed
"""

import time

import numpy as np
import torch

from neural.cv import W
from neural.dataset import load_rows, windows
from neural.final_model import FinalModel

CANDIDATES = ("LightGBM", "SSM", "TemporalCNN", "Transformer")    # best first, then by per-row error
N, WARMUP, REPS, TIE = 1000, 3, 20, 0.10


def median_ms(fn) -> float:
    """Median wall time of fn() in milliseconds, over REPS calls after WARMUP calls.

    The warm-up calls are not timed: the first calls pay one-off costs (memory allocation, CUDA kernels
    compiled and cached) that C pays once at start, not at every decision. GPU work is asynchronous, but
    predict() copies its result back to the CPU, which waits for the GPU, so the timer sees the whole call.
    """
    for _ in range(WARMUP):
        fn()
    times = []
    for _ in range(REPS):
        t0 = time.perf_counter()
        fn()
        times.append(time.perf_counter() - t0)
    return float(np.median(times)) * 1000


def main() -> None:
    rows, _ = load_rows()
    X = windows(rows[:3], W)[0][:N]                        # real windows; their content does not change the cost
    devices = ["cpu"] + (["cuda"] if torch.cuda.is_available() else [])
    print(f"{N} windows, {WARMUP} warm-up calls, median of {REPS}; milliseconds")
    print(f"{'':14s}{'device':>8s}{'one model':>11s}{'final model':>13s}")
    best = {}
    for name in CANDIDATES:
        for device in (["cpu"] if name == "LightGBM" else devices):
            one = median_ms(lambda m=FinalModel(name, device, limit=1): m.predict(X))
            final = median_ms(lambda m=FinalModel(name, device): m.predict(X))
            print(f"{name:14s}{device:>8s}{one:11.1f}{final:13.1f}", flush=True)
            if name not in best or final < best[name][1]:
                best[name] = (device, final)
    fastest = min(t for _, t in best.values())
    winner = next(n for n in CANDIDATES if best[n][1] <= fastest * (1 + TIE))
    print("\nfaster device per candidate: " + ", ".join(f"{n} {d} {t:.1f} ms" for n, (d, t) in best.items()))
    print(f"chosen (fastest; within {TIE:.0%} a tie goes to the lower per-row error): {winner}")


if __name__ == "__main__":
    main()
