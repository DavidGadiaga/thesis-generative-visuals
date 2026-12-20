"""F64 check: the intensity direction PURE_AROUSAL + beta * texture_motion (beta 0 = as frozen).

    python -m checks.check_intensity_beta

1. The decoded change of BUILD is the same for every beta (D of texture_motion is 0).
2. The split of the offsets into composition (neutral) and temporary intensity is exact for every beta:
   a composition plus a BUILD gives back the same composition and the same BUILD.
3. RESOLVE removes the whole BUILD (turbulence part included) and keeps the composition.
4. On real training songs with beta > 0: after every RESOLVE the temporary layer is gone, and what
   memory stores contains no decoded emotion.
5. C-multi v1.2 (the composition stays in range by itself) on the same songs with beta 1.0: the
   composition never leaves the range, so the intensity layer can always be removed (v1.1 for contrast).
"""

import numpy as np

from controllers.agentic.agent import C_MEMORY, CreativeAgentController
from controllers.agentic.decoder import CONTROLS, DECODER, NEUTRAL, PURE_AROUSAL
from controllers.agentic.planner import (PlannerConfig, candidates, intensity_direction, intensity_part,
                                         neutral_part)

BETAS = (0.0, 0.5, 0.8, 1.0, 1.2)
TURB = CONTROLS.index("turbulence")


def visible_sizes():
    print("1. BUILD per beta: decoded change and control change (build steps 0.05 / 0.10)")
    for beta in BETAS:
        w = intensity_direction(beta)
        dec = DECODER @ w
        print(f"   beta {beta:.1f}: decoded {np.round(dec, 6)}  turbulence {0.05 * w[TURB]:.3f} / "
              f"{0.10 * w[TURB]:.3f}  speed {0.10 * w[CONTROLS.index('speed')]:+.4f}  "
              f"deformation {0.10 * w[CONTROLS.index('deformation')]:.3f}")
        assert np.allclose(dec, [0.0, 1.0], atol=1e-12)


def exact_split():
    print("2. Split of composition + BUILD (largest error over 2,000 random cases)")
    rng = np.random.default_rng(0)
    dirs = list(NEUTRAL.values())
    for beta in BETAS:
        worst = 0.0
        for _ in range(2000):
            comp = sum(rng.uniform(-0.12, 0.12) * d for d in dirs)
            build = rng.uniform(-0.15, 0.15) * intensity_direction(beta)
            o = comp + build
            worst = max(worst, np.abs(neutral_part(o, beta) - comp).max(),
                        np.abs(intensity_part(o, beta) - build).max())
        print(f"   beta {beta:.1f}: {worst:.2e}")
        assert worst < 1e-12


def resolve_removes_all():
    print("3. RESOLVE after BUILD 0.10 on a composition (texture_motion +0.06)")
    comp = 0.06 * NEUTRAL["texture_motion"]
    for beta in BETAS:
        cfg = PlannerConfig(layered=True, build_steps=(0.05, 0.10), intensity_beta=beta)
        o = np.array(candidates(cfg, "BUILD", 10.0, comp, [10.0], None)[1].end)   # the 0.10 step
        end = np.array(candidates(cfg, "RESOLVE", 20.0, o, [20.0], None)[0].end)
        print(f"   beta {beta:.1f}: turbulence after BUILD {o[TURB]:+.3f}, after RESOLVE {end[TURB]:+.3f} "
              f"(composition {comp[TURB]:+.3f}); left over {np.abs(end - comp).max():.1e}")
        assert np.abs(end - comp).max() < 1e-12


def on_songs():
    """Check 4: C v1 with beta 1.0 on three training A-B-A playlists. Prints the largest intensity
    left at the end of every RESOLVE (should be about 0) and the largest decoded emotion of a
    stored motif (should be about 0: motifs are neutral).
    """
    print("4. Training songs, C v1 with beta 1.0: temporary layer at the end of each RESOLVE; memory")
    from dataclasses import replace
    import re
    from evaluation import evaluate_c as E
    from evaluation import evaluate_c_memory as EM
    from sources.emopia import EmopiaSource
    E.CONFIGS["C v1 beta 1.0"] = replace(C_MEMORY, planner=replace(C_MEMORY.planner, intensity_beta=1.0))
    for i, playlist in enumerate(EM.aba_playlists("train")[:3]):
        frames, _, _ = EM.frames_of(EmopiaSource(playlist, seed=7000 + i))
        ctrl, _, offs = E.run(frames, "C v1 beta 1.0")
        t = np.array([f.t for f in frames])
        left = []
        for d in ctrl.decisions:
            m = re.match(r"RESOLVE .* in ([0-9.]+) s from ([0-9.]+) s", d.get("plan", ""))
            if m:
                j = int(np.searchsorted(t, float(m.group(2)) + float(m.group(1))))
                if j < len(t):
                    left.append(float(np.abs(intensity_part(offs[j], 1.0)).max()))
        motifs = [s.motif for s in ctrl.memory.sections if s.motif is not None]
        dec = max((float(np.abs(DECODER @ m).max()) for m in motifs), default=0.0)
        builds = sum(d.get("plan", "").startswith("BUILD") for d in ctrl.decisions)
        print(f"   playlist {i + 1}: BUILD {builds}, RESOLVE {len(left)}, largest temporary left at a "
              f"RESOLVE end {max(left, default=0.0):.3f}; motifs {len(motifs)}, largest decoded emotion "
              f"in a motif {dec:.1e}")


def team_range():
    """Check 5: C-multi v1.1 and v1.2 with beta 1.0 on three training playlists, frame by frame.
    Prints the largest composition offset (offsets minus intensity layer); asserts v1.2 keeps it
    within max_offset 0.20 so the layer stays removable.
    """
    print("5. Training songs, beta 1.0: largest composition (offsets - intensity layer); range 0.20")
    from dataclasses import replace
    from evaluation import evaluate_c as E
    from evaluation import evaluate_c_memory as EM
    from controllers.agentic.team import C_MULTI_V11, C_MULTI_V12
    from core import Smoother, VisualAction
    from sources.emopia import EmopiaSource
    for name, cfg in (("C-multi v1.1", C_MULTI_V11), ("C-multi v1.2", C_MULTI_V12)):
        E.CONFIGS[f"{name} beta 1.0"] = replace(cfg, planner=replace(cfg.planner, intensity_beta=1.0))
    for i, playlist in enumerate(EM.aba_playlists("train")[:3]):
        frames, _, _ = EM.frames_of(EmopiaSource(playlist, seed=7000 + i))
        line = []
        for name in ("C-multi v1.1", "C-multi v1.2"):
            ctrl = E.make(f"{name} beta 1.0")
            ctrl.reset()
            smoother, current, worst = Smoother(), VisualAction(), 0.0
            for f in frames:
                current = smoother(ctrl.act(f, current), f.t)
                comp = ctrl.plan.offsets_at(f.t) - ctrl.iplan.offsets_at(f.t)
                worst = max(worst, float(np.abs(comp).max()))
            line.append(f"{name} {worst:.3f}")
            if name == "C-multi v1.2":
                assert worst <= 0.20 + 1e-9
        print(f"   playlist {i + 1}: " + ", ".join(line))


if __name__ == "__main__":
    visible_sizes()
    exact_split()
    resolve_removes_all()
    on_songs()
    team_range()
    print("OK")
