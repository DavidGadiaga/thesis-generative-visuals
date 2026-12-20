"""F67: the four controllers side by side on the same music, in a 2x2 grid (engine v2).

    python -m blind_tests.f67 --check      # which grid videos are done / missing
    python -m blind_tests.f67 --render     # 8 clips x 4 versions -> Videos/thesis_stage2/f67/g01-g08.mp4 (resumable)
    python -m blind_tests.f67 --blind      # phase 1, blind: rank the four quadrants of every grid
    python -m blind_tests.f67 --summary    # after phase 1 only: mean ranks, Friedman tests, position check
    python -m blind_tests.f67 --reveal     # phase 2, after phase 1: the names are shown, notes as the artist

Each grid video is one training clip rendered with A, B v1, C v1 and C-multi v1, each cropped to the
square around the sphere, placed in the quadrants W (top left), X (top right), Y (bottom left) and
Z (bottom right), with the same piano, in sync. Which controller is where changes from clip to clip;
the key is runs/f67_plan.csv: do not open it before the end of phase 1 (--summary reads it).
"""

import argparse
import csv
import glob
import math
import random
from collections import defaultdict
from datetime import datetime

from blind_tests import stage2 as S
from checks.check_visibility_render import player
from sources.emopia import load_clips, official_split

SEED = 67
CONDS = ("A", "B v1", "C v1", "C-multi v1")
POS = "WXYZ"
WHERE = "W top left, X top right, Y bottom left, Z bottom right"
LOOK_CLIPS = ("Q1_e8NQ2NH0nc8_0", "Q3_9Xg69XrVaYU_1", "Q3_JNzqL24ZcZ8_1")   # seen many times: songs excluded
OUT = S.VIDEOS / "f67"
RAW = OUT / "raw"
PLAN = S.HERE / "runs" / "f67_plan.csv"
CELL, LINE = 536, 8                                   # 2 x 536 + 8 = 1080: the grid fills a 1080p screen
CRITERIA = (("emotion", "Which best expresses the EMOTION of the music?"),
            ("music", "Which follows the MUSIC best (energy, changes)?"),
            ("develop", "Which DEVELOPS best, with changes that look intended?"),
            ("fluid", "Which is the most FLUID?"),
            ("like", "Which do you PREFER as an artwork?"))


def plan() -> list:
    """8 steady training clips (2 per quadrant, 25-45 s), no song used in stage 2 or in the looks, no
    song twice; random order; random place of the four controllers in every grid."""
    clips, songs = load_clips(), official_split()
    p2 = S.plan()
    seen = [c for x in [p2["repeat"]] + p2["2a"] + p2["2b"] for c in x["clips"]] + list(LOOK_CLIPS)
    used = {clips[c].song for c in seen}
    rng = random.Random(SEED)
    chosen = []
    for q in "1234":
        pool = sorted(c.id for c in clips.values() if not c.conflict and songs.get(c.song) == "train"
                      and c.quadrant == q and 25 <= c.duration <= 45)
        rng.shuffle(pool)
        n = 0
        for cid in pool:
            if clips[cid].song not in used:
                used.add(clips[cid].song)
                chosen.append(cid)
                n += 1
                if n == 2:
                    break
    rng.shuffle(chosen)
    grids = []
    for i, cid in enumerate(chosen, 1):
        conds = list(CONDS)
        rng.shuffle(conds)
        grids.append({"gid": f"g{i:02d}", "clip": cid, "seed": 6800 + i, **dict(zip(POS, conds))})
    return grids


def write_plan(grids) -> None:
    PLAN.parent.mkdir(exist_ok=True)
    with open(PLAN, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["gid", "clip", "seed", *POS])
        w.writeheader()
        w.writerows(grids)


def make_grid(movies, wav, seconds: float, out) -> None:
    """Four renders (W, X, Y, Z) cropped to the central square, 2 x 2 with thin grey lines, same piano."""
    fps = S.TD_FPS
    w, h = S.video_size(movies[0])
    side = min(w, h)
    x0, y0 = (w - side) // 2, (h - side) // 2
    g = [f"[{i}:v]setpts=N/({fps}*TB),crop={side}:{side}:{x0}:{y0},scale={CELL}:{CELL}:flags=lanczos,"
         f"format=yuv420p[c{i}]" for i in range(4)]
    g += [f"color=c=0x3a3a3a:s={LINE}x{CELL}:r={fps}:d={seconds:.4f},format=yuv420p[l{i}]" for i in (1, 2)]
    g += [f"color=c=0x3a3a3a:s={2 * CELL + LINE}x{LINE}:r={fps}:d={seconds:.4f},format=yuv420p[hl]",
          "[c0][l1][c1]hstack=inputs=3:shortest=1[top]",
          "[c2][l2][c3]hstack=inputs=3:shortest=1[bot]",
          "[top][hl][bot]vstack=inputs=3:shortest=1[v]",
          f"[4:a]atrim=end={seconds:.4f},asetpts=N/SR/TB,aresample=44100[a]"]
    args = [a for m in movies for a in ("-i", m)]
    S.run_ffmpeg(*args, "-i", wav, "-filter_complex", ";".join(g), "-map", "[v]", "-map", "[a]",
                 "-r", f"{fps}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                 "-c:a", "aac", "-b:a", "192k", "-ac", "1", out)


def render(check_only: bool) -> None:
    """Render every missing grid: the four versions of one clip, each recorded by TouchDesigner,
    cropped and tiled 2 x 2 with the piano (make_grid); raw movies are deleted after. The key of
    which version sits where is written to PLAN first. check_only just reports progress.
    """
    grids = plan()
    todo = [g for g in grids if not (OUT / f"{g['gid']}.mp4").exists()]
    print(f"{len(grids)} grids, {len(grids) - len(todo)} done, {len(todo)} to do.")
    if check_only or not todo:
        return
    no_audio = [g["clip"] for g in grids if not S.audio_path([g["clip"]]).exists()]
    if no_audio:
        raise SystemExit(f"Missing audio for {no_audio} in data/stage2_audio (render_audio.py)")
    write_plan(grids)
    stage = S.Stage(S.OSCOut())
    for n, g in enumerate(todo, 1):
        raws = []
        for k, p in enumerate(POS):
            _, stream = S.make_stream([g["clip"]], g["seed"], g[p])
            raw = RAW / f"{g['gid']}_{p}.mov"
            stage.render(stream, raw, run=4000 + 10 * int(g["gid"][1:]) + k)
            raws.append(raw)
        seconds = len(stream) / S.FPS
        make_grid(raws, S.audio_path([g["clip"]]), seconds, OUT / f"{g['gid']}.mp4")
        for raw in raws:
            raw.unlink()
        print(f"  {g['gid']} ({seconds:.0f} s of music) - {n}/{len(todo)}", flush=True)
    print(f"\nGrids ready in {OUT}. Key in {PLAN.name}: do not open it before the end of phase 1.")


def answered(kind: str) -> dict:
    out = {}
    for f in sorted(glob.glob(str(S.HERE / "runs" / f"f67_*_{kind}.csv"))):
        for r in csv.DictReader(open(f, newline="", encoding="utf-8")):
            out[r["gid"]] = r
    return out


def ask_rank(text: str) -> str:
    while True:
        a = input(f"  {text}\n    from best to worst, e.g. XZWY   (r replay) > ").strip().upper()
        if a == "R" or sorted(a) == list(POS):
            return a
        print("    type the four letters W X Y Z once each, or r")


def blind() -> None:
    """Phase 1: play every unanswered grid and ask a rank of the four quadrants per criterion
    (R replays the grid), plus an optional note; rows are flushed to runs/f67_<date>_blind.csv
    after every grid, so the phase can be split over sessions.
    """
    grids = plan()
    missing = [g["gid"] for g in grids if not (OUT / f"{g['gid']}.mp4").exists()]
    if missing:
        raise SystemExit(f"Missing grids {missing}: first run  python -m blind_tests.f67 --render")
    done = answered("blind")
    todo = [g for g in grids if g["gid"] not in done]
    if not todo:
        raise SystemExit("Phase 1 already complete: python -m blind_tests.f67 --summary, then --reveal")
    play = player()
    out = S.HERE / "runs" / f"f67_{datetime.now():%Y%m%d_%H%M%S}_blind.csv"
    print(f"PHASE 1, blind. {len(todo)} grids. {WHERE}.\nWatch the overall behaviour "
          f"(form, colour, motion, how it develops with the music). You can replay as often as you like.")
    input("Press Enter for the first grid... ")
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["time", "gid", *(k for k, _ in CRITERIA), "note"])
        w.writeheader()
        for i, g in enumerate(todo, 1):
            print(f"\nGriglia {i}/{len(todo)} ({g['gid']})")
            play(OUT / f"{g['gid']}.mp4")
            row = {"time": datetime.now().isoformat(timespec="seconds"), "gid": g["gid"]}
            for key, text in CRITERIA:
                a = ask_rank(text)
                while a == "R":
                    play(OUT / f"{g['gid']}.mp4")
                    a = ask_rank(text)
                row[key] = a
            row["note"] = input("  Note (Enter to skip) > ").strip()
            w.writerow(row)
            f.flush()
    print(f"\nSaved: {out}")


def reveal() -> None:
    grids, done = plan(), answered("blind")
    if len(done) < len(grids):
        raise SystemExit("Finish phase 1 first (python -m blind_tests.f67 --blind)")
    play = player()
    out = S.HERE / "runs" / f"f67_{datetime.now():%Y%m%d_%H%M%S}_reveal.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["time", "gid", "note"])
        w.writeheader()
        for g in grids:
            print(f"\n{g['gid']}: " + ", ".join(f"{p} = {g[p]}" for p in POS) + f"   (blind, preferred: {done[g['gid']]['like']})")
            play(OUT / f"{g['gid']}.mp4")
            w.writerow({"time": datetime.now().isoformat(timespec="seconds"), "gid": g["gid"],
                        "note": input("  Artist's note, now that you know which is which (Enter to skip) > ").strip()})
            f.flush()
    print(f"\nSaved: {out}")


def chi2_sf_df3(x: float) -> float:
    return math.erfc(math.sqrt(x / 2)) + math.sqrt(2 * x / math.pi) * math.exp(-x / 2)


def summary() -> None:
    """Per criterion: Friedman chi2 over the grids (df 3), its p value and Kendall's W, the mean rank
    and number of first places of every controller (decoded with the key), and the mean rank by
    screen position as a position-bias check; then the phase 1 and phase 2 notes.
    """
    key = {r["gid"]: r for r in csv.DictReader(open(PLAN, newline="", encoding="utf-8"))}
    ans = answered("blind")
    n, k = len(ans), len(CONDS)
    print(f"Grids judged: {n} of {len(key)}")
    for crit, _ in CRITERIA:
        ranks, firsts, by_pos = defaultdict(list), defaultdict(int), defaultdict(list)
        for gid, a in ans.items():
            for r, p in enumerate(a[crit], 1):
                ranks[key[gid][p]].append(r)
                by_pos[p].append(r)
            firsts[key[gid][a[crit][0]]] += 1
        sums = {c: sum(ranks[c]) for c in CONDS}
        chi2 = 12 / (n * k * (k + 1)) * sum(s * s for s in sums.values()) - 3 * n * (k + 1)
        order = sorted(CONDS, key=lambda c: sums[c])
        print(f"\n{crit}: Friedman chi2 {chi2:.2f}, p {chi2_sf_df3(chi2):.3f}, W {chi2 / (n * (k - 1)):.2f}")
        for c in order:
            print(f"  {c:12s} mean rank {sums[c] / n:.2f}  first {firsts[c]}/{n}")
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


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    for a in ("check", "render", "blind", "summary", "reveal"):
        g.add_argument(f"--{a}", action="store_true")
    a = ap.parse_args()
    if a.check or a.render:
        render(a.check)
    elif a.blind:
        blind()
    elif a.summary:
        summary()
    else:
        reveal()


if __name__ == "__main__":
    main()
