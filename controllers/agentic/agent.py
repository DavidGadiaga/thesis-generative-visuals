"""Condition C: the creative agent (C-single). Abilities: C-2 skeleton, C-3 beat timing, C-4 planning.

The agent sits ON TOP of B: it reuses B's perception unchanged and only adds an agent layer.
Every frame (30 fps):

  1. PERCEPTION   B v1's two _Dimension objects -> accepted (valence, arousal), HOLD/TRACK.
                  Same code, same numbers as B: C never second-guesses B's "is it real?".
  2. MUSIC STATE  onset envelope -> AttackDetector -> BeatTracker (past only).
  3. SLOW LOOP    every `replan_every` s the agent may decide a new plan.
                  (C-null: it only updates its beat estimate and decides nothing.)
                  With planning (C-4): goal manager -> planner (candidates) -> world model
                  (each candidate simulated 5 s ahead) -> critic (reject / score) -> commitment
                  (keep the current plan unless a new one is clearly better or it became unsafe)
                  -> the chosen plan's offsets are executed by the fast path. Every decision is
                  written to `decisions` (time, goal, action, plan, score, candidates, rejected).
                  C-4.1 (C_LAYERS): the offsets are a NEUTRAL CREATIVE layer (DEVELOP / CONTRAST,
                  may stay) + a TEMPORARY INTENSITY layer (BUILD, removed by RESOLVE when the music
                  stops rising), separated exactly by the decoder (planner.py, "TWO LAYERS").
  4. COMMIT       which emotion is SHOWN now. Without beat timing: B's accepted emotion, at
                  once. With beat timing (C-3): when B starts a change (HOLD -> TRACK), the old
                  value is kept until the next predicted beat, if the beat estimate is trusted
                  (confidence >= beat_min_confidence) and the beat comes within beat_wait_max s;
                  otherwise the change is shown at once. Then C follows B again.
  5. FAST PATH    A's exact formulas(shown emotion, CURRENT music) + the plan's offsets
                  -> shared smoother (outside, the same for A, B and C).

With every ability off (C_NULL) the output is EXACTLY B's: same perception, same mapping,
zero offsets. checks/check_c_null.py verifies this frame by frame. It is the clean starting point:
whatever C does differently later comes from the agent layer only.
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
    """All of C's numbers in one place (ENGINEERING starting values, notes/conditionC_design.md)."""
    replan_every: float = 1.0          # s between two slow decisions
    horizon: float = 5.0               # s a plan looks ahead
    beat_wait_max: float = 0.6         # s, the longest a transition may wait for a beat
    beat_min_confidence: float = 0.6   # below this the beat estimate is not trusted
    beat_window: float = 3.0           # s of past attacks the agent's beat tracker uses
    beat_confidence_window: float = 2.0  # s: confidence from the recent grid only (step C-3)
    # abilities (all off = C-null = B); switched on one by one in the next steps
    beat_timing: bool = False
    planning: bool = False
    # numbers of the planning parts (C-4)
    planner: PlannerConfig = PlannerConfig()
    critic: CriticConfig = CriticConfig()
    # ablation switches (C-4 evaluation): remove one ability of the planning agent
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
# C-4.1 (after E3, F51-F52): BUILD becomes a TEMPORARY INTENSITY layer, removed by RESOLVE when the
# music stops rising; intensity budget 0.10 = readability radius 0.25 - B's own error (p90 0.15,
# training songs). Chosen on training songs only; confirmed on held-out songs (E3b).
C_LAYERS = AgentConfig(beat_timing=True, planning=True,
                       planner=PlannerConfig(layered=True, build_steps=(0.05, 0.10)),
                       critic=CriticConfig(radius_intensity=0.10, desired_arousal=0.10))
# C-5: C-4.1 + episodic memory: RETURN (recall a returning emotion's look) + IDENTITY (keep a new
# emotion's look away from the other emotions' motifs). Ties between equally good candidates go to
# the first one in the fixed candidate order on every machine (tie_tolerance), see F54.
C_MEMORY = replace(C_LAYERS, use_memory=True, tie_tolerance=1e-9,
                   critic=replace(C_LAYERS.critic, w_identity=0.5))
# ablations of C-5 (E4)
C_RETURN_ONLY = replace(C_MEMORY, critic=C_LAYERS.critic)                       # no IDENTITY
C_IDENTITY_ONLY = replace(C_MEMORY, memory=MemoryConfig(return_min=float("inf")))  # never RETURN
C_RESET = replace(C_MEMORY, critic=C_LAYERS.critic, memory=MemoryConfig(blank=True))  # blank look at every new emotion


def with_offsets(action: VisualAction, offsets: dict) -> VisualAction:
    """The mapping's action plus the plan's offsets, kept inside [0, 1]."""
    if not offsets:
        return action                  # nothing added: exactly the mapping's action
    return VisualAction(**{f.name: getattr(action, f.name) + offsets.get(f.name, 0.0)
                           for f in fields(action)}).clipped()


class _Commit:
    """Stage 4 for ONE emotion dimension: decides when B's accepted value is shown."""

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
        self.decisions = []            # readable log of the slow decisions (filled later)
        self.beat_log = []             # beat estimate at every slow tick (for checks and plots)
        self.info = {}
        # planning state (C-4)
        self.plan = Plan("HOLD", "none", 0.0, 0.0)   # the plan being executed (offsets 0)
        self.plan_score = 0.0          # the critic's score when the plan was adopted
        self.last_change = 0.0         # time the last accepted change STARTED (the start counts as one)
        self.prev_modes = ("HOLD", "HOLD")
        self.prev_tick = -1.0          # time of the previous slow tick
        self.last_used = {}            # direction -> last time a plan used it
        self.last_move = None          # (direction, change vector) of the last DEVELOP / CONTRAST
        self.last_move_goal = None
        self.music = deque()           # (t, loudness, onset) of the last seconds
        self.predictions = []          # (times, predicted controls) of every adopted plan
        # episodic memory (C-5)
        self.memory = EpisodicMemory(self.config.memory)
        self.pending_motif = None      # motif to RETURN to in this section (None = nothing to do)

    def act(self, frame: PerformanceFrame, current: VisualAction) -> VisualAction:
        # 1. PERCEPTION: B's, unchanged
        v = self._valence.update(frame.t, frame.valence)
        a = self._arousal.update(frame.t, frame.arousal)
        modes = (self._valence.mode, self._arousal.mode)
        if any(p == "HOLD" and m == "TRACK" for p, m in zip(self.prev_modes, modes)):
            self.last_change = frame.t                 # B starts accepting a change now
        self.prev_modes = modes

        # 2. MUSIC STATE: attacks so far -> beat tracker; recent loudness / onset for the plans
        attack = self._attacks.update(frame.t, frame.onset)
        if attack is not None:
            self._beats.add(attack)
        if self.config.planning:
            self.music.append((frame.t, frame.loudness, frame.onset))
            while self.music and self.music[0][0] < frame.t - self.config.planner.trend_window:
                self.music.popleft()

        # 3. SLOW LOOP
        if frame.t >= self.next_tick:
            while self.next_tick <= frame.t:
                self.next_tick += self.config.replan_every
            self._slow_tick(frame.t, v, a, current)

        # 4. COMMIT: which emotion is shown now (beat timing: a starting change may wait)
        dt = 0.0 if self.last_t is None else frame.t - self.last_t
        self.last_t = frame.t
        shown_v = self._commit_v.update(frame.t, dt, v, self._valence.mode,
                                        lambda: self._beat_to_wait_for(frame.t))
        shown_a = self._commit_a.update(frame.t, dt, a, self._arousal.mode,
                                        lambda: self._beat_to_wait_for(frame.t))

        # 5. FAST PATH: A's formulas with the shown emotion and the CURRENT music, + offsets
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
        """The agent's decision point. C-null / C-beat: only look at the beat, decide nothing."""
        self.beat = self._beats.estimate(now)
        self.beat_log.append(self.beat)
        if not self.config.planning:
            return
        pc = self.config.planner

        # OBSERVE
        # "changing" = a change STARTED since the last tick (or is waiting for its beat). If B then
        # keeps tracking for long (a slow drift, or a false alarm), the agent is not frozen: after
        # `settle` s it plans again, on top of whatever B shows.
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

        # MEMORY (C-5): which section are we in? did an emotion with a remembered look come back?
        if self.config.use_memory:
            beta = self.config.planner.intensity_beta
            if self.memory.observe(now, v, a, neutral_part(offsets, beta)):
                motif = self.memory.motif_for(self.memory.current.quadrant)
                far = motif is not None and np.abs(motif - neutral_part(offsets, beta)).max() > self.config.memory.return_min
                self.pending_motif = motif if far else None

        # GOAL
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

        # PREDICT what "no plan" and "do nothing new" look like (the critic compares with them)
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
            """PLAN + PREDICT + CRITIQUE: all candidates for goal g, the best valid one."""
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

        # COMMITMENT: an intention (running move, or its dwell) is kept unless
        #   - it has become unsafe (re-judged now), or
        #   - the MUSIC asks for a different goal (BUILD / RELEASE) and that plan is clearly better.
        # DEVELOP / CONTRAST alternation is decided only when the agent is free.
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
        if best_v is not None:                         # what the world model expected (for its error)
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