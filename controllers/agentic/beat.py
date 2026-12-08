"""Online beat prediction: part of C's music state.

C wants to start visual changes ON the music's pulse, so it needs to know when the next beat
will come. It may only use what a live system would have: the note attacks heard so far.

Two pieces:

AttackDetector  recovers attack times from the onset envelope in the PerformanceFrame.
                The envelope jumps up to 1 at an attack and then fades linearly to 0 in
                ONSET_FADE s, so a RISE of the envelope means "a new attack", and its value
                tells exactly when it happened: t_attack = t - (1 - onset) * ONSET_FADE.
                So C works with any source (scenarios, EMOPIA, later live audio) without
                changing the PerformanceFrame.

BeatTracker     causal adaptation of Dixon & Cambouropoulos (ECAI 2000), whose system is
                OFFLINE. Using only the attacks of the last WINDOW s:
                1. TEMPO: inter-onset intervals (IOIs) between all pairs of attacks
                   (25 ms ... 2.5 s apart) are grouped into clusters 25 ms wide. A cluster
                   scores its size, plus a bonus from clusters at 2x, 3x, 4x or 1/2, 1/3, 1/4
                   of its length (a beat is supported by notes at half or double speed).
                   The beat period = best cluster between 0.3 and 1.0 s (200 ... 60 BPM).
                2. PHASE: each recent attack is tried as an anchor of a beat grid with that
                   period; the grid that has the most attacks within +-70 ms of its points
                   wins (70 ms = their tolerance). A straight line through the matched
                   attacks (least squares) then refines both phase and period.
                3. PREDICTION: next beat = first grid point after now.
                   confidence = share of grid points in the window that had an attack.

Known limit: like every beat tracker it can lock on half or double the "true" beat (metrical
level). For C this is harmless: both grids fall on attacks of the music.
"""

import math
from bisect import bisect_left, bisect_right
from dataclasses import dataclass

ONSET_FADE = 0.3          # s, must match the sources' onset envelope
WINDOW = 6.0              # s of past attacks used
MIN_IOI, MAX_IOI = 0.025, 2.5
CLUSTER_WIDTH = 0.025     # s
MIN_PERIOD, MAX_PERIOD = 0.3, 1.0
TOLERANCE = 0.07          # s
MIN_ATTACKS = 4
RELATION_BONUS = {2: 3, 3: 2, 4: 1}   # weight of a related cluster at n x or 1/n x (ENGINEERING)


@dataclass(frozen=True)
class BeatEstimate:
    period: float        # s per beat; 0 = no estimate
    next_beat: float     # time of the next predicted beat; inf = no estimate
    confidence: float    # 0 ... 1

    @property
    def known(self) -> bool:
        return self.period > 0


NO_BEAT = BeatEstimate(0.0, math.inf, 0.0)


class AttackDetector:
    """Onset envelope of consecutive frames -> attack times."""

    def __init__(self, onset_fade: float = ONSET_FADE):
        self.onset_fade = onset_fade
        self.reset()

    def reset(self) -> None:
        self._last = 0.0

    def update(self, t: float, onset: float):
        """Return the attack time if a new attack happened since the last frame, else None."""
        attack = None
        if onset > self._last + 1e-9:               # the envelope only rises at a new attack
            attack = float(t - (1.0 - onset) * self.onset_fade)
        self._last = onset
        return attack



def _clusters(iois):
    """Group sorted IOIs: a value joins the current cluster if within CLUSTER_WIDTH of its mean."""
    clusters = []                                   # [sum, count]
    for x in sorted(iois):
        if clusters and abs(x - clusters[-1][0] / clusters[-1][1]) <= CLUSTER_WIDTH:
            clusters[-1][0] += x
            clusters[-1][1] += 1
        else:
            clusters.append([x, 1])
    merged = []                                     # second pass: merge clusters whose means
    for s, n in clusters:                           # ended up closer than CLUSTER_WIDTH
        if merged and abs(s / n - merged[-1][0] / merged[-1][1]) <= CLUSTER_WIDTH:
            merged[-1][0] += s
            merged[-1][1] += n
        else:
            merged.append([s, n])
    return [(s / n, n) for s, n in merged]          # (mean, size)



class BeatTracker:

    def __init__(self, window: float = WINDOW, confidence_window: float | None = None):
        """window: s of past attacks used. confidence_window: if given, the confidence counts
        only the grid points of the last confidence_window s, so it drops quickly when the
        music changes (an old grid can still fit the older attacks of the window)."""
        self.window = window
        self.confidence_window = confidence_window
        self.reset()

    def reset(self) -> None:
        self.attacks = []

    def add(self, t_attack: float) -> None:
        self.attacks.append(t_attack)
        while self.attacks and self.attacks[0] < t_attack - self.window:
            self.attacks.pop(0)

    def tempo(self, attacks) -> float:
        """Beat period in s from IOI clusters, or 0 if none is plausible."""
        iois = [b - a for i, a in enumerate(attacks) for b in attacks[i + 1:]
                if MIN_IOI <= b - a <= MAX_IOI]
        cl = _clusters(iois)
        best, best_score = 0.0, 0.0
        for mean, size in cl:
            if not MIN_PERIOD <= mean <= MAX_PERIOD:
                continue
            score = size
            for other, osize in cl:
                for n, w in RELATION_BONUS.items():
                    if abs(other - n * mean) <= CLUSTER_WIDTH * n or abs(other * n - mean) <= CLUSTER_WIDTH:
                        score += w * osize
            if score > best_score:
                best, best_score = mean, score
        return best

    def phase(self, attacks, period, now):
        """(anchor, period, confidence) of the best beat grid; the period is refined too."""
        lo = now - self.window
        best = (None, -1, 0)                       # anchor, hits, grid points
        for anchor in attacks:
            k0 = math.ceil((lo - anchor) / period)
            k1 = math.floor((now - anchor) / period)
            hits, n = 0, 0
            for k in range(k0, k1 + 1):
                g = anchor + k * period
                n += 1
                i = bisect_left(attacks, g - TOLERANCE)
                if i < len(attacks) and attacks[i] <= g + TOLERANCE:
                    hits += 1
            if n and (hits > best[1] or (hits == best[1] and anchor > best[0])):
                best = (anchor, hits, n)
        anchor, hits, n = best
        if anchor is None:
            return None, period, 0.0
        # refine: straight-line fit "attack time = anchor + period * k" through the matched attacks
        # (least squares), so both the phase and the period follow the player's actual timing
        ks, ts = [], []
        for k in range(math.ceil((lo - anchor) / period), math.floor((now - anchor) / period) + 1):
            g = anchor + k * period
            i = bisect_left(attacks, g - TOLERANCE)
            j = bisect_right(attacks, g + TOLERANCE)
            if i < j:
                ks.append(k)
                ts.append(min(attacks[i:j], key=lambda x: abs(x - g)))
        if len(ks) >= 3:
            mk, mt = sum(ks) / len(ks), sum(ts) / len(ts)
            var = sum((k - mk) ** 2 for k in ks)
            fitted = sum((k - mk) * (x - mt) for k, x in zip(ks, ts)) / var
            if abs(fitted - period) <= 0.1 * period:          # keep the fit only if plausible
                period = fitted
                anchor = mt - period * mk
        elif ks:
            anchor += sum(x - (anchor + k * period) for k, x in zip(ks, ts)) / len(ks)
        if self.confidence_window is None:
            return anchor, period, hits / n
        # confidence from the recent grid points only
        lo_c = now - self.confidence_window
        rh, rn = 0, 0
        for k in range(math.ceil((lo_c - anchor) / period), math.floor((now - anchor) / period) + 1):
            g = anchor + k * period
            rn += 1
            i = bisect_left(attacks, g - TOLERANCE)
            if i < len(attacks) and attacks[i] <= g + TOLERANCE:
                rh += 1
        return anchor, period, (rh / rn if rn else 0.0)

    def estimate(self, now: float) -> BeatEstimate:
        attacks = [x for x in self.attacks if now - self.window <= x <= now]
        if len(attacks) < MIN_ATTACKS:
            return NO_BEAT
        period = self.tempo(attacks)
        if period <= 0:
            return NO_BEAT
        anchor, period, confidence = self.phase(attacks, period, now)
        if anchor is None:
            return NO_BEAT
        k = math.floor((now - anchor) / period) + 1
        return BeatEstimate(period, anchor + k * period, confidence)