"""Contracts between the three stages: PerformanceSource -> Controller -> Renderer.

Any source works with any controller and any renderer, so swapping the simulated
estimator for the real one, or TouchDesigner for another engine, is one new class.
"""

from abc import ABC, abstractmethod

from .types import PerformanceFrame, VisualAction


class PerformanceSource(ABC):
    """Performance state at time t (seconds)."""

    @abstractmethod
    def read(self, t: float) -> PerformanceFrame:
        ...

    @property
    def duration(self) -> float:
        """Length in seconds; float('inf') for a live source."""
        return float("inf")


class Controller(ABC):
    """Decides the next visual action.

    `current` is the visual state Z_t: reactive controllers ignore it, stateful and
    agentic ones combine it with the history they keep.
    """

    name: str = "controller"

    @abstractmethod
    def act(self, frame: PerformanceFrame, current: VisualAction) -> VisualAction:
        ...

    def reset(self) -> None:
        """Forget all history before a new run."""


class Renderer(ABC):
    """Turns a visual action into something visible or logged."""

    @abstractmethod
    def send(self, action: VisualAction, t: float) -> None:
        ...

    def close(self) -> None:
        """Release connections or files."""
