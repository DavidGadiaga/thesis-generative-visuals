"""Explore EMOPIA 2.2 before using it (step 2 of the EMOPIA plan).

Answers, with the standard library only:
  1. Do labels, MIDI files and timestamps agree?
  2. How many clips per quadrant, and how long are they?
  3. How many songs change quadrant, and are those clips back-to-back?
     (= how many REAL emotion transitions EMOPIA gives us)
  4. Is anything unusable (e.g. the tempo column)?

Writes one row per clip to runs/emopia_clips.csv for the next step.

    python -m tools.explore_emopia
"""

import argparse
import csv
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
DEFAULT_ROOT = HERE / "data" / "EMOPIA_2.2" / "EMOPIA_2.2"

# Russell quadrants -> sign of (valence, arousal)
SIGNS = {"1": (+1, +1), "2": (-1, +1), "3": (-1, -1), "4": (+1, -1)}

BACK_TO_BACK = 1.0  # s; timestamps are whole seconds, so a 1 s gap may be rounding


def seconds(hms: str) -> float:
    h, m, s = hms.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def split_id(clip_id: str):
    """'Q1_0vLPYiPN7qY_2' -> ('1', '0vLPYiPN7qY', 2). Song IDs can contain '_'."""
    q, rest = clip_id.split("_", 1)
    song, seg = rest.rsplit("_", 1)
    return q[1], song, int(seg)


def describe(values):
    return (f"n={len(values):4d}  mean={statistics.mean(values):5.1f}  "
            f"median={statistics.median(values):5.1f}  "
            f"min={min(values):5.1f}  max={max(values):6.1f}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    root = ap.parse_args().root

    with open(root / "label.csv", encoding="utf-8") as f:
        labels = {r["ID"]: r for r in csv.DictReader(f)}
    midis = {p.stem for p in (root / "midis").glob("*.mid")}
    with open(root / "timestamps.json", encoding="utf-8") as f:
        timestamps = json.load(f)  # song -> [[start, end, quadrant], ...] in segment order

    # ---- 1. files agree? --------------------------------------------------
    print("1. FILES")
    print(f"   label.csv rows: {len(labels)}   MIDI files: {len(midis)}   "
          f"timestamp entries: {sum(len(v) for v in timestamps.values())} "
          f"({len(timestamps)} songs)")
    no_midi = sorted(set(labels) - midis)
    print(f"   labels without MIDI (removed in 2.2, excluded): {len(no_midi)}")
    print(f"   MIDI without label: {len(midis - set(labels))}")

    # One row per clip: label.csv is the official label (file names, paper, baselines);
    # timestamps.json only gives the timing.
    clips = {}
    conflicts = Counter()
    for clip_id in sorted(midis & set(labels)):
        q, song, seg = split_id(clip_id)
        start, end, ts_q = timestamps[song][seg]
        clips[clip_id] = dict(id=clip_id, song=song, seg=seg, quadrant=q,
                              start=seconds(start), end=seconds(end),
                              annotator=labels[clip_id]["annotator"],
                              conflict=int(ts_q != q))
        clips[clip_id]["duration"] = clips[clip_id]["end"] - clips[clip_id]["start"]
        if ts_q != q:
            conflicts[f"timestamps Q{ts_q} vs label Q{q}"] += 1
    n_conf = sum(conflicts.values())
    print(f"   quadrant in timestamps.json != label.csv: {n_conf} clips "
          f"({100 * n_conf / len(clips):.1f}%) -> flagged, kept out of transitions")
    for k, v in conflicts.most_common():
        print(f"      {k}: {v}")

    usable = [c for c in clips.values() if not c["conflict"]]

    # ---- 2. clips ------------------------------------------------------------
    print("\n2. CLIPS (MIDI present, no label conflict)")
    print(f"   usable clips: {len(usable)}")
    for q in "1234":
        d = [c["duration"] for c in usable if c["quadrant"] == q]
        print(f"   Q{q} duration (s): {describe(d)}")
    print(f"   all duration (s): {describe([c['duration'] for c in usable])}")
    per_annot = Counter(c["annotator"] for c in clips.values())
    print(f"   clips per annotator: {dict(sorted(per_annot.items()))}")

    # ---- 3. songs and transitions -------------------------------------------
    by_song = defaultdict(list)
    for c in clips.values():
        by_song[c["song"]].append(c)
    for v in by_song.values():
        v.sort(key=lambda c: c["seg"])

    annot_per_song = Counter(len({c["annotator"] for c in v}) for v in by_song.values())
    multi_q = [s for s, v in by_song.items() if len({c["quadrant"] for c in v}) > 1]
    playlists = [s for s, v in by_song.items()
                 if len(v) >= 10 or v[-1]["end"] - v[0]["start"] > 600]
    print("\n3. SONGS")
    print(f"   songs: {len(by_song)}   clips per song: "
          f"{dict(sorted(Counter(len(v) for v in by_song.values()).items()))}")
    print(f"   songs with clips from >1 annotator: {annot_per_song.get(2, 0) + annot_per_song.get(3, 0)}")
    print(f"   songs with clips in >1 quadrant: {len(multi_q)}")
    print(f"   possible playlists (>=10 clips or >10 min span): {len(playlists)}")

    pairs = Counter()
    gaps_change = []
    for song, v in by_song.items():
        for a, b in zip(v, v[1:]):
            if b["seg"] != a["seg"] + 1 or a["conflict"] or b["conflict"]:
                continue
            gap = b["start"] - a["end"]
            adjacent = gap <= BACK_TO_BACK
            if a["quadrant"] == b["quadrant"]:
                pairs[("same quadrant", adjacent)] += 1
                continue
            (va, aa), (vb, ab) = SIGNS[a["quadrant"]], SIGNS[b["quadrant"]]
            kind = ("valence+arousal" if va != vb and aa != ab
                    else "valence only" if va != vb else "arousal only")
            pairs[(kind, adjacent)] += 1
            gaps_change.append(gap)
            if song in playlists:
                pairs[("change inside a possible playlist", adjacent)] += 1

    print("\n4. CONSECUTIVE CLIP PAIRS (same song, segment i -> i+1)")
    print(f"   {'':34s}{'back-to-back':>14s}{'with a gap':>12s}")
    for kind in ["same quadrant", "valence only", "arousal only", "valence+arousal",
                 "change inside a possible playlist"]:
        if kind.startswith("change inside"):
            print("   (subset of the three change rows above)")
        print(f"   {kind:34s}{pairs[(kind, True)]:14d}{pairs[(kind, False)]:12d}")
    if gaps_change:
        print(f"   gap at quadrant changes (s): {describe(gaps_change)}")

    # ---- 4. anything unusable? -----------------------------------------------
    with open(root / "key_mode_tempo.csv", encoding="utf-8") as f:
        tempi = [float(r["tempo"]) for r in csv.DictReader(f)]
    print("\n5. TEMPO COLUMN (key_mode_tempo.csv)")
    print(f"   range {min(tempi):.1f}-{max(tempi):.1f} BPM over {len(tempi)} clips")
    if max(tempi) - min(tempi) < 10:
        print("   -> almost constant: it reflects the transcription's default MIDI tempo,"
              " not the music. Not usable; estimate tempo from onsets if needed.")

    out = HERE / "runs" / "emopia_clips.csv"
    out.parent.mkdir(exist_ok=True)
    fields = ["id", "song", "seg", "quadrant", "start", "end", "duration", "annotator", "conflict"]
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for c in sorted(clips.values(), key=lambda c: (c["song"], c["seg"])):
            w.writerow({k: c[k] for k in fields})
    print(f"\nWrote {out.relative_to(HERE)} ({len(clips)} clips)")


if __name__ == "__main__":
    main()
