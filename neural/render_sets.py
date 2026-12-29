"""C-neural: the sets of renders beyond the dataset, each a list of plan rows for neural.render_night --set.

    f67   the 32 versions of the blind test F67 (8 clips x A, B v1, C v1, C-multi v1), for the confirmation of F68
    t1    F69 T1: 16 training steady clips (4 per quadrant, seed 69) run with C-neural, to check the model on
          the controls C-neural itself chooses (the check against a planner exploiting the model's errors)
    t3    F69 T3 (primary, held-out): 24 held-out steady clips (6 per quadrant, seed 69), each run with C v1 and
          with C-neural on the same input (same clip, same seed)
    t5    F69 T5 (exploratory, held-out): 8 new held-out steady clips (2 per quadrant, seed 69, songs outside T3
          too), each run with C v1, C-neural, C-neural-LGBM and the fourth condition decided on 15 January

A row: {'id', 'kind': 'controller', 'controller', 'playlist': [clip], 'seed', 'seconds'}. Clips for new sets
are steady, 25-45 s long (as F65 / F67), and from songs used neither in the dataset nor in F67, so that no
music the model was trained on comes back.
"""

import csv
import json
import random

from blind_tests import stage2 as S
from sources.emopia import load_clips, official_split

F67_CSV = S.HERE / "runs" / "f67_plan.csv"
DATASET_PLAN = S.HERE / "runs" / "neural_plan.json"


def f67_rows() -> list:
    """The 32 F67 versions: one per clip and controller, with the clip's seed."""
    rows = []
    with open(F67_CSV, newline="", encoding="utf-8") as fh:
        for g in csv.DictReader(fh):
            for slot in "WXYZ":                       # the four blind positions of the grid
                rows.append({"id": f"f67_{g['gid']}_{slot}", "kind": "controller", "controller": g[slot],
                             "playlist": [g["clip"]], "seed": int(g["seed"]), "seconds": None})
    return rows


def used_songs(clips) -> set:
    """Songs already in the dataset or in F67: new sets avoid them."""
    ids = [c for r in json.load(open(DATASET_PLAN, encoding="utf-8")) for c in r.get("playlist", [])]
    with open(F67_CSV, newline="", encoding="utf-8") as fh:
        ids += [g["clip"] for g in csv.DictReader(fh)]
    return {clips[c].song for c in ids if c in clips}


def pick(split: tuple, per_quadrant: int, seed: int, avoid: set = frozenset()) -> list:
    """per_quadrant steady clips of the split (25-45 s), from new songs, one clip per song, chosen with seed."""
    clips, songs = load_clips(), official_split()
    taken, rng, out = used_songs(clips) | set(avoid), random.Random(seed), []
    for q in "1234":
        pool = sorted(c.id for c in clips.values() if not c.conflict and songs.get(c.song) in split
                      and c.quadrant == q and 25 <= c.duration <= 45 and c.song not in taken)
        rng.shuffle(pool)
        for c in pool:
            if len([x for x in out if clips[x].quadrant == q]) == per_quadrant:
                break
            if clips[c].song not in taken:
                out.append(c)
                taken.add(clips[c].song)
    return out


def t1_rows() -> list:
    return [{"id": f"t1_{c}", "kind": "controller", "controller": "C-neural", "playlist": [c],
             "seed": 6900 + i, "seconds": None} for i, c in enumerate(pick(("train",), 4, 69))]


T3_CONDITIONS = {"Cv1": "C v1", "Cneural": "C-neural"}        # id suffix -> controller


def t3_rows() -> list:
    """Two rows per clip, C v1 and C-neural, sharing the clip's seed so that only the controller differs."""
    clips = pick(("val", "test"), 6, 69)
    return [{"id": f"t3_{c}_{tag}", "kind": "controller", "controller": name, "playlist": [c],
             "seed": 7300 + i, "seconds": None}
            for i, c in enumerate(clips) for tag, name in T3_CONDITIONS.items()]


T5_CONDITIONS = ("C v1", "C-neural", "C-neural-LGBM")
T5_FOURTH = None        # F69: decided on 15 January, C-multi-neural if built, else C-multi v1; its rows come then


def tag(controller: str) -> str:
    """Controller name as it appears in a row id: "C-neural-LGBM" -> "CneuralLGBM"."""
    return controller.replace("-", "").replace(" ", "")


def t5_clips() -> list:
    """The 8 clips of T5: held-out steady clips from songs used neither in the dataset, F67 nor T3."""
    clips = load_clips()
    t3_songs = {clips[r["playlist"][0]].song for r in t3_rows()}
    return pick(("val", "test"), 2, 69, avoid=t3_songs)


def t5_rows() -> list:
    """One row per clip and condition, sharing the clip's seed; the fourth condition only once it is decided."""
    conditions = T5_CONDITIONS + ((T5_FOURTH,) if T5_FOURTH else ())
    return [{"id": f"t5_{c}_{tag(name)}", "kind": "controller", "controller": name, "playlist": [c],
             "seed": 7500 + i, "seconds": None}
            for i, c in enumerate(t5_clips()) for name in conditions]


SETS = {"f67": (f67_rows, 9500), "t1": (t1_rows, 9600), "t3": (t3_rows, 9700), "t5": (t5_rows, 9900)}
