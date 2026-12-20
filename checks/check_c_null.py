"""C-null must be EXACTLY B (step C-2).

    python check_c_null.py

C-null = the agent with every ability switched off. It runs B's perception, A's mapping and
adds zero offsets, so every control it sends must be identical to B v1's, frame by frame, and
B's HOLD/TRACK modes must be identical too. Checked on:
  - every synthetic scenario, seeds 0-2 (same runs as Evaluation v1.1)
  - 21 EMOPIA clips and 10 natural transitions (real music, real onsets -> the beat tracker runs)
Any difference > 0 means the skeleton changed something it should not.
"""

from evaluation.compare_conditions import simulate
from controllers import B_V1, StatefulController
from controllers.agentic.agent import C_NULL, CreativeAgentController
from core import ACTION_NAMES, VisualAction
from evaluation.evaluate_emopia import drive, frames_of
from sources import SCENARIOS
from sources.emopia import EmopiaSource, load_clips, transition_pairs


def make_b():
    return StatefulController(B_V1)


def make_c_null():
    return CreativeAgentController(C_NULL)


def biggest_difference(sent_b, sent_c):
    return max(abs(getattr(x, ch) - getattr(y, ch)) for x, y in zip(sent_b, sent_c) for ch in ACTION_NAMES)


def main():
    worst, mode_mismatch, runs = 0.0, 0, 0

    for name in SCENARIOS:
        d_name = 0.0
        for seed in (0, 1, 2):
            rows_b = simulate(name, make_b, seed=seed)
            rows_c = simulate(name, make_c_null, seed=seed)
            d = biggest_difference([r[3] for r in rows_b], [r[3] for r in rows_c])
            m = sum(rb[4][dim]["mode"] != rc[4][dim]["mode"]
                    for rb, rc in zip(rows_b, rows_c) for dim in ("valence", "arousal"))
            d_name = max(d_name, d)
            worst, mode_mismatch, runs = max(worst, d), mode_mismatch + m, runs + 1
        print(f"  scenario {name:12s} seeds 0-2   biggest difference {d_name:.1e}")

    clips = sorted(c.id for c in load_clips().values() if not c.conflict)[::50]
    playlists = [[c] for c in clips] + [list(p) for p in transition_pairs()["natural"][:10]]
    for i, playlist in enumerate(playlists):
        frames, _, _ = frames_of(EmopiaSource(playlist, seed=2000 + i))
        sent_b, modes_b = drive(frames, make_b, None)
        sent_c, modes_c = drive(frames, make_c_null, None)
        d = biggest_difference(sent_b, sent_c)
        m = sum(x != y for x, y in zip(modes_b, modes_c))
        worst, mode_mismatch, runs = max(worst, d), mode_mismatch + m, runs + 1
    print(f"  EMOPIA {len(clips)} clips + 10 transitions   biggest difference so far {worst:.1e}")

    # the music state is alive inside C-null (it just has no effect yet): show its last estimate
    src = EmopiaSource(playlists[0], seed=0)
    c = make_c_null()
    current = VisualAction()
    for f in frames_of(src)[0]:
        current = c.act(f, current)
    known = [b for b in c.beat_log if b.known]
    print(f"  inside C-null on {playlists[0][0]}: beat known at {len(known)}/{len(c.beat_log)} slow ticks, "
          f"median {sorted(60 / b.period for b in known)[len(known) // 2]:.0f} BPM")

    print(f"\n{runs} runs. Biggest difference in any control, any frame: {worst}")
    print(f"Frames with a different HOLD/TRACK mode: {mode_mismatch}")
    print("C-null == B: OK" if worst == 0.0 and mode_mismatch == 0 else "C-null != B: SOMETHING CHANGED")


if __name__ == "__main__":
    main()