from .reactive import ReactiveController
from .stateful import BConfig, StatefulController

CONTROLLERS = {
    "A": ReactiveController,
    "B": StatefulController,   # DRAFT v0, for discussion
}

__all__ = ["ReactiveController", "StatefulController", "BConfig", "CONTROLLERS"]
