"""Stage 2 (F65): the blind test on the rendered pairs (render_stage2.py first).

    python -m blind_tests.stage2_test --block 1     # pairs a01-a10 (about 17 min)
    python -m blind_tests.stage2_test --block 2     # pairs a11-a20 (about 17 min)
    python -m blind_tests.stage2_test --block 3     # A-B-A pairs b01-b04 (about 16 min)
    python -m blind_tests.stage2_test --summary     # only after all three blocks: joins answers and truth

Each pair is one video: the first version, 2 s of black, the second version, same music. Answer
about the whole behaviour (shape, colour, motion, how it develops with the music), not about single
grains of light. 'r' at the first question plays the pair again. Answers go to
runs/stage2_<date>_b<block>.csv. Do not open runs/stage2_plan.csv before the end: --summary reads it.
"""

import argparse
import csv
import glob
import random
from collections import Counter, defaultdict
from datetime import datetime

from blind_tests import render_stage2 as R
from blind_tests import stage2 as S
from checks.check_visibility import SEEN, ask
from checks.check_visibility_render import player

WHICH = {"1": "1", "2": "2", "=": "="}
QUESTIONS = (("music", "Quale segue meglio la musica (energia, cambi)?        1 prima  2 seconda  = uguali > "),
             ("develop", "Quale si sviluppa di piu', con cambi che sembrano voluti?  1 / 2 / = > "),
             ("fluid", "Quale e' piu' fluida?                                   1 / 2 / = > "),
             ("like", "Quale preferisci come opera?                            1 / 2 / = > "))
RECALL = ("recall", "Quando torna la prima emozione (ultima parte), in quale somiglia di piu' alla PRIMA parte?  1 / 2 / = > ")


def verdict(score: float) -> str:
    return "VISIBLY DIFFERENT" if score >= 0.75 else "NO RELIABLE DIFFERENCE" if score <= 0.25 else "UNCERTAIN"


def run_block(block: int, auto: bool) -> None:
    ps = [x for x in R.pairs() if x["block"] == block]
    missing = [x["pid"] for x in ps if not (R.OUT / f"{x['pid']}.mp4").exists()]
    if missing and not auto:
        raise SystemExit(f"Mancano le coppie {missing}: prima  python -m blind_tests.render_stage2")
    play = (lambda f: None) if auto else player()
    rng = random.Random(block) if auto else None
    out = S.HERE / "runs" / f"stage2_{datetime.now():%Y%m%d_%H%M%S}_b{block}.csv"
    print(__doc__.split("\n\n")[1])
    print(f"\nBlocco {block}: {len(ps)} coppie. Risposte in {out.name}.")
    if not auto:
        input("Premi Invio per la prima coppia... ")
    rows = []
    try:
        with open(out, "w", newline="", encoding="utf-8") as f:
            writer = None
            for i, x in enumerate(ps, 1):
                video = R.OUT / f"{x['pid']}.mp4"
                print(f"\nCoppia {i}/{len(ps)} ({x['pid']}): OSSERVA - prima versione, nero, seconda versione")
                while True:
                    play(video)
                    seen = ask("  Erano diverse?  s si'  f forse  n no  r rivedi  (q esci) > ",
                               {**SEEN, "r": None}, rng)
                    if seen != "r":
                        break
                row = {"time": datetime.now().isoformat(timespec="seconds"), "block": block, "pid": x["pid"],
                       "seen": seen, "score": SEEN[seen]}
                questions = QUESTIONS + ((RECALL,) if x["stage"] == "2b" else ())
                for key, text in questions:
                    row[key] = "=" if seen == "n" else ask("  " + text, WHICH, rng)
                row["note"] = "" if auto else input("  Nota (Invio per saltare) > ").strip()
                if writer is None:
                    writer = csv.DictWriter(f, fieldnames=["time", "block", "pid", "seen", "score",
                                                           *(k for k, _ in QUESTIONS), RECALL[0], "note"])
                    writer.writeheader()
                writer.writerow(row)
                f.flush()
                rows.append(row)
    except KeyboardInterrupt:
        print("\nInterrotto: le coppie finite sono salvate; rilancia il blocco per rifarlo da capo.")
    print(f"\nBlocco {block} salvato: {out}")


def summary(files) -> None:
    truth = {r["pid"]: r for r in csv.DictReader(open(R.PLAN, newline="", encoding="utf-8"))}
    answers = {}
    for f in files:
        for r in csv.DictReader(open(f, newline="", encoding="utf-8")):
            answers[r["pid"]] = r                           # a repeated pair: the last answer counts
    print(f"Risposte: {len(answers)} coppie su {len(truth)}" + ("" if len(answers) == len(truth) else "  (INCOMPLETO)"))
    by = defaultdict(list)
    for pid, a in answers.items():
        by[truth[pid]["comparison"]].append((truth[pid], a))
    catch = [float(a["score"]) for _, a in by.get("catch", [])]
    if catch:
        fa = sum(catch) / len(catch)
        print(f"Coppie uguali: {len(catch)}, falsi allarmi {fa:.2f} -> sessione "
              f"{'VALIDA' if fa <= 0.25 else 'NON VALIDA (troppi falsi allarmi)'}")
    print(f"\n{'confronto':30s} {'n':>2s} {'diverse':>8s}  esito")
    for comp, items in by.items():
        if comp == "catch":
            continue
        score = sum(float(a["score"]) for _, a in items) / len(items)
        print(f"{comp:30s} {len(items):2d} {score:8.2f}  {verdict(score)}")
    print("\nPreferenze (solo coppie giudicate diverse; conteggi, non test):")
    for comp, items in by.items():
        if comp == "catch":
            continue
        keys = [k for k, _ in QUESTIONS] + ([RECALL[0]] if items[0][0]["stage"] == "2b" else [])
        for key in keys:
            c = Counter()
            for t, a in items:
                v = a.get(key, "=")
                c[t["first"] if v == "1" else t["second"] if v == "2" else "="] += 1
            print(f"  {comp:30s} {key:8s} " + ", ".join(f"{k}: {n}" for k, n in c.most_common()))
    notes = [(pid, a["note"]) for pid, a in sorted(answers.items()) if a.get("note")]
    if notes:
        print("\nNote:")
        for pid, n in notes:
            t = truth[pid]
            print(f"  {pid} ({t['first']} | {t['second']}): {n}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--block", type=int, choices=(1, 2, 3))
    ap.add_argument("--summary", nargs="*", metavar="CSV", help="answer files (default: runs/stage2_*_b*.csv)")
    ap.add_argument("--auto", action="store_true", help="random answers, no videos (test only)")
    args = ap.parse_args()
    if args.summary is not None:
        files = args.summary or sorted(glob.glob(str(S.HERE / "runs" / "stage2_*_b*.csv")))
        summary(files)
    elif args.block:
        run_block(args.block, args.auto)
    else:
        ap.error("--block 1|2|3 or --summary")


if __name__ == "__main__":
    main()
