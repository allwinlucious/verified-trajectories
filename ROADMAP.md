# Roadmap

**The goal:** to demonstrate that from a good spec, AI agents can prove the math, translate it into Rattle, and
build a binary that is proved to meet the spec.

Every phase goes through the same four steps:

1. **Spec:** what every correct answer must satisfy, in physics terms.
2. **Lean:** the math, proved: the answer is time-optimal, and the feasible durations are what the spec says.
3. **Rattle:** the code, written from the spec alone (clean room), proved to meet it down to floating point, and built
   to a verified x86-64 binary.
4. **Tests and comparison:** every guarantee of the spec checked on tens of thousands of cases, with
   [Ruckig](https://github.com/pantor/ruckig) run as an independent check that the spec says the right thing; the
   binary checked against the same cases, and its duration and speed per call compared with Ruckig's where the
   problems match.

Legend: ✅ done · 🟡 partly · 🔜 next · ⬜ planned · — not applicable

## The plan from here (2026-12-22)

**Rule: everything is proved.** A feature counts as done only when its guarantees are machine-checked. Passing tests
is not enough, and anything only argued stays listed as open.

| Step | Done when | Status |
|---|---|---|
| **Translator:** use Rattle's translator (`antt/mathlib/tools/translate`) on this repository's theorems, and replace the hand-written AnTT versions, so the link between the provers is checked by a machine | every binary's optimality rests on the translated theorem | 🟡 trial on one theorem: `Velocity1D.fastest_isLeast` translated and checked by both AnTT kernels; the Rattle crate cannot use it yet without a bridge proof |
| **One-axis general binary:** one axis, any state to any state, a binary for the general case | optimal and within limits at every instant, proved | ✅ [`position_jerk_general`](rattle/position_jerk_general/NOTES.md#what-is-proved): proved for every valid input; 4.4 to 7.0 µs a call on average by class of input on a cloud machine, 0.6 ms on the slowest input known; the version before its last change took 12 to 15 µs on an older Xeon |
| **Control-loop library:** one library with an online control loop that samples position, velocity and acceleration at time `t`, replans every cycle, validates input and reports errors | a C++ or Python program can drive a simulated joint with it | 🟡 planning, sampling and an online control loop with a protective stop are built and proved for one joint ([`motion`](docs/library.md), [`controller`](rattle/controller/NOTES.md)), callable from C, C++, Rust and Python; open: guarantees across a change of the input, extrema and the other parts listed in the [spec](spec/library-and-online-loop.md#the-controller) |
| **The same bits again:** the same binary, input, stored state and floating-point settings give the same bits, on any thread and in any order ([spec](spec/determinism-and-running-time.md#deterministic)) | proved for every public function of the library and its C interface | 🟡 stated, with what is assumed of the processor. Proved for `velocity`'s `plan` and `too_long` in the pattern package ([`determinism_and_steps`](rattle/determinism_and_steps/NOTES.md)); for the whole C interface only tested, on twelve threads in shuffled order ([`tests/check_repeat.py`](tests/check_repeat.py)). Open: one answer per input for every other function, the control loop first, in the [order listed](docs/determinism-and-running-time.md#the-order-of-the-work) |
| **A limit on the steps of a call:** a number of loop passes, recursive calls and limb steps that no call exceeds, for accepted and refused inputs ([spec](spec/determinism-and-running-time.md#a-limit-on-the-steps-of-a-call)). A number of steps is not a time | proved for every solver, `plan`, `sample`, `stop`, the control loop and the C functions | 🟡 stated; every loop and recursion is [listed](docs/determinism-and-running-time.md#every-loop-and-recursion) with its proved and its believed bound. Proved for a counted copy of the shared search: at most 93 probes for every bracket it accepts, where the shipped proof gives `4.8·10^18` and 85 occur. The number is one that the program reports; that it is the work done is read from the body. Open: the shipped searches do not count yet, every exact operation allocates and no contract bounds the length of its numbers, and a control cycle runs three exact searches. The control loop comes first |
| **Many-axes modes:** time and phase synchronization, no synchronization, per-axis settings, disabled axes | verified binary, compared with Ruckig | 🟡 from rest to rest, time and straight-line synchronization are built and proved ([`multi_axis`](rattle/multi_axis/NOTES.md), [spec](spec/multi-axis-rest.md)), time synchronization with durations equal within a factor `1 + 2⁻⁵²` plus `2⁻¹⁰⁷⁰ s` and not exactly, except for axes that may stay still; from any states [`group_motion`](rattle/group_motion/NOTES.md) gives a common duration that is proved not later than the optimum to rounding, with no bound on how much earlier, also on a straight line; `plan_joints` of the library ([`joint_modes`](rattle/joint_modes/NOTES.md)) has a mode for each joint, joints that are off included, and is compared with Ruckig; what is left is in the spec ([`spec/many-axes-modes.md`](spec/many-axes-modes.md)) |
| **Limits per direction, states outside the limits, and duration settings:** different limits in each direction, starting outside the limits, minimum duration, durations as multiples of the control cycle | proved and built, with the guarantees of its spec met | 🟡 spec written ([`spec/limits-and-durations.md`](spec/limits-and-durations.md)); minimum and whole-cycle durations are built and proved for joints of all kinds ([`durations`](rattle/durations/NOTES.md)) and are settings of `plan_joints`; starts outside the limits are built and proved for one joint, several joints and both control loops ([`spec/start-outside.md`](spec/start-outside.md)); limits per direction are built and proved for joints with a jerk limit, one or several together ([position](rattle/position_jerk_directional/NOTES.md), [velocity](rattle/velocity_state/NOTES.md#limits-per-direction), and the [protective stop](rattle/velocity_state/NOTES.md#the-protective-stop-with-limits-per-direction)) and are in the library and both control loops, on a line and with a given duration too ([rules](spec/library-and-online-loop.md#limits-for-each-direction)); not without a jerk limit, nor from a start outside such limits ([list](spec/motion.md#what-is-refused-with-limits-per-direction)) |
| **Robot demos:** MuJoCo on a laptop for quick tests; Isaac Sim for the demos in this repository. An industrial arm, a collaborative arm and a humanoid | videos and a script that reproduces them | 🟡 five MuJoCo demos with a script for each ([examples](examples/README.md)); nothing in Isaac Sim |
| **Intermediate waypoints, position limits, tracking:** intermediate waypoints, position limits, tracking a moving target | proved, and compared where a comparison is possible | ⬜ |
| **Retiming the action chunk of a VLA model:** all joints reach the points of a recorded action chunk together, within their limits. This needs joints that start and end in motion, and later paths through waypoints | proved, and shown on a recorded chunk | ⬜ (later) |
| **Blends and other features:** | | ⬜ (deferred) |

## Quality bar

- One library with one interface, and its shared math and proofs written once.
- Code readable by a robotics engineer, with no copied or dead code.
- A short README with the proofs explained and the history elsewhere.
- C++ and Python bindings, clear errors, and examples.
- Verified binaries are x86-64 only (accepted limitation).
- Accepted input range (this repository's own specification, implemented by the verified solvers): all kinematic limits below
  `1e9`, duration at most `7e3`, anything else rejected with an error (within a relative `2⁻⁵²` of `7e3` a move may
  fall on either side: `multi_axis` may refuse it, `position_jerk_general` and
  `multi_axis` may take that much longer); accuracy is relative to the value and
  ulp-floored, as tight as [wide-limit-bounds.md](docs/wide-limit-bounds.md) shows.
- The library is released only after the general any-state solver is proved (done, 2026-12-23). An importable C++/Python library
  without a verdict ships beside the verified control program, labelled as such.

## The problems

One axis through arbitrary states; many axes is time-synchronized. The table is the record of the math and the
binaries so far; the plan above says what comes next.

| Step | Spec | Lean | Rattle binary | Test evidence |
|---|---|---|---|---|
| **velocity control** — velocity, acceleration limit | ✅ | ✅ | ✅ safety + optimality proofs: time-optimal (Lean in AnTT) | ✅ identical durations; ✅ speed per call measured (benchmark) |
| **position control** — position rest to rest, velocity + acceleration limits | ✅ | ✅ | ✅ safety + optimality proofs: time-optimal (Lean in AnTT) | ✅ binary within 1.14 ulp of the optimum, Ruckig 1.57 |
| **S-curve** — velocity, jerk limit | ✅ | ✅ | ✅ safety + optimality proofs: time-optimal (Lean in AnTT) | ✅ binary within 2.14 ulp of the optimum, Ruckig 2.50 on the same cases |
| **7-phase jerk-limited** — position rest to rest, jerk limit | ✅ | ✅ | ✅ safety + optimality proofs: time-optimal (Lean in AnTT) | ✅ binary within 1.90 ulp of the optimum, Ruckig 4.56 on the same cases |
| **braking** — braking from every state that can stop within the limits (see *Braking* below), jerk limit | ✅ | ✅ | ✅ safety + optimality proofs: time-optimal (Lean in AnTT) | ✅ binary: every stop within the limits on 20,148 states, durations within 10.6 ulp (5.9·2⁻⁵² relative) of the optimum; Ruckig 3.1 ulp, but wrong on 35 near-rest states |
| **arbitrary states** — from any `(p0, v0, a0)` to any `(pf, vf, af)` under velocity, acceleration and jerk limits; and velocity control from any `(v0, a0)` | ✅ velocity from any state, position from any state, jerk-limited moving states, general case | 🟡 `VelocityState1D`, `PositionState1D`, `PositionJerkState1D`; general `a0`, `af`: least time and its closed form proved (`PositionJerkGeneral1D`) | ✅ velocity from any state, position from any state, jerk-limited moving states, general case: safety + optimality proofs, time-optimal (the general case proves its own optimum in AnTT). The jerk-limited moving states solver takes under 0.1 ms a case on average and has the wider range and relative bounds. The general solver takes 4.4 to 7.0 µs a call on average by class of input on a cloud machine; the version before its last change took 12 to 15 µs on an older Xeon Gold 5218 | 🟡 velocity from any state: within 1.82 ulp; position from any state, jerk-limited moving states: no unexpected differences; jerk-limited moving states binary worst 1.73 ulp, Ruckig 50.7 ulp outside the four known differences |
| **many axes** — many DoF, time-synchronized: any number of axes, each with its own limits, from arbitrary states, finishing together | ✅ | 🟡 rest to rest proved (`Sync`, `BrakeN`); arbitrary states: `T_sync` exists and is attained (`SyncGeneral`) | 🟡 rest to rest: [`multi_axis`](rattle/multi_axis/NOTES.md), durations equal within a factor `1 + 2⁻⁵²` plus `2⁻¹⁰⁷⁰ s`, not exactly; any states: [`moving_axes_general`](rattle/moving_axes_general/NOTES.md), bounded on one side only | ✅ 10,000 cases, 0 unexpected differences |
| **blends** — blends through a corner (2-D, zone or turn rate) | ✅ | 🟡 see Blends | ⬜ | Ruckig has no blends: compared against stopping at `B` |

Arbitrary states ran in four steps: **velocity from any state** velocity control from any `(v0, a0)` to any
`(vf, af)` with a jerk limit (`spec/velocity-state-1dof.md`, `VelocityState1D`); **position from any state** position
from any `(p0, v0)` to any `(pf, vf)` without a jerk limit; **jerk-limited moving states** jerk-limited position from
any `(p0, v0, 0)` to any `(pf, vf, 0)` (`spec/position-jerk-state-1dof.md`, `PositionJerkState1D`), which had a
proved binary of its own until 2026-12-26 and is now a case of the next one; **the general case** any `(p0, v0, a0)` to any `(pf, vf, af)`
(`spec/position-jerk-general-1dof.md`, `position_jerk_general`), proved too. Many axes then takes any number of axes,
time-synchronized, from arbitrary states: from there an axis may not be able to stretch to every longer duration, so
the common time is the earliest one every axis can meet.

The arbitrary-states problem for one axis brings in profiles that overshoot and come back, targets with nonzero
acceleration, and durations that are feasible only in some intervals (blocked intervals), so its `with_duration` is
no longer "every `t ≥ T*`".

**Rattle track, cross-cutting:**

| Milestone | Status |
|---|---|
| **Rattle compiler:** build the compiler | ✅ |
| **Float error bound:** the computed `T*` is within a few ulps of the real optimum | ✅ proved for the eight one-axis optimal crates, on both sides; `multi_axis` and `moving_axes_general` bound one side only (not later than the optimum, to rounding); each crate's spec states its bound, for the first five: `2⁻⁵¹·T* + 2⁻¹⁰⁷⁴` for velocity, `8·2⁻⁵²·T* + 2⁻¹⁰⁷⁴` for position, the S-curve and the 7-phase profile, and `8·2⁻⁵²·T* + 4·2⁻¹⁰⁷⁴` for brake |
| **Lean to AnTT proofs:** state each Lean theorem again in Rattle's logic (AnTT) and prove it there | ✅ done by hand for the first five crates, and for the others as their notes say ([From Lean to AnTT](docs/lean-to-antt.md)). No program checks that the two statements agree (see *Translator* above) |
| **Benchmark:** time per call of the verified binary against Ruckig's, on the same cases | ✅ native x86-64. The five closed-form solvers, solver only: 2.2–5.3× faster per call than a release-built Ruckig, each doing less work than its general solver. The four moving-state binaries, only end to end, text included: 0.97× and 1.11× Ruckig's time for velocity and position from any state, 11× and 7× for the two jerk-limited ones, before their arithmetic became faster ([benchmark](docs/speed.md)) |

The sections below are the math track, in the order it was proved.

## Time-optimal profiles without jerk limits

| Problem | What gets proved | Status |
|---|---|---|
| Velocity control, acceleration limit | Full acceleration is time-optimal; a profile of duration `t_f` exists iff `t_f ≥ T*` | ✅ |
| Position control, rest to rest, velocity + acceleration limits | The trapezoid (or triangle) is time-optimal | ✅ |
| Synchronization for position control | A motion of duration `T` exists **iff** `T ≥ T*`: the feasible durations are exactly `[T*, ∞)` | ✅ |
| Many axes, time-synchronized | The slowest axis's `T*` is the optimal common time, and every axis can meet it (from position-control synchronization) | ✅ |

## Jerk limits

Real motors and gearboxes need bounded jerk; this is the core one-axis jerk-limited problem.

| Problem | What gets proved | Status |
|---|---|---|
| Velocity control with acceleration + jerk limits (S-curve) | The S-curve (jerk up, constant acceleration, jerk down) is time-optimal; every longer duration is possible | ✅ |
| Position control, rest to rest, with jerk limits (7-phase) | The 7-phase S-curve is time-optimal, with its 4 shape cases (`PositionJerk1D.fastest_isLeast`) | ✅ |
| Synchronization for 7-phase jerk-limited | Which durations are feasible (with jerk limits, not always an interval: a known subtlety) | 🟡 rest to rest, the least common duration is the slowest axis's (`SyncGeneral.sync_isLeast_of_rest`); from moving states it can be longer than every axis's own (`ManyAxes`) |

## Braking

The safety guarantee: **from any state within the limits whose speed is still within them once its acceleration is gone,
`|v + a|a|/(2j)| ≤ v_max`, the axis can stop, and it does so within a proved time.** This is what an emergency stop or a protective stop relies on.

| Problem | What gets proved | Status |
|---|---|---|
| Stop from `(v, a)` under acceleration + jerk limits | The time-optimal stop: the least duration whose velocity change fits between the two jerk envelopes, attained by an envelope (`Brake.optimal_stop`; matches Ruckig on 24,749 states) | ✅ |
| A worst-case bound | For every state within the limits, a stop within all limits in at most `T_stop = v_max/a_max + 2 a_max/j`, and from no other state (`Brake.exists_stop`, `Brake.exists_stop_iff`; Ruckig's optimal stops come within 0.0001 % of it) | ✅ |
| Many axes | From states within the limits on every axis, all axes stop within the largest of their bounds and hold at rest, within every limit at every instant (`BrakeN.all_stop`) | ✅ |

## Blends

Moving from `A` to `C` through a corner `B` without stopping, and without passing through `B`. The motion obeys
the stricter of the two segments' limits, speed `V` and acceleration `A` (as magnitudes in the plane). Two
separate scenarios, one constraint each (see [`docs/blends.md`](docs/blends.md)):

- **Blend zone `r`:** inside the circle of radius `r` around `B` the path can be anything; outside, it stays on
  the lines.
- **Turn rate `ω`:** the direction of motion turns no faster than `ω`; the path can leave the lines anywhere.

Before the acceleration limit, the first proofs used a speed limit with a turn-rate limit or a minimum turning
radius.

| Problem | What gets proved | Status |
|---|---|---|
| The blend problem, stated exactly | The spec: the motion, the two scenarios, and why a zone needs an acceleration limit to have an optimum | ✅ |
| A lower bound on every blend | For every direction `ψ` (within `π/2` of the turn), a calibration inequality bounds the time of any blend from below (`Blend.lower_bound`) | ✅ |
| Time-optimal blend, radius scenario | Arc – straight – arc at full speed is the fastest blend of a symmetric corner (`Blend.radius_isLeast`) | ✅ |
| Time-optimal blend, turn-rate scenario | The same with `ρ = v_max / ω` (`Blend.turnRate_isLeast`) | ✅ |
| Asymmetric corners | Legs of different lengths: the straight is the outer tangent of the turning circles at `A` and `C`, and the lower bound for its direction `ψ` is tight (`Blend.radius_isLeast2`, `Blend.turnRate_isLeast2`) | ✅ |
| Short legs, turn rate | When `L ≤ (v_max / ω) tan(θ/2)` the turn doesn't fit at full speed: the arc tangent at `A` and `C`, at the reduced speed that turns at exactly `ω`, takes `θ / ω` and is fastest (`Blend.turnRate_short_isLeast`) | ✅ |
| Zone, the turn fits, `θ ≤ 120°` | Full-speed arc – straight – arc from the circle is fastest; a calibration in velocity space (`BlendZone.zone_isLeast`, `zone_lower_bound`) | ✅ |
| Turn rate with an acceleration limit | Arc – straight – arc with `ρ = max(V/ω, V²/A)`, symmetric and asymmetric, where the turn rate binds or the knees are at most 60° (`BlendZone.turnAccel_isLeast`, `…2`) | ✅ |
| Zone, tight | Proved bracket: the slow arc above (`slowArc_mem`), a zone-size bound below for `θ ≤ 120°` (`zone_lower_bound_tight`); the optimum in between, numerically | 🟡 bracket proved, exact optimum open |
| Zone, `θ > 120°` | Full speed is no longer fastest, proved in a zone with room for the slowdown (`BlendSharp.zone_not_optimal`); the fastest blend follows catenaries in velocity space, computed (removed blend script, in git history at `c1d8366f72b7392b9a30ed93074f2595d282c488`) | 🟡 threshold proved, optimum computed |
| Jerk limit everywhere, lower bounds | The full-speed times without the jerk limit bound every jerk-limited blend from below, in a general model with revisits and stops, for `θ ≤ 120°` (for the turn rate, also when it binds) (`BlendJerk.jerkZone_lower`, `jerkRate_lower`) | ✅ |
| Jerk limit everywhere, the optimum | A full-speed blend with its turn rate ramped within the jerk limit is feasible where the ramp and the zone or legs have room (in a zone, with `J > A²/V`). Where the lower bound holds too (`θ ≤ 120°`; for the turn rate, equal legs, and `θ ≤ 120°` or `V/ω ≥ V²/A`), the infimum of the times lies within a gap of at most `τ(1 − cos(θ/2))` of it, which in a zone with `J ≥ 2A²/V` is at most `(2A/J)(1 − cos(θ/2))` (`BlendJerkUpper.jerkZone_bracket2`, `jerk_gap_le`, `jerkRate_bracket2`). Numerically, the construction with the fastest ramp matches the optimum | 🟡 bracket proved, exact optimum open |

The findings: the common blend, a single arc tangent to both lines, is fastest only when it starts right at
`A`; otherwise arc – straight – arc is strictly faster. With an acceleration limit, full speed is proved fastest up to a 120° turn, where the turn fits the zone.
Past 120°, in a zone with room, it is proved not to be; computed, not proved, the fastest blend slows down a little to
turn and never stops.

## Tests against Ruckig

| Problem | Status |
|---|---|
| Velocity control, 1 axis | ✅ every guarantee met in the old test range; durations within 0.92 ulp. The current range is compared in [docs/ruckig-comparison.md](docs/ruckig-comparison.md) |
| Position control, rest to rest | ✅ durations within 1.57 ulp of the Lean-proved `T*` |
| S-curve (jerk-limited velocity) | ✅ durations within 1.54 ulp of the Lean-proved `T*`; 2 peaks over `a_max` by `1e-13`, within Ruckig's `1e-12` |
| 7-phase jerk-limited position | ✅ durations within 2.99 ulp of the spec's closed-form `T*` on 20,048 moves (proved optimal in Lean) |
| Braking | ✅ every stop within the proved bound (within 0.0001 % of it); the proved optimal stop matches Ruckig's on all 24,749 states |
| Blends | Ruckig has no blends; the baseline is stopping at `B`, 30–55 % slower than the numerical jerk-limited blend ([comparison](docs/ruckig-comparison.md)) |

## Open questions

- **Exact blend optima** above 120° and with the jerk limit are research problems (see [`docs/blends.md`](docs/blends.md)).
- **Can the Lean statements be carried into AnTT mechanically,** with Rattle's translator, or does each need
  a hand-written bridge?
