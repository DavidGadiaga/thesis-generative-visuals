from .reactive import ReactiveController
from .stateful import StatefulController

CONTROLLERS = {
    "A": ReactiveController,
    "B": StatefulController,   # DRAFT v0, for discussion
}

__all__ = ["ReactiveController", "StatefulController", "CONTROLLERS"]
