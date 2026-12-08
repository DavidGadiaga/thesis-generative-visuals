from .reactive import ReactiveController
from .stateful import B_ROBUST_ALT, B_V1, BConfig, StatefulController

CONTROLLERS = {
    "A": ReactiveController,
    "B": StatefulController,   # DRAFT v0, for discussion
    "B1": lambda: StatefulController(B_V1),            # B v1 = minimal change (F36)
    "Brob": lambda: StatefulController(B_ROBUST_ALT),  # secondary robustness-oriented alternative
}

__all__ = ["ReactiveController", "StatefulController", "BConfig", "B_V1", "B_ROBUST_ALT", "CONTROLLERS"]
