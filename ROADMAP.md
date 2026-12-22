# Roadmap

**The goal:** to demonstrate that from a good spec, AI agents can prove the math, translate it into Rattle, and
build a binary that is proved to meet the spec, and that the result is **on par with or better than the industry
standard**, Ruckig, on every problem both solve.

Every phase goes through the same four steps:

1. **Spec:** what every correct answer must satisfy, in physics terms.
2. **Lean:** the math, proved: the answer is time-optimal, and the feasible durations are what the spec says.
3. **Rattle:** the code, written from the spec alone (clean room), proved to meet it down to floating point, and built
   to a verified x86-64 binary.
4. **Parity with Ruckig,** on tens of thousands of cases. Parity means: every guarantee of the spec holds; durations
   equal Ruckig's within a few ulp (both are proved optimal, so neither can be faster); the binary is checked against
   the same cases; and its speed per call is measured against Ruckig's. "Better" means something Ruckig can't
   offer: a proof, a fixed spec ambiguity, or a problem it doesn't solve (blends).

Legend: ✅ done · 🟡 partly · 🔜 next · ⬜ planned · — not applicable

## The plan from here (2026-12-22)

**Rule: everything is proved.** A feature counts as done only when its guarantees are machine-checked. Passing tests
is not enough, and anything only argued stays listed as open.

| # | Step | Done when | Status |
|---|---|---|---|
| S1 | **Lean → AnTT by translator.** Use Rattle's translator (`antt/mathlib/tools/translate`) on our theorems, and replace the hand-written AnTT versions, so the link between the provers is checked by a machine | every binary's optimality rests on the translated theorem | 🟡 trial on one theorem: `Velocity1D.fastest_isLeast` translated and checked by both AnTT kernels; the Rattle crate cannot use it yet without a bridge proof |
| S2 | **One axis, any state to any state:** a binary for the general case (P6c done) | optimal and within limits at every instant, proved | 🟡 in progress |
| S3 | **One library with an online control loop:** sample position, velocity and acceleration at time `t`, replan every cycle, validate input, report errors | a C++ or Python program can drive a simulated joint with it | ⬜ spec written ([`spec/library-and-online-loop.md`](spec/library-and-online-loop.md)); nothing built or proved |
| S4 | **Many axes:** time and phase synchronization, no synchronization, per-axis settings, disabled axes | verified binary, compared with Ruckig | 🟡 spec written for the modes ([`spec/many-axes-modes.md`](spec/many-axes-modes.md)); nothing built or proved for the modes — the time-synchronization core was already partly proved and compared (P7) |
| S5 | **The rest of Ruckig Community:** different limits in each direction, starting outside the limits, minimum duration, durations as multiples of the control cycle | every row of the parity table below is ✅ | ⬜ spec written ([`spec/limits-and-durations.md`](spec/limits-and-durations.md)); nothing built or proved for it yet, beyond the one-axis pieces it builds on |
| S6 | **Robots:** MuJoCo on a laptop for quick tests; Isaac Sim for the demos in this repository. An industrial arm, a collaborative arm and a humanoid | videos and a script that reproduces them | ⬜ (starts after S5) |
| S7 | **Ruckig Pro parity and beyond:** intermediate waypoints, position limits, tracking a moving target | proved, and compared where a comparison is possible | ⬜ |
| S8 | **Blends and other features** | | ⬜ (deferred) |

### Parity with Ruckig

The list comes from Ruckig's public README. "Community" is the free version; "Pro" the paid one.

| Ruckig feature | Version | Here | Step |
|---|---|---|---|
| Velocity and position control from any state (one axis) | Community | 🟡 math proved; general binary open (P6c done) | S2 |
| Time-synchronized axes | Community | 🟡 math partly proved; no binary | S4 |
| Phase synchronization, no synchronization, per-axis settings, disabled axes | Community | ⬜ | S4 |
| Different limits in each direction (`min_velocity`, `min_acceleration`) | Community | ⬜ | S5 |
| Current state outside the limits | Community | 🟡 braking covers part | S5 |
| Minimum duration | Community | 🟡 some one-axis binaries | S5 |
| Durations as multiples of the control cycle | Community | ⬜ | S5 |
| Online update loop, sampling at any time, position extrema | Community | ⬜ | S3 |
| Input validation and error codes; one library | Community | ⬜ | S3 |
| Intermediate waypoints | Pro (Community uses a cloud service) | ⬜ | S7 |
| Position limits | Pro | ⬜ | S7 |
| Tracking interface | Pro | ⬜ | S7 |

## The phases

One axis through P6; P7 is many axes, time-synchronized. P1–P8 are the record of the math and the binaries so
far; the plan above says what comes next.

| # | Phase | Spec | Lean | Rattle binary | Parity with Ruckig |
|---|---|---|---|---|---|
| P1 | Velocity, acceleration limit | ✅ | ✅ | ✅ Phase 1 + 2: time-optimal (Lean in AnTT) | ✅ identical durations; ✅ speed per call measured (R5) |
| P2 | Position rest to rest, velocity + acceleration limits | ✅ | ✅ | ✅ Phase 1 + 2: time-optimal (Lean in AnTT) | ✅ binary within 1.14 ulp of the optimum, Ruckig 1.57 |
| P3 | Velocity, jerk limit (S-curve) | ✅ | ✅ | ✅ Phase 1 + 2: time-optimal (Lean in AnTT) | ✅ binary within 2.14 ulp of the optimum, Ruckig 2.50 on the same cases |
| P4 | Position rest to rest, jerk limit (7-phase) | ✅ | ✅ | ✅ Phase 1 + 2: time-optimal (Lean in AnTT) | ✅ binary within 1.90 ulp of the optimum, Ruckig 4.56 on the same cases |
| P5 | Braking from any state, jerk limit | ✅ | ✅ | ✅ Phase 1 + 2: time-optimal (Lean in AnTT) | ✅ binary: every stop within the limits on 20,148 states, durations within 10.6 ulp (5.9·2⁻⁵² relative) of the optimum; Ruckig 3.1 ulp, but wrong on 35 near-rest states |
| P6 | **Arbitrary states:** from any `(p0, v0, a0)` to any `(pf, vf, af)` under velocity, acceleration and jerk limits; and velocity control from any `(v0, a0)` | ✅ P6a, P6b, P6c, general | 🟡 `VelocityState1D`, `PositionState1D`, `PositionJerkState1D`; general `a0`, `af`: least time and its closed form proved (`PositionJerkGeneral1D`) | 🟡 P6a, P6b, P6c: Phase 1 + 2, time-optimal (Lean in AnTT); general case next. P6c takes about 10 ms a case and carries the open long-reversal position limitation from its spec | 🟡 P6a: within 1.82 ulp; P6b, P6c: no unexpected differences; P6c binary worst 1.73 ulp, Ruckig 50.7 ulp outside the four known differences |
| P7 | **Many DoF, time-synchronized:** any number of axes, each with its own limits, from arbitrary states, finishing together | ✅ | 🟡 rest to rest proved (`Sync`, `BrakeN`); arbitrary states: `T_sync` exists and is attained (`SyncGeneral`) | ⬜ | ✅ 10,000 cases, 0 unexpected differences |
| P8 | Blends through a corner (2-D, zone or turn rate) | ✅ | 🟡 see Stage 4 | ⬜ | Ruckig has no blends: compared against stopping at `B` |

P6 runs in three steps: **P6a** velocity control from any `(v0, a0)` to any `(vf, af)` with a jerk limit
(`spec/velocity-state-1dof.md`, `VelocityState1D`); **P6b** position from any `(p0, v0)` to any `(pf, vf)` without a
jerk limit; **P6c** jerk-limited position from any `(p0, v0, 0)` to any `(pf, vf, 0)`
(`spec/position-jerk-state-1dof.md`, `PositionJerkState1D`), whose binary is done — Phase 1 + 2, worst
1.73 ulp, about 10 ms a case, with the spec's open long-reversal position limitation; the general
nonzero-acceleration case is next. P7 then takes any number of axes, time-synchronized, from arbitrary
states: from there an axis may not be able to stretch to every longer duration, so the common time is the earliest one
every axis can meet.

P6 is Ruckig's central problem for one axis. It brings in profiles that overshoot and come back, targets with
nonzero acceleration, and durations that are feasible only in some intervals (Ruckig's "blocked intervals"), so its
`with_duration` is no longer "every `t ≥ T*`".

**Rattle track, cross-cutting:**

| # | Milestone | Status |
|---|---|---|
| R0 | Build the Rattle compiler | ✅ |
| R2 | Float error: the computed `T*` is within a few ulps of the real optimum | ✅ proved for all five crates; each crate's spec states its bound: `2⁻⁵¹·T* + 2⁻¹⁰⁷⁴` for velocity, `8·2⁻⁵²·T* + 2⁻¹⁰⁷⁴` for position, the S-curve and the 7-phase profile, and `8·2⁻⁵²·T* + 4·2⁻¹⁰⁷⁴` for brake |
| R3 | Carry the Lean theorems into Rattle's logic (AnTT), so the proof chain is unbroken | ✅ done for all five crates ([From Lean to AnTT](docs/lean-to-antt.md)) |
| R5 | A benchmark: time per call of the verified binary against Ruckig's, on the same cases | ✅ solver-only, native x86-64: 2.4–7× faster than a release-built Ruckig per call ([benchmark](docs/benchmark.md)) |

The stages below are the math track, in the order it was proved.

## Stage 1: time-optimal profiles without jerk limits

| # | Problem | What gets proved | Status |
|---|---|---|---|
| 1.1 | Velocity control, acceleration limit | Full acceleration is time-optimal; a profile of duration `t_f` exists iff `t_f ≥ T*` | ✅ |
| 1.2 | Position control, rest to rest, velocity + acceleration limits | The trapezoid (or triangle) is time-optimal | ✅ |
| 1.3 | Synchronization for 1.2 | A motion of duration `T` exists **iff** `T ≥ T*`: the feasible durations are exactly `[T*, ∞)` | ✅ |
| 1.4 | Many axes, time-synchronized | The slowest axis's `T*` is the optimal common time, and every axis can meet it (from 1.3) | ✅ |

## Stage 2: jerk limits

Real motors and gearboxes need bounded jerk; this is the core of Ruckig's problem.

| # | Problem | What gets proved | Status |
|---|---|---|---|
| 2.1 | Velocity control with acceleration + jerk limits | The S-curve (jerk up, constant acceleration, jerk down) is time-optimal; every longer duration is possible | ✅ |
| 2.2 | Position control, rest to rest, with jerk limits | The 7-phase S-curve is time-optimal, with its 4 shape cases (`PositionJerk1D.fastest_isLeast`) | ✅ |
| 2.3 | Synchronization for 2.2 | Which durations are feasible (with jerk limits, not always an interval: a known subtlety) | ⬜ |

## Stage 3: braking

The safety guarantee: **from any state within the limits, the axis can stop, and it does so within a proved
time and distance.** This is what an emergency stop or a protective stop relies on.

| # | Problem | What gets proved | Status |
|---|---|---|---|
| 3.1 | Stop from `(v, a)` under acceleration + jerk limits | The time-optimal stop: the least duration whose velocity change fits between the two jerk envelopes, attained by an envelope (`Brake.optimal_stop`; matches Ruckig on 20,000 states) | ✅ |
| 3.2 | A worst-case bound | For every state within the limits, a stop within all limits in at most `T_stop = v_max/a_max + 2 a_max/j` (`Brake.exists_stop`; tight on Ruckig's optimal stops, 99.95 %) | ✅ |
| 3.3 | Many axes | All axes stop within the largest of their bounds and hold at rest, within every limit at every instant (`BrakeN.all_stop`) | ✅ |

## Stage 4: blends

Moving from `A` to `C` through a corner `B` without stopping, and without passing through `B`. The motion obeys
the stricter of the two segments' limits, speed `V` and acceleration `A` (as magnitudes in the plane). Two
separate scenarios, one constraint each (see [`spec/blend.md`](spec/blend.md)):

- **Blend zone `r`:** inside the circle of radius `r` around `B` the path can be anything; outside, it stays on
  the lines.
- **Turn rate `ω`:** the direction of motion turns no faster than `ω`; the path can leave the lines anywhere.

Before the acceleration limit, the first proofs used a speed limit with a turn-rate limit or a minimum turning
radius (4.1–4.6).

| # | Problem | What gets proved | Status |
|---|---|---|---|
| 4.1 | The blend problem, stated exactly | The spec: the motion, the two scenarios, and why a zone needs an acceleration limit to have an optimum | ✅ |
| 4.2 | A lower bound on every blend | For every direction `ψ` (within `π/2` of the turn), a calibration inequality bounds the time of any blend from below (`Blend.lower_bound`) | ✅ |
| 4.3 | Time-optimal blend, radius scenario | Arc – straight – arc at full speed is the fastest blend of a symmetric corner (`Blend.radius_isLeast`) | ✅ |
| 4.4 | Time-optimal blend, turn-rate scenario | The same with `ρ = v_max / ω` (`Blend.turnRate_isLeast`) | ✅ |
| 4.5 | Asymmetric corners | Legs of different lengths: the straight is the outer tangent of the turning circles at `A` and `C`, and the lower bound for its direction `ψ` is tight (`Blend.radius_isLeast2`, `Blend.turnRate_isLeast2`) | ✅ |
| 4.6 | Short legs, turn rate | When `L ≤ (v_max / ω) tan(θ/2)` the turn doesn't fit at full speed: the arc tangent at `A` and `C`, at the reduced speed that turns at exactly `ω`, takes `θ / ω` and is fastest (`Blend.turnRate_short_isLeast`) | ✅ |
| 4.7 | Zone, the turn fits, `θ ≤ 118.7°` | Full-speed arc – straight – arc from the circle is fastest; a calibration in velocity space (`BlendZone.zone_isLeast`, `zone_lower_bound`) | ✅ |
| 4.8 | Turn rate with an acceleration limit | Arc – straight – arc with `ρ = max(V/ω, V²/A)`, symmetric and asymmetric (`BlendZone.turnAccel_isLeast`, `…2`) | ✅ |
| 4.9 | Zone, tight | Proved bracket: the slow arc above (`slowArc_mem`), a zone-size bound below (`zone_lower_bound_tight`); the optimum in between, numerically | 🟡 bracket proved, exact optimum open |
| 4.10 | Zone, `θ > 120°` | Full speed is no longer fastest, proved (`BlendSharp.zone_not_optimal`); the fastest blend follows catenaries in velocity space, computed (`tools/blend_fast.py`) | 🟡 threshold proved, optimum computed |
| 4.11 | Jerk limit everywhere, lower bounds | The speed-and-acceleration optima bound every jerk-limited blend from below, in a general model with revisits and stops (`BlendJerk.jerkZone_lower`, `jerkRate_lower`) | ✅ |
| 4.12 | Jerk limit everywhere, the optimum | A full-speed blend with its turn rate ramped within the jerk limit is feasible, so the optimum lies within `τ(1 − cos(θ/2)) ≤ (2A/J)(1 − cos(θ/2))` of the lower bound (`BlendJerkUpper.jerkZone_bracket2`, `jerk_gap_le`, `jerkRate_bracket2`). Numerically, the construction with the fastest ramp is the optimum | 🟡 bracket proved, exact optimum open |

The findings: the common blend, a single arc tangent to both lines, is fastest only when it starts right at
`A`; otherwise arc – straight – arc is strictly faster. With an acceleration limit, that holds up to a 120° turn.
Past 120° the fastest blend slows down a little to turn, and it never stops.

## Tests against Ruckig

| Spec | Status |
|---|---|
| Velocity, 1 axis (1.1) | ✅ every guarantee met in Ruckig's range; durations within 0.92 ulp |
| Position, rest to rest (1.2) | ✅ durations within 1.57 ulp of the Lean-proved `T*` |
| Jerk-limited velocity (2.1) | ✅ durations within 1.54 ulp of the Lean-proved `T*`; 2 peaks over `a_max` by `1e-13`, within Ruckig's `1e-12` |
| Jerk-limited position (2.2) | ✅ durations within 2.99 ulp of the spec's closed-form `T*` on 20,048 moves (proved optimal in Lean) |
| Braking (3.1, 3.2) | ✅ every stop within the proved bound (up to 99.95 %); the proved optimal stop matches Ruckig's on all 20,000 states |
| Blends | Ruckig has no blends; the baseline is stopping at `B`, 30–55 % slower than the numerical jerk-limited blend ([comparison](docs/ruckig-comparison.md)) |

## Open questions

- **P6 is the hardest Lean step.** The proofs so far bound the motion pointwise by envelopes and integrate, or use
  calibrations. From arbitrary states, the optimal profile has many shapes, and the set of feasible durations can
  have gaps; whether the envelope method still works there is open.
- **Exact blend optima** above 120° and with the jerk limit are research problems (see [`spec/blend.md`](spec/blend.md)).
- **Can the Lean statements be carried into AnTT mechanically,** with Rattle's translator, or does each need
  a hand-written bridge?
