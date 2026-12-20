"""Before stage 2: how should the baseline drift be? Live look at drift 0, 0.5 and 1.0 on real music.

    python -m checks.check_drift            # 6 runs (2 clips x 3 drifts), about 6 min with answers
    python -m checks.check_drift --dry      # test without TouchDesigner

Not a blind test: an artistic look to choose the drift that every condition of stage 2 will use
(0.5 = the original evolution of Design 2, field slide 0.08 / s and the original rotation; 0 = still;
1.0 = twice as fast). The controller is B v1 (A's mapping held by B, no creative moves), so what
changes between runs is only the drift. Two training clips not used in stage 2: an excited one (Q1)
and a calm one (Q3). Before every run: reset and 9 s settle with the field still, then the clip with
its piano. Live (Realtime on): this computer computes about 23-26 frames per second, so the particles
move a little slower than in the renders; the field slide and the rotation keep their real speed.
Answers (0-3) and notes go to runs/drift_<date>.csv.
"""

import argparse
import csv
import sys
import time
from dataclasses import replace
from datetime import datetime

from blind_tests import stage2 as S
from checks.check_visibility import ask
from core import VisualAction

CLIPS = (["Q1_e8NQ2NH0nc8_0"], ["Q3_9Xg69XrVaYU_1"])
DRIFTS = (0.0, 0.5, 1.0)
CONDITION = "B v1"
SCALE = {"0": 0, "1": 1, "2": 2, "3": 3}
QUESTIONS = (("open", "La forma si apre e si chiude?        0 mai  1 poco  2 abbastanza  3 molto > "),
             ("alive", "L'opera sembra viva, in evoluzione?  0 per niente ... 3 molto > "),
             ("music", "Si capisce il legame con la musica?  0 per niente ... 3 molto > "),
             ("like", "Quanto ti piace?                     0 per niente ... 3 molto > "))


def send(out, look: VisualAction) -> None:
    for c in S.CONTROLS:
        out.message(f"/{c}", min(max(getattr(look, c), 0.0), 1.0))


def hold_stream(out, looks, dry: bool) -> None:
    wall0 = time.perf_counter()
    for k, look in enumerate(looks):
        send(out, look)
        wait = wall0 + (k + 1) / S.FPS - time.perf_counter()
        if wait > 0 and not dry:
            time.sleep(wait)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--dry", action="store_true", help="no OSC, no waiting, random answers")
    args = p.parse_args()
    out = S.DryOut() if args.dry else S.OSCOut()
    audio = sys.platform == "win32" and not args.dry
    import random
    auto = random.Random(0) if args.dry else None
    print(__doc__.split("\n\n")[1])
    if auto is None:
        input("\nTouchDesigner a schermo intero, poi premi Invio per iniziare... ")
    rows, n = [], 0
    path = S.HERE / "runs" / f"drift_{datetime.now():%Y%m%d_%H%M%S}.csv"
    try:
        for clips in CLIPS:
            times, stream = S.make_stream(clips, 6700, CONDITION)
            for drift in DRIFTS:
                n += 1
                still = replace(stream[0], drift=0.0)
                print(f"\nRun {n}/{len(CLIPS) * len(DRIFTS)}: clip {clips[0][:2]}, drift {drift}  (reset e assestamento)")
                out.message("/reset", 1.0)
                hold_stream(out, [still] * 30, args.dry)
                out.message("/reset", 0.0)
                hold_stream(out, [still] * 270, args.dry)
                print(f"  OSSERVA ({times[-1]:.0f} s)\a")
                if audio:
                    import winsound
                    winsound.PlaySound(str(S.audio_path(clips)), winsound.SND_FILENAME | winsound.SND_ASYNC)
                try:
                    hold_stream(out, [replace(x, drift=drift) for x in stream], args.dry)
                finally:
                    if audio:
                        import winsound
                        winsound.PlaySound(None, 0)
                row = {"time": datetime.now().isoformat(timespec="seconds"), "clip": clips[0],
                       "condition": CONDITION, "drift": drift}
                for key, text in QUESTIONS:
                    row[key] = int(ask("  " + text, SCALE, auto))
                row["note"] = "" if auto else input("  Note (Invio per saltare) > ").strip()
                rows.append(row)
    except KeyboardInterrupt:
        print("\nInterrotto: le risposte date sono salvate.")
    finally:
        send(out, VisualAction())
    if rows:
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        print(f"\nSalvato: {path}")
        print(f"{'clip':6s} {'drift':>5s} " + " ".join(f"{k:>6s}" for k, _ in QUESTIONS))
        for r in rows:
            print(f"{r['clip'][:2]:6s} {r['drift']:5.1f} " + " ".join(f"{r[k]:6d}" for k, _ in QUESTIONS))


if __name__ == "__main__":
    main()
