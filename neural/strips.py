"""C-neural, step 2: do the measured qualities match what the artist sees? Strips for an eye check.

    python -m neural.strips --measure            # measures the 32 versions of the F67 grids (engine v2)
    python -m neural.strips --strips             # runs/neural_strips/: one strip per still quality,
                                                 # a low | high clip pair per time quality

Source: the 8 F67 grid videos (Videos/thesis_stage2/f67), each quadrant one version on engine v2.
Still qualities: 6 frames from the lowest to the highest value (2nd to 98th percentile), value under
each. Time qualities (motion, jerk, evolution): two windows side by side, LOW on the left, HIGH on the
right, same length, from the same set of renders.
"""

import argparse
import json
import os
import pickle
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from neural.descriptors import STATIC, TIME, Meter, jerk_ratio, read_video

HERE = Path(__file__).resolve().parent.parent
GRIDS = Path.home() / "Videos" / "thesis_stage2" / "f67"
if not GRIDS.exists():                                   # the Linux shell of the session mounts it elsewhere
    GRIDS = Path.home() / "mnt" / "thesis_stage2" / "f67"
OUT = HERE / "runs" / "neural_strips"
CACHE = HERE / "runs" / "neural_strips" / "measures.pkl"
FPS, GRID_PX = 10.0, 320
CELL = 158                                               # 536 of 1080 at 320 px
ORIGINS = {"W": (0, 0), "X": (0, 162), "Y": (162, 0), "Z": (162, 162)}   # (row, col) at 320 px
SRC = {"W": (0, 0), "X": (544, 0), "Y": (0, 544), "Z": (544, 544)}       # (x, y) at 1080 px, side 536
WIN = {"motion": 3.0, "jerk": 3.0, "evolution": 8.0}


def measure() -> None:
    """Measure the four versions of every F67 grid video with a Meter each and cache the rows
    plus one thumbnail per second to CACHE.
    """
    data = {}
    for video in sorted(GRIDS.glob("g*.mp4")):
        gid = video.stem
        meters = {q: Meter(CELL, FPS) for q in ORIGINS}
        thumbs = {q: [] for q in ORIGINS}
        for i, frame in enumerate(read_video(video, FPS, GRID_PX)):
            for q, (r, c) in ORIGINS.items():
                cell = frame[r:r + CELL, c:c + CELL]
                meters[q].add(cell)
                if i % int(FPS) == 0:
                    thumbs[q].append(cell.copy())
        for q in ORIGINS:
            data[(gid, q)] = {"rows": meters[q].rows, "thumbs": thumbs[q]}
        print(f"  {gid}: {len(meters['W'].rows)} frames", flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    with open(CACHE, "wb") as f:
        pickle.dump(data, f)
    print(f"saved {CACHE}")


def label(img: Image.Image, text: str) -> Image.Image:
    out = Image.new("RGB", (img.width, img.height + 22), (245, 244, 239))
    out.paste(img, (0, 0))
    ImageDraw.Draw(out).text((6, img.height + 5), text, fill=(20, 26, 46))
    return out


def strips() -> None:
    """Build the eye-check strips from the cache.

    Still qualities: six thumbnails at the 2nd, 20th, 40th, 60th, 80th and 98th percentile of the
    quality, value under each. Time qualities: the windows at the 3rd and 97th percentile of the
    window value (from 5 s on, when every quality is defined), saved to time_windows.json for
    clips().
    """
    data = pickle.load(open(CACHE, "rb"))
    OUT.mkdir(parents=True, exist_ok=True)
    for qname in STATIC:
        pool = []                                        # (value, thumb) at the stored frames (1 per s)
        for (gid, q), d in data.items():
            for k, th in enumerate(d["thumbs"]):
                pool.append((d["rows"][k * int(FPS)][qname], th, f"{gid}{q}"))
        pool.sort(key=lambda t: t[0])
        picks = [pool[int(p / 100 * (len(pool) - 1))] for p in (2, 20, 40, 60, 80, 98)]
        tiles = [label(Image.fromarray(th).resize((240, 240), Image.LANCZOS), f"{v:.3f}  {src}") for v, th, src in picks]
        strip = Image.new("RGB", (sum(t.width for t in tiles) + 5 * 8, tiles[0].height + 30), (245, 244, 239))
        ImageDraw.Draw(strip).text((6, 8), f"{qname}: from the lowest (left) to the highest (right)", fill=(20, 26, 46))
        x = 0
        for t in tiles:
            strip.paste(t, (x, 30))
            x += t.width + 8
        strip.save(OUT / f"strip_{qname}.png")
        print(f"  strip_{qname}.png  range {pool[0][0]:.3f} - {pool[-1][0]:.3f}")
    windows = {}
    for qname in TIME:
        n = int(WIN[qname] * FPS)
        cand = []
        for (gid, q), d in data.items():
            rows = d["rows"]
            for a in range(int(5 * FPS), len(rows) - n, int(FPS)):          # from 5 s: every quality defined
                v = jerk_ratio(rows, a, a + n) if qname == "jerk" else float(np.nanmean([r[qname] for r in rows[a:a + n]]))
                cand.append((v, gid, q, a / FPS))
        cand.sort()
        lo, hi = cand[int(0.03 * (len(cand) - 1))], cand[int(0.97 * (len(cand) - 1))]
        windows[qname] = {"low": lo, "high": hi, "seconds": WIN[qname]}
        print(f"  {qname}: low {lo[0]:.4f} ({lo[1]}{lo[2]} at {lo[3]:.0f} s), high {hi[0]:.4f} ({hi[1]}{hi[2]} at {hi[3]:.0f} s)")
    json.dump(windows, open(OUT / "time_windows.json", "w"), indent=1)


def clips(only=()) -> None:
    """Low | high clip pair per time quality, cut from the grid videos (needs ffmpeg)."""
    import subprocess
    w = json.load(open(OUT / "time_windows.json"))
    for qname, d in w.items():
        if only and qname not in only:
            continue
        parts = []
        for side in ("low", "high"):
            v, gid, q, t = d[side]
            x, y = SRC[q]
            parts += ["-ss", f"{t:g}", "-t", f"{d['seconds']:g}", "-i", str(GRIDS / f"{gid}.mp4")]
        g = (f"[0:v]crop=536:536:{SRC[d['low'][2]][0]}:{SRC[d['low'][2]][1]},scale=400:400,fps=60,setpts=PTS-STARTPTS[l];"
             f"[1:v]crop=536:536:{SRC[d['high'][2]][0]}:{SRC[d['high'][2]][1]},scale=400:400,fps=60,setpts=PTS-STARTPTS[h];"
             f"color=c=0x3a3a3a:s=8x400:r=60:d={d['seconds']:g}[m];[l][m][h]hstack=inputs=3:shortest=1[v]")
        subprocess.run(["ffmpeg", "-v", "error", "-y", *parts, "-filter_complex", g, "-map", "[v]", "-an", "-r", "60",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", str(OUT / f"clip_{qname}.mp4")], check=True)
        print(f"  clip_{qname}.mp4  (left LOW, right HIGH)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--measure", action="store_true")
    ap.add_argument("--strips", action="store_true")
    ap.add_argument("--clips", nargs="*", help="time qualities to cut (default: all)")
    a = ap.parse_args()
    if a.measure:
        measure()
    if a.strips:
        strips()
    if a.clips is not None:
        clips(tuple(a.clips))


if __name__ == "__main__":
    main()
