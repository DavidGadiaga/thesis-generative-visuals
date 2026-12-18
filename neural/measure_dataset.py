"""C-neural, step 3: measure the nine qualities on every rendered row and align them with the controls.

The render night left, for each row of runs/neural_plan.json:
    Videos/thesis_stage2/neural/<id>.mp4        what is seen (central square, 720 px, 60 frames a second)
    runs/neural_data/<id>_controls.npz          the controls (7 values, 30 a second)
This script reads each video at 10 frames a second and 160 px (as the eye-check strips), measures the nine
qualities of each frame with neural.descriptors.Meter, takes the controls at the same instants and saves both:
    runs/neural_data/<id>_qualities.npz         q: frames x 9 qualities, x: frames x 7 controls, t: seconds
One row of q and x is one instant: how the controls were and what was seen. Motion needs 0.5 s of past and
evolution 5 s, so their first values are nan. A row already measured is skipped: after a change of a measure,
delete the _qualities files (or use --force) and run it again; the night does not need to be redone.

    python -m neural.measure_dataset --limit 1    # a test on one row
    python -m neural.measure_dataset              # every rendered row not measured yet
"""

import argparse
import json
from pathlib import Path

import numpy as np

from neural.descriptors import STATIC, TIME, Meter, read_video

HERE = Path(__file__).resolve().parent.parent
PLAN = HERE / "runs" / "neural_plan.json"
DATA = HERE / "runs" / "neural_data"                          # controls in, measures out
VIDEOS = Path.home() / "Videos" / "thesis_stage2" / "neural"
if not VIDEOS.exists():                                       # the Linux shell of the session mounts it elsewhere
    VIDEOS = Path.home() / "mnt" / "thesis_stage2" / "neural"
QUALITIES = STATIC + TIME                                     # the 9 names, in this order
FPS, SIZE = 10.0, 160                                         # as the strips checked by eye
CTRL_STEP = 3                                                 # controls at 30 a second, qualities at 10


def blank(name: str):
    raise NotImplementedError(f"buco {name} da riempire")     # TEMPORANEO: sparisce quando riempi i buchi


def measure_row(row: dict) -> int:
    """Measures one rendered row and saves <id>_qualities.npz. Returns the number of instants."""
    meter = Meter(SIZE, FPS)
    for frame in read_video(VIDEOS / f"{row['id']}.mp4", FPS, SIZE):
        # [B] Cosa fai con ogni fotogramma?
        #     (a) meter.add(frame)       lo misuri: una riga con le 9 qualità si aggiunge a meter.rows
        #     (b) read_video(frame)      lo rileggi
        meter.add(frame)  # aggiungo la riga a meter.rows
        
    q = np.array([[r[k] for k in QUALITIES] for r in meter.rows], dtype=np.float32)  # instants x 9
    step = np.array([r["step"] for r in meter.rows], dtype=np.float32)               # change frame to frame
    c = np.load(DATA / f"{row['id']}_controls.npz")
    x = c["x"]                                                                       # 30 a second x 7
    # [C] Come passi da 30 valori al secondo a 10? (il valore 0 dei controlli e il fotogramma 0 del video
    #     sono allo stesso istante)
    #     (a) uno ogni tre: i valori 0, 3, 6, ...      in Python:  x[::CTRL_STEP]
    #     (b) il primo terzo della lista               in Python:  x[:len(x) // 3]
    x10 = x[::CTRL_STEP]  # uno ogni tre, allineato al primo fotogramma del video
    
    n = min(len(q), len(x10))                                  # same length (the last instant may differ by one)
    np.savez(DATA / f"{row['id']}_qualities.npz", q=q[:n], x=x10[:n], step=step[:n],
             t=np.arange(n, dtype=np.float32) / FPS, qualities=np.array(QUALITIES), controls=c["names"],
             kind=c["kind"], controller=c["controller"])
    return n


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="measure at most this many rows (a test)")
    ap.add_argument("--force", action="store_true", help="measure again rows already measured")
    a = ap.parse_args()
    plan = json.load(open(PLAN, encoding="utf-8"))
    rendered = [r for r in plan if (VIDEOS / f"{r['id']}.mp4").exists()]
    print(f"{len(plan)} rows, {len(rendered)} rendered")
    done = 0
    for row in rendered:
        # [A] Come sai che questa riga è già stata misurata? Quale file esiste solo a misura finita?
        #     (a) il video:              (VIDEOS / f"{row['id']}.mp4").exists()
        #     (b) il file delle misure:  (DATA / f"{row['id']}_qualities.npz").exists()
        measured = (DATA / f"{row['id']}_qualities.npz").exists()   # c'è il file delle misure: già fatta
        if measured and not a.force:
            continue
       
        n = measure_row(row)
        done += 1
        print(f"  {row['id']} {row.get('controller', 'random'):10s} {n} instants", flush=True)
        if a.limit and done >= a.limit:
            break
    print(f"measured {done} rows -> {DATA}")


if __name__ == "__main__":
    main()
