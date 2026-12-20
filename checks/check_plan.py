"""Check C-4 as a whole: does the agent now develop the visuals, without breaking B's strengths?

    python -m checks.check_plan          # ~1 min

1. THE AGENT'S DIARY: every decision on one long EMOPIA clip (86 s, one emotion), readable.
2. FIRST NUMBERS on 51 steady EMOPIA clips (every 20th clean clip), from 5 s to 0.5 s before
   the end, B v1 vs C-beat vs C-plan (same music, same noise):
   offsets       C's deliberate development: mean size of its offsets and how far they travel
                 per minute (0 for B by definition)
   diversity     Vendi score of the visual states (5 controls, every 0.5 s), Gaussian kernel
                 sigma 0.05: the "effective number of different looks" in the clip. Never used by
                 the critic, so it is an independent measure. B also varies (music, false alarms).
   readable      share of frames whose decoded emotion keeps the right quadrant and stays
                 within 0.25 of the true emotion (guard rail, see check_decoder.py)
   music r       correlation between the fast parts (what is left after a 1 s moving average)
                 of sent and ideal speed / density: does the music still come through? The slow
                 plans are removed by the moving average, so they are not counted as errors.
   jitter        std of the fast part of palette (palette has no music: pure nervousness)
   decisions     plans adopted per minute, and how they were chosen
This is a preview; the full evaluation (all clips, transitions, bootstrap) is the next step.
"""

import statistics
from collections import Counter

import numpy as np

from controllers import B_V1, StatefulController
from controllers.agentic.agent import C_BEAT, C_PLAN, CreativeAgentController
from controllers.agentic.decoder import CONTROLS, decode_action, readable
from core import Smoother, VisualAction
from evaluation.evaluate_emopia import frames_of
from sources.emopia import EmopiaSource, load_clips

FPS = 30
DIARY_CLIP = "Q2_9v2WSpn4FCw_6"


def run(frames, make):
    ctrl = make()
    ctrl.reset()
    smoother, current, sent, offsets = Smoother(), VisualAction(), [], []
    for f in frames:
        current = smoother(ctrl.act(f, current), f.t)
        sent.append(current)
        off = ctrl.info.get("agent", {}).get("offsets", {})
        offsets.append([off.get(c, 0.0) for c in CONTROLS])
    return ctrl, sent, np.array(offsets)


def fast(x):
    """What is left after a 1 s centred moving average."""
    x = np.asarray(x)
    k = np.ones(FPS + 1) / (FPS + 1)
    return x - np.convolve(x, k, mode="same")


def vendi(x, sigma=0.05):
    """Vendi score (Friedman & Dieng 2023): exp of the entropy of the eigenvalues of K/n."""
    d2 = ((x[:, None, :] - x[None, :, :]) ** 2).sum(-1)
    lam = np.linalg.eigvalsh(np.exp(-d2 / (2 * sigma ** 2)) / len(x))
    lam = lam[lam > 1e-12]
    return float(np.exp(-(lam * np.log(lam)).sum()))


def main():
    src = EmopiaSource([DIARY_CLIP], seed=2000)
    frames, _, _ = frames_of(src)
    agent, _, _ = run(frames, lambda: CreativeAgentController(C_PLAN))
    print(f"1. THE AGENT'S DIARY on {DIARY_CLIP} ({src.duration:.0f} s, one emotion all along)")
    for d in agent.decisions:
        score = "" if d["score"] is None else f"score {d['score']:.2f}"
        print(f"   {d['t']:5.1f} s  {d['goal']:10s} {d['action']:35s} {d['plan']}   {score} "
              f"({d['candidates']} candidates, {d['rejected']} rejected)")

    conditions = {"B v1": lambda: StatefulController(B_V1),
                  "C-beat": lambda: CreativeAgentController(C_BEAT),
                  "C-plan": lambda: CreativeAgentController(C_PLAN)}
    clips = sorted(c.id for c in load_clips().values() if not c.conflict)[::20]
    res = {name: {k: [] for k in ("off_size", "off_path", "vendi", "readable", "r_spd", "r_den", "jitter")}
           for name in conditions}
    actions, goals, adopted, minutes = Counter(), Counter(), 0, 0.0
    for i, cid in enumerate(clips):
        src = EmopiaSource([cid], seed=2000 + i)
        frames, truth, ideals = frames_of(src)
        keep = [j for j, f in enumerate(frames) if 5 <= f.t <= frames[-1].t - 0.5]
        for name, make in conditions.items():
            ctrl, sent, offs = run(frames, make)
            r = res[name]
            o = offs[keep]
            r["off_size"].append(float(np.linalg.norm(o, axis=1).mean()))
            r["off_path"].append(float(np.abs(np.diff(o, axis=0)).sum() / ((len(keep) / FPS) / 60)))
            states = np.array([[getattr(sent[j], c) for c in CONTROLS] for j in keep[::FPS // 2]])
            r["vendi"].append(vendi(states))
            r["readable"].append(statistics.mean(
                readable(decode_action(sent[j], frames[j].loudness, frames[j].onset), truth[j], radius=0.25)
                for j in keep))
            for key, ch in (("r_spd", "speed"), ("r_den", "density")):
                s_ = fast([getattr(x, ch) for x in sent])[keep]
                g = fast([getattr(x, ch) for x in ideals])[keep]
                r[key].append(float(np.corrcoef(s_, g)[0, 1]))
            r["jitter"].append(float(np.std(fast([x.palette for x in sent])[keep])))
            if name == "C-plan":
                minutes += frames[-1].t / 60
                for d in ctrl.decisions:
                    actions[d["action"].split(" (")[0]] += 1
                    goals[d["goal"]] += 1
                    adopted += d["action"] != "no valid plan"

    print(f"\n2. FIRST NUMBERS on {len(clips)} steady EMOPIA clips (median over clips)")
    print(f"   {'':8s}{'offset size':>12s}{'offset path/min':>16s}{'diversity':>11s}{'readable':>10s}"
          f"{'music r spd':>13s}{'music r den':>13s}{'jitter pal':>12s}")
    for name, r in res.items():
        print(f"   {name:8s}{statistics.median(r['off_size']):12.3f}{statistics.median(r['off_path']):16.2f}"
              f"{statistics.median(r['vendi']):11.2f}{statistics.median(r['readable']):10.1%}"
              f"{statistics.median(r['r_spd']):13.3f}{statistics.median(r['r_den']):13.3f}"
              f"{statistics.median(r['jitter']):12.4f}")
    print(f"\n   C-plan decisions: {adopted / minutes:.1f} plans adopted per minute")
    print("   goals:   " + ", ".join(f"{g} {n}" for g, n in goals.most_common()))
    print("   actions: " + ", ".join(f"{a} {n}" for a, n in actions.most_common()))


if __name__ == "__main__":
    main()