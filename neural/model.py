"""C-neural, step 4: the networks, a window of past controls -> the nine qualities now.

Input X: batch x W x 5 (the last W instants of the five moving controls, oldest first, as neural.dataset).
Output: batch x 9 (the nine qualities, normalized: mean 0, std 1 on the training rows).

Several networks, so that the thesis can compare them:
    MLP          the window flattened to W x 5 numbers, then fully connected layers. It sees every instant,
                 but nothing tells it that instant 31 comes right after instant 30.
    TemporalCNN  1-D convolutions along time: small filters slide over the window and react to short
                 patterns ("turbulence jumped half a second ago", "speed is rising"). Dilated layers look
                 further back (receptive field 61 instants, more than the 5-s window). The features of the
                 last instant and the average over the window then go to a small fully connected head.
    Recurrent    a GRU or an LSTM: reads the window one instant at a time, oldest first, and carries a state
                 (a vector of numbers) from one instant to the next, as the artwork carries its own state
                 (particles, lag). The state after the last instant goes to the head. Live, the state can be
                 updated one instant at a time, without reading the whole window again.
    Transformer  every instant becomes a vector (a "token"), plus a vector that says its position in the window.
                 Self-attention lets each instant look at every other instant directly and decide, with
                 learned weights, which ones matter ("a jump of turbulence 3 s ago"). Two such layers, then
                 the last instant and the average over the window, as in TemporalCNN.
    SSM          a diagonal state space model (in the family of S4D): every channel goes through a bank of
                 first-order lags, each with its own learned time constant (from 0.1 s to 10 s at the start),
                 the same filter as the Lag CHOP in the artwork. Between two such layers, a non-linearity and
                 a mixing of the channels. The time constants can be read after training.
                 The layer is linear, so it is also a convolution with a kernel (its impulse response) made
                 of decaying exponentials: forward computes it that way, in one go (fast, for training, as S4
                 does); forward_loop computes the same output one instant at a time (the reference, and the
                 natural form for live use). python -m neural.model checks that the two agree.
All are small (tens of thousands of weights): there are many instants but only 93 different training rows.

    python -m neural.model        # a check: output shape and number of weights of every network
"""

import math

import torch
from torch import nn

N_CONTROLS, N_QUALITIES = 5, 9
DT = 0.1                                                         # seconds between two instants (10 per second)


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
        # [A] nn.Conv1d vuole i dati come  batch x canali x tempo,  la finestra arriva come  batch x tempo x canali.
        #     Come la giri?
        #     (a) scambiando gli assi 1 e 2:            x = x.transpose(1, 2)
        #     (b) rileggendo gli stessi numeri in un'altra forma:   x = x.reshape(len(x), N_CONTROLS, -1)
        x = x.transpose(1, 2)
        f = self.conv(x)                                        # batch x channels x W: features over time
        # [B] Come riassumi le features nel tempo prima della testa finale?
        #     (a) le features dell'ultimo istante (adesso) e la media su tutta la finestra, una accanto all'altra:
        #             summary = torch.cat([f[:, :, -1], f.mean(dim=2)], dim=1)
        #     (b) le features del primo istante (il più vecchio), ripetute due volte:
        #             summary = torch.cat([f[:, :, 0], f[:, :, 0]], dim=1)
        summary = torch.cat([f[:, :, -1], f.mean(dim=2)], dim=1)
        # [C] L'ultima uscita: le qualità normalizzate possono essere negative (sotto la media) o positive.
        #     (a) nessuna funzione alla fine:                    return self.head(summary)
        #     (b) una sigmoide, che stringe tutto tra 0 e 1:     return torch.sigmoid(self.head(summary))
        return self.head(summary)


class Recurrent(nn.Module):
    def __init__(self, cell: str = "gru", hidden: int = 64, dropout: float = 0.2):
        super().__init__()
        rnn = {"gru": nn.GRU, "lstm": nn.LSTM}[cell]                # same interface, different cell inside
        # [D] nn.GRU e nn.LSTM, se non si dice nulla, vogliono i dati come  tempo x batch x canali;
        #     la finestra arriva come  batch x tempo x canali. Cosa scrivi?
        #     (a) dirgli che il batch viene prima:      batch_first=True
        #     (b) lasciare il default:                  batch_first=False
        self.rnn = rnn(input_size=N_CONTROLS, hidden_size=hidden, batch_first=True)
        self.head = nn.Sequential(nn.Dropout(dropout), nn.Linear(hidden, N_QUALITIES))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        # [E] La rete restituisce due cose: gli stati dopo ogni istante (batch x W x hidden) e lo stato finale,
        #     che per la LSTM e' una coppia (h, c) e per la GRU un tensore solo. Come la scrivi, uguale per tutte e due?
        #     (a) tieni la prima cosa, butti la seconda:    out, _ = self.rnn(x)
        #     (b) tieni tutto in una variabile:             out = self.rnn(x)
        out, _ = self.rnn(x)
        # [F] Quale stato va alla testa finale?
        #     (a) quello dopo l'ultimo istante (ha letto tutta la finestra):   last = out[:, -1, :]
        #     (b) quello dopo il primo istante (il piu' vecchio):              last = out[:, 0, :]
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
        # [G] L'attenzione, da sola, non sa in che ordine arrivano gli istanti: se li mescoli, ogni istante
        #     guarda gli stessi altri e trova gli stessi pesi. Come entra la posizione?
        #     (a) si somma a ogni istante il vettore della sua posizione:   x = self.embed(x) + self.position
        #     (b) solo i controlli, senza posizione:                         x = self.embed(x)
        x = self.embed(x) + self.position
        h = self.encoder(x)                                         # batch x W x d: every instant, after attention
        # [H] Lo stesso riassunto della TemporalCNN (ultimo istante + media nel tempo). Ma qui h e'  batch x W x d:
        #     il tempo e' l'asse 1, non l'ultimo. Quale riga?
        #     (a) summary = torch.cat([h[:, -1, :], h.mean(dim=1)], dim=1)
        #     (b) summary = torch.cat([h[:, :, -1], h.mean(dim=2)], dim=1)      (copiata dalla TemporalCNN)
        summary = torch.cat([h[:, -1, :], h.mean(dim=1)], dim=1)
        # [I] L'ultima uscita: le qualità normalizzate possono essere negative (sotto la media) o positive.
        #     (a) nessuna funzione alla fine:                    return self.head(summary)
        #     (b) una sigmoide, che stringe tutto tra 0 e 1:     return torch.sigmoid(self.head(summary))   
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
        # [M] La matrice T[t, s] = K[t - s] dice quanto l'ingresso dell'istante s conta nell'uscita dell'istante t.
        #     Un lag sente solo il passato (e il presente). Quali caselle tieni?
        #     (a) solo quelle con s <= t, le altre a zero:   T = K[:, lag.clamp(min=0)] * (lag >= 0)
        #     (b) tutte, con la distanza senza segno:        T = K[:, lag.abs()]
        T = K[:, lag.clamp(min=0)] * (lag >= 0)
        y = torch.einsum("cts,bsc->btc", T, u)                      # for every t: sum over s of T[t, s] * u[s]
        # [N] Manca qualcosa rispetto al ciclo? Li' lo stato partiva gia' assestato sul primo valore (x = B * u0),
        #     e quella partenza svanisce piano (G). E c'e' la strada diretta D, ingresso -> uscita.
        #     (a) return y + G.T[None] * u[:, :1, :] + self.D * u
        #     (b) return y + self.D * u
        return y + G.T[None] * u[:, :1, :] + self.D * u

    def forward_loop(self, u: torch.Tensor) -> torch.Tensor:
        """The reference: the lags updated one instant at a time (the form for live use)."""
        a = torch.exp(-DT / torch.exp(self.log_tau))                # share of each lag that survives one instant (0..1)
        # [J] Da dove parte lo stato dei lag all'inizio della finestra? La finestra e' un pezzo di un video
        #     piu' lungo: prima del suo primo istante i controlli c'erano gia'.
        #     (a) da zero, come se prima non ci fosse stato niente:    x = u.new_zeros(len(u), *a.shape)
        #     (b) come se i controlli fossero rimasti fermi al primo valore della finestra:
        #                                                               x = self.B * u[:, 0, :, None]
        x = self.B * u[:, 0, :, None]
        ys = []
        for t in range(u.shape[1]):
            u_t = u[:, t, :, None]                                  # batch x channels x 1: this instant
            # [K] Il passo del lag (lo stesso del Lag CHOP). a e' la parte dello stato che sopravvive a un istante:
            #     con tau grande, a e' vicino a 1 (lag lento).
            #     (a) x = a * x + (1 - a) * self.B * u_t
            #     (b) x = (1 - a) * x + a * self.B * u_t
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
            # [L] Un blocco: lag -> non linearita' -> mescola i canali. Come si attacca all'ingresso del blocco?
            #     (a) con la scorciatoia, come nel Transformer:  h = norm(h + self.drop(mix(self.act(ssm(h)))))
            #     (b) senza:                                      h = norm(self.drop(mix(self.act(ssm(h)))))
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
        layer.log_tau.add_(0.5 * torch.randn_like(layer.log_tau))   # time constants and direct path not at their start
        layer.D.normal_()
    u = torch.rand(4, W, 8)
    diff = (layer(u) - layer.forward_loop(u)).abs().max().item()
    print(f"SSM layer: convolution vs loop, largest difference {diff:.1e}  ({'same' if diff < 1e-4 else 'DIFFERENT'})")


if __name__ == "__main__":
    main()
