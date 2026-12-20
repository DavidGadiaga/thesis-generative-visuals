"""EMOPIA as a performance source: real piano MIDI with clip-level quadrant labels.

Same interface as ScenarioSource (read, duration, true_emotion), so controllers cannot tell
a script from EMOPIA. A run plays a playlist of clips on one timeline:

    EmopiaSource(["Q3_abc_1", "Q1_abc_2"])      # one transition, at the end of the first clip

Encoding choices (F39, F40):
  true emotion  quadrant of the clip at t as the point (+-LEVEL, +-LEVEL), LEVEL 0.5 being
                the quadrant centre. Our encoding: EMOPIA gives only the quadrant.
  "Part I"      true emotion sampled at 2 Hz plus seeded Gaussian noise (sd 0.1), as in the
                synthetic scenarios, so results stay comparable until a real estimator exists.
  onset         every attack starts a 1 to 0 pulse over ONSET_FADE s. Notes within
                CHORD_WINDOW s are one attack: pianists spread chord notes by about 30 ms
                (Goebl 2001).
  loudness      MIDI has no audio level, so velocity stands in: mean velocity of the notes
                started in the last LOUDNESS_WINDOW s, scaled so p5 of all notes maps to 0 and
                p95 to 1. Percentiles come from training songs only (official split). An empty
                window gives 0.
  clip length   labelled length from timestamps.json. MIDI files run about 4 s longer
                (release tails); notes starting after the labelled end are dropped.

label.csv is the label of record; timestamps.json is used only for timing. Clips where the
two disagree on the quadrant are flagged conflict=True (F39).
"""

import json
import math
import random
from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from core import PerformanceFrame, PerformanceSource

DEFAULT_ROOT = Path(__file__).resolve().parent.parent / "data" / "EMOPIA_2.2" / "EMOPIA_2.2"
NORM_FILE = Path(__file__).resolve().parent.parent / "runs" / "emopia_norm.json"

LEVEL = 0.5             # |valence| = |arousal| of a quadrant centre
CHORD_WINDOW = 0.03     # s, notes closer than this = one attack
ONSET_FADE = 0.3        # s, same as the scenarios
LOUDNESS_WINDOW = 1.0   # s

SIGNS = {"1": (+1, +1), "2": (-1, +1), "3": (-1, -1), "4": (+1, -1)}   # Russell quadrants


@dataclass(frozen=True)
class Clip:
    id: str
    song: str
    seg: int
    quadrant: str       # "1".."4", from label.csv
    start: float        # s, position in the original YouTube recording
    end: float
    annotator: str
    conflict: bool      # timestamps.json gives a different quadrant

    @property
    def duration(self) -> float:
        return self.end - self.start


def _seconds(hms: str) -> float:
    h, m, s = hms.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def split_id(clip_id: str):
    """'Q1_0vLPYiPN7qY_2' -> ('1', '0vLPYiPN7qY', 2). Song IDs can contain '_'."""
    q, rest = clip_id.split("_", 1)
    song, seg = rest.rsplit("_", 1)
    return q[1], song, int(seg)


@lru_cache(maxsize=None)
def load_clips(root: Path = DEFAULT_ROOT) -> dict:
    """All clips that have a MIDI file, as {id: Clip}."""
    import csv
    with open(root / "label.csv", encoding="utf-8") as f:
        labels = {r["ID"]: r for r in csv.DictReader(f)}
    with open(root / "timestamps.json", encoding="utf-8") as f:
        timestamps = json.load(f)
    clips = {}
    for p in sorted((root / "midis").glob("*.mid"), key=lambda p: p.name.lower()):   # same order on every OS
        if p.stem not in labels:
            continue
        q, song, seg = split_id(p.stem)
        start, end, ts_q = timestamps[song][seg]
        clips[p.stem] = Clip(p.stem, song, seg, q, _seconds(start), _seconds(end),
                             labels[p.stem]["annotator"], ts_q != q)
    return clips


@lru_cache(maxsize=None)
def official_split(root: Path = DEFAULT_ROOT) -> dict:
    """{song: 'train' | 'val' | 'test'}, identical to EMOPIA's scripts/prepare_split.ipynb.

    The notebook draws 8 songs per dominant quadrant for test, then 8 for val, via pandas
    .sample(8, random_state=1), which equals numpy RandomState(1).permutation(n)[:8].
    Reimplemented with numpy so pandas is not a dependency.
    """
    import csv
    import numpy as np
    with open(root / "metadata_by_song.csv", encoding="utf-8") as f:
        rows = [(r["songID"], int(r["DominantQ"])) for r in csv.DictReader(f)]

    def pick(pool):
        chosen = []
        for q in (1, 2, 3, 4):
            group = [s for s, dq in pool if dq == q]
            idx = np.random.RandomState(1).permutation(len(group))[:8]
            chosen += [group[i] for i in idx]
        return chosen

    test = pick(rows)
    rest = [r for r in rows if r[0] not in set(test)]
    val = pick(rest)
    split = {s: "train" for s, _ in rows}
    split.update({s: "val" for s in val})
    split.update({s: "test" for s in test})
    return split


@lru_cache(maxsize=None)
def _midi(root: Path, clip_id: str, duration: float):
    """(note start times, velocities) sorted by time, only notes inside the labelled clip."""
    import pretty_midi
    pm = pretty_midi.PrettyMIDI(str(root / "midis" / f"{clip_id}.mid"))
    notes = sorted((n.start, n.velocity) for inst in pm.instruments for n in inst.notes
                   if n.start < duration)
    return [n[0] for n in notes], [n[1] for n in notes]


def _attacks(note_times):
    """Group notes closer than CHORD_WINDOW into one attack; return attack times."""
    attacks = []
    for t in note_times:
        if not attacks or t - attacks[-1] >= CHORD_WINDOW:
            attacks.append(t)
    return attacks


def velocity_range(root: Path = DEFAULT_ROOT, recompute: bool = False) -> tuple:
    """(p5, p95) of note velocity over the training songs; cached in runs/emopia_norm.json."""
    if NORM_FILE.exists() and not recompute:
        d = json.loads(NORM_FILE.read_text())
        return d["velocity_p5"], d["velocity_p95"]
    import statistics
    split = official_split(root)
    vels = []
    for c in load_clips(root).values():
        if split[c.song] == "train":
            vels += _midi(root, c.id, c.duration)[1]
    q = statistics.quantiles(vels, n=20)
    p5, p95 = q[0], q[18]
    NORM_FILE.parent.mkdir(exist_ok=True)
    NORM_FILE.write_text(json.dumps({"velocity_p5": p5, "velocity_p95": p95,
                                     "notes": len(vels), "split": "train (official EMOPIA)"},
                                    indent=2))
    return p5, p95


def _clip(x: float) -> float:
    return -1.0 if x < -1.0 else 1.0 if x > 1.0 else x


class EmopiaSource(PerformanceSource):

    def __init__(self, playlist, update_hz: float = 2.0, noise: float = 0.1, seed: int = 0,
                 level: float = LEVEL, root: Path = DEFAULT_ROOT):
        all_clips = load_clips(root)
        self.clips = [all_clips[c] for c in playlist]
        self.level = level
        self.update_hz = update_hz
        self.p5, self.p95 = velocity_range(root)

        # clip i starts at offsets[i] on the shared timeline
        self.offsets, t = [], 0.0
        for c in self.clips:
            self.offsets.append(t)
            t += c.duration
        self._duration = t

        self.note_times, self.velocities, self.attacks = [], [], []
        for off, c in zip(self.offsets, self.clips):
            times, vels = _midi(root, c.id, c.duration)
            self.note_times += [off + x for x in times]
            self.velocities += vels
            self.attacks += [off + x for x in _attacks(times)]

        # noise drawn once per update, so the same seed reproduces the run
        rng = random.Random(seed)
        n = int(self._duration * update_hz) + 2
        self._noise = [(rng.gauss(0.0, noise), rng.gauss(0.0, noise)) for _ in range(n)]

    @property
    def duration(self) -> float:
        return self._duration

    @property
    def boundaries(self) -> list:
        """Clip boundaries, where the labelled emotion may change."""
        return self.offsets[1:]

    def clip_at(self, t: float) -> Clip:
        i = max(0, bisect_right(self.offsets, t) - 1)
        return self.clips[i]

    def true_emotion(self, t: float) -> tuple:
        sv, sa = SIGNS[self.clip_at(t).quadrant]
        return sv * self.level, sa * self.level

    def loudness(self, t: float) -> float:
        lo = bisect_left(self.note_times, t - LOUDNESS_WINDOW)
        hi = bisect_right(self.note_times, t)
        if hi <= lo:
            return 0.0
        mean_vel = sum(self.velocities[lo:hi]) / (hi - lo)
        return min(1.0, max(0.0, (mean_vel - self.p5) / (self.p95 - self.p5)))

    def onset(self, t: float) -> float:
        i = bisect_right(self.attacks, t) - 1
        if i < 0:
            return 0.0
        return max(0.0, 1.0 - (t - self.attacks[i]) / ONSET_FADE)

    def read(self, t: float) -> PerformanceFrame:
        n = min(int(math.floor(t * self.update_hz)), len(self._noise) - 1)
        v, a = self.true_emotion(n / self.update_hz)   # sample and hold: value of the last update
        nv, na = self._noise[max(n, 0)]
        return PerformanceFrame(t=t, valence=_clip(v + nv), arousal=_clip(a + na),
                                loudness=self.loudness(t), onset=self.onset(t))


def transition_pairs(root: Path = DEFAULT_ROOT) -> dict:
    """Consecutive clips of the same song whose quadrant changes, without label conflicts.

    {'natural': [(id_a, id_b), ...]   back-to-back (gap <= 1 s; timestamps are whole seconds)
     'same_song': [...]}              with a gap; playing them in a row skips the gap
    """
    by_song = {}
    for c in load_clips(root).values():
        by_song.setdefault(c.song, []).append(c)
    out = {"natural": [], "same_song": []}
    for clips in by_song.values():
        clips.sort(key=lambda c: c.seg)
        for a, b in zip(clips, clips[1:]):
            if b.seg != a.seg + 1 or a.conflict or b.conflict or a.quadrant == b.quadrant:
                continue
            out["natural" if b.start - a.end <= 1.0 else "same_song"].append((a.id, b.id))
    return out
