"""C-neural, step 3: the plan of the render night (what to render, in which order).

The plan is only a LIST written to runs/neural_plan.json; nothing is rendered here. The render script
reads it row by row, so the plan can be checked before the night and a stopped night resumes from the
first row not done. Two kinds of row:

    {"id": "r001", "kind": "random", "seed": 8000, "seconds": 120}
        a random sequence: neural.random_streams.make_random_stream(seed, seconds)
    {"id": "p001", "kind": "controller", "controller": "C v1", "playlist": ["Q1_...", ...], "seed": 7001,
     "seconds": 88.0}
        a controller playing EMOPIA clips one after the other: stage2.make_stream(playlist, seed, controller)
        (the seed fixes the noise of the simulated emotion estimate)

Budget (one night of about 8 h): half random, half controllers. TouchDesigner computes about 30 of the
60 frames a second of sequence needs, so a render takes about 2 x (seconds + 11 s of reset and settle).

Clips: EMOPIA training songs only, no song of F67 (the final test), 25-45 s, no label conflict; each
clip at most once in the whole plan.

    python -m neural.dataset_plan            # build the plan, print the summary, save it
    python -m neural.dataset_plan --force    # same, overwriting an existing plan
"""

import argparse
import csv
import json
import random
from pathlib import Path

from sources.emopia import load_clips, official_split

HERE = Path(__file__).resolve().parent.parent
PLAN = HERE / "runs" / "neural_plan.json"
F67_PLAN = HERE / "runs" / "f67_plan.csv"
PLAN_SEED = 7000
CONTROLLERS = ("A", "B v1", "C v1", "C-multi v1")
PER_CONTROLLER = 27 * 60          # seconds of playlists for each controller
PLAYLIST_SECONDS = 90.0           # one playlist: about 90 s, 2-3 clips of different emotions
N_RANDOM, RANDOM_SECONDS = 50, 120
OVERHEAD, RENDER_SPEED = 11.0, 2.0   # reset + settle per render; render time / sequence time


# ---------------------------------------------------------------- the clips (written)
def available_clips() -> dict:
    """The four decks: {quadrant: [(clip id, seconds), ...]}, sorted (shuffle them with rng)."""
    clips, songs = load_clips(), official_split()
    with open(F67_PLAN, newline="", encoding="utf-8") as f:
        test_songs = {clips[r["clip"]].song for r in csv.DictReader(f)}
    decks = {q: [] for q in "1234"}
    for c in clips.values():
        if c.conflict or songs.get(c.song) != "train" or c.song in test_songs or not 25 <= c.duration <= 45:
            continue
        decks[c.quadrant].append((c.id, c.duration))
    for q in decks:
        decks[q].sort()
    return decks


# ---------------------------------------------------------------- one playlist 
def make_playlist(rng: random.Random, decks: dict, target: float = PLAYLIST_SECONDS) -> tuple:
    playlist = []                                                # the ids of the chosen clips
    tot = 0.0                                                    # seconds of the playlist
    last = None                                                  # the deck of the last clip
    while tot < target:                                          # until about 90 s
        options = [q for q in decks if q != last and decks[q]]   # another emotion, deck not empty
        if not options:                                          # no deck left: stop
            break
        q = rng.choice(options)                                  # one deck at random
        clip_id, dur = decks[q].pop()                            # the top card, taken out of the deck
        playlist.append(clip_id)
        tot += dur
        last = q
    return playlist, tot


# ---------------------------------------------------------------- the plan 
def make_plan(rng: random.Random, decks: dict) -> list:
    rows = []
    for c in CONTROLLERS:                                        # for each controller
        tot_c = 0.0
        while tot_c < PER_CONTROLLER:                            # until 27 minutes (in seconds)
            playlist, dur = make_playlist(rng, decks)
            if not playlist:                                     # decks empty: no more playlists
                break
            n = len(rows) + 1
            rows.append({"id": f"p{n:03d}", "kind": "controller", "controller": c,
                         "playlist": playlist, "seed": PLAN_SEED + n, "seconds": round(dur, 1)})
            tot_c += dur
    for k in range(N_RANDOM):                                    # the random sequences
        rows.append({"id": f"r{k + 1:03d}", "kind": "random", "seed": PLAN_SEED + 1000 + k,
                     "seconds": RANDOM_SECONDS})
    rng.shuffle(rows)                                            # mixed order: a short night still has all kinds
    return rows


# ---------------------------------------------------------------- checks, summary, save (written)
def summary(rows: list) -> None:
    used = [cid for r in rows if r["kind"] == "controller" for cid in r["playlist"]]
    assert len(used) == len(set(used)), "a clip is used twice"
    for kind in ("random", "controller"):
        rs = [r for r in rows if r["kind"] == kind]
        print(f"  {kind:10s} {len(rs):3d} rows  {sum(r['seconds'] for r in rs) / 60:6.1f} min of sequence")
    for c in CONTROLLERS:
        rs = [r for r in rows if r.get("controller") == c]
        n_clips = sum(len(r["playlist"]) for r in rs)
        print(f"    {c:11s} {len(rs):2d} playlists, {n_clips:3d} clips, {sum(r['seconds'] for r in rs) / 60:5.1f} min")
    hours = sum(RENDER_SPEED * (r["seconds"] + OVERHEAD) for r in rows) / 3600
    print(f"  {len(used)} clips, none twice.  Estimated render time: {hours:.1f} h")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="overwrite an existing plan")
    a = ap.parse_args()
    rng = random.Random(PLAN_SEED)
    decks = available_clips()
    print("decks: " + ", ".join(f"Q{q} {len(v)}" for q, v in decks.items()))
    for q in decks:
        rng.shuffle(decks[q])
    rows = make_plan(rng, decks)
    summary(rows)
    if PLAN.exists() and not a.force:
        print(f"{PLAN} exists: not overwritten (--force to replace it)")
        return
    PLAN.parent.mkdir(exist_ok=True)
    with open(PLAN, "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=1)
    print(f"saved {PLAN}")


if __name__ == "__main__":
    main()
