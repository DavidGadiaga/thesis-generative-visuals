"""C-neural step 4: networks mapping a window of past controls to the nine qualities now.

X: batch x W x 5 (last W instants of the five moving controls, oldest first, as neural.dataset).
Y: batch x 9 (qualities normalised to mean 0, std 1 on the training rows).

Each network is a hypothesis about how the artwork works:
    MLP          flattened window: sees every instant but has no notion of their order.
    TemporalCNN  dilated 1-D convolutions for short patterns ("turbulence jumped 0.5 s ago");
                 receptive field 61 instants, beyond the 5 s window. Head on last instant + window mean.
    Recurrent    GRU or LSTM carrying a state across instants, as the artwork carries particles and
                 lags; live it updates one instant at a time.
    Transformer  per-instant tokens plus learned positions; self-attention lets any instant weigh any
                 other directly. Head as in TemporalCNN.
    SSM          diagonal state space layer (S4D family): per channel a bank of first-order lags with
                 learned time constants (0.1 to 10 s at init), the same filter as the artwork's Lag CHOP,
                 so the constants can be read after training. Linear, hence also a convolution with its
                 impulse response: `forward` uses that form for training speed, `forward_loop` is the
                 recurrence used live and as reference; python -m neural.model checks they agree.
All are small (tens of thousands of weights): many instants but only about 90 training rows.

    python -m neural.model        # shapes and weight counts of every network
"""

import math

import torch
from torch import nn

N_CONTROLS, N_QUALITIES = 5, 9
DT = 0.1                                                         # s between instants (10 Hz)


class MLP(nn.Module):
    def __init__(self, W: int, hidden: int = 128, dropout: float = 0.2):
        super().__init__()
        self.net = nn.Sequential(
            nn.Flatten(),                                       # batch x W x 5 -> batch x (W*5)
            nn.Linear(W * N_CONTROLS, hidden), nn.ReLU(), nn.Dropout(dropout),
            nn.Linear(hidden, hidden), nn.ReLU(), nn.Dropout(dropout),
            nn.Linear(hidden, N_QUALITIES),                     # no activation: the targets can be negative
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


class TemporalCNN(nn.Module):
    def __init__(self, channels: int = 32, hidden: int = 64, dropout: float = 0.2):
        super().__init__()
        layers, c_in = [], N_CONTROLS
        for dilation in (1, 2, 4, 8):                           # each layer looks twice as far back
            layers += [nn.Conv1d(c_in, channels, kernel_size=5, dilation=dilation, padding=2 * dilation),
                       nn.ReLU()]
            c_in = channels
        self.conv = nn.Sequential(*layers)
        self.head = nn.Sequential(nn.Linear(2 * channels, hidden), nn.ReLU(), nn.Dropout(dropout),
                                  nn.Linear(hidden, N_QUALITIES))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = x.transpose(1, 2)
        f = self.conv(x)                                        # batch x channels x W: features over time
        summary = torch.cat([f[:, :, -1], f.mean(dim=2)], dim=1)
        return self.head(summary)


class Recurrent(nn.Module):
    def __init__(self, cell: str = "gru", hidden: int = 64, dropout: float = 0.2):
        super().__init__()
        rnn = {"gru": nn.GRU, "lstm": nn.LSTM}[cell]                # same interface, different cell inside
        self.rnn = rnn(input_size=N_CONTROLS, hidden_size=hidden, batch_first=True)
        self.head = nn.Sequential(nn.Dropout(dropout), nn.Linear(hidden, N_QUALITIES))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        out, _ = self.rnn(x)
        last = out[:, -1, :]
        return self.head(last)


class Transformer(nn.Module):
    def __init__(self, W: int, d: int = 32, heads: int = 4, layers: int = 2, dropout: float = 0.1):
        super().__init__()
        self.embed = nn.Linear(N_CONTROLS, d)                       # 5 controls -> d numbers, for every instant
        self.position = nn.Parameter(0.02 * torch.randn(1, W, d))   # one learned vector per position in the window
        layer = nn.TransformerEncoderLayer(d_model=d, nhead=heads, dim_feedforward=2 * d,
                                           dropout=dropout, batch_first=True)
        self.encoder = nn.TransformerEncoder(layer, num_layers=layers, enable_nested_tensor=False)
        self.head = nn.Sequential(nn.Linear(2 * d, d), nn.ReLU(), nn.Dropout(dropout),
                                  nn.Linear(d, N_QUALITIES))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = self.embed(x) + self.position
        h = self.encoder(x)                                         # batch x W x d: every instant, after attention
        summary = torch.cat([h[:, -1, :], h.mean(dim=1)], dim=1)
        return self.head(summary)


class DiagonalSSM(nn.Module):
    """One layer: for each channel, `states` lags in parallel. Input and output: batch x W x channels."""

    def __init__(self, channels: int, states: int = 16):
        super().__init__()
        tau = torch.logspace(-1, 1, states).repeat(channels, 1)     # channels x states: 0.1 s ... 10 s
        self.log_tau = nn.Parameter(torch.log(tau))                 # learned as a log, so tau stays > 0
        self.B = nn.Parameter(torch.randn(channels, states) / math.sqrt(states))   # how much input enters each lag
        self.C = nn.Parameter(torch.randn(channels, states) / math.sqrt(states))   # how much each lag counts in the output
        self.D = nn.Parameter(torch.zeros(channels))                # a direct path, input -> output

    def time_constants(self) -> torch.Tensor:
        return torch.exp(self.log_tau).detach()                     # channels x states, in seconds

    def forward(self, u: torch.Tensor) -> torch.Tensor:
        """The same output as forward_loop, computed as one convolution over the window: much faster."""
        W = u.shape[1]
        a = torch.exp(-DT / torch.exp(self.log_tau))                            # channels x states
        powers = a[..., None] ** torch.arange(W + 1, device=u.device)           # channels x states x (W+1): a^0 ... a^W
        # the kernel: K[c, l] = how much an input l instants ago still counts in the output now (impulse response)
        K = ((self.C * (1 - a) * self.B)[..., None] * powers[..., :W]).sum(1)   # channels x W
        # the starting state (steady at the first value of the window) fading away, instant after instant
        G = ((self.C * self.B)[..., None] * powers[..., 1:]).sum(1)             # channels x W
        lag = torch.arange(W, device=u.device)[:, None] - torch.arange(W, device=u.device)[None, :]  # W x W: t - s
        T = K[:, lag.clamp(min=0)] * (lag >= 0)
        y = torch.einsum("cts,bsc->btc", T, u)                      # for every t: sum over s of T[t, s] * u[s]
        return y + G.T[None] * u[:, :1, :] + self.D * u

    def forward_loop(self, u: torch.Tensor) -> torch.Tensor:
        """The reference: the lags updated one instant at a time (the form for live use)."""
        a = torch.exp(-DT / torch.exp(self.log_tau))                # share of each lag that survives one instant (0..1)
        x = self.B * u[:, 0, :, None]
        ys = []
        for t in range(u.shape[1]):
            u_t = u[:, t, :, None]                                  # batch x channels x 1: this instant
            x = a * x + (1 - a) * self.B * u_t
            ys.append((self.C * x).sum(dim=-1) + self.D * u[:, t, :])   # batch x channels: read the lags
        return torch.stack(ys, dim=1)                               # batch x W x channels


class SSM(nn.Module):
    def __init__(self, channels: int = 64, states: int = 16, layers: int = 2, dropout: float = 0.1):
        super().__init__()
        self.embed = nn.Linear(N_CONTROLS, channels)                # 5 controls -> channels, for every instant
        self.ssms = nn.ModuleList([DiagonalSSM(channels, states) for _ in range(layers)])
        self.mixes = nn.ModuleList([nn.Linear(channels, channels) for _ in range(layers)])
        self.norms = nn.ModuleList([nn.LayerNorm(channels) for _ in range(layers)])
        self.act, self.drop = nn.GELU(), nn.Dropout(dropout)
        self.head = nn.Sequential(nn.Linear(2 * channels, channels), nn.ReLU(), nn.Dropout(dropout),
                                  nn.Linear(channels, N_QUALITIES))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        h = self.embed(x)                                           # batch x W x channels
        for ssm, mix, norm in zip(self.ssms, self.mixes, self.norms):
            h = norm(h + self.drop(mix(self.act(ssm(h)))))
        summary = torch.cat([h[:, -1, :], h.mean(dim=1)], dim=1)
        return self.head(summary)


def n_weights(model: nn.Module) -> int:
    return sum(p.numel() for p in model.parameters())


def main() -> None:
    W = 50
    x = torch.rand(8, W, N_CONTROLS)                            # 8 fake windows, just to check the shapes
    models = {"MLP": MLP(W), "TemporalCNN": TemporalCNN(),
              "GRU": Recurrent("gru"), "LSTM": Recurrent("lstm"), "Transformer": Transformer(W),
              "SSM": SSM()}
    for name, model in models.items():
        y = model(x)
        print(f"{name:12s} in {tuple(x.shape)} -> out {tuple(y.shape)}   {n_weights(model):,} weights")

    layer = DiagonalSSM(8)                                      # the two forms of the SSM must give the same output
    with torch.no_grad():
        layer.log_tau.add_(0.5 * torch.randn_like(layer.log_tau))   # move off the init so the check is not trivial
        layer.D.normal_()
    u = torch.rand(4, W, 8)
    diff = (layer(u) - layer.forward_loop(u)).abs().max().item()
    print(f"SSM layer: convolution vs loop, largest difference {diff:.1e}  ({'same' if diff < 1e-4 else 'DIFFERENT'})")


if __name__ == "__main__":
    main()
