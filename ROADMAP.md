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

| Step | Done when | Status |
|---|---|---|
| **Translator:** use Rattle's translator (`antt/mathlib/tools/translate`) on our theorems, and replace the hand-written AnTT versions, so the link between the provers is checked by a machine | every binary's optimality rests on the translated theorem | 🟡 trial on one theorem: `Velocity1D.fastest_isLeast` translated and checked by both AnTT kernels; the Rattle crate cannot use it yet without a bridge proof |
| **One-axis general binary:** one axis, any state to any state, a binary for the general case (jerk-limited moving states done) | optimal and within limits at every instant, proved | 🟡 in progress |
| **Control-loop library:** one library with an online control loop that samples position, velocity and acceleration at time `t`, replans every cycle, validates input and reports errors | a C++ or Python program can drive a simulated joint with it | ⬜ spec written ([`spec/library-and-online-loop.md`](spec/library-and-online-loop.md)); nothing built or proved |
| **Many-axes modes:** time and phase synchronization, no synchronization, per-axis settings, disabled axes | verified binary, compared with Ruckig | 🟡 spec written for the modes ([`spec/many-axes-modes.md`](spec/many-axes-modes.md)); nothing built or proved for the modes — the time-synchronization core was already partly proved and compared (many axes) |
| **Ruckig Community parity:** the rest of Ruckig Community: different limits in each direction, starting outside the limits, minimum duration, durations as multiples of the control cycle | every row of the parity table below is ✅ | ⬜ spec written ([`spec/limits-and-durations.md`](spec/limits-and-durations.md)); nothing built or proved for it yet, beyond the one-axis pieces it builds on |
| **Robot demos:** MuJoCo on a laptop for quick tests; Isaac Sim for the demos in this repository. An industrial arm, a collaborative arm and a humanoid | videos and a script that reproduces them | ⬜ (starts after Ruckig Community parity) |
| **Ruckig Pro parity:** Ruckig Pro parity and beyond: intermediate waypoints, position limits, tracking a moving target | proved, and compared where a comparison is possible | ⬜ |
| **Blends and other features:** | | ⬜ (deferred) |

### Parity with Ruckig

The list comes from Ruckig's public README. "Community" is the free version; "Pro" the paid one.

| Ruckig feature | Version | Here | Step |
|---|---|---|---|
| Velocity and position control from any state (one axis) | Community | 🟡 math proved; general binary open (jerk-limited moving states done) | one-axis general binary |
| Time-synchronized axes | Community | 🟡 math partly proved; no binary | many-axes modes |
| Phase synchronization, no synchronization, per-axis settings, disabled axes | Community | ⬜ | many-axes modes |
| Different limits in each direction (`min_velocity`, `min_acceleration`) | Community | ⬜ | Ruckig Community parity |
| Current state outside the limits | Community | 🟡 braking covers part | Ruckig Community parity |
| Minimum duration | Community | 🟡 some one-axis binaries | Ruckig Community parity |
| Durations as multiples of the control cycle | Community | ⬜ | Ruckig Community parity |
| Online update loop, sampling at any time, position extrema | Community | ⬜ | control-loop library |
| Input validation and error codes; one library | Community | ⬜ | control-loop library |
| Intermediate waypoints | Pro (Community uses a cloud service) | ⬜ | Ruckig Pro parity |
| Position limits | Pro | ⬜ | Ruckig Pro parity |
| Tracking interface | Pro | ⬜ | Ruckig Pro parity |

## Never worse than Ruckig

**Requirement (user, 2026-12-22):** the result is not worse than Ruckig in any way.

**Accepted input range (decision, 2026-12-22):** the accepted input range is Ruckig's documented one: all kinematic limits below `1e9`, duration at most `7e3`, reject otherwise; Ruckig tests position and velocity to `1e-8`, acceleration to `1e-10`, limits to `1e-12`. Not yet implemented.

| Gap | Where it stands | How it gets closed | Status |
|---|---|---|---|
| **Speed** | Jerk-limited moving states takes about 10 ms a case (20,046 cases took 209 s including container startup). Speed per call is measured only for the first five binaries (velocity, position, S-curve, 7-phase, brake): 4.3–31.0 ns/call on native x86-64 against Ruckig's 28.7–142.6 ns/call, not for velocity from any state, position from any state or jerk-limited moving states. | Benchmark all eight binaries, add a proved or measured time bound per call ([`spec/library-and-online-loop.md`](spec/library-and-online-loop.md) notes time per call has no bound yet), and replace the jerk-limited moving-states root search with a faster, bounded-iteration solver. | Open |
| **Precision** | Braking returns durations within 10.6 ulp (5.9·2⁻⁵² relative) of the proved optimum; Ruckig reaches 3.1 ulp on ordinary states (but returns a wrong stop on 35 near-rest states). The proved position allowance is loose at extreme speed-to-acceleration ratios: position from any state allows `max(1e-8, 3e-15·v_max²/a_max)`, about 3,000 m at `v_max = 1e6, a_max = 1e-6`; velocity from any state allows about 3,000 m/s at the `a_max = 1e6, j_max = 1e-6` corner; jerk-limited moving states allows `1e-9 + 1e-14·v_max·T`, about 40,000 on the long-reversal example where exact replay gives `p(T) ≈ −180` for a target distance of `1`. | Tighten the braking solver's rounding to match Ruckig's accuracy, and derive tighter endpoint bounds (or use compensated or exact arithmetic) at extreme ratios; close the long-reversal position limitation of jerk-limited moving states. | Open |
| **Input ranges** | Every one-axis spec caps limits at `[1e-6, 1e6]` and the library spec uses the same range, against Ruckig's documented limits below `1e9`. Velocity caps are `−1e6 ≤ v0, vf ≤ 1e6` in velocity control and `−2000 ≤ v0, vf ≤ 2000` in jerk-limited velocity and velocity from any state. Displacements are `0 ≤ D ≤ 2e3` for rest-to-rest position and the 7-phase profile, `−1e4 ≤ D ≤ 1e4` for position from any state, `−2e3 ≤ D ≤ 2e3` for jerk-limited moving states, and `−1e9 ≤ p0, pf ≤ 1e9` with `−1e4 ≤ pf − p0 ≤ 1e4` in the library spec. Requested durations `t_f` are accepted up to `1e13`, not capped at `7e3`. Braking accepts only states inside the limits with `a0² ≤ 2j(v_max − v)` (where `v` is the absolute value of `v0`), and rest-to-rest position and the 7-phase profile accept only `D ≥ 0`. | Replace every spec's input domain with the decision above (limits below `1e9`, duration at most `7e3`, reject otherwise), extending proofs, solvers and test corpora to the new bounds and boundary rejections. | Open |
| **Callable library and control loop** | Spec written ([`spec/library-and-online-loop.md`](spec/library-and-online-loop.md)); nothing built or proved. There is no callable library, online update loop, sampling at any time, position extrema, or input validation with error codes. | Build and prove one library with the online loop and its C++ and Python bindings; acceptance is both programs driving a simulated joint. | Open |
| **Many-axis binary** | Time-synchronization math is partly proved (`Sync`, `BrakeN`, `SyncGeneral`) and compared with Ruckig on 10,000 cases (0 unexpected differences); the modes spec is written ([`spec/many-axes-modes.md`](spec/many-axes-modes.md)); no binary is built. | Prove the modes (time and phase synchronization, no synchronization, per-axis settings, disabled axes), build a verified many-axis binary, and compare it with Ruckig. | Open |
| **Asymmetric limits and states outside the limits** | Spec written ([`spec/limits-and-durations.md`](spec/limits-and-durations.md)). Only acceleration-limited velocity control with different acceleration limits is proved (`Velocity1D`), and braking covers part of the states outside the limits; nothing else is built or proved. | Prove and implement per-direction limits (`v_min`, `a_min`) and starting states outside the limits, then compare with Ruckig. | Open |
| **Minimum and discrete durations** | Spec written ([`spec/limits-and-durations.md`](spec/limits-and-durations.md)). The parity table lists minimum duration as partly present in some one-axis binaries, and durations as multiples of the control cycle as not started; nothing is built or proved for the library. | Prove and implement the minimum duration and durations as multiples of the control cycle `δ`, then compare with Ruckig. | Open |
| **General jerk-limited position binary** | The unmerged crate branch passes strict replay on 20,019 profiles and 28 edge cases (worst about 1.28 ulp, Ruckig 10.40 ulp), but proves optimality and its float bound only for identical states; the moving-state minimum, root isolation, least-feasible choice, rounding hypotheses and acceptance have no complete proof. It also returns wrong short moves: on 11,565 valid replans after retries, 2,357 missed the time bound, 1,535 fell below the allowed lower bound and 734 were below `T*/2` (worst relative excess 1.57·10⁻¹²). It is not merged. | Prove the moving-state time optimality and acceptance conditions, replace the endpoint cutoff with a test that rejects short moves without rejecting good contacts, fix the fallback, rerun the strict replay and Ruckig comparison, and merge. | Open |
| **Platforms** | The verified binaries are x86-64 only, and Rattle runs on x86-64 Linux only. | Extend Rattle's backend and the proving and building pipeline to other platforms (such as Arm), or prove portability with a checked build, and verify binaries there. | Open |

## The problems

One axis through arbitrary states; many axes is time-synchronized. The table is the record of the math and the
binaries so far; the plan above says what comes next.

| Step | Spec | Lean | Rattle binary | Parity with Ruckig |
|---|---|---|---|---|
| **velocity control** — velocity, acceleration limit | ✅ | ✅ | ✅ safety + optimality proofs: time-optimal (Lean in AnTT) | ✅ identical durations; ✅ speed per call measured (benchmark) |
| **position control** — position rest to rest, velocity + acceleration limits | ✅ | ✅ | ✅ safety + optimality proofs: time-optimal (Lean in AnTT) | ✅ binary within 1.14 ulp of the optimum, Ruckig 1.57 |
| **S-curve** — velocity, jerk limit | ✅ | ✅ | ✅ safety + optimality proofs: time-optimal (Lean in AnTT) | ✅ binary within 2.14 ulp of the optimum, Ruckig 2.50 on the same cases |
| **7-phase jerk-limited** — position rest to rest, jerk limit | ✅ | ✅ | ✅ safety + optimality proofs: time-optimal (Lean in AnTT) | ✅ binary within 1.90 ulp of the optimum, Ruckig 4.56 on the same cases |
| **braking** — braking from any state, jerk limit | ✅ | ✅ | ✅ safety + optimality proofs: time-optimal (Lean in AnTT) | ✅ binary: every stop within the limits on 20,148 states, durations within 10.6 ulp (5.9·2⁻⁵² relative) of the optimum; Ruckig 3.1 ulp, but wrong on 35 near-rest states |
| **arbitrary states** — from any `(p0, v0, a0)` to any `(pf, vf, af)` under velocity, acceleration and jerk limits; and velocity control from any `(v0, a0)` | ✅ velocity from any state, position from any state, jerk-limited moving states, general case | 🟡 `VelocityState1D`, `PositionState1D`, `PositionJerkState1D`; general `a0`, `af`: least time and its closed form proved (`PositionJerkGeneral1D`) | 🟡 velocity from any state, position from any state, jerk-limited moving states: safety + optimality proofs, time-optimal (Lean in AnTT); general case next. The jerk-limited moving states solver takes about 10 ms a case and carries the open long-reversal position limitation from its spec | 🟡 velocity from any state: within 1.82 ulp; position from any state, jerk-limited moving states: no unexpected differences; jerk-limited moving states binary worst 1.73 ulp, Ruckig 50.7 ulp outside the four known differences |
| **many axes** — many DoF, time-synchronized: any number of axes, each with its own limits, from arbitrary states, finishing together | ✅ | 🟡 rest to rest proved (`Sync`, `BrakeN`); arbitrary states: `T_sync` exists and is attained (`SyncGeneral`) | ⬜ | ✅ 10,000 cases, 0 unexpected differences |
| **blends** — blends through a corner (2-D, zone or turn rate) | ✅ | 🟡 see Blends | ⬜ | Ruckig has no blends: compared against stopping at `B` |

Arbitrary states runs in three steps: **velocity from any state** velocity control from any `(v0, a0)` to any
`(vf, af)` with a jerk limit (`spec/velocity-state-1dof.md`, `VelocityState1D`); **position from any state** position
from any `(p0, v0)` to any `(pf, vf)` without a jerk limit; **jerk-limited moving states** jerk-limited position from
any `(p0, v0, 0)` to any `(pf, vf, 0)` (`spec/position-jerk-state-1dof.md`, `PositionJerkState1D`), whose binary is
done — safety + optimality proofs, worst 1.73 ulp, about 10 ms a case, with the spec's open long-reversal position
limitation; the general nonzero-acceleration case is next. Many axes then takes any number of axes,
time-synchronized, from arbitrary states: from there an axis may not be able to stretch to every longer duration, so
the common time is the earliest one every axis can meet.

The arbitrary-states problem is Ruckig's central problem for one axis. It brings in profiles that overshoot and come
back, targets with nonzero acceleration, and durations that are feasible only in some intervals (Ruckig's "blocked
intervals"), so its `with_duration` is no longer "every `t ≥ T*`".

**Rattle track, cross-cutting:**

| Milestone | Status |
|---|---|
| **Rattle compiler:** build the compiler | ✅ |
| **Float error bound:** the computed `T*` is within a few ulps of the real optimum | ✅ proved for all five crates; each crate's spec states its bound: `2⁻⁵¹·T* + 2⁻¹⁰⁷⁴` for velocity, `8·2⁻⁵²·T* + 2⁻¹⁰⁷⁴` for position, the S-curve and the 7-phase profile, and `8·2⁻⁵²·T* + 4·2⁻¹⁰⁷⁴` for brake |
| **Lean to AnTT proofs:** carry the Lean theorems into Rattle's logic (AnTT), so the proof chain is unbroken | ✅ done for all five crates ([From Lean to AnTT](docs/lean-to-antt.md)) |
| **Benchmark:** time per call of the verified binary against Ruckig's, on the same cases | ✅ solver-only, native x86-64: 2.4–7× faster than a release-built Ruckig per call ([benchmark](docs/benchmark.md)) |

The sections below are the math track, in the order it was proved.

## Time-optimal profiles without jerk limits

| Problem | What gets proved | Status |
|---|---|---|
| Velocity control, acceleration limit | Full acceleration is time-optimal; a profile of duration `t_f` exists iff `t_f ≥ T*` | ✅ |
| Position control, rest to rest, velocity + acceleration limits | The trapezoid (or triangle) is time-optimal | ✅ |
| Synchronization for position control | A motion of duration `T` exists **iff** `T ≥ T*`: the feasible durations are exactly `[T*, ∞)` | ✅ |
| Many axes, time-synchronized | The slowest axis's `T*` is the optimal common time, and every axis can meet it (from position-control synchronization) | ✅ |

## Jerk limits

Real motors and gearboxes need bounded jerk; this is the core of Ruckig's problem.

| Problem | What gets proved | Status |
|---|---|---|
| Velocity control with acceleration + jerk limits (S-curve) | The S-curve (jerk up, constant acceleration, jerk down) is time-optimal; every longer duration is possible | ✅ |
| Position control, rest to rest, with jerk limits (7-phase) | The 7-phase S-curve is time-optimal, with its 4 shape cases (`PositionJerk1D.fastest_isLeast`) | ✅ |
| Synchronization for 7-phase jerk-limited | Which durations are feasible (with jerk limits, not always an interval: a known subtlety) | ⬜ |

## Braking

The safety guarantee: **from any state within the limits, the axis can stop, and it does so within a proved
time and distance.** This is what an emergency stop or a protective stop relies on.

| Problem | What gets proved | Status |
|---|---|---|
| Stop from `(v, a)` under acceleration + jerk limits | The time-optimal stop: the least duration whose velocity change fits between the two jerk envelopes, attained by an envelope (`Brake.optimal_stop`; matches Ruckig on 20,000 states) | ✅ |
| A worst-case bound | For every state within the limits, a stop within all limits in at most `T_stop = v_max/a_max + 2 a_max/j` (`Brake.exists_stop`; tight on Ruckig's optimal stops, 99.95 %) | ✅ |
| Many axes | All axes stop within the largest of their bounds and hold at rest, within every limit at every instant (`BrakeN.all_stop`) | ✅ |

## Blends

Moving from `A` to `C` through a corner `B` without stopping, and without passing through `B`. The motion obeys
the stricter of the two segments' limits, speed `V` and acceleration `A` (as magnitudes in the plane). Two
separate scenarios, one constraint each (see [`spec/blend.md`](spec/blend.md)):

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
| Zone, the turn fits, `θ ≤ 118.7°` | Full-speed arc – straight – arc from the circle is fastest; a calibration in velocity space (`BlendZone.zone_isLeast`, `zone_lower_bound`) | ✅ |
| Turn rate with an acceleration limit | Arc – straight – arc with `ρ = max(V/ω, V²/A)`, symmetric and asymmetric (`BlendZone.turnAccel_isLeast`, `…2`) | ✅ |
| Zone, tight | Proved bracket: the slow arc above (`slowArc_mem`), a zone-size bound below (`zone_lower_bound_tight`); the optimum in between, numerically | 🟡 bracket proved, exact optimum open |
| Zone, `θ > 120°` | Full speed is no longer fastest, proved (`BlendSharp.zone_not_optimal`); the fastest blend follows catenaries in velocity space, computed (`tools/blend_fast.py`) | 🟡 threshold proved, optimum computed |
| Jerk limit everywhere, lower bounds | The speed-and-acceleration optima bound every jerk-limited blend from below, in a general model with revisits and stops (`BlendJerk.jerkZone_lower`, `jerkRate_lower`) | ✅ |
| Jerk limit everywhere, the optimum | A full-speed blend with its turn rate ramped within the jerk limit is feasible, so the optimum lies within `τ(1 − cos(θ/2)) ≤ (2A/J)(1 − cos(θ/2))` of the lower bound (`BlendJerkUpper.jerkZone_bracket2`, `jerk_gap_le`, `jerkRate_bracket2`). Numerically, the construction with the fastest ramp is the optimum | 🟡 bracket proved, exact optimum open |

The findings: the common blend, a single arc tangent to both lines, is fastest only when it starts right at
`A`; otherwise arc – straight – arc is strictly faster. With an acceleration limit, that holds up to a 120° turn.
Past 120° the fastest blend slows down a little to turn, and it never stops.

## Tests against Ruckig

| Problem | Status |
|---|---|
| Velocity control, 1 axis | ✅ every guarantee met in Ruckig's range; durations within 0.92 ulp |
| Position control, rest to rest | ✅ durations within 1.57 ulp of the Lean-proved `T*` |
| S-curve (jerk-limited velocity) | ✅ durations within 1.54 ulp of the Lean-proved `T*`; 2 peaks over `a_max` by `1e-13`, within Ruckig's `1e-12` |
| 7-phase jerk-limited position | ✅ durations within 2.99 ulp of the spec's closed-form `T*` on 20,048 moves (proved optimal in Lean) |
| Braking | ✅ every stop within the proved bound (up to 99.95 %); the proved optimal stop matches Ruckig's on all 20,000 states |
| Blends | Ruckig has no blends; the baseline is stopping at `B`, 30–55 % slower than the numerical jerk-limited blend ([comparison](docs/ruckig-comparison.md)) |

## Open questions

- **Arbitrary states are the hardest Lean step.** The proofs so far bound the motion pointwise by envelopes and
  integrate, or use calibrations. From arbitrary states, the optimal profile has many shapes, and the set of
  feasible durations can have gaps; whether the envelope method still works there is open.
- **Exact blend optima** above 120° and with the jerk limit are research problems (see [`spec/blend.md`](spec/blend.md)).
- **Can the Lean statements be carried into AnTT mechanically,** with Rattle's translator, or does each need
  a hand-written bridge?
