from .reactive import ReactiveController
from .stateful import B_V1, BConfig, StatefulController

CONTROLLERS = {
    "A": ReactiveController,
    "B": StatefulController,   # DRAFT v0, for discussion
    "B1": lambda: StatefulController(B_V1),   # B v1 (sensitivity analysis, 2 Nov)
}

__all__ = ["ReactiveController", "StatefulController", "BConfig", "B_V1", "CONTROLLERS"]
