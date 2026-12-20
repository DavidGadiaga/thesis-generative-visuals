"""Condition C: the creative agent (C-single), with C-2 skeleton, C-3 beat timing, C-4 planning.

The agent sits on top of B: B's perception is reused unchanged and only an agent layer is
added. Every frame (30 fps):

  1. perception   B v1's two _Dimension objects give accepted (valence, arousal) and
                  HOLD/TRACK. Same code and numbers as B, so C never second-guesses B.
  2. music state  onset envelope to AttackDetector to BeatTracker, past only.
  3. slow loop    every `replan_every` s the agent may adopt a plan (C-null only updates
                  the beat estimate). Planning: goal manager, planner candidates, world model
                  (5 s ahead), critic, then commitment (keep the current plan unless a new one
                  is clearly better or the current one became unsafe). Every decision goes to
                  `decisions`. C-4.1 (C_LAYERS) splits the offsets into a neutral creative layer
                  and a temporary intensity layer (planner.py, "Two layers").
  4. commit       which emotion is shown now. Without beat timing, B's accepted emotion at
                  once. With beat timing (C-3), a change B starts (HOLD to TRACK) is held until
                  the next predicted beat if the estimate is trusted (confidence >=
                  beat_min_confidence) and the beat is within beat_wait_max s; otherwise shown
                  at once.
  5. fast path    A's formulas(shown emotion, current music) + plan offsets, then the shared
                  smoother outside, same for A, B and C.

With every ability off (C_NULL) the output is exactly B's: same perception, same mapping,
zero offsets, verified frame by frame by checks/check_c_null.py. Whatever C does differently
comes from the agent layer only.
"""

from collections import deque
from dataclasses import dataclass, fields, replace

import numpy as np

from core import Controller, PerformanceFrame, VisualAction
from controllers.reactive import ReactiveController
from controllers.stateful import B_V1, BConfig, _Dimension   # B's perception, reused as is
from .beat import NO_BEAT, AttackDetector, BeatTracker
from .critic import Context, Critic, CriticConfig, RandomChoiceCritic
from .memory import EpisodicMemory, MemoryConfig
from .plan import ZERO, Plan
from .planner import PlannerConfig, candidates, choose_goal, intensity_size, neutral_part
from .world_model import WorldModel


@dataclass(frozen=True)
class AgentConfig:
    """All of C's numbers; engineering starting values (notes/conditionC_design.md)."""
    replan_every: float = 1.0          # s between two slow decisions
    horizon: float = 5.0               # s a plan looks ahead
    beat_wait_max: float = 0.6         # s, the longest a transition may wait for a beat
    beat_min_confidence: float = 0.6   # below this the beat estimate is not trusted
    beat_window: float = 3.0           # s of past attacks the agent's beat tracker uses
    beat_confidence_window: float = 2.0  # s: confidence from the recent grid only (step C-3)
    # abilities; all off is C-null, identical to B
    beat_timing: bool = False
    planning: bool = False
    planner: PlannerConfig = PlannerConfig()
    critic: CriticConfig = CriticConfig()
    # C-4 ablations, each removes one ability
    use_critic: bool = True            # False: random choice among the candidates, no safety rules
    naive_world_model: bool = False    # True: predictions assume the visuals jump to the target
    # C-5: episodic memory (sections, motifs, RETURN) and a machine-independent tie-break
    use_memory: bool = False
    memory: MemoryConfig = MemoryConfig()
    tie_tolerance: float = 0.0         # a candidate must beat the best so far by more than this


C_NULL = AgentConfig()
C_BEAT = AgentConfig(beat_timing=True)                  # C-3: only beat timing switched on
C_PLAN = AgentConfig(beat_timing=True, planning=True)   # C-4: + planning
C_PLAN_NO_CRITIC = AgentConfig(beat_timing=True, planning=True, use_critic=False)        # ablation
C_PLAN_NAIVE_WM = AgentConfig(beat_timing=True, planning=True, naive_world_model=True)   # ablation
# C-4.1 (F51, F52): BUILD becomes a temporary intensity layer that RESOLVE removes when the music
# stops rising. Intensity budget 0.10 = readability radius 0.25 minus B's own error (p90 0.15,
# training songs). Chosen on training songs, confirmed on held-out songs (E3b).
C_LAYERS = AgentConfig(beat_timing=True, planning=True,
                       planner=PlannerConfig(layered=True, build_steps=(0.05, 0.10)),
                       critic=CriticConfig(radius_intensity=0.10, desired_arousal=0.10))
# C-5: C-4.1 plus episodic memory (RETURN and IDENTITY). Ties go to the first candidate in the
# fixed order, so runs match across machines (tie_tolerance, F54).
C_MEMORY = replace(C_LAYERS, use_memory=True, tie_tolerance=1e-9,
                   critic=replace(C_LAYERS.critic, w_identity=0.5))
# ablations of C-5 (E4)
C_RETURN_ONLY = replace(C_MEMORY, critic=C_LAYERS.critic)                       # no IDENTITY
C_IDENTITY_ONLY = replace(C_MEMORY, memory=MemoryConfig(return_min=float("inf")))  # never RETURN
C_RESET = replace(C_MEMORY, critic=C_LAYERS.critic, memory=MemoryConfig(blank=True))  # blank look at every new emotion


def with_offsets(action: VisualAction, offsets: dict) -> VisualAction:
    """The mapping's action plus the plan's offsets, kept inside [0, 1]."""
    if not offsets:
        return action                  # untouched, so C-null matches B bit for bit
    return VisualAction(**{f.name: getattr(action, f.name) + offsets.get(f.name, 0.0)
                           for f in fields(action)}).clipped()


class _Commit:
    """Stage 4 for one emotion dimension: when B's accepted value is shown."""

    def __init__(self):
        self.reset()

    def reset(self) -> None:
        self.shown = None          # the value currently shown
        self.last_mode = "HOLD"
        self.release_at = None     # time of the beat we are waiting for (None = not waiting)

    def update(self, t: float, dt: float, value: float, mode: str, next_beat) -> float:
        """value, mode = B's accepted value and mode now. next_beat() gives a fresh beat
        estimate, or None if beat timing is off / not trusted / too far away."""
        if self.shown is None:
            self.shown = value
        starting = self.last_mode == "HOLD" and mode == "TRACK"    # B starts a change now
        self.last_mode = mode
        if starting and self.release_at is None:
            self.release_at = next_beat()
        if self.release_at is not None:
            if t + 0.5 * dt < self.release_at:     # the frame nearest the beat releases
                return self.shown                  # keep the old value until the beat
            self.release_at = None
        self.shown = value
        return value


class CreativeAgentController(Controller):

    name = "C_agent"

    def __init__(self, config: AgentConfig | None = None, perception: BConfig = B_V1):
        self.config = config or AgentConfig()
        self._mapping = ReactiveController()          # A's exact formulas
        self._valence = _Dimension(perception)        # B's perception
        self._arousal = _Dimension(perception)
        self._attacks = AttackDetector()
        self._beats = BeatTracker(self.config.beat_window, self.config.beat_confidence_window)
        self._commit_v = _Commit()
        self._commit_a = _Commit()
        self._world = WorldModel(horizon=self.config.horizon, naive=self.config.naive_world_model)
        self.reset()

    def reset(self) -> None:
        self._valence.reset()
        self._arousal.reset()
        self._attacks.reset()
        self._beats.reset()
        self._commit_v.reset()
        self._commit_a.reset()
        self._critic = Critic(self.config.critic) if self.config.use_critic else RandomChoiceCritic(seed=0)
        self.last_t = None
        self.offsets = {}              # control name -> offset added on top of the mapping
        self.beat = NO_BEAT            # latest beat estimate (updated in the slow loop)
        self.next_tick = 0.0           # time of the next slow decision
        self.decisions = []            # readable log of slow decisions
        self.beat_log = []             # beat estimate at every slow tick (for checks and plots)
        self.info = {}
        self.plan = Plan("HOLD", "none", 0.0, 0.0)   # the plan being executed (offsets 0)
        self.plan_score = 0.0          # the critic's score when the plan was adopted
        self.last_change = 0.0         # start time of the last accepted change; the start is what counts
        self.prev_modes = ("HOLD", "HOLD")
        self.prev_tick = -1.0          # time of the previous slow tick
        self.last_used = {}            # direction -> last time a plan used it
        self.last_move = None          # (direction, change vector) of the last DEVELOP / CONTRAST
        self.last_move_goal = None
        self.music = deque()           # (t, loudness, onset) of the last seconds
        self.predictions = []          # (times, predicted controls) of every adopted plan
        self.memory = EpisodicMemory(self.config.memory)
        self.pending_motif = None      # motif to RETURN to in this section (None = nothing to do)

    def act(self, frame: PerformanceFrame, current: VisualAction) -> VisualAction:
        # perception is B's, unchanged
        """One frame of C: B's perception, beat tracking, a slow decision when due, then the fast path.

        Args:
            frame: performance state at frame.t (estimated emotion, loudness, onset envelope).
            current: visual state Z_t, i.e. the smoother's output; read only by the world model.

        Returns:
            Target action: A's mapping of the shown emotion and the current music plus the active
            plan's offsets, kept in [0, 1]. Diagnostics go to self.info.
        """
        v = self._valence.update(frame.t, frame.valence)
        a = self._arousal.update(frame.t, frame.arousal)
        modes = (self._valence.mode, self._arousal.mode)
        if any(p == "HOLD" and m == "TRACK" for p, m in zip(self.prev_modes, modes)):
            self.last_change = frame.t                 # B starts accepting a change now
        self.prev_modes = modes

        attack = self._attacks.update(frame.t, frame.onset)
        if attack is not None:
            self._beats.add(attack)
        if self.config.planning:
            self.music.append((frame.t, frame.loudness, frame.onset))
            while self.music and self.music[0][0] < frame.t - self.config.planner.trend_window:
                self.music.popleft()

        if frame.t >= self.next_tick:
            while self.next_tick <= frame.t:
                self.next_tick += self.config.replan_every
            self._slow_tick(frame.t, v, a, current)

        # a starting change may wait for the beat
        dt = 0.0 if self.last_t is None else frame.t - self.last_t
        self.last_t = frame.t
        shown_v = self._commit_v.update(frame.t, dt, v, self._valence.mode,
                                        lambda: self._beat_to_wait_for(frame.t))
        shown_a = self._commit_a.update(frame.t, dt, a, self._arousal.mode,
                                        lambda: self._beat_to_wait_for(frame.t))

        # music is always current; only the shown emotion may lag
        if self.config.planning:
            self.offsets = self.plan.offsets_dict(frame.t)
        target = self._mapping.act(replace(frame, valence=shown_v, arousal=shown_a), current)
        self.info = {"valence": self._valence.info, "arousal": self._arousal.info,
                     "agent": {"beat": self.beat, "offsets": dict(self.offsets),
                               "shown": (shown_v, shown_a), "goal": self.plan.goal,
                               "waiting": (self._commit_v.release_at, self._commit_a.release_at)}}
        return with_offsets(target, self.offsets)

    def _beat_to_wait_for(self, now: float):
        """Time of the next beat to wait for, or None (= show the change at once)."""
        if not self.config.beat_timing:
            return None
        beat = self._beats.estimate(now)            # fresh estimate at the moment of the change
        if not beat.known or beat.confidence < self.config.beat_min_confidence:
            return None
        if beat.next_beat - now > self.config.beat_wait_max:
            return None
        return beat.next_beat

    def _slow_tick(self, now: float, v: float, a: float, current: VisualAction) -> None:
        """One slow decision, every replan_every s.

        Reads the situation (a change starting or waiting for its beat, loudness trend, shown
        emotion, last second's mean music, a trusted beat within beat_wait_max), updates episodic
        memory and arms RETURN when the remembered motif is farther than return_min, then picks a
        goal. TRANSITION is adopted at once, on the beat if trusted; HOLD and a running transition
        change nothing. Otherwise every candidate is simulated by the world model and judged against
        two references, baseline (zero offsets) and hold (current offsets kept). A running move or
        its dwell is kept while still safe, unless the music asks for BUILD or RELEASE and the best
        such plan beats the current score by commit_margin; an unsafe plan is replaced, falling back
        to releasing all offsets when nothing is valid.

        Args:
            now: tick time, s.
            v, a: B's accepted valence and arousal; the shown values may still wait for a beat.
            current: visual state Z_t, the world model's starting point.

        Returns:
            Nothing; updates self.plan and logs to self.decisions and self.predictions.
        """
        self.beat = self._beats.estimate(now)
        self.beat_log.append(self.beat)
        if not self.config.planning:
            return
        pc = self.config.planner

        # changing = a change started since the last tick or waits for its beat. A long B track
        # (slow drift or false alarm) does not freeze the agent: after `settle` s it plans again.
        waiting = self._commit_v.release_at is not None or self._commit_a.release_at is not None
        changing = waiting or self.last_change > self.prev_tick
        self.prev_tick = now
        trend = self._loudness_trend()
        offsets = self.plan.offsets_at(now)
        shown = (v if self._commit_v.shown is None else self._commit_v.shown,
                 a if self._commit_a.shown is None else self._commit_a.shown)
        recent = [m for m in self.music if m[0] >= now - 1.0] or [(now, 0.5, 0.0)]
        music = (float(np.mean([m[1] for m in recent])), float(np.mean([m[2] for m in recent])))
        beat_ok = (self.beat.known and self.beat.confidence >= self.config.beat_min_confidence
                   and 0 < self.beat.next_beat - now <= self.config.beat_wait_max)
        next_beat = self.beat.next_beat if beat_ok else None

        # C-5: detect a returning emotion with a remembered look
        if self.config.use_memory:
            beta = self.config.planner.intensity_beta
            if self.memory.observe(now, v, a, neutral_part(offsets, beta)):
                motif = self.memory.motif_for(self.memory.current.quadrant)
                far = motif is not None and np.abs(motif - neutral_part(offsets, beta)).max() > self.config.memory.return_min
                self.pending_motif = motif if far else None

        goal = choose_goal(pc, now, changing, self.last_change, trend, self.last_move_goal,
                           intensity_size(offsets), self.pending_motif is not None)
        plan_end = self.plan.start + self.plan.duration
        if goal == "TRANSITION":
            if self.plan.goal != "TRANSITION":
                start = next_beat if next_beat is not None else now
                pool = candidates(pc, goal, now, offsets, [start], self.last_move) or [
                    Plan("TRANSITION", "to_zero", start, pc.transition_time, tuple(offsets.tolist()), ZERO)]
                self._adopt(pool[0], 0.0, now, goal, "adopt", 1, 0)
            return
        if goal == "HOLD" or (self.plan.goal == "TRANSITION" and now < plan_end):
            return

        # critic references: no plan (baseline) and do nothing new (hold)
        hold_plan = Plan("HOLD", "none", now, 0.0, tuple(offsets.tolist()), tuple(offsets.tolist()))
        baseline = self._world.predict(now, current, shown, music)
        hold = self._world.predict(now, current, shown, music, hold_plan)
        running = now < plan_end
        resting = (not running) and now < plan_end + pc.dwell and self.plan.goal not in ("HOLD", "TRANSITION")
        avoid = ()
        if self.config.use_memory and self.memory.current is not None:
            avoid = self.memory.other_motifs(self.memory.current.quadrant)
        ctx = Context(now=now, accepted=(v, a), next_beat=next_beat,
                      idle={d: now - t for d, t in self.last_used.items()},
                      current_plan=self.plan if running else None, avoid=avoid,
                      beta=self.config.planner.intensity_beta)
        starts = [now] + ([next_beat] if next_beat is not None else [])

        def best_for(g):
            """Best valid candidate for goal g after prediction and critique."""
            pool = candidates(pc, g, now, offsets, starts, self.last_move, self.pending_motif)
            best, best_v, rejected = None, None, 0
            for cand in pool:
                pred = self._world.predict(now, current, shown, music, cand)
                verdict = self._critic.judge(cand, pred, hold, baseline, ctx)
                if not verdict.ok:
                    rejected += 1
                elif best_v is None or verdict.score > best_v.score + self.config.tie_tolerance:
                    best, best_v = cand, verdict
                    self._best_pred = pred
            return best, best_v, len(pool), rejected

        # commitment: keep the running move or its dwell unless it became unsafe (re-judged now)
        # or the music asks for BUILD or RELEASE and that plan is clearly better. DEVELOP and
        # CONTRAST alternate only when the agent is free.
        if running or resting:
            cur_v = self._critic.judge(self.plan, self._world.predict(now, current, shown, music, self.plan),
                                       hold, baseline, ctx)
            if cur_v.ok:
                if goal not in ("BUILD", "RELEASE") or goal == self.plan.goal:
                    return
                best, best_v, n, rejected = best_for(goal)
                if best_v is None or best_v.score < self.plan_score + pc.commit_margin:
                    return
                action = "switch: music asks, clearly better"
            else:
                best, best_v, n, rejected = best_for(goal)
                action = f"switch: current plan unsafe ({cur_v.reason})"
                if best is None:                        # nothing valid: back to B's look
                    best = Plan("RELEASE", "to_zero", now, pc.move_time, tuple(offsets.tolist()), ZERO,
                                "fallback: no valid plan")
        else:
            best, best_v, n, rejected = best_for(goal)
            action = "adopt"
        if best is None:
            self.decisions.append({"t": now, "goal": goal, "action": "no valid plan",
                                   "plan": "", "score": None, "candidates": n, "rejected": rejected})
            return
        self._adopt(best, best_v.score if best_v else 0.0, now, goal, action, n, rejected)
        if best_v is not None:                         # what the world model expected, to measure its error
            self.predictions.append((self._best_pred.times, self._best_pred.controls))

    def _adopt(self, plan, score, now, goal, action, n, rejected) -> None:
        self.plan, self.plan_score = plan, score
        if self.config.use_memory:
            if plan.goal == "RETURN":
                self.pending_motif = None             # done once per section
            self.memory.remember(t=now, goal=plan.goal, direction=plan.direction, start=plan.start,
                                 duration=plan.duration, end=plan.end, action=action,
                                 quadrant=None if self.memory.current is None else self.memory.current.quadrant)
        if plan.goal in ("DEVELOP", "CONTRAST", "BUILD", "RELEASE"):
            self.last_used[plan.direction] = now
        if plan.goal in ("DEVELOP", "CONTRAST"):
            self.last_move = (plan.direction, np.asarray(plan.end) - np.asarray(plan.begin))
            self.last_move_goal = plan.goal
        self.decisions.append({"t": now, "goal": goal, "action": action, "plan": plan.describe(),
                               "score": score, "candidates": n, "rejected": rejected})

    def _loudness_trend(self) -> float:
        """Slope of loudness (per s) over the last trend_window s; 0 if too little history."""
        if len(self.music) < 2 or self.music[-1][0] - self.music[0][0] < 0.5 * self.config.planner.trend_window:
            return 0.0
        t = np.array([m[0] for m in self.music])
        y = np.array([m[1] for m in self.music])
        t = t - t.mean()
        return float((t * (y - y.mean())).sum() / (t * t).sum())