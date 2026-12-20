from .reactive import ReactiveController
from .stateful import B_ROBUST_ALT, B_V1, BConfig, StatefulController

CONTROLLERS = {
    "A": ReactiveController,
    "B": StatefulController,   # draft v0
    "B1": lambda: StatefulController(B_V1),            # frozen B v1, selected before the holdout (F36)
    "Brob": lambda: StatefulController(B_ROBUST_ALT),  # secondary robustness alternative (F35)
}

__all__ = ["ReactiveController", "StatefulController", "BConfig", "B_V1", "B_ROBUST_ALT", "CONTROLLERS"]
