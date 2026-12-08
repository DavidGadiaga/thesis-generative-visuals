"""Check the online beat predictor on real EMOPIA piano (step C-1).

    python check_beat.py              # every 10th clean clip (~100 clips), a few seconds

For every clip the frames go through the same chain C will use live:
    onset envelope -> AttackDetector -> BeatTracker -> predicted next beat
Every 0.5 s (from 6 s on, when the tracker has a full window) it predicts the next beat and we
look, AFTERWARDS, whether a real attack falls within +-70 ms of it. Looking at the future is only
for this check; the predictor itself never sees it.

Chance level: the same check for a random time in the same interval (now, now + period]. With
~5 attacks per second some random times hit an attack too, so the predictor is useful only if
its hit rate is clearly above chance.
"""

import random
import statistics
from bisect import bisect_left

from controllers.agentic.beat import TOLERANCE, WINDOW, AttackDetector, BeatTracker
from sources.emopia import EmopiaSource, load_clips

FPS = 30
EVERY = 0.5


def hit(attacks, t):
    i = bisect_left(attacks, t - TOLERANCE)
    return bool(i < len(attacks) and attacks[i] <= t + TOLERANCE)


def main():
    clips = sorted(c.id for c in load_clips().values() if not c.conflict)[::10]
    rng = random.Random(0)
    rows = []                     # (hit, chance_hit, confidence, bpm)
    detect_err = []
    for cid in clips:
        src = EmopiaSource([cid], seed=0)
        det, bt = AttackDetector(), BeatTracker()
        next_check = WINDOW
        for i in range(int(src.duration * FPS) + 1):
            t = i / FPS
            a = det.update(t, src.read(t).onset)
            if a is not None:
                bt.add(a)
                j = bisect_left(src.attacks, a - 0.04)
                detect_err.append(min(abs(x - a) for x in src.attacks[j:j + 2]) if j < len(src.attacks) else 1)
            if t >= next_check:
                next_check += EVERY
                e = bt.estimate(t)
                if not e.known or e.next_beat > src.duration:
                    continue
                rand_t = t + rng.random() * e.period
                rows.append((hit(src.attacks, e.next_beat), hit(src.attacks, rand_t), e.confidence, 60 / e.period))

    print(f"{len(clips)} clips, {len(rows)} predictions")
    print(f"attack detection: {sum(x <= 1 / FPS for x in detect_err) / len(detect_err):.1%} of detected attacks "
          f"within one frame of a real attack")
    print(f"next beat hits a real attack (+-{TOLERANCE * 1000:.0f} ms): {statistics.mean(r[0] for r in rows):.1%}"
          f"   chance: {statistics.mean(r[1] for r in rows):.1%}")
    for lo, hi in ((0, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.01)):
        sub = [r for r in rows if lo <= r[2] < hi]
        if sub:
            print(f"   confidence {lo:.1f}-{min(hi, 1):.1f}: n={len(sub):5d}  hit {statistics.mean(r[0] for r in sub):.1%}"
                  f"  chance {statistics.mean(r[1] for r in sub):.1%}")
    bpm = [r[3] for r in rows]
    print(f"estimated tempo (BPM): median {statistics.median(bpm):.0f}, "
          f"5-95% {statistics.quantiles(bpm, n=20)[0]:.0f}-{statistics.quantiles(bpm, n=20)[18]:.0f}")


if __name__ == "__main__":
    main()