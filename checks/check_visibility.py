"""Blind visibility test: are the moves C really makes visible on Design 2?

Plays live over OSC the exact changes C makes (same sizes, same 4 s smooth move), starting
from realistic looks (A's look for the four emotion quadrants). Some trials change nothing
(catch trials). The terminal shows only the trial number: watch TouchDesigner, then answer
whether something changed and what.

    python check_visibility.py                  # whole test, 4 blocks (about 25 min with answers)
    python check_visibility.py --block 2        # only block 2 (same plan: the seed fixes it)
    python check_visibility.py --summary runs/visibility_*.csv    # summary of finished runs
    python check_visibility.py --dry --auto --speedup 100         # test without TouchDesigner

The truth (which move, which sign) is written only to the CSV in runs/: open it at the end.
"""

import argparse
import csv
import glob
import random
import time
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import numpy as np

from controllers.agentic.agent import C_LAYERS
from controllers.agentic.decoder import CONTROLS, DECODER, NEUTRAL, PURE_AROUSAL
from controllers.agentic.team import MOVES, complements
from controllers.reactive import ReactiveController
from core import PerformanceFrame, VisualAction, Smoother

# ---------------------------------------------------------------- piece 1: the moves to test
SEED = 63                                  # fixes bases, signs, order and onsets on every machine
FPS = 30.0                                  # frames sent per second over OSC
TD_FPS = 30.0                               # TouchDesigner cook rate, Realtime on (29 Nov)
DRIFT = 0.0                                 # composition still during the test: only the move changes it
MOVE_TIME = C_LAYERS.planner.move_time      # 4 s: how long one of C's moves takes
DEVELOP = C_LAYERS.planner.amplitudes       # (0.06, 0.12): DEVELOP sizes (largest control change)
BUILD = C_LAYERS.planner.build_steps        # (0.05, 0.10): BUILD / RELEASE, decoded arousal
SINGLE = DEVELOP[0]                         # one control alone, at the smallest DEVELOP size


def unit(control: str) -> np.ndarray:
    e = np.zeros(len(CONTROLS))
    e[CONTROLS.index(control)] = 1.0
    return e


def build_items() -> dict:
    """Every move to test: name -> (group, change of the 5 controls for sign +)."""
    items = {}
    for name, direction in NEUTRAL.items():                 # DEVELOP / CONTRAST, both sizes
        for amp in DEVELOP:
            items[f"{name}_{amp:.2f}"] = ("neutral", amp * direction)
    for k in BUILD:                                         # BUILD (+) / RELEASE (-)
        items[f"intensity_{k:.2f}"] = ("intensity", k * PURE_AROUSAL)
    lead = SINGLE * MOVES["COLOUR"]["palette"]              # team: COLOUR moves, a partner cancels
    _, comp = complements(DECODER @ lead, ["FORM", "MOTION"], 1e-6)[0]
    items["team_colour+form"] = ("team", lead + comp)
    for c in CONTROLS:                                      # diagnosis: one knob at a time
        items[f"single_{c}"] = ("single", SINGLE * unit(c))
    return items


# ---------------------------------------------------------------- piece 2: starting looks and plan
QUADRANTS = {"Q1": (0.5, 0.5), "Q2": (-0.5, 0.5), "Q3": (-0.5, -0.5), "Q4": (0.5, -0.5)}
OBSERVE = 20.0                              # s watched in each trial (base, move, result)
ONSET = (4.0, 8.0)                          # the move starts at a random time in this window


def base_look(valence: float, arousal: float) -> VisualAction:
    """A's look for this emotion: the realistic point C moves from (B holds about this)."""
    frame = PerformanceFrame(t=0.0, valence=valence, arousal=arousal, loudness=0.5, onset=0.0)
    return replace(ReactiveController().act(frame, VisualAction()), drift=DRIFT)


def follow_time(deformation: float) -> float:
    """Seconds Design 2 needs to follow a change at this deformation (inertia, F7): the pull back
    to the sphere is 0.01 * 10 ** (1 - 2 d) per frame, so the shape follows in ~1 / pull frames."""
    pull = 0.01 * 10 ** (1 - 2 * deformation)
    return 1.0 / (pull * TD_FPS)


def make_plan(items: dict, reps: int = 2, catch_share: float = 0.2, seed: int = SEED) -> list:
    """Blocks of trials, one block per starting look. Each move appears `reps` times, on different
    starting looks, with alternating sign; catch trials (no change) are `catch_share` of all."""
    rng = random.Random(seed)
    bases = list(QUADRANTS)
    load = {b: 0 for b in bases}

    def least_used(k):
        return sorted(bases, key=lambda b: (load[b], rng.random()))[:k]

    trials = []
    for name in items:
        sign = rng.choice((1, -1))
        for b in least_used(reps):
            load[b] += 1
            trials.append({"base": b, "item": name, "sign": sign})
            sign = -sign
    n_catch = round(catch_share * len(trials) / (1 - catch_share))
    for _ in range(n_catch):
        b = least_used(1)[0]
        load[b] += 1
        trials.append({"base": b, "item": "catch", "sign": 0})

    order = bases[:]
    rng.shuffle(order)
    blocks = []
    for b in order:
        block = [t for t in trials if t["base"] == b]
        rng.shuffle(block)
        for t in block:
            t["onset"] = round(rng.uniform(*ONSET), 2)
        blocks.append(block)
    return blocks


# ---------------------------------------------------------------- piece 3: playing the looks live
def smoothstep(u: float) -> float:
    """C's move shape: starts and ends gently, h(u) = 3u^2 - 2u^3."""
    u = min(max(u, 0.0), 1.0)
    return u * u * (3.0 - 2.0 * u)


def shifted(look: VisualAction, change) -> VisualAction:
    """`look` with `change` added to the 5 controls C moves (feedback untouched)."""
    values = look.as_dict()
    for c, d in zip(CONTROLS, change):
        values[c] += float(d)
    return VisualAction(**values)


class Player:
    """Sends looks at FPS through the same Smoother as run_live.py. speedup > 1 only for tests:
    performance time still advances 1/FPS per frame, the wall clock just waits less."""

    def __init__(self, renderer, speedup: float = 1.0):
        self.renderer, self.speedup = renderer, speedup
        self.smoother = Smoother()
        self.t = 0.0

    def move(self, start: VisualAction, end: VisualAction, seconds: float) -> None:
        frames = max(1, round(seconds * FPS))
        t0, wall0 = self.t, time.perf_counter()
        for k in range(1, frames + 1):
            look = start.blend(end, smoothstep(k / frames))
            self.t = t0 + k / FPS
            self.renderer.send(self.smoother(look, self.t), self.t)
            wait = wall0 + k / (FPS * self.speedup) - time.perf_counter()
            if wait > 0:
                time.sleep(wait)

    def hold(self, look: VisualAction, seconds: float) -> None:
        self.move(look, look, seconds)


# ---------------------------------------------------------------- piece 4: one blind trial
SEEN = {"s": 1.0, "f": 0.5, "n": 0.0}       # si / forse / no -> score
WHAT = {"c": "palette", "o": "deformation", "v": "speed", "d": "density", "t": "turbulence",
        "a": "other"}
WHAT_HELP = "c colore  o forma (sfera aperta/chiusa)  v velocita'  d densita' (quanti punti)  " \
            "t turbolenza (pieghe)  a altro"


def ask(prompt: str, valid, auto: random.Random | None, several: bool = False) -> str:
    """Read an answer from the keyboard (or a random one with --auto). 'q' stops the test."""
    if auto is not None:
        return "".join(auto.sample(sorted(valid), auto.randint(1, 2))) if several else auto.choice(sorted(valid))
    while True:
        text = input(prompt).strip().lower().replace(" ", "")
        if text == "q":
            raise KeyboardInterrupt
        if text and (all(ch in valid for ch in text) if several else text in valid):
            return "".join(dict.fromkeys(text)) if several else text
        print("  risposta non valida, riprova")


def main_controls(change) -> set:
    """Controls carrying the move: at least 40% of its largest single-control change
    (so the team move counts its colour lead, 0.06 of 0.135)."""
    a = np.abs(np.asarray(change))
    return {c for c, x in zip(CONTROLS, a) if a.max() > 0 and x >= 0.4 * a.max()}


def run_trial(player: Player, trial: dict, items: dict, look: VisualAction, settle: float,
              label: str, auto: random.Random | None) -> dict:
    group, change = ("catch", np.zeros(len(CONTROLS))) if trial["item"] == "catch" \
        else (items[trial["item"]][0], trial["sign"] * items[trial["item"]][1])
    end = shifted(look, change)

    print(f"\n{label}   pausa {settle:.0f} s: guarda altrove")
    player.hold(look, settle)                              # back to the starting look, let it settle
    print("  OSSERVA ora (20 s)\a")
    player.hold(look, trial["onset"])
    player.move(look, end, MOVE_TIME)                      # C's move, or nothing for catch trials
    player.hold(end, OBSERVE - trial["onset"] - MOVE_TIME)

    seen = ask("  E' cambiato qualcosa?  s si'  f forse  n no  (q esci) > ", SEEN, auto)
    what = ""
    if seen != "n":
        what = ask(f"  Che cosa? una o piu' lettere: {WHAT_HELP} > ", WHAT, auto, several=True)
    named = {WHAT[ch] for ch in what}
    row = {"time": datetime.now().isoformat(timespec="seconds"), "seed": SEED, **trial,
           "group": group, "settle_s": round(settle, 1), "seen": seen, "score": SEEN[seen],
           "what": "+".join(sorted(named)),
           "what_ok": "" if group == "catch" or not named else int(bool(named & main_controls(change)))}
    row.update({f"d_{c}": round(float(x), 4) + 0.0 for c, x in zip(CONTROLS, change)})
    return row


# ---------------------------------------------------------------- piece 5: summary (rules fixed before)
def verdict(score: float) -> str:
    """Pre-registered: mean score >= 0.75 visible, <= 0.25 not visible, otherwise uncertain."""
    return "VISIBILE" if score >= 0.75 else "NON VISIBILE" if score <= 0.25 else "INCERTO"


def summarize(rows: list) -> None:
    rows = [r for r in rows if r.get("seen")]
    if not rows:
        print("Nessuna risposta.")
        return
    catch = [float(r["score"]) for r in rows if r["item"] == "catch"]
    false_alarm = float(np.mean(catch)) if catch else float("nan")
    print(f"\n=== RIEPILOGO ({len(rows)} prove) ===")
    if not catch:
        state = "nessuna prova vuota: falsi allarmi non misurabili"
    else:
        state = "VALIDA" if false_alarm <= 0.25 else "NON VALIDA: troppi falsi allarmi, i si' non sono affidabili"
    print(f"Prove senza cambiamento: {len(catch)}, falsi allarmi = {false_alarm:.2f} -> sessione {state}")
    print(f"\n{'mossa':22s} {'prove (base, segno, risposta, che cosa)':58s} punteggio  esito")
    by_group = {}
    rank = {g: i for i, g in enumerate(("neutral", "intensity", "team", "single"))}
    names = sorted({(rank.get(r["group"], 9), r["item"]) for r in rows if r["item"] != "catch"})
    for _, name in names:
        rs = [r for r in rows if r["item"] == name]
        score = float(np.mean([float(r["score"]) for r in rs]))
        shown = "  ".join(f"{r['base']}{'+' if int(r['sign']) > 0 else '-'} {r['seen']}"
                          f"({r['what'] or '-'})" for r in rs)
        print(f"{name:22s} {shown:58s} {score:9.2f}  {verdict(score)}")
        by_group.setdefault(rs[0]["group"], []).append(score)
    print("\nPer gruppo (media dei punteggi):")
    for g, scores in by_group.items():
        print(f"  {g:10s} {np.mean(scores):.2f}  ({len(scores)} mosse)")
    named = [int(r["what_ok"]) for r in rows if str(r.get("what_ok", "")) in ("0", "1")]
    if named:
        print(f"Che cosa e' cambiato, indovinato: {sum(named)}/{len(named)}")


# ---------------------------------------------------------------- piece 6: running the test
def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--block", type=int, choices=(1, 2, 3, 4), help="run only this block")
    p.add_argument("--summary", nargs="+", metavar="CSV", help="only print the summary of these runs")
    p.add_argument("--dry", action="store_true", help="do not send OSC (test without TouchDesigner)")
    p.add_argument("--auto", action="store_true", help="random answers (test only)")
    p.add_argument("--speedup", type=float, default=1.0, help="run faster than real time (test only)")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=7000)
    args = p.parse_args()

    if args.summary:
        files = [f for pattern in args.summary for f in sorted(glob.glob(pattern))]
        rows = [r for f in files for r in csv.DictReader(open(f, newline="", encoding="utf-8"))]
        print(f"File: {len(files)}")
        summarize(rows)
        return

    if args.dry:
        class DryRenderer:
            def send(self, action, t):
                pass
        renderer = DryRenderer()
    else:
        from renderers import OSCRenderer                 # needs python-osc, only for live runs
        renderer = OSCRenderer(args.host, args.port)

    items = build_items()
    blocks = make_plan(items)
    chosen = [args.block] if args.block else [1, 2, 3, 4]
    total = sum(len(blocks[b - 1]) for b in chosen)
    auto = random.Random(0) if args.auto else None
    player = Player(renderer, args.speedup)

    out = Path("runs") / f"visibility_s{SEED}_{datetime.now():%Y%m%d_%H%M%S}_{'b%d' % args.block if args.block else 'all'}.csv"
    out.parent.mkdir(exist_ok=True)
    print(__doc__.split("\n\n")[1])
    print(f"\nProve: {total} in {len(chosen)} blocchi. Risposte salvate in {out} (non aprirlo prima della fine).")
    if auto is None:
        input("TouchDesigner a schermo intero, poi premi Invio per iniziare... ")

    rows, n = [], 0
    try:
        with open(out, "w", newline="", encoding="utf-8") as f:
            writer = None
            for b in chosen:
                block = blocks[b - 1]
                look = base_look(*QUADRANTS[block[0]["base"]])
                follow = follow_time(look.deformation)
                print(f"\n=== Blocco {b}: nuovo aspetto di partenza, lascialo assestare ===")
                player.hold(look, max(20.0, 4 * follow))        # long settle after the change of base
                for i, trial in enumerate(block, 1):
                    n += 1
                    row = run_trial(player, trial, items, look, max(8.0, 2.5 * follow),
                                    f"Prova {n}/{total}", auto)
                    row.update(block=b, trial_in_block=i)
                    if writer is None:
                        writer = csv.DictWriter(f, fieldnames=list(row))
                        writer.writeheader()
                    writer.writerow(row)
                    f.flush()                                    # nothing lost if stopped
                    rows.append(row)
                if b != chosen[-1] and auto is None:
                    input("\nFine blocco. Pausa: premi Invio per continuare (Ctrl+C per fermarti)... ")
    except KeyboardInterrupt:
        print("\nTest interrotto: le prove finite sono salvate.")
    finally:
        player.move(player.smoother.state, VisualAction(), 1.0)  # back to neutral (all 0.5)
    summarize(rows)
    print(f"\nRisultati: {out}\nRiepilogo di piu' sessioni:  python check_visibility.py --summary runs/visibility_*.csv")


if __name__ == "__main__":
    main()
