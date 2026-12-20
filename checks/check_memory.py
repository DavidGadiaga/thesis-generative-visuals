"""Check C-5: episodic memory (sections, motifs), RETURN and IDENTITY.

    python -m checks.check_memory        # ~20 s

1. MOTIF = the look on screen the longest. Two made-up sections: one with a dominant look, one with
   four looks of equal length (a weak motif: it still picks one; its share is the diagnostic that
   "motif confidence" would use later, see conditionC_design.md).
2. SECTIONS. A scripted performance Q1 20 s -> Q3 spike 5 s -> Q1 15 s -> Q3 20 s -> Q1: which
   sections are stored, and which motif a returning emotion gets. The 5-s spike (a false alarm) is
   not stored, and after it the composition is still the motif: no RETURN needed.
3. RETURN and IDENTITY as plans: RETURN moves only the neutral layer to the motif (intensity kept,
   decoded emotion unchanged -> a neutral move for the critic); IDENTITY ranks the DEVELOP candidates
   by their distance from another emotion's motif.
4. THE AGENT'S DIARY with C_MEMORY on the first training A -> B -> A playlist of E4, with the section
   it is in; and the distances same / different emotion for C-layers vs C-memory on it.
5. One emotion only (the check_plan clip): C-memory takes exactly the same decisions as C-layers.
"""

import numpy as np

from controllers.agentic.agent import C_LAYERS, C_MEMORY, CreativeAgentController
from controllers.agentic.critic import Context, Critic
from controllers.agentic.decoder import DECODER, NEUTRAL, PURE_AROUSAL
from controllers.agentic.memory import EpisodicMemory, MemoryConfig, most_held
from controllers.agentic.planner import candidates, intensity_size, neutral_part
from controllers.agentic.world_model import WorldModel
from checks.check_plan import DIARY_CLIP, run
from core import VisualAction
from evaluation.evaluate_c_memory import aba_playlists, recall_distinct, sections
from evaluation.evaluate_emopia import frames_of
from sources.emopia import EmopiaSource

FPS = 30


def main():
    print("1. MOTIF = the look on screen the longest (one sample per second)")
    looks = [k * 0.05 * NEUTRAL["motion_trade"] for k in range(-2, 3)]
    for name, held in (("dominant look", (2, 2, 2, 2, 4)), ("no dominant look", (3, 3, 3, 3))):
        samples = [looks[i] for i, n in enumerate(held) for _ in range(n)]
        motif, n = most_held(samples, MemoryConfig().eps)
        which = int(np.argmin([np.abs(motif - x).max() for x in looks]))
        print(f"   {name:17s} seconds per look {held}: motif = look {which + 1}, on screen {n} of "
              f"{len(samples)} s ({n / len(samples):.0%})")

    print("\n2. SECTIONS (accepted emotion every second; the composition changes at 40 s)")
    mem = EpisodicMemory()
    comp_a, comp_b = 0.10 * NEUTRAL["colour_form"], -0.10 * NEUTRAL["texture_motion"]
    script = [((0.5, 0.5), 20, comp_a), ((-0.5, -0.5), 5, comp_a), ((0.5, 0.5), 15, comp_a),
              ((-0.5, -0.5), 20, comp_b), ((0.5, 0.5), 5, comp_b)]
    now = 0.0
    for (v, a), dur, comp in script:
        for _ in range(dur):
            if mem.observe(now, v, a, comp):
                m = mem.motif_for(mem.current.quadrant)
                note = "no motif yet" if m is None else (
                    f"motif remembered, composition {np.abs(m - comp).max():.3f} away -> "
                    f"{'RETURN' if np.abs(m - comp).max() > MemoryConfig().return_min else 'no RETURN needed'}")
                print(f"   {now:5.0f} s  new section {mem.current.quadrant}: {note}")
            now += 1.0
    print("   stored sections: " + ", ".join(f"{s.quadrant} {s.start:.0f}-{s.end:.0f} s (motif on screen "
                                           f"{s.held}/{len(s.samples)} s)" for s in mem.sections))
    print(f"   other emotions' motifs seen from Q1: {len(mem.other_motifs((1, 1)))} (the Q3 one)")

    print("\n3. RETURN and IDENTITY as plans")
    pc = C_MEMORY.planner
    now_comp = 0.12 * NEUTRAL["motion_trade"] + 0.05 * PURE_AROUSAL       # composition + intensity
    motif = 0.10 * NEUTRAL["colour_form"]
    ret = candidates(pc, "RETURN", 20.0, now_comp, [20.0], None, motif)[0]
    end = np.asarray(ret.end)
    print(f"   {ret.describe()}")
    print(f"      neutral layer -> motif: {np.abs(neutral_part(end) - motif).max():.1e}; intensity kept: "
          f"{intensity_size(end):.3f} (was {intensity_size(now_comp):.3f})")
    wm, critic = WorldModel(), Critic(C_MEMORY.critic)
    current, music = VisualAction(), (0.5, 0.0)
    hold_plan = candidates(pc, "HOLD", 20.0, now_comp, [20.0], None)[0]
    hold, base = wm.predict(20.0, current, (0.5, 0.5), music, hold_plan), wm.predict(20.0, current, (0.5, 0.5), music)
    v = critic.judge(ret, wm.predict(20.0, current, (0.5, 0.5), music, ret), hold, base, Context(20.0, (0.5, 0.5)))
    print(f"      critic: {'accepted' if v.ok else 'REJECTED ' + v.reason} (a neutral move: decoded emotion "
          f"changes by at most 0.05)")
    ctx = Context(20.0, (0.5, 0.5), avoid=(motif,))
    hold = wm.predict(20.0, current, (0.5, 0.5), music, candidates(pc, "HOLD", 20.0, motif, [20.0], None)[0])
    pool = candidates(pc, "DEVELOP", 20.0, motif, [20.0], None)
    scored = [(critic.judge(p, wm.predict(20.0, current, (0.5, 0.5), music, p), hold, base, ctx), p) for p in pool]
    scored = sorted(((v_, p) for v_, p in scored if v_.ok), key=lambda x: -x[0].score)
    print("   IDENTITY: DEVELOP candidates starting AT another emotion's motif, best 3 and worst 1 (valid ones):")
    for verdict, p in scored[:3] + scored[-1:]:
        print(f"      {p.describe().split(' in ')[0]:62s} identity {verdict.parts['identity']:.2f}  "
              f"score {verdict.score:.2f}")

    playlist = aba_playlists("train")[0]
    print(f"\n4. THE AGENT'S DIARY with C_MEMORY on {' -> '.join(playlist)} (first training A-B-A of E4)")
    src = EmopiaSource(playlist, seed=4000)
    frames, truth, _ = frames_of(src)
    agent, _, offs = run(frames, lambda: CreativeAgentController(C_MEMORY))
    print(f"   true emotion changes at {', '.join(f'{b:.1f} s' for b in src.boundaries)}")
    for d in agent.decisions:
        if d["action"] == "no valid plan":
            continue
        j = min(len(offs) - 1, int(round(d["t"] * FPS)))
        print(f"   {d['t']:5.1f} s  {d['plan'].split(' in ')[0]:84s} neutral {np.linalg.norm(neutral_part(offs[j])):.3f}")
    print("   stored: " + ", ".join(f"{s.quadrant} {s.start:.0f}-{s.end:.0f} s" for s in agent.memory.sections))
    secs, _ = sections(frames, truth)
    quads = [q for q, _ in secs]
    for name, cfg in (("C-layers", C_LAYERS), ("C-memory", C_MEMORY)):
        _, _, o = run(frames, lambda: CreativeAgentController(cfg))
        neu = np.array([neutral_part(x) for x in o])
        r, dd = recall_distinct([neu[idx].mean(0) for _, idx in secs], quads)
        print(f"   {name}: same emotion {r:.3f}, different emotions {dd:.3f} -> "
              f"{'same emotion looks MORE alike' if r < dd else 'same emotion does NOT look more alike'}")

    print(f"\n5. ONE EMOTION ONLY ({DIARY_CLIP}): C-memory vs C-layers")
    src = EmopiaSource([DIARY_CLIP], seed=2000)
    frames, _, _ = frames_of(src)
    a, _, oa = run(frames, lambda: CreativeAgentController(C_LAYERS))
    b, _, ob = run(frames, lambda: CreativeAgentController(C_MEMORY))
    same = [x["plan"] for x in a.decisions] == [x["plan"] for x in b.decisions]
    print(f"   same decisions: {same}; biggest offset difference {np.abs(oa - ob).max():.1e} -> "
          f"{'OK' if same and np.abs(oa - ob).max() < 1e-12 else 'CHECK!'}")


if __name__ == "__main__":
    main()
