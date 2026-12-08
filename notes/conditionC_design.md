# Condition C: creative agent(s) - DESIGN v0 (3 Nov 2026, for implementation and the professor)

Status: conceptual architecture to freeze before coding. Numbers marked ENGINEERING are starting
values for a sensitivity analysis (same discipline as B: tuning seeds -> holdout).
Labels as for A and B: LIT = the source implements/finds this; ADAPT = supports the principle, we
translate it; ENGINEERING / ARTIST = our own choice. Read status is given for every source.

## 1. Research purpose
- A (reactive controller): current input -> action. B (stateful controller): recent history -> accepted emotion -> action.
  C (agentic): accepted emotion + music + visual state + memory -> GOAL -> alternative plans ->
  predicted consequences -> critique -> act part -> observe -> replan.
- Gap C addresses (F43, measured; CORRECTED 5 Nov): with B the emotion-driven controls change during
  stable emotion only through ERRORS (false alarms), never deliberately (the first "frozen, range
  0.001" figure was a seed-0 artefact; with a seed per clip: range 0.038, from false alarms),
  and visual changes start at arbitrary moments (B confirms ~1.5 s after the change, ignoring the
  musical pulse). Saturation never occurs (0% of frames) -> a constraint, not a goal.
- RQ-C1: does a goal-directed planning agent create temporal development during stable emotion and
  musically timed transitions WITHOUT losing emotional readability, music following or calm?
- RQ-C2 (C-multi): does a team of specialist agents coordinating through a shared state produce more
  varied yet coherent development than one central planner?
- RQ-C3 (C-neural): does a learned PERCEPTUAL world model (rendered frames) improve plan choice?

## 2. C-single architecture (hierarchical: slow agent over a fast path)

    PerformanceFrame (30 fps)
       |-> PERCEPTION  = B v1's two _Dimension objects, unchanged -> accepted (v, a), mode, info
       |-> MUSIC STATE = loudness, onsets, online tempo/phase -> predicted next beat (past only)
       v
    SLOW AGENT (every 1 s + on events: accepted change, plan failure)
       GOAL MANAGER -> PLANNER (candidates) -> WORLD MODEL (simulate H s) -> CRITIC (score)
       -> chosen plan = offset trajectories d(t) for some controls + start time
       -> MEMORY stores the episode; after execution, outcome is compared with the prediction
       v
    FAST PATH (every frame, like B): A's formulas(committed emotion, CURRENT music) + d(t)
       -> shared smoother -> TouchDesigner

- Design rule (as A -> B): C differs from B ONLY in the agent layer. With the agent switched off
  (d = 0, no beat wait) C reproduces B exactly ("C-null" = sanity check and first ablation).
- The music path stays per-frame and untouched (the reason B beat smoothing on EMOPIA, F41-F42).

## 3. State (what the agent observes; nothing from the future)
- Emotion: B's accepted (v, a), mode per dimension, time since the last accepted change.
- Music: loudness level and trend (last 4 s), attack rate, predicted next beat time and tempo,
  confidence of the beat prediction.
- Visual: current sent controls Z_t, the agent's current offsets d, last 20 s of Z.
- Agent: current goal and plan, progress, memory (Sec. 6).

## 4. Goal vocabulary (small on purpose)
| Goal | Meaning | Typical trigger (rule of the goal manager) |
|---|---|---|
| TRANSITION | carry an accepted emotion change, start on a beat | B accepts a change |
| HOLD | keep the current composition | just after a transition; low beat confidence |
| DEVELOP | slow drift of one aspect inside the emotion region | stable emotion, stable music, an aspect dormant |
| BUILD | raise intensity inside the region | music energy rising (loudness / attack rate trend) |
| RELEASE | lower intensity inside the region / return offsets toward 0 | music energy falling, or after a BUILD |
| CONTRAST | move one aspect up and another down, same overall intensity | the same aspect has led for long |
| RETURN | come back to an earlier configuration (motif) from memory | long stable section, a remembered motif in the same quadrant |
Goals are intentions (WHAT); plans are means (HOW: which controls, how far, how fast, when).

## 5. Plan representation
- Plan = goal, control group(s), offset trajectory d_c(t) over horizon H = 5 s (ENGINEERING),
  start time (now or the predicted next beat if it comes within 0.6 s, ENGINEERING), shape
  (smooth S-curve), expected outcome (from the world model), reason code.
- Control groups (also the C-multi agents): COLOUR = palette; FORM = deformation, turbulence;
  MOTION = speed, density. Feedback stays fixed (F2 fairness rule).
- The planner proposes ~3-6 candidates per goal (different groups / amplitudes / start times).

## 6. Memory
- Working memory (20 s): emotion, music, controls, plans and their outcomes.
- Episodic memory (whole performance): episode = {goal, group, offsets, start, end, context
  (quadrant, music energy), predicted vs observed outcome, success flag}.
- Uses: repetition penalty (recency-weighted use of each group/goal); RETURN retrieves a past
  successful configuration in the same quadrant; reflection = predicted vs observed outcome ->
  failure flag -> early replan and lower preference for that plan type in that context.
  ADAPT: Reflexion (Shinn et al. 2023; abstract read): feedback stored as episodic memory to improve
  later decisions; ours is numeric, not verbal.

## 7. Hand-built world model (C-single, C-multi)
- Simulates H s ahead: future control = shared smoother applied to (A's formulas(committed emotion,
  music held at its recent average) + plan offsets). Emotion and music assumed persistent over H.
- Derived predictions: per-control trajectories, overall intensity (mean of the arousal-driven
  controls), activity (|change| per s), decoded emotion (Sec. 8), distance to the 0/1 limits.
- It predicts CONTROL values (known dynamics). Predicting what the viewer SEES is C-neural (Sec. 15).

## 8. Critic (internal, operational rules; NOT the evaluation)
- Hard constraints (plan rejected): decoded emotion must stay in B's accepted quadrant with a margin
  (decoding = inverse of A's linear formulas, music terms removed); controls within [0.05, 0.95];
  rate limit |dZ/dt| <= a maximum (ENGINEERING).
- Soft score: goal fit (does the predicted outcome realise the goal?) + start on the predicted beat
  - repetition (memory) + balance (prefer groups dormant longest) - effort (sum |d change|).
- Weights: ENGINEERING, sensitivity analysis later. Independence from evaluation: Sec. 17.

## 9. Replanning loop
- Every 1 s (ENGINEERING) and immediately on: accepted emotion change, plan failure (observed
  deviates from predicted by > tolerance), predicted beat missed. Execute only the first part, then
  observe and replan (receding horizon; ADAPT from MPC and from ReAct's interleaving of reasoning,
  acting and observing - Yao et al., ICLR 2023, abstract read).

## 10. Fast / slow
- Fast (30 fps): committed emotion + current music via A's formulas + interpolated d(t) -> smoother.
- Slow (1 Hz + events): the agent. Cost per decision is small (few candidates x 5 s simulation),
  so the same code runs offline on 10 h of EMOPIA and live.
- No LLM in C v1: latency, non-determinism and cost would prevent the offline evaluation at scale
  and reproducibility. Agents exchange STRUCTURED messages (plans, scores, bids); a readable text log
  of every decision (goal, plan, reason code, scores) is kept for the thesis and the live demo.

## 11. C-multi architecture
- Three specialist agents, each = its own goal manager, planner, critic and memory, LIMITED to its
  controls: COLOUR (palette), FORM (deformation, turbulence), MOTION (speed, density).
- Shared state = blackboard (accepted emotion, music, all controls, every agent's intention).
  ADAPT: blackboard architecture - specialist knowledge sources contribute to a shared state and a
  separate control component decides who acts (Hayes-Roth 1985, BB1; read via secondary source only).
- Conductor: timing and global constraints only, NO aesthetic decisions (see Sec. 14).
  LIT: Musebots (Eigenfeldt, MUME 2016, read): autonomous agents, one per musical part, exchange
  state and intentions over OSC; the Conductor generates timecode, routes messages, launches
  ensembles - musical decisions stay with the agents. LIT: Kinetic Engine (Eigenfeldt 2009,
  eContact 11.4, read): rhythm agents with personalities negotiate by messages (request -> accept ->
  interlock or align); a conductor agent sets tempo and a density goal and sends ratings back
  ("too low"); behaviour emerges bottom-up, the composer shapes it top-down.

## 12. Agent responsibilities
| Agent | Controls | Own goal question | Own memory |
|---|---|---|---|
| COLOUR | palette | how should the colour evolve inside this emotion? | last colour moves, colour motifs |
| FORM | deformation, turbulence | how should the shape / texture evolve? | last form moves, form motifs |
| MOTION | speed, density | how should movement / fullness evolve with the music energy? | last motion moves |
- The fast music path stays outside the agents (identical for every condition).

## 13. Communication protocol (structured messages on the blackboard)
- INTENT {agent, goal, plan summary, urgency bid, earliest start}: each slow tick.
- REQUEST {from, to, kind: complement | align}: e.g. FORM asks MOTION to RELEASE while it BUILDs
  (ADAPT: Kinetic Engine's request/accept interactions).
- AWARD / DEFER {agent}: from the conductor (ADAPT: Contract Net, Smith 1980, IEEE Trans. Computers,
  key sections read: announcement -> bids -> award, negotiation as a local process without global
  control).
- BROADCAST {TRANSITION, beat time}: all agents carry an accepted emotion change on the same beat.

## 14. Coordination rules (the conductor allocates turns; it never designs plans)
- At most 2 agents in BUILD at once; at most 1 CONTRAST leader.
- Conflicting intents: the higher urgency bid wins (bid = time since the agent's last development +
  fit of its goal to the music trend); ties -> agent dormant longest.
- Global readability veto: a set of awarded plans that together makes the decoded quadrant unreadable
  is cut back (the lowest bid is deferred).
- TRANSITION overrides everything and is synchronised on one beat.
- Check that it stays decentralised: log how often the conductor overrides vs simply awards.

## 15. C-neural extension
- A neural world model only makes sense for what is NOT known analytically: the RENDERED result.
  Learned perceptual forward model: (current visual descriptors, planned control trajectory over H)
  -> predicted descriptor trajectory.
- Descriptors from TouchDesigner frames: brightness, colour statistics, motion energy (optical flow
  magnitude), spatial spread, visual complexity (edge density / compression ratio). Motivation:
  the measured coupled effects (F2: speed x feedback trails, density looks faster).
- Data: the recording pipeline (roadmap week 6) drives TD with random and structured control
  sequences; thousands of (state, controls, next descriptors) samples.
- The same agent(s); only the world model changes -> C-neural vs C-single/C-multi isolates it.

## 16. Perceptual world model: inputs / outputs (first spec)
- In: last 1 s of descriptors (k x 1 s), control trajectory for the next H s, (optional) music
  energy. Out: descriptors over the next H s. Baseline to beat: the hand-built model + a linear
  regression from controls to descriptors. Metric: prediction error on held-out sequences.

## 17. Evaluation (fixed before building; independent from the critic)
- Guard rails vs B (C must not lose): emotion readability (share of time the decoded quadrant is
  right, computed on the OUTPUT); music following (correlation of the music-driven part of speed /
  density with the music); calm (fluctuation not caused by plans); false moves (B's false alarms,
  shared perception -> should be equal).
- Independent measures the critic never optimises directly: diversity over time (Vendi score of
  the 6-D control vectors in sliding windows; Friedman & Dieng, TMLR 2023, checked); recurrence /
  structure (recurrence rate; Marwan et al. 2007, not read); development during holds (range of the
  emotion-driven controls within a clip); transitions on salient attacks (+-70 ms, salience as in
  Dixon & Cambouropoulos, ECAI 2000, read: longer, louder, lower notes; compared with the chance
  rate from attack density); smoothness (sum |dZ|, max rate); world-model prediction error.
- Human study (later): emotion match, coherence with the music, interest / intentionality.
- Protocol: EMOPIA with simulated Part I first (E3), then real estimator (E2); tuning seeds on train
  songs, holdout on val/test songs and new seeds; paired bootstrap as before.

## 18. Ablations
- C-null (agent off = B), C without memory, C without critic (first candidate), C without world
  model (plans scored without simulation), C without beat timing.
- C-multi: without negotiation (agents act independently), conductor as central planner (to show
  the difference between coordination and centralisation).
- C-neural: hand-built vs learned world model, same agent(s).

## Online beat prediction (needed for TRANSITION and plan start times)
- Causal adaptation of Dixon & Cambouropoulos (ECAI 2000, read; their system is OFFLINE): attacks =
  notes within 70 ms; IOIs of the last ~6 s clustered with 25 ms width; tempo = best cluster
  (with integer-multiple bonus); phase from the last salient attack; next beat = last beat + period.
  Check: share of predicted beats that hit an attack within +-70 ms vs chance.

## Agent framing for the thesis
- Wording for the thesis (careful): "The experimental progression is ANALOGOUS to the classical
  distinction between reflex, state/model-informed and goal-directed agents (Russell & Norvig,
  AI: A Modern Approach - textbook)." A and B are controllers, not full autonomous agents; the
  agent contribution of the thesis is C.
- LLM-agent planning taxonomy (Huang et al. 2024, arXiv 2402.02716, abstract read): task
  decomposition (goal -> plan -> gestures), plan selection (candidates + critic), external module
  (world model), reflection and memory (episodes) - C has all four, implemented without an LLM.
- Computational creativity: "creative tripod" skill, appreciation, imagination (Colton 2008,
  "Creativity versus the perception of creativity in computational systems", read in part): the
  critic is the system's appreciation of its own output.
- Closest precedent of a predictive planner in music: Augustine, "Predictive Controlled Music"
  (arXiv 2601.04221, 2025, read): MPC with an aesthetic assessment function, offline, no evaluation.

## To read next
- Bown, Carey & Eigenfeldt 2015, "Manifesto for a Musebot Ensemble" (ISEA) - original protocol.
- Hayes-Roth 1985 "A blackboard architecture for control" (original).
- Berlyne 1971 (novelty / arousal potential) - why moderate development, not random change.
- Ha & Schmidhuber 2018 "World Models"; Hafner et al. Dreamer - for C-neural.
- Ventura 2016 ICCC "Mere generation" (levels of creative autonomy); Jordanous (evaluation of creativity).

## How C's design was decided (decision record, 2-5 Nov)
Each step: options considered -> arguments / evidence -> decision.

1. Starting point (after B was finished, 2 Nov). The plan said "C v1: single planner, short horizon,
   same mapping and smoother" (evaluation_literature Sec. 7). C = "planning": what should happen NEXT.
2. First options considered (3 Nov): (1) start transitions on the music's beat, (2) plan smooth
   coordinated moves of all controls, (3) anticipate emotion changes before B confirms them,
   (4) variation during long stable moments, or all of them in one planner. The first
   recommendation was 1 + 2 (measurable now, no new false-alarm risk).
3. Aim raised: a STRONG contribution that is really about AGENTS. The proposal that followed: C as a
   closed-loop agent (perceive -> goal -> memory -> plan alternatives -> predict -> critique -> act ->
   observe -> replan), semantic actions (BUILD, RELEASE, HOLD, ...), a slow agent over a fast reflex
   path, B's accepted emotion as fixed input (experimental isolation: C must not replace B's change
   detection), no future MIDI, v1 with a hand-built world model and v2 with a learned one, and
   ablations to show which agent ability helps. Adopted.
4. Evidence check before deciding the goals (F43): controls never saturate (0% of frames) ->
   "headroom / avoid saturation", one of the proposed examples, has nothing to fix: kept as a
   constraint only. B's emotion side does not develop deliberately during stable emotion ->
   development during stable emotion moved INTO C v1 (an earlier proposal had postponed it), because
   without it goals, memory and critic would have almost nothing to decide. Anticipation (option 3)
   postponed to a later C version: it would change B's detection and break the isolation.
5. Evaluation independence: if the critic's score is also the evaluation, C wins by definition.
   -> Guard rails C must not lose vs B + measures the critic never optimises + ablations + human
   study. Added on review: readability is a constraint, not evidence; diversity (Vendi) is only
   reported together with jitter, plan stability and readability (random jumping is also "diverse").
6. Neural world model: predicting control values would be pointless (they are known exactly); a
   learned model is worth it only for what the viewer SEES (descriptors of the rendered
   TouchDesigner frames), where the coupled effects of F2 live.
7. Multi-agent (3 Nov). A first proposal used role agents (Director / Critic / Memory / Executor).
   Objection: in a structured (non-LLM) system these are one agent's modules in separate boxes ->
   same decisions, no measurable difference ("one agent split into functions"). Adopted instead:
   specialist agents owning PARTS of the artwork with their own goals (Colour, Form, Motion) and a
   conductor that only allocates turns (bids), never designs plans - as in Musebots, Kinetic Engine,
   Contract Net and blackboard systems. Research question: one central planner vs a coordinating
   team. Progression: A -> B -> C-single -> C-multi -> C-neural.
8. No LLM in C v1: latency, non-determinism and cost would prevent evaluating on ~10 h of music
   reproducibly. Agents exchange structured messages; a readable decision log is kept.
9. Scope and time: plan for everything, cut only if needed -> notes/roadmap.md with weekly plan,
   gates (G1-G4) and an ordered cut list.
10. Wording: the A/B/C progression is ANALOGOUS to reflex / state-informed / goal-directed agents;
    A and B are controllers, the agent contribution of the thesis is C.
11. Working mode (4 Nov): because C is the core of the thesis, every idea is explained before coding
    and the code is added piece by piece, each piece with its own check script.
12. C-3 beat timing (4-5 Nov): first version failed; diagnosed (beat prediction collapses right
    after musical changes) and fixed on training songs only (F46).
13. C-4 design (5 Nov): "same emotion" defined with a DECODER (inverse of A's mapping) and the
    emotion-NEUTRAL directions of its null space; goals become directions; plans simulated by a world
    model and judged by a critic; commitment. Review of the design led to two corrections, both
    adopted: neutral ratios SOLVED from the matrix (not by intuition), and the emotion rule = same
    quadrant AND close to B's emotion (radius), stricter for neutral moves. RETURN and episodic
    memory moved to C-5 -> clean ablation steps C-beat -> C-plan -> C-plan + memory.
14. Implementation lessons (5 Nov, see "As built"): only the START of a change triggers TRANSITION;
    commitment rewritten after the first version dithered; TRANSITION keeps the neutral composition;
    F43 corrected and the development metric changed accordingly.

## As built: changes from v0 during implementation (C-1 to C-4, 3-5 Nov) - details in F44-F49
Code: controllers/agentic/ beat.py (C-1), agent.py (C-2 skeleton, C-3 commit stage, C-4 slow loop),
decoder.py, plan.py, world_model.py, critic.py, planner.py (C-4). Checks: checks/ (python -m checks.<name>).
Configs: C_NULL (= B exactly), C_BEAT (+ beat timing), C_PLAN (+ planning). Every ability is a switch.
- Beat prediction (Sec. "Online beat prediction"): as planned, plus the agent's tracker uses a 3 s
  window and confidence from the last 2 s, because the prediction collapses right after the music
  changes (F46). C-3 timing: wait for the next beat only if confidence >= 0.6 and within 0.6 s.
- Emotion rule (Sec. 8): implemented with the DECODER (Sec. 7-8): signs kept AND distance to B's
  emotion within a radius: own move 0.05 for HOLD / DEVELOP / CONTRAST, 0.20 for BUILD / RELEASE;
  total shift vs B's look <= 0.20. The critic compares three predictions (baseline, hold, plan).
- DEVELOP / CONTRAST (Sec. 4-5): along the 3 emotion-NEUTRAL directions SOLVED from the decoder's
  null space (motion_trade, texture_motion, colour_form), not guessed. BUILD / RELEASE along the pure
  arousal direction (a column of M). CONTRAST = undo or mirror the last move (A-B-A structure).
- RETURN and episodic memory moved to C-5 (Sec. 4, 6): C-4 = planning WITHOUT memory (working memory
  only: idle time per direction for the balance term, last move for CONTRAST).
- Goal manager rules fixed (Sec. 4): TRANSITION only at the START of a change (not during the whole
  TRACK); HOLD 4 s after it; BUILD / RELEASE when the 4-s loudness slope is beyond +-0.045/s
  (80th percentile of |slope| on training songs); else DEVELOP / CONTRAST alternating.
- Commitment (new, Sec. 9): an intention (move + 3 s dwell) is kept unless it becomes unsafe
  (re-judged every second) or the music asks for BUILD / RELEASE with a plan better by >= 0.15.
- TRANSITION (Sec. 4): removes only the part of the offsets the decoder sees (o - M D o) and keeps
  the emotion-neutral composition; B's false alarms no longer wipe the development.
- Evaluation (Sec. 17), refined before the full run: development = C's own offsets (deliberate) +
  diversity (Vendi, sigma 0.05, 5 controls every 0.5 s); "range" dropped (cannot separate B's false
  alarms from deliberate moves, see F43 correction); music following = correlation of the FAST parts
  (1 s moving average removed) of speed / density with the ideal; calm = std of the fast part of
  palette; readability = guard rail (constraint), not a claim. Plus plans per minute and switch reasons.


## C-4.1: two layers (after E3, 5 Nov) - details in F51-F53
- E3 showed the readability loss came only from BUILD: its arousal offset stayed in the offsets
  until a RELEASE, and its budget (0.20) ignored how far B itself already is from the true emotion.
- Options compared on training songs: smaller budget only; "resolve" only; both; no BUILD / RELEASE
  at all (best numbers, but the agent would lose its only goal that reacts to musical structure).
- Adopted: both, conceptualised as TWO LAYERS of offsets with different artistic meanings:
  NEUTRAL CREATIVE layer (DEVELOP / CONTRAST = composition, emotion-neutral, may stay) and
  TEMPORARY INTENSITY layer (BUILD = a transient, music-conditioned intensity modulation that
  disappears when its musical cause disappears: goal RESOLVE). Thesis wording: "persistent offsets
  encode compositional development, whereas BUILD is a transient music-conditioned intensity
  modulation." The decoder separates the layers exactly (no bookkeeping).
- Symmetric (amendment before the held-out run): BUILD = intensity layer up (music rising),
  RELEASE = intensity layer down (music falling: temporarily calmer, same pure arousal direction),
  RESOLVE = intensity layer back to 0 whatever its sign (the energy trend ended). In C-4 (E3)
  RELEASE removed a share of ALL offsets, composition included: inconsistent with the two layers.
  DEVELOP / CONTRAST = "what composition am I building?"; BUILD / RELEASE = "what is the music's
  energy doing now?"; RESOLVE = "that trend ended". Costs 0.3 pp readability vs the asymmetric
  version on training songs (F53 amendment); accepted for consistency and balanced intensity.
- Intensity budget derived, not tuned: 0.10 = readability radius 0.25 - p90 of B's own error.
- Option for later (not built now, to keep one mechanism per problem): ADAPTIVE BUILD budget. The
  agent asks the decoder how much room is left before readability is threatened:
  BUILD_max = min(0.10, remaining readability budget), e.g. little room when the output is already
  0.18 away, the full 0.10 when it is 0.05 away. Mathematically elegant, but it adds a mechanism
  and parameters to explain, tune and evaluate; considered only if E3b or later results need it.

## C-5: episodic memory = RETURN + IDENTITY (6 Nov) - details in F55
- Problem shown on training playlists A -> B -> A: without memory the agent's composition carries no
  emotional identity (a returning emotion looks less like itself than a different emotion does).
- Sections (one quadrant as B accepts it, >= 10 s), motif = composition on screen the longest; only the
  neutral creative layer is remembered (the intensity layer is temporary by definition).
- RETURN = "I have seen this emotion before: bring back its old composition" (recall).
  IDENTITY = "this is a different emotion: do not make it look like the other ones" (contrast).
  Both are needed: on training songs neither alone gives the structure, together they do.
- Options considered: RETURN only (simplest, recall but no contrast); RETURN + IDENTITY (adopted);
  "motif confidence" (only trust a motif that was dominant in its section) - kept in reserve as the
  first robustness improvement if E4 shows bad recalls, its share is reported; not now: several motifs
  per emotion, decay, weighting, reflection (with C-neural), learned similarity.
- Progression for the thesis: C-4.1 planning -> C-5 memory (RETURN + IDENTITY) -> if needed memory
  confidence / richer episodic memory -> C-neural reflection / learned consequences.
- The deferred design-doc uses: repetition penalty (the balance term already covers recency of
  directions), reflection (needs prediction errors: C-neural).

## C-multi v1 as built (6 Nov): complement negotiation around a SHARED emotion budget
- Roles: COLOUR (palette) composer; FORM (deformation, turbulence) composer; MOTION (speed, density)
  composer + intensity specialist (BUILD / RELEASE / RESOLVE). Perception, beat timing, world model,
  critic, episodic memory and fast path are C v1's (C v1's files untouched; code in team.py).
- Finding that shapes the design (decoder, exact): alone, only MOTION can develop without changing the
  decoded emotion (speed up / density down). COLOUR's palette always shifts valence (and a little
  arousal); FORM's controls shift both. Who can cancel whom exactly: COLOUR <- FORM; FORM turbulence <-
  MOTION; FORM deformation <- COLOUR + MOTION (both needed); MOTION's intensity move has a small
  valence side effect (~0.15 of the arousal) <- FORM. -> the decoded emotion is a SHARED resource and
  cooperation is necessary, not decorative.
- Mechanism: an agent proposes a move in its own controls; the shift beyond what its goal intends (0
  for DEVELOP / CONTRAST / RETURN; arousal only for BUILD / RELEASE; back to 0 for RESOLVE) gets a
  COMPLEMENT request: the smallest change in ONE partner's controls that cancels it, both partners only
  if no single one can ("smallest necessary complement"). Partners ACCEPT or DECLINE from their own
  state (busy with their own move; would leave their range; would undo most of their recent move). The
  lead's critic judges each candidate on the JOINT predicted state (C v1's hard rules = shared budget).
- Conductor kept weak: awards one fully agreed proposal per tick (bid = waiting time + RETURN / music
  urgency), defers the rest, broadcasts TRANSITION (everyone on one beat). It never designs a plan.
- RETURN (memory) is a joint plan: one lead (the agent farthest from its share of the motif), the others
  join; they wait for it rather than starting new moves.
- Ablation "no negotiation": no complements; each agent may show only a small PRIVATE share of emotion
  (budget / 3) with its own controls -> three small C-singles side by side.
- Options considered: private budgets + conductor veto as the main design (simpler, but closer to parallel
  C-singles) -> kept as the ablation; letting the conductor plan (would make it a central planner) -> no.
- First look (training sample: 104 steady clips, 24 A-B-A; not a pre-registered test): Vendi C v1 15.6
  -> C-multi 26.3 (no negotiation 15.7); steady readable 98.31% / 98.45% / 98.68% (B 98.87%); music r
  and jitter unchanged; A-B-A identity 0.041 / 0.045 / 0.045. Diary: 133 requests, 30 accepts, 103
  declines (busy 80, would undo 19, out of range 4) on one 86-s clip; every joint DEVELOP / CONTRAST
  keeps the decoded emotion exactly (<1e-16).
