"""The three contracts of the system.

    PerformanceSource  ->  Controller  ->  Renderer
    (Part I, real or       (A, B or C)     (TouchDesigner,
     simulated)                             console, file...)

Any source works with any controller, and any controller with any
renderer. Replacing the simulated Part I with the real one, or
TouchDesigner with another engine, means writing one new class.
"""

from abc import ABC, abstractmethod

from .types import PerformanceFrame, VisualAction


class PerformanceSource(ABC):
    """Gives the performance state at time t (seconds)."""

    @abstractmethod
    def read(self, t: float) -> PerformanceFrame:
        ...

    @property
    def duration(self) -> float:
        """Length in seconds; float('inf') for a live source."""
        return float("inf")


class Controller(ABC):
    """Decides the next visual action.

    It receives the latest performance frame and the current visual
    state (Z_t). A reactive controller ignores `current`; stateful and
    agentic controllers use it, together with any history they keep.
    """

    name: str = "controller"

    @abstractmethod
    def act(self, frame: PerformanceFrame, current: VisualAction) -> VisualAction:
        ...

    def reset(self) -> None:
        """Forget all history before a new run."""


class Renderer(ABC):
    """Turns a visual action into something visible (or loggable)."""

    @abstractmethod
    def send(self, action: VisualAction, t: float) -> None:
        ...

    def close(self) -> None:
        """Release connections or files."""
