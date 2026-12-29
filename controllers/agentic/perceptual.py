"""C-neural v1 (step 5, F69 in notes/thesis_findings.md): C v1 judging its plans on the predicted image.

Everything of C v1 (C_MEMORY) is kept: perception, goals, candidates, beat timing, memory, the hard rules and
the score. Two things change, both inside the critic, which now looks at what the viewer will see:
    goal of DEVELOP and CONTRAST   the visible change V: how far the plan moves the predicted image away from
                                   hold, above the image's own variation (C v1: how far the controls move)
    image limits                   a new plan may not push the predicted image out of the range the
                                   controllers produce ("too full", "empty") further than hold already is;
                                   the running plan is not re-judged by them (F69 amendment, 25 Dec)
How one prediction is made: the hand-built world model still simulates the controls over the plan (smoother
included); they are appended to the last 5 s of controls actually on screen and cut to the 5 s window that
ends where the plan ends; the final model of F68 (15 TemporalCNN fold models) predicts the qualities of that
window, member by member. The numbers below were fixed in F69 from training data only; nothing is tuned here.
"""

from collections import Counter, deque

import numpy as np

from controllers.agentic.agent import C_MEMORY, CreativeAgentController
from controllers.agentic.critic import Critic, Verdict
from controllers.agentic.decoder import CONTROLS as WORLD_CONTROLS
from neural.final_model import FinalModel

MODEL_CONTROLS = ("density", "speed", "turbulence", "palette", "deformation")   # the dataset's order
TO_MODEL = [WORLD_CONTROLS.index(c) for c in MODEL_CONTROLS]   # the world model uses another order
W, STEP = 50, 0.1                                            # the model's window: 5 s at 10 per second
QUALITIES = ("brightness", "density", "warmth", "folds", "opening", "depth", "motion", "jerk", "evolution")
CRITIC_QUALITIES = ("brightness", "density", "warmth", "folds", "depth", "motion", "evolution")   # F68
IDX = [QUALITIES.index(q) for q in CRITIC_QUALITIES]
# F69: the image's own variation (residual sd on the controllers' rows, out of fold) and the 5-95% range
SIGMA = {"TemporalCNN": np.array([0.0155, 0.0797, 0.0123, 0.0076, 0.0937, 0.0093, 0.0184]),
         "LightGBM": np.array([0.0155, 0.0796, 0.0111, 0.0077, 0.0939, 0.0093, 0.0188])}   # C-neural-LGBM, T5
LOW = np.array([0.077, 0.356, -0.108, 0.026, 0.608, 0.020, 0.045])
HIGH = np.array([0.237, 0.849, 0.113, 0.064, 0.995, 0.086, 0.144])
DEVELOPMENT = ("DEVELOP", "CONTRAST")
_LOADED = {}                                                 # (model, device) -> FinalModel, once per process


def final_model(name: str, device: str) -> FinalModel:
    """The final model, loaded once per process: an evaluation creates a controller for every clip."""
    if (name, device) not in _LOADED:
        _LOADED[name, device] = FinalModel(name, device)
    return _LOADED[name, device]


def visible_change(plan_m: np.ndarray, hold_m: np.ndarray, sigma: np.ndarray) -> float:
    """V of F69: the change a plan makes to the predicted image, in units of the image's own variation.

    Prudence: only the part of the change the members agree on counts (the mean difference minus its
    spread), so a change one member sees and the others do not is worth little.

    Args:
        plan_m, hold_m: members x 7, the predicted critic qualities at the end of the plan, with the plan
            and with hold (current offsets kept).
        sigma: (7,) the image's own variation of each quality.

    Returns:
        The largest over the qualities; 1 means one sigma above the image's own variation.
    """
    diff = plan_m - hold_m                                       # members x 7
    mean_diff = np.mean(diff, axis=0)
    sd_diff = np.std(diff, axis=0)
    v = np.maximum(0, np.abs(mean_diff) - sd_diff) / sigma
    return float(np.max(v))


def beyond(q: np.ndarray, low: np.ndarray, high: np.ndarray) -> np.ndarray:
    """How far each quality lies outside [low, high]: 0 inside, the distance to the nearest limit outside."""
    return np.maximum(q - high, 0) + np.maximum(low - q, 0)     # at most one side is positive


class PerceptualCritic(Critic):
    """C v1's critic with the two changes of F69; every other rule and score term is inherited."""

    def __init__(self, config, model: FinalModel, history, sigma: np.ndarray):
        super().__init__(config)
        self.model, self.history, self.sigma = model, history, sigma
        self.image_rejected = Counter()          # quality -> plans rejected by the image limits (reported in T2)
        self.visible = []                        # (goal, V) of every development plan that reached the image test

    def _windows(self, predictions, end: float) -> np.ndarray:
        """One 5 s window per prediction, ending at `end`: the controls on screen, then the simulated ones."""
        past = self.history()
        out = []
        for pred in predictions:
            future = pred.controls[pred.times <= end + 1e-9][:, TO_MODEL]
            window = np.concatenate([past, future])[-W:]
            if len(window) < W:                                 # first seconds of a run: oldest value held
                window = np.concatenate([np.repeat(window[:1], W - len(window), axis=0), window])
            out.append(window)
        return np.stack(out).astype(np.float32)

    def judge(self, plan, pred, hold, baseline, ctx) -> Verdict:
        """C v1's verdict, then the image limits and, for DEVELOP and CONTRAST, the goal on the image."""
        verdict = super().judge(plan, pred, hold, baseline, ctx)
        if not verdict.ok:
            return verdict
        end = min(plan.start + plan.duration, float(pred.times[-1]))
        members = self.model.predict_members(self._windows((pred, hold), end))[:, :, IDX]   # members x 2 x 7
        p, h = members[:, 0], members[:, 1]
        worse = beyond(p.mean(0), LOW, HIGH) - beyond(h.mean(0), LOW, HIGH)
        choosing = plan is not ctx.current_plan        # F69 amendment: the running plan is not re-judged here
        if choosing and worse.max() > 1e-9:
            q = CRITIC_QUALITIES[int(worse.argmax())]
            self.image_rejected[q] += 1
            return Verdict(False, float("-inf"), f"image: {q} pushed out of the controllers' range", {})
        if plan.goal not in DEVELOPMENT:
            return verdict
        v = visible_change(p, h, self.sigma)
        self.visible.append((plan.goal, v))
        goal = min(1.0, v)
        score = verdict.score + self.cfg.w_goal * (goal - verdict.parts["goal"])   # only the goal term changes
        return Verdict(True, score, "ok", {**verdict.parts, "goal": goal, "visible": v})


class CNeuralController(CreativeAgentController):
    """C v1 with the perceptual critic: C-neural v1 of F69."""

    name = "C_neural"

    def __init__(self, config=C_MEMORY, model: str = "TemporalCNN", device: str = "cpu"):
        self.model_name = model
        self._final = final_model(model, device)
        self._shown = deque(maxlen=W)
        super().__init__(config)

    def reset(self) -> None:
        super().reset()
        self._shown.clear()
        self._next_sample = 0.0
        self._critic = PerceptualCritic(self.config.critic, self._final, self._history, SIGMA[self.model_name])

    def _history(self) -> np.ndarray:
        return np.array(self._shown, np.float32).reshape(-1, len(MODEL_CONTROLS))

    def act(self, frame, current):
        """Keeps the controls on screen 10 times a second, as the dataset was sampled, then acts as C v1."""
        if frame.t >= self._next_sample:
            self._shown.append([getattr(current, c) for c in MODEL_CONTROLS])
            while self._next_sample <= frame.t:
                self._next_sample += STEP
        return super().act(frame, current)
