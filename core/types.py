"""Data that flows through the system.

PerformanceFrame  : what Part I delivers (real or simulated) at time t.
VisualAction      : what a controller (A, B or C) asks the visuals to do.

Neither type knows anything about TouchDesigner or about how the
valence/arousal was produced. That is what keeps the parts swappable.
"""

from dataclasses import dataclass, asdict, fields, replace


@dataclass(frozen=True)
class PerformanceFrame:
    """One snapshot of the performance.

    Affect comes from Part I (simulated for now); the musical features
    come from the audio. Features are normalised to fixed ranges so
    controllers never need the original units; tempo is the one
    exception and keeps its unit in the name.
    """
    t: float                 # seconds since the start of the piece
    valence: float           # [-1, 1]  negative ... positive
    arousal: float           # [-1, 1]  calm ... intense
    loudness: float = 0.0    # [0, 1]   RMS, normalised
    onset: float = 0.0       # [0, 1]   onset strength in this frame
    tempo_bpm: float = 0.0   # beats per minute, 0 if unknown
    brightness: float = 0.0  # [0, 1]   spectral centroid, normalised


def _clip01(x: float) -> float:
    return 0.0 if x < 0.0 else 1.0 if x > 1.0 else x


@dataclass(frozen=True)
class VisualAction:
    """The generic visual action vector, every value in [0, 1].

    The meaning of each value is decided by the artist inside the
    renderer. For example, palette = 0 is the cold/dark end of the
    artist's palette and palette = 1 the warm/bright end.
    """
    density: float = 0.5
    speed: float = 0.5
    turbulence: float = 0.5
    palette: float = 0.5
    deformation: float = 0.5
    feedback: float = 0.5
    drift: float = 0.5       # how fast the composition evolves by itself (0 = still, 0.5 = original)

    def clipped(self) -> "VisualAction":
        """Return a copy with every value forced into [0, 1]."""
        return VisualAction(**{k: _clip01(v) for k, v in asdict(self).items()})

    def as_dict(self) -> dict:
        return asdict(self)

    def blend(self, target: "VisualAction", alpha: float) -> "VisualAction":
        """Move a fraction alpha of the way towards target.

        alpha = 0 keeps self, alpha = 1 jumps to target. The fast loop
        will use this to glide smoothly towards the agents' targets.
        """
        a = _clip01(alpha)
        return VisualAction(**{
            f.name: (1 - a) * getattr(self, f.name) + a * getattr(target, f.name)
            for f in fields(self)
        })


ACTION_NAMES = tuple(f.name for f in fields(VisualAction))
