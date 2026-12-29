"""C-neural, step 5: T5 of F69, the blind visual comparison (exploratory, held-out songs).

T3 and T4 judge a move alone; T5 looks at the whole artwork with its music, as F67 did. 8 held-out clips, each
run with C v1, C-neural, C-neural-LGBM and the fourth condition decided on 15 January, side by side in a 2x2 grid
with the piano, ranked on the five F67 criteria. Same grid, questions and summary as F67 (blind_tests/f67.py);
added: the share of grids where C-neural ranks above C v1 on "develop" and on "like".

    python -m neural.render_night --set t5     # the 32 renders (dataset pipeline, frame-exact; TouchDesigner open)
    python -m neural.verify_t5 --grids         # the 8 grid videos from the renders and the piano
    python -m neural.verify_t5 --blind         # phase 1, blind: rank the four quadrants of every grid
    python -m neural.verify_t5 --summary       # after phase 1 only: mean ranks, Friedman tests, C-neural vs C v1
    python -m neural.verify_t5 --reveal        # phase 2, after phase 1: the names are shown, notes as the artist

Which condition sits where changes from grid to grid; the key is runs/t5_plan.csv: do not open it before the end
of phase 1 (--summary reads it).
"""

import argparse
import csv
import glob
import random
from collections import defaultdict
from datetime import datetime

import numpy as np

from blind_tests import stage2 as S
from blind_tests.f67 import CRITERIA, POS, WHERE, ask_rank, chi2_sf_df3, make_grid
from checks.check_visibility_render import player
from neural import render_sets as R

SEED = 69
RENDERS = S.VIDEOS / "neural_t5"                 # neural.render_night --set t5
CONTROLS = S.HERE / "runs" / "neural_t5"         # the controls saved with every render
OUT = S.VIDEOS / "t5"
PLAN = S.HERE / "runs" / "t5_plan.csv"


def conditions() -> tuple:
    if not R.T5_FOURTH:
        raise SystemExit("The fourth condition of T5 is decided on 15 January (neural/render_sets.py, T5_FOURTH)")
    return R.T5_CONDITIONS + (R.T5_FOURTH,)


def plan() -> list:
    """The 8 grids in playing order: gid, clip, and the condition in each position W X Y Z (seed 69)."""
    rng = random.Random(SEED)
    clips = R.t5_clips()
    rng.shuffle(clips)
    grids = []
    for i, clip in enumerate(clips, 1):
        shuffled_list = list(conditions())        # a list: shuffle works in place and returns None
        rng.shuffle(shuffled_list)
        grid = {"gid": f"g{i:02d}", "clip": clip, **dict(zip(POS, shuffled_list))}
        grids.append(grid)
    return grids


def render_of(clip: str, condition: str):
    return RENDERS / f"t5_{clip}_{R.tag(condition)}.mp4"


def seconds_of(clip: str, condition: str) -> float:
    """Length of one render: its saved controls, 30 a second, start where its video starts."""
    return len(np.load(CONTROLS / f"t5_{clip}_{R.tag(condition)}_controls.npz")["t"]) / S.FPS


def grids() -> None:
    """Every missing grid video from the four renders of its clip and the clip's piano; the key is written first."""
    key = plan()
    missing = [render_of(g["clip"], g[p]).name for g in key for p in POS if not render_of(g["clip"], g[p]).exists()]
    if missing:
        raise SystemExit(f"Missing renders {missing[:4]}...: first run  python -m neural.render_night --set t5")
    no_audio = [g["clip"] for g in key if not S.audio_path([g["clip"]]).exists()]
    if no_audio:
        raise SystemExit(f"Missing audio for {no_audio} in data/stage2_audio (blind_tests.render_audio)")
    with open(PLAN, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["gid", "clip", *POS])
        w.writeheader()
        w.writerows(key)
    OUT.mkdir(parents=True, exist_ok=True)
    for g in key:
        out = OUT / f"{g['gid']}.mp4"
        if out.exists():
            continue
        movies = [render_of(g["clip"], g[p]) for p in POS]
        seconds = min(seconds_of(g["clip"], g[p]) for p in POS)
        make_grid(movies, S.audio_path([g["clip"]]), seconds, out)
        print(f"  {g['gid']} ({seconds:.0f} s)", flush=True)
    print(f"\nGrids ready in {OUT}. Key in {PLAN.name}: do not open it before the end of phase 1.")


def answered(kind: str) -> dict:
    out = {}
    for f in sorted(glob.glob(str(S.HERE / "runs" / f"t5_*_{kind}.csv"))):
        for r in csv.DictReader(open(f, newline="", encoding="utf-8")):
            out[r["gid"]] = r
    return out


def blind() -> None:
    """Phase 1, as F67: every unanswered grid, a rank of the four quadrants per criterion (r replays), a note;
    rows flushed to runs/t5_<date>_blind.csv after every grid, so the phase can be split over sessions."""
    key = plan()
    missing = [g["gid"] for g in key if not (OUT / f"{g['gid']}.mp4").exists()]
    if missing:
        raise SystemExit(f"Missing grids {missing}: first run  python -m neural.verify_t5 --grids")
    done = answered("blind")
    todo = [g for g in key if g["gid"] not in done]
    if not todo:
        raise SystemExit("Phase 1 already complete: python -m neural.verify_t5 --summary, then --reveal")
    play = player()
    out = S.HERE / "runs" / f"t5_{datetime.now():%Y%m%d_%H%M%S}_blind.csv"
    print(f"PHASE 1, blind. {len(todo)} grids. {WHERE}.\nWatch the overall behaviour "
          f"(form, colour, motion, how it develops with the music). You can replay as often as you like.")
    input("Press Enter for the first grid... ")
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["time", "gid", *(k for k, _ in CRITERIA), "note"])
        w.writeheader()
        for i, g in enumerate(todo, 1):
            print(f"\nGrid {i}/{len(todo)} ({g['gid']})")
            play(OUT / f"{g['gid']}.mp4")
            row = {"time": datetime.now().isoformat(timespec="seconds"), "gid": g["gid"]}
            for crit, text in CRITERIA:
                a = ask_rank(text)
                while a == "R":
                    play(OUT / f"{g['gid']}.mp4")
                    a = ask_rank(text)
                row[crit] = a
            row["note"] = input("  Note (Enter to skip) > ").strip()
            w.writerow(row)
            f.flush()
    print(f"\nSaved: {out}")


def above(answer: str, grid: dict, first: str, second: str) -> bool:
    """Whether condition `first` is ranked above condition `second` in one answer.

    Args:
        answer: the four positions from best to worst, e.g. "XZWY".
        grid: one row of the key: position -> condition, e.g. {"W": "C v1", "X": "C-neural", ...}.
        first, second: condition names, e.g. "C-neural" and "C v1".
    """
    pos = {cond: p for p, cond in grid.items()}       # condition -> its letter
    return answer.index(pos[first]) < answer.index(pos[second])


def summary() -> None:
    """Per criterion, as F67: Friedman chi2 over the grids (df 3), p, Kendall's W, the mean rank and first places
    of every condition and the mean rank by position (position bias); then the share of grids where C-neural
    ranks above C v1 on every criterion ("develop" and "like" are the ones F69 names); then the notes."""
    key = {r["gid"]: r for r in csv.DictReader(open(PLAN, newline="", encoding="utf-8"))}
    ans, conds = answered("blind"), conditions()
    n, k = len(ans), len(conds)
    print(f"Grids judged: {n} of {len(key)}")
    for crit, _ in CRITERIA:
        ranks, firsts, by_pos = defaultdict(list), defaultdict(int), defaultdict(list)
        for gid, a in ans.items():
            for r, p in enumerate(a[crit], 1):
                ranks[key[gid][p]].append(r)
                by_pos[p].append(r)
            firsts[key[gid][a[crit][0]]] += 1
        sums = {c: sum(ranks[c]) for c in conds}
        chi2 = 12 / (n * k * (k + 1)) * sum(s * s for s in sums.values()) - 3 * n * (k + 1)
        wins = sum(above(a[crit], key[gid], "C-neural", "C v1") for gid, a in ans.items())
        print(f"\n{crit}: Friedman chi2 {chi2:.2f}, p {chi2_sf_df3(chi2):.3f}, W {chi2 / (n * (k - 1)):.2f}; "
              f"C-neural above C v1 in {wins}/{n} grids")
        for c in sorted(conds, key=lambda c: sums[c]):
            print(f"  {c:14s} mean rank {sums[c] / n:.2f}  first {firsts[c]}/{n}")
        print("  position (mean rank): " + ", ".join(f"{p} {sum(by_pos[p]) / n:.2f}" for p in POS))
    notes = [(g, a["note"]) for g, a in sorted(ans.items()) if a.get("note")]
    if notes:
        print("\nNotes (phase 1):")
        for g, t in notes:
            print(f"  {g} ({', '.join(f'{p}={key[g][p]}' for p in POS)}): {t}")
    rev = answered("reveal")
    if rev:
        print("\nArtist's notes (phase 2):")
        for g, a in sorted(rev.items()):
            if a["note"]:
                print(f"  {g}: {a['note']}")


def reveal() -> None:
    key, done = plan(), answered("blind")
    if len(done) < len(key):
        raise SystemExit("Finish phase 1 first (python -m neural.verify_t5 --blind)")
    play = player()
    out = S.HERE / "runs" / f"t5_{datetime.now():%Y%m%d_%H%M%S}_reveal.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["time", "gid", "note"])
        w.writeheader()
        for g in key:
            print(f"\n{g['gid']}: " + ", ".join(f"{p} = {g[p]}" for p in POS)
                  + f"   (blind, preferred: {done[g['gid']]['like']})")
            play(OUT / f"{g['gid']}.mp4")
            w.writerow({"time": datetime.now().isoformat(timespec="seconds"), "gid": g["gid"],
                        "note": input("  Artist's note, now that you know which is which (Enter to skip) > ").strip()})
            f.flush()
    print(f"\nSaved: {out}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    for a in ("grids", "blind", "summary", "reveal"):
        g.add_argument(f"--{a}", action="store_true")
    a = ap.parse_args()
    if a.grids:
        grids()
    elif a.blind:
        blind()
    elif a.summary:
        summary()
    else:
        reveal()


if __name__ == "__main__":
    main()
