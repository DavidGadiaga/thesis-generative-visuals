"""Data passed between the stages.

Neither type knows about TouchDesigner or about how valence and arousal were
produced, which keeps the stages swappable.
"""

from dataclasses import dataclass, asdict, fields, replace


@dataclass(frozen=True)
class PerformanceFrame:
    """One snapshot of the performance.

    Features are normalised to fixed ranges so controllers never see raw units;
    tempo_bpm is the exception and carries its unit in the name.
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
    """Generic visual action, every value in [0, 1].

    The renderer owns the meaning: palette 0 is the cold, dark end of the artist's
    palette and 1 the warm, bright end.
    """
    density: float = 0.5
    speed: float = 0.5
    turbulence: float = 0.5
    palette: float = 0.5
    deformation: float = 0.5
    feedback: float = 0.5
    drift: float = 0.5       # how fast the composition evolves by itself (0 = still, 0.5 = original)

    def clipped(self) -> "VisualAction":
        """Copy with every value clipped to [0, 1]."""
        return VisualAction(**{k: _clip01(v) for k, v in asdict(self).items()})

    def as_dict(self) -> dict:
        return asdict(self)

    def blend(self, target: "VisualAction", alpha: float) -> "VisualAction":
        """Move a fraction alpha of the way towards target (0 keeps self, 1 jumps).

        Per call, so the glide depends on the frame rate; core.smoothing is the
        time-based version.
        """
        a = _clip01(alpha)
        return VisualAction(**{
            f.name: (1 - a) * getattr(self, f.name) + a * getattr(target, f.name)
            for f in fields(self)
        })


ACTION_NAMES = tuple(f.name for f in fields(VisualAction))
