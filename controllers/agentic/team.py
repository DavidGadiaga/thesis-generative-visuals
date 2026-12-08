"""C-multi v1: a TEAM of specialist agents that negotiate around a SHARED emotion budget.

THE AGENTS. Three specialists, each owning some of the five emotion-driven controls:
  COLOUR  palette                    composer
  FORM    deformation, turbulence    composer
  MOTION  speed, density             composer + INTENSITY specialist (BUILD / RELEASE / RESOLVE)
Each has its own state (its plan, its last move, DEVELOP / CONTRAST alternation, when it last led).
Perception (B), beat timing, the world model, the critic, episodic memory and the fast path are C v1's.

WHY THEY MUST COOPERATE. The emotion that A's mapping expresses is decoded from ALL controls together
(decoder.py). Alone, only MOTION can move without changing it (speed up / density down). A colour move
always shifts the decoded valence; a form move shifts valence and arousal. The decoded emotion is a
SHARED resource: a creative move of one agent needs a COMPLEMENT from others to keep the emotion.
Who can cancel whom (exactly, with the decoder): COLOUR <- FORM; FORM turbulence <- MOTION;
FORM deformation <- COLOUR + MOTION; MOTION's small valence side effect <- FORM.

ONE TICK (every second, after C v1's perception / music / memory steps):
  TRANSITION  B starts accepting a change -> the conductor BROADCASTS it: every agent removes its share
              of the intensity layer on the same beat, the composition is kept (as in C v1).
  HOLD        settle s after a change: nobody proposes.
  PROPOSE     every agent that is free to lead (not moving, not resting after its own move) picks a goal
              (RETURN if the emotion came back with a remembered motif - one lead, the others join;
              MOTION: BUILD / RELEASE / RESOLVE from the music, else DEVELOP / CONTRAST; COLOUR, FORM:
              DEVELOP / CONTRAST) and builds candidates in ITS OWN controls. For each, the shift it would
              cause beyond what the goal intends is computed; if not ~0 the candidate carries a
              COMPLEMENT: the smallest change in ONE partner's controls that cancels it (smallest first),
              or in both partners only if no single partner can. Its critic judges each candidate on the
              JOINT predicted state (shared budget: C v1's hard rules on everything that will be on screen).
  NEGOTIATE   the lead sends its best valid candidate as REQUESTs; each partner answers from its own state:
              DECLINE if it is busy with its own move, if the complement would push its controls out of
              range, or if it would undo most of its own recent move; else ACCEPT. On a decline the lead
              tries its next candidate (another partner, a smaller move), up to max_tries.
  CONDUCTOR   gets the fully accepted proposals, AWARDS one per tick (highest bid: waiting time + RETURN /
              music urgency) and DEFERS the rest. It never designs a plan.
  EXECUTE     the lead and its partners start their parts together (same start, same duration).

ABLATION "no negotiation" (negotiation=False): no complements; each agent may only cause a small
PRIVATE emotion shift (private_budget, its own controls' decoded effect) - three small C-singles.
C-MULTI v1.1 (intensity_layer=True; follow-up, developed on TRAINING songs only). In v1 MOTION had ONE
plan slot for two jobs: teammate (its own creative moves, complements for others, the rest after its
moves) and intensity specialist (BUILD / RELEASE / RESOLVE), so the music often found it busy. v1.1
separates them as C-4.1 separated the two layers: the agents' negotiated plans are the CREATIVE layer
(emotion-neutral); ONE shared INTENSITY layer holds the temporary music-driven arousal, managed by
MOTION with C v1's rules (the music's goal; C v1's pure-arousal moves over all controls; a running
intensity move is kept unless the music asks for the other direction and that plan is clearly
better). The two layers ADD; the critic judges the sum (one shared budget, the same hard rules), so
nothing the team agreed is interrupted. TRANSITION keeps the composition and brings the intensity
layer to 0, as before.
"""

from dataclasses import dataclass, fields, replace

import numpy as np

from .agent import AgentConfig, C_MEMORY, CreativeAgentController
from .critic import Context
from .decoder import CONTROLS, DECODER, NEUTRAL
from .plan import Plan
from .planner import candidates, intensity_part, intensity_size, neutral_part

AGENTS = ("COLOUR", "FORM", "MOTION")
OWNS = {"COLOUR": ("palette",), "FORM": ("deformation", "turbulence"), "MOTION": ("speed", "density")}
IDX = {a: [CONTROLS.index(c) for c in OWNS[a]] for a in AGENTS}


def unit(control: str) -> np.ndarray:
    e = np.zeros(len(CONTROLS))
    e[CONTROLS.index(control)] = 1.0
    return e


def part_of(agent: str, x) -> np.ndarray:
    """The agent's share of a 5-control vector (zeros elsewhere)."""
    out = np.zeros(len(CONTROLS))
    out[IDX[agent]] = np.asarray(x, dtype=float)[IDX[agent]]
    return out


# each agent's own creative directions (largest change of the agent's own controls = 1)
MOVES = {"COLOUR": {"palette": unit("palette")},
         "FORM": {"deformation": unit("deformation"), "turbulence": unit("turbulence")},
         "MOTION": {"motion_trade": NEUTRAL["motion_trade"]}}
# MOTION's intensity direction: speed and density as A's mapping raises them with arousal, scaled so
# that the decoded arousal rises by exactly 1 (its decoded valence side effect is ~0.15 of that)
_m = 0.3 * unit("speed") + 0.15 * unit("density")
AROUSAL_MOVE = _m / (DECODER @ _m)[1]


def complements(shift, partners, tol: float):
    """Ways to cancel a decoded shift with the partners' controls: [(partners tuple, change), ...],
    single partners first (smallest change first), the pair only if no single partner can."""
    def solve(group):
        idx = [i for p in group for i in IDX[p]]
        sub = DECODER[:, idx]
        c = np.linalg.pinv(sub) @ (-np.asarray(shift))
        if np.abs(sub @ c + shift).max() > tol:
            return None
        full = np.zeros(len(CONTROLS))
        full[idx] = c
        return full
    singles = [((p,), c) for p in partners if (c := solve((p,))) is not None]
    if singles:
        return sorted(singles, key=lambda x: float(np.linalg.norm(x[1])))
    if len(partners) >= 2 and (c := solve(tuple(partners))) is not None:
        return [(tuple(partners), c)]
    return []



@dataclass(frozen=True)
class TeamConfig(AgentConfig):
    negotiation: bool = True           # False = ablation: no complements, private budgets only
    private_budget: float = 0.10 / 3   # ablation: decoded shift each agent may cause on its own
    complement_tol: float = 1e-6       # a complement must cancel the shift to this precision
    max_tries: int = 6                 # candidates a lead may put up for negotiation per tick
    undo_share: float = 0.5            # a partner declines if a complement would undo more of its last move
    intensity_layer: bool = False      # v1.1: BUILD / RELEASE / RESOLVE on a separate shared layer
    composition_range: bool = False    # v1.2 (F64): the composition must fit the range BY ITSELF too, so
                                       # the intensity layer can always be removed (RESOLVE)


class TeamPlan:
    """What the fast path executes: the sum of every agent's own plan (each moves only its controls)."""
    goal = "TEAM"

    def __init__(self, parts: dict):
        self.parts = dict(parts)

    def offsets_at(self, t: float) -> np.ndarray:
        return sum((p.offsets_at(t) for p in self.parts.values()), np.zeros(len(CONTROLS)))

    def offsets_dict(self, t: float) -> dict:
        return dict(zip(CONTROLS, self.offsets_at(t).tolist()))


@dataclass(frozen=True)
class JointPlan:
    """A proposal as the critic and the world model see it: the whole team's offsets if it is adopted
    (the lead's and partners' new parts + the other agents' plans as they are)."""
    goal: str
    direction: str
    start: float
    duration: float
    begin: tuple                       # all offsets now
    end: tuple                         # all offsets once every part has finished
    parts: tuple                       # ((agent, Plan), ...) for ALL agents
    lead: str = ""
    partners: tuple = ()

    def offsets_at(self, t: float) -> np.ndarray:
        return sum((p.offsets_at(t) for _, p in self.parts), np.zeros(len(CONTROLS)))

    def describe(self) -> str:
        new = {a: p for a, p in self.parts if a == self.lead or a in self.partners}
        moved = ", ".join(f"{c} {x:+.3f}" for p in new.values()
                          for c, x in zip(CONTROLS, np.asarray(p.end) - np.asarray(p.begin)) if abs(x) > 1e-9)
        who = self.lead + (f" + {'/'.join(self.partners)}" if self.partners else "")
        return (f"{self.goal} {self.direction} by {who} [{moved or 'no change'}] in {self.duration:.1f} s "
                f"from {self.start:.2f} s")


class LayerPlan:
    """v1.1: an intensity-layer proposal as the critic and the world model see it. goal / begin / end are
    the LAYER's own (what the move is: its size, its effort, RESOLVE's target); offsets_at is what will
    be on screen (the creative plans as they are + this layer), so every hard rule judges the sum."""

    def __init__(self, plan: Plan, creative: tuple):
        self.plan, self.creative = plan, creative
        self.goal, self.direction = plan.goal, plan.direction
        self.start, self.duration = plan.start, plan.duration
        self.begin, self.end = plan.begin, plan.end
        self.total_end = sum((np.asarray(p.end) for _, p in creative), np.asarray(plan.end, dtype=float))

    def offsets_at(self, t: float) -> np.ndarray:
        return sum((p.offsets_at(t) for _, p in self.creative), self.plan.offsets_at(t))
    
class _Agent:
    def __init__(self, name: str):
        self.name = name
        self.plan = Plan("HOLD", "none", 0.0, 0.0)
        self.led = False               # the current plan is its own move (it then rests `dwell` s)
        self.last_move = None          # its own last creative change (5 controls)
        self.last_dir = None           # ... and its direction name (CONTRAST keeps it)
        self.last_goal = None          # DEVELOP / CONTRAST alternation
        self.last_lead = -1e9          # when it last led a move

    def moving(self, now) -> bool:
        return now < self.plan.start + self.plan.duration

    def free_to_lead(self, now, dwell) -> bool:
        return not self.moving(now) and not (self.led and now < self.plan.start + self.plan.duration + dwell)

    

class TeamController(CreativeAgentController):
    name = "C_team"

    def __init__(self, config: TeamConfig | None = None, **kw):
        super().__init__(config or C_MULTI, **kw)

    def reset(self) -> None:
        super().reset()
        self.team = {a: _Agent(a) for a in AGENTS}
        self.iplan = Plan("HOLD", "none", 0.0, 0.0)   # v1.1: the shared intensity layer
        self.iplan_score = 0.0
        self._refresh()
        self.messages = []             # (t, sender, receiver, kind, detail)
        self.return_todo = set()       # agents whose share still differs from the remembered motif
        self.awards = []               # every awarded joint move: time, goal, lead, partners, change

    # ---- one tick -----------------------------------------------------------------------------
    def _slow_tick(self, now: float, v: float, a: float, current) -> None:
        cfg, pc = self.config, self.config.planner
        self.beat = self._beats.estimate(now)
        self.beat_log.append(self.beat)

        # OBSERVE (as C v1)
        waiting = self._commit_v.release_at is not None or self._commit_a.release_at is not None
        changing = waiting or self.last_change > self.prev_tick
        self.prev_tick = now
        trend = self._loudness_trend()
        total = self.plan.offsets_at(now)
        shown = (v if self._commit_v.shown is None else self._commit_v.shown,
                 a if self._commit_a.shown is None else self._commit_a.shown)
        recent = [m for m in self.music if m[0] >= now - 1.0] or [(now, 0.5, 0.0)]
        music = (float(np.mean([m[1] for m in recent])), float(np.mean([m[2] for m in recent])))
        beat_ok = (self.beat.known and self.beat.confidence >= cfg.beat_min_confidence
                   and 0 < self.beat.next_beat - now <= cfg.beat_wait_max)
        next_beat = self.beat.next_beat if beat_ok else None
        beta = cfg.planner.intensity_beta                     # F64 (0 = as frozen)
        if cfg.use_memory and self.memory.observe(now, v, a, neutral_part(total, beta)):
            motif = self.memory.motif_for(self.memory.current.quadrant)
            far = motif is not None and np.abs(motif - neutral_part(total, beta)).max() > cfg.memory.return_min
            self.pending_motif = motif if far else None
            diff = (motif - neutral_part(total, beta)) if far else np.zeros(len(CONTROLS))
            self.return_todo = {n for n in AGENTS if np.abs(diff[IDX[n]]).max() > 1e-6}

        # TRANSITION: broadcast, everyone on the same beat (the conductor's only "order")
        layer = cfg.intensity_layer and cfg.negotiation
        if changing:
            if not any(ag.plan.goal == "TRANSITION" and ag.moving(now) for ag in self.team.values()):
                start = next_beat if next_beat is not None else now
                target = neutral_part(total, beta)
                io = self.iplan.offsets_at(now) if layer else None
                for name, ag in self.team.items():
                    if layer:                                 # v1.1: the composition stays as it is ...
                        keep = tuple(part_of(name, total - io))
                        ag.plan = Plan("TRANSITION", "keep_neutral", start, pc.transition_time, keep, keep)
                    else:
                        ag.plan = Plan("TRANSITION", "keep_neutral", start, pc.transition_time,
                                       tuple(part_of(name, total)), tuple(part_of(name, target)))
                    ag.led = False
                if layer:                                     # ... and the intensity layer goes to 0
                    self.iplan = Plan("TRANSITION", "to_zero", start, pc.transition_time, tuple(io),
                                      tuple(np.zeros(len(CONTROLS))))
                self._refresh()
                self._log(now, "TRANSITION", "broadcast", f"TRANSITION keep_neutral by conductor in "
                          f"{pc.transition_time:.1f} s from {start:.2f} s", None, 0, 0)
            return
        if now - self.last_change < pc.settle or any(
                ag.plan.goal == "TRANSITION" and ag.moving(now) for ag in self.team.values()):
            return                                            # HOLD

        # PREDICT "no plan" and "everyone just continues" (the critic compares with them)
        current_team = JointPlan("HOLD", "none", now, 0.0, tuple(total), tuple(self.plan.offsets_at(now + 1e6)),
                                 tuple(self.plan.parts.items()))
        baseline = self._world.predict(now, current, shown, music)
        hold = self._world.predict(now, current, shown, music, current_team)
        avoid = self.memory.other_motifs(self.memory.current.quadrant) if (
            cfg.use_memory and self.memory.current is not None) else ()
        starts = [now] + ([next_beat] if next_beat is not None else [])
        
        # INTENSITY (v1.1): the music is answered on its own layer, whatever the agents are doing
        if layer and self._intensity_step(now, trend, current, shown, music, hold, baseline, starts,
                                          Context(now=now, accepted=(v, a), next_beat=next_beat,
                                                  idle={d: now - t for d, t in self.last_used.items()},
                                                  avoid=avoid, beta=beta)):
            current_team = JointPlan("HOLD", "none", now, 0.0, tuple(total), tuple(self.plan.offsets_at(now + 1e6)),
                                     tuple(self.plan.parts.items()))
            hold = self._world.predict(now, current, shown, music, current_team)

        # PROPOSE + NEGOTIATE
        proposals = []
        # RETURN: with negotiation ONE lead returns the whole composition, the others join (they wait
        # for it); without negotiation every agent returns its own share on its own
        return_lead = self._return_lead(total) if (self.return_todo and cfg.negotiation) else None
        for name, ag in self.team.items():
            if not ag.free_to_lead(now, pc.dwell):
                continue
            if return_lead is not None and name != return_lead:
                continue                                      # wait to join the RETURN
            returning = name == return_lead or (not cfg.negotiation and name in self.return_todo)
            goal = "RETURN" if returning else self._goal_for(name, trend, total)
            ctx = Context(now=now, accepted=(v, a), next_beat=next_beat,
                          idle={d: now - t for d, t in self.last_used.items()}, avoid=avoid, beta=beta)
            judged = []
            for cand in self._candidates(name, goal, now, total, starts):
                pred = self._world.predict(now, current, shown, music, cand)
                verdict = self._critic.judge(cand, pred, hold, baseline, ctx)
                if verdict.ok:
                    judged.append((round(verdict.score, 9), cand, pred))
            judged.sort(key=lambda x: -x[0])                  # stable: ties keep the candidate order
            for score, cand, pred in judged[:cfg.max_tries]:
                if self._negotiate(now, cand):
                    bid = min(1.0, (now - ag.last_lead) / self.config.critic.idle_ref) + self._urgency(goal, trend)
                    proposals.append((bid, name, score, cand, pred))
                    break
            else:
                if judged:
                    self.messages.append((now, name, "conductor", "NO AGREEMENT",
                                          f"{goal}: {min(len(judged), cfg.max_tries)} candidates declined"))

        # CONDUCTOR: award one proposal per tick, defer the others
        if not proposals:
            return
        proposals.sort(key=lambda p: (-round(p[0], 9), AGENTS.index(p[1])))
        bid, name, score, cand, pred = proposals[0]
        for other in proposals[1:]:
            self.messages.append((now, "conductor", other[1], "DEFER", f"lower bid ({other[0]:.2f} < {bid:.2f})"))
        self.messages.append((now, "conductor", name, "AWARD", cand.describe()))
        self._execute(now, name, cand)
        self.predictions.append((pred.times, pred.controls))
        self._log(now, cand.goal, "award", cand.describe(), score, len(proposals), 0)

        
    # ---- goals, candidates, negotiation ---------------------------------------------------------
    def _intensity(self, total) -> np.ndarray:
        """The emotion the offsets show (decoded). With negotiation every creative move is neutral, so
        this is the intensity layer; without it (ablation) MOTION only counts its own controls."""
        return DECODER @ (total if self.config.negotiation else part_of("MOTION", total))

    def _goal_for(self, name, trend, total) -> str:
        pc, ag = self.config.planner, self.team[name]
        if name == "MOTION" and not (self.config.intensity_layer and self.config.negotiation):
            if trend > pc.trend_threshold:
                return "BUILD"
            if trend < -pc.trend_threshold:
                return "RELEASE"
            if float(np.hypot(*self._intensity(total))) > pc.resolve_min:
                return "RESOLVE"
        return "CONTRAST" if ag.last_goal == "DEVELOP" else "DEVELOP"

    def _urgency(self, goal, trend) -> float:
        if goal == "RETURN":
            return 1.0
        if goal in ("BUILD", "RELEASE"):
            return min(1.0, abs(trend) / self.config.planner.trend_threshold)
        return 0.5 if goal == "RESOLVE" else 0.0

    def _return_lead(self, total):
        diff = self.pending_motif - neutral_part(total, self.config.planner.intensity_beta)
        return max(sorted(self.return_todo, key=AGENTS.index), key=lambda n: float(np.abs(diff[IDX[n]]).max()))

    def _candidates(self, name, goal, now, total, starts):
        """Joint candidates: the lead's own change + (if needed) a partner complement."""
        cfg, pc, ag = self.config, self.config.planner, self.team[name]
        own_now = part_of(name, total)
        if cfg.intensity_layer and cfg.negotiation:          # v1.1: range with the intensity layer's END
            own_now = part_of(name, total - self.iplan.offsets_at(now) + np.asarray(self.iplan.end))
        if cfg.composition_range:                             # v1.2: the composition alone, without the layer
            own_comp = part_of(name, total - self.iplan.offsets_at(now))
        moves = []                                            # (direction, own change, intended shift)
        if goal == "RETURN":
            change = np.asarray(self.pending_motif) + intensity_part(total, pc.intensity_beta) - total
            if cfg.negotiation:                               # the whole composition, together
                changes = {n: part_of(n, change) for n in AGENTS if n in self.return_todo}
            else:                                             # ABLATION: only its own share, if it fits
                own = self._fit_private(name, own_now, part_of(name, change))
                if own is None:
                    return
                changes = {name: own}
            yield from self._joint(name, "RETURN", "motif", now, total, starts, changes)
            return
        if goal in ("BUILD", "RELEASE"):
            sign = 1.0 if goal == "BUILD" else -1.0
            for k in pc.build_steps:
                moves.append(("pure_arousal" if sign > 0 else "arousal_down", sign * k * AROUSAL_MOVE,
                              np.array([0.0, sign * k])))
        elif goal == "RESOLVE":
            shift = self._intensity(total)                    # the emotion the offsets show now
            moves.append(("to_neutral", -shift[1] * AROUSAL_MOVE, -shift))
        elif goal == "CONTRAST" and ag.last_move is not None:
            for f in (1.0, 2.0):
                moves.append((ag.last_dir, -f * ag.last_move, np.zeros(2)))
        else:
            goal = "DEVELOP"
            for dname, x in MOVES[name].items():
                for sign in (1, -1):
                    for amp in pc.amplitudes:
                        moves.append((dname, sign * amp * x, np.zeros(2)))
        for dname, own, intended in moves:
            if np.abs(own_now + own).max() > pc.max_offset + 1e-9:
                continue
            if cfg.composition_range and np.abs(own_comp + own).max() > pc.max_offset + 1e-9:
                continue                                      # v1.2: the layer must stay removable
            unintended = DECODER @ own - intended
            if not cfg.negotiation:                           # ABLATION: private budget, no partners
                own = self._fit_private(name, own_now, own)
                if own is None:
                    continue
                yield from self._joint(name, goal, dname, now, total, starts, {name: own})
            elif np.abs(unintended).max() <= cfg.complement_tol:
                yield from self._joint(name, goal, dname, now, total, starts, {name: own})
            else:
                others = tuple(n for n in AGENTS if n != name)
                for partners, comp in complements(unintended, others, cfg.complement_tol):
                    changes = {name: own, **{p: part_of(p, comp) for p in partners}}
                    yield from self._joint(name, goal, dname, now, total, starts, changes)

    def _fit_private(self, name, own_now, own):
        """ABLATION: shrink the move until the agent's own controls show at most private_budget of
        decoded emotion (MOTION: of VALENCE only - its arousal is the intensity it is there for, limited
        by the shared budget like everyone's)."""
        for scale in (1.0, 0.5, 0.25, 0.125):
            shift = DECODER @ (own_now + scale * own)
            shown = abs(float(shift[0])) if name == "MOTION" else float(np.linalg.norm(shift))
            if shown <= self.config.private_budget + 1e-12:
                return scale * own
        return None

    def _joint(self, lead, goal, direction, now, total, starts, changes):
        pc = self.config.planner
        step = max(float(np.abs(c).max()) for c in changes.values())
        duration = max(pc.move_time, 1.5 * step / pc.return_rate)
        layer = self.config.intensity_layer and self.config.negotiation
        base = total - self.iplan.offsets_at(now) if layer else total   # v1.1: creative layer only
        for s in starts:
            parts = []
            for n, ag in self.team.items():
                if n in changes:
                    b = part_of(n, base)
                    parts.append((n, Plan(goal, direction, s, duration, tuple(b), tuple(b + changes[n]))))
                else:
                    parts.append((n, ag.plan))
            if layer:
                parts.append(("INTENSITY", self.iplan))
            end = sum((np.asarray(p.end) for _, p in parts), np.zeros(len(CONTROLS)))
            yield JointPlan(goal, direction, s, duration, tuple(total), tuple(end), tuple(parts),
                            lead, tuple(n for n in changes if n != lead))

    def _negotiate(self, now, cand) -> bool:
        """REQUEST each partner; True if all ACCEPT (each answers from its own state)."""
        ok = True
        new = dict(cand.parts)
        for p in cand.partners:
            ag = self.team[p]
            change = np.asarray(new[p].end) - np.asarray(new[p].begin)
            self.messages.append((now, cand.lead, p, "REQUEST", f"{cand.goal}: complement "
                                  + ", ".join(f"{CONTROLS[i]} {change[i]:+.3f}" for i in IDX[p])))
            if ag.moving(now):
                answer = "DECLINE: busy with its own move"
            elif np.abs((np.asarray(new[p].end) + self._layer_end())[IDX[p]]).max() > (self.config.planner.max_offset + 1e-9):  # v1.1: with the intensity layer
                answer = "DECLINE: would leave its range"
            elif self.config.composition_range and np.abs(np.asarray(new[p].end)[IDX[p]]).max() > (
                    self.config.planner.max_offset + 1e-9):     # v1.2: and without it
                answer = "DECLINE: would leave its range"
            elif (cand.goal != "RETURN" and ag.last_move is not None
                  and now - ag.last_lead < self.config.planner.move_time + self.config.planner.dwell
                  and float(change @ ag.last_move) < -self.config.undo_share * float(ag.last_move @ ag.last_move)):
                answer = "DECLINE: would undo its own last move"
            else:
                answer = "ACCEPT"
            self.messages.append((now, p, cand.lead, answer.split(":")[0], answer))
            ok = ok and answer == "ACCEPT"
            if not ok:
                break
        return ok

    def _execute(self, now, lead, cand) -> None:
        parts = dict(cand.parts)
        change = sum((np.asarray(parts[n].end) - np.asarray(parts[n].begin) for n in (lead,) + cand.partners),
                     np.zeros(len(CONTROLS)))
        self.awards.append({"t": now, "goal": cand.goal, "lead": lead, "partners": cand.partners, "change": change})
        for n in (lead,) + cand.partners:
            self.team[n].plan = parts[n]
            self.team[n].led = n == lead
        ag = self.team[lead]
        ag.last_lead = now
        if cand.goal in ("DEVELOP", "CONTRAST"):
            ag.last_move = np.asarray(parts[lead].end) - np.asarray(parts[lead].begin)
            ag.last_goal = cand.goal
            ag.last_dir = cand.direction
        if cand.goal in ("DEVELOP", "CONTRAST", "BUILD", "RELEASE"):
            self.last_used[cand.direction] = now
        if cand.goal == "RETURN":
            self.return_todo -= {lead, *cand.partners}
            if not self.return_todo:
                self.pending_motif = None
        if self.config.use_memory:
            self.memory.remember(t=now, goal=cand.goal, direction=cand.direction, lead=lead,
                                 partners=cand.partners, start=cand.start, duration=cand.duration, end=cand.end)
        self._refresh()

    def _layer_end(self) -> np.ndarray:
        """v1.1: where the intensity layer will be (zeros without it)."""
        if self.config.intensity_layer and self.config.negotiation:
            return np.asarray(self.iplan.end, dtype=float)
        return np.zeros(len(CONTROLS))

    def _refresh(self) -> None:
        parts = {a: ag.plan for a, ag in self.team.items()}
        if self.config.intensity_layer and self.config.negotiation:
            parts["INTENSITY"] = self.iplan
        self.plan = TeamPlan(parts)

    # ---- v1.1: the shared intensity layer ------------------------------------------------------
    def _intensity_step(self, now, trend, current, shown, music, hold, baseline, starts, ctx) -> bool:
        """BUILD / RELEASE / RESOLVE with C v1's rules, on the intensity layer only. True if adopted."""
        pc, ip = self.config.planner, self.iplan
        io = ip.offsets_at(now)
        if trend > pc.trend_threshold:
            goal = "BUILD"
        elif trend < -pc.trend_threshold:
            goal = "RELEASE"
        elif intensity_size(io) > pc.resolve_min:
            goal = "RESOLVE"                          # the musical cause is gone: intensity too
        else:
            return False
        end = ip.start + ip.duration
        running = now < end
        resting = not running and now < end + pc.dwell and ip.goal not in ("HOLD", "TRANSITION")
        action = "adopt"
        if running or resting:                        # COMMITMENT, as C v1
            if goal not in ("BUILD", "RELEASE") or goal == ip.goal:
                return False
            action = "switch: music asks, clearly better"
        creative = tuple((n, ag.plan) for n, ag in self.team.items())
        ctx = replace(ctx, current_plan=ip if running else None)
        pool = candidates(pc, goal, now, io, starts, None)
        best, rejected = None, 0
        for p in pool:
            cand = LayerPlan(p, creative)
            if np.abs(cand.total_end).max() > pc.max_offset + 1e-9:
                rejected += 1                         # the SUM must stay in range
                continue
            pred = self._world.predict(now, current, shown, music, cand)
            verdict = self._critic.judge(cand, pred, hold, baseline, ctx)
            if not verdict.ok:
                rejected += 1
            elif best is None or verdict.score > best[0] + self.config.tie_tolerance:
                best = (verdict.score, p, pred)
        if best is None or (action != "adopt" and best[0] < self.iplan_score + pc.commit_margin):
            return False
        score, plan, pred = best
        self.iplan, self.iplan_score = plan, score
        if plan.goal in ("BUILD", "RELEASE"):
            self.last_used[plan.direction] = now
        if self.config.use_memory:
            self.memory.remember(t=now, goal=plan.goal, direction=plan.direction, lead="MOTION", partners=(),
                                 start=plan.start, duration=plan.duration, end=plan.end)
        self._refresh()
        self.messages.append((now, "MOTION", "team", "INTENSITY", plan.describe()))
        self.predictions.append((pred.times, pred.controls))
        self._log(now, plan.goal, action, plan.describe(), score, len(pool), rejected)
        return True

    def _log(self, now, goal, action, plan, score, n, rejected) -> None:
        self.decisions.append({"t": now, "goal": goal, "action": action, "plan": plan, "score": score,
                               "candidates": n, "rejected": rejected})


C_MULTI = TeamConfig(**{f.name: getattr(C_MEMORY, f.name) for f in fields(C_MEMORY)})
C_MULTI_NO_NEGOTIATION = replace(C_MULTI, negotiation=False)
C_MULTI_V11 = replace(C_MULTI, intensity_layer=True)
# v1.2 (F64): + the composition stays in range by itself (with a larger intensity layer the specialists
# could fill the room left by a RELEASE, and the layer could then not be removed)
C_MULTI_V12 = replace(C_MULTI_V11, composition_range=True)
TeamConfig.controller = TeamController