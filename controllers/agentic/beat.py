"""Online beat prediction for C's music state.

C starts visual changes on the pulse, so it needs the next beat time, using only the
attacks heard so far, as a live system would.

AttackDetector  recovers attack times from the onset envelope. The envelope jumps to 1 at
                an attack and fades linearly to 0 over ONSET_FADE s, so a rise marks a new
                attack and its value dates it: t_attack = t - (1 - onset) * ONSET_FADE.
                Keeps C source agnostic (scenarios, EMOPIA, live audio) without extending
                PerformanceFrame.

BeatTracker     causal adaptation of Dixon & Cambouropoulos (ECAI 2000), which is offline.
                From the attacks of the last WINDOW s:
                1. tempo: inter-onset intervals between all attack pairs (25 ms to 2.5 s)
                   are clustered 25 ms wide. A cluster scores its size plus a bonus from
                   clusters at 2x, 3x, 4x or 1/2, 1/3, 1/4 of its length, since a beat is
                   supported by notes at half or double speed. Period = best cluster in
                   0.3 to 1.0 s (200 to 60 BPM).
                2. phase: every recent attack anchors a candidate grid; the grid with most
                   attacks within +-70 ms (their tolerance) wins. A least-squares line through
                   the matched attacks refines phase and period.
                3. prediction: next beat = first grid point after now; confidence = share of
                   grid points in the window that had an attack.

Like any beat tracker it can lock onto half or double the true metrical level. Harmless
for C: both grids fall on attacks.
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
        """Beat period in s from inter-onset-interval clusters, or 0 if none is plausible.

        Every pair of attacks 25 ms to 2.5 s apart gives an IOI. IOIs are clustered, and each cluster
        inside 0.3 to 1.0 s scores its size plus the RELATION_BONUS weighted sizes of clusters at 2x,
        3x, 4x or 1/2, 1/3, 1/4 of its length, since notes at half or double speed support the same
        beat.

        Args:
            attacks: sorted attack times in s, inside the tracking window.

        Returns:
            Mean IOI of the best scoring cluster, or 0.0.
        """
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
        """Best beat grid for a known period: (anchor, refined period, confidence).

        Every attack is tried as a grid anchor; the grid with most attacks within TOLERANCE of its
        points wins, ties going to the latest anchor. A least-squares line through the matched attacks
        then refines anchor and period (kept only within 10% of the clustered period; with fewer than
        3 matches only the phase shifts). Confidence is the share of grid points that hit an attack,
        counted over confidence_window s when set, so it drops quickly when the music changes.

        Args:
            attacks: sorted attack times in s, inside the window.
            period: period from tempo(), s.
            now: current time; grid points after it are not counted.

        Returns:
            (anchor time or None, period, confidence in [0, 1]).
        """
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
        # least-squares fit of attack = anchor + period * k over the matched attacks, so phase
        # and period follow the player's actual timing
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
        """Beat prediction at `now` from the attacks of the last `window` s.

        NO_BEAT with fewer than MIN_ATTACKS attacks or no plausible period; otherwise the period, the
        first grid point after now and the grid's confidence.
        """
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