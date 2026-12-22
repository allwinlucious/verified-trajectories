# Spec: many axes, synchronization modes and per-axis settings

ROADMAP: many-axes modes. This builds on [sync-ndof.md](sync-ndof.md), which defines time synchronization of jerk-limited
position control and proves in Lean that the earliest common duration exists whenever any common duration does.
This file adds the other modes, per-axis settings, what each axis does, and what still has to be proved.
[library-and-online-loop.md](library-and-online-loop.md) gives the types, sampling, the loop and the errors, which
apply to each axis here.

**Status:** only what *What is already proved* lists. No program constructs synchronized motions yet, so no
binary accepts the new input range below.

**Accepted input range (not yet implemented).** Each enabled axis follows the library spec's range: positive
`v_max, a_max, j_max` in `[1e-6, 1e9)` (the lower bound is kept because the solver proofs need bounded nonzero
divisors, reciprocals and rounding terms), finite positions, velocities and
accelerations obeying the state conditions, and a common trajectory duration `T ≤ 7e3 s`. Anything outside the
library's range or a disabled axis's finite-state condition is `ErrorInvalidInput`; a valid group whose common
duration exceeds `7e3 s` is `ErrorTrajectoryDuration` (replacing the old `1e13` cap). The existing one-axis
binaries still use their old narrower ranges; no many-axis binary exists yet.

## Input

`n ≥ 1` axes. Each axis `i` has the one-axis input (`p0, v0, a0, pf, vf, af, v_max, a_max, j_max`) and three
settings. A setting given per axis overrides the global one. Each synchronization mode is defined in its section
below.

| Setting | Values | Default |
|---|---|---|
| `control` | `position`, `velocity` | `position` |
| `synchronization` | `Time`, `TimeIfNecessary`, `Phase`, `None` | `Time` |
| `enabled` | yes, no | yes |

## The output

One trajectory per axis, sharing the time origin, and one duration `T`: the largest duration of an enabled axis
(`0` if no axis is enabled). `sample(t)` returns all axes at the same `t`.

An axis whose own motion ends at `Tᵢ < T` continues after `Tᵢ` at constant acceleration from its end state, as in
the library spec's sampling after `T`, with one difference: when `af = 0` the continuation has acceleration exactly
`0`, so the computed end acceleration (within `1e-8` of `0`) does not build up velocity. That is a step of at most
`1e-8` in acceleration at `Tᵢ`, the one exception to continuity.

## Disabled axes

A disabled axis is not planned. It moves at its current acceleration for all `t ≥ 0`:

    a(t) = a0,   v(t) = v0 + a0 t,   p(t) = p0 + v0 t + a0 t²/2.

Its target and limits are ignored and **not validated**; `p0, v0, a0` must be finite. No limit is promised for it:
with `a0 ≠ 0` its velocity grows without bound. Its `a0` is used whatever its `j_max`, which is not read. Its
ignored fields are not compared by the loop either. A disabled axis never changes another axis's motion.

## Time synchronization

Let `S` be the enabled axes with `Time`. For axis `i`, `Feasibleᵢ` is the set of durations at which a motion of
that axis exists (position or velocity control, with its own limits). The common duration is

    T_S = min ⋂_{i ∈ S} Feasibleᵢ,

and every axis in `S` performs some motion of duration exactly `T_S`. Which motion is free: any that satisfies the
guarantees.

`T_S` can exceed the largest of the axes' own optima, because a duration can be **blocked** for one axis:

- jerk-limited: the example in [sync-ndof.md](sync-ndof.md), `T_S = 4 > 3.17`;
- acceleration-limited: axis 1 has `D = 0`, `v0 = vf = 1`, `v_max = a_max = 1`, so it is feasible exactly at
  `{0} ∪ [4, ∞)`; axis 2 is rest to rest with `D = v_max = a_max = 1`, feasible on `[2, ∞)`. So `T_S = 4`.

### A common duration always exists (to be proved)

sync-ndof.md takes `⋂ Feasibleᵢ ≠ ∅` as a hypothesis. Under the validity conditions of the library spec plus the two
directional conditions, the following shows that it always holds.

Each axis can: remove `a0` at full jerk, stop, **wait at rest for any time `W ≥ 0`**, start again, and add `af`.
Concretely, in jerk-limited position control, join the initial ramp, a
[motion of jerk-limited moving states](position-jerk-state-1dof.md) to rest covering any distance, a wait, a motion of jerk-limited moving states from rest covering
the remaining distance, and the final ramp. The jerk-limited moving states problem is solvable for every distance, so the durations of this family are
`Bᵢ + W`. Hence `[Bᵢ, ∞) ⊆ Feasibleᵢ`, the intersection contains `[maxᵢ Bᵢ, ∞)`, and every blocked duration is
below `Bᵢ`. Velocity control is the same with a hold at zero acceleration in place of the wait.

This argument is not yet in Lean. In acceleration-limited position control it follows from
`PositionState1D.exists_motion_iff`.

If a directional condition fails for an axis, its set can be empty, or bounded. Then an empty intersection is
possible, and the result is `ErrorInvalidInput`. Where the failing condition is that of the current state,
[limits-and-durations.md](limits-and-durations.md) replaces the error by a recovery.

An axis replanned from the stored state with its target unchanged also has the rest of its old trajectory (library
spec), usable when the common duration equals the time that rest still takes. It cannot be stretched.

### Where the common duration is (to be proved)

- At `T_S`, either `T_S = maxᵢ Tᵢ*`, or some axis is infeasible at times arbitrarily close below `T_S`, so `T_S` is
  on the boundary of that axis's feasible set.
- **Jerk-limited:** every boundary point of `Feasibleᵢ` is an envelope contact, so it is among the finitely many
  candidate roots of [position-jerk-general-1dof.md](position-jerk-general-1dof.md) (position control). In velocity
  control the boundaries are `|af − a0|/j` and the roots of `∫H_T = vf − v0` and `∫G_T = vf − v0`
  ([velocity-state-1dof.md](velocity-state-1dof.md)).
- **Acceleration-limited:** the only boundaries above `Tᵢ*` that are infeasible just below are the right ends `T₂` of
  the blocked intervals.

So `T_S` is the least element of an explicit finite set of candidates that is feasible for every axis in `S`. For
acceleration-limited position control the candidates are the `Tᵢ*` and the `T₂ᵢ`.

Today's Lean results give less: the one-axis closed form identifies only the **first** contact, under the
directional conditions.

### The motion at a given duration (to be proved)

At `T ∈ Feasibleᵢ`, mixing the lower and upper envelope accelerations with weight `(D − L)/(U − L)` gives a motion
of duration `T` (`PositionJerkGeneral1D.exists_motion_iff` proves this exists). If each envelope has at most 7
phases, the mixture has at most 13, each with constant jerk in `[−j_max, j_max]`. The phase bound is not yet proved.

## TimeIfNecessary

An axis with `TimeIfNecessary` runs as `None` if `vf = 0` and `af = 0`, and as `Time` otherwise (the test is
exact). An axis that ends at rest can wait there; one that ends moving cannot.

## No synchronization

Each axis with `None` performs its own time-optimal motion, of duration `Tᵢ*`. Afterwards it continues at constant
acceleration until `T`. An axis with `vfᵢ ≠ 0` passes its target and keeps moving; that is what the target asks for.

## Axes that end before `T`

A `None` axis can be longer than the synchronized group, so `Time` and `Phase` axes can end before `T` too. In
position control an axis with `af ≠ 0` then keeps accelerating. Limits must hold on all of `[0, T]`, so for **every**
enabled position-control axis, of any mode, whose own motion ends at `Tᵢ < T`: if its velocity
at `T` under that continuation (`v_end`, or `v_end + a_end (T − Tᵢ)` when `af ≠ 0`) is outside
`[−(1 + τ) v_maxᵢ, (1 + τ) v_maxᵢ]` (with the limits per direction of limits-and-durations.md, outside `[v_minᵢ, v_maxᵢ]` with the same tolerance), the result is
`ErrorSynchronizationCalculation`. The test is exact. With `af = 0` it never fails.

## Phase synchronization

The enabled axes with `Phase` move along a **straight line** in joint space. Let `P` be that set.

`P` is **collinear** if all its axes use the same control interface and there are a vector `u ∈ ℝ^P` and numbers
`δ, σ0, α0, σf, αf` with, for every `i ∈ P`,

    (Dᵢ, v0ᵢ, a0ᵢ, vfᵢ, afᵢ) = uᵢ · (δ, σ0, α0, σf, αf)

exactly over the reals (in velocity control, `Dᵢ` and `δ` are left out). Then `pᵢ(t) = p0ᵢ + uᵢ s(t)` for one scalar
motion `s` from `(0, σ0, α0)` to `(δ, σf, αf)` under

    V = min v_maxᵢ / |uᵢ|,   A = min a_maxᵢ / |uᵢ|,   J = min j_maxᵢ / |uᵢ|    over uᵢ ≠ 0.

Axes with `uᵢ = 0` stay at their state, which is zero velocity and acceleration. If `u = 0`, nothing moves.

The line is straight, but `s` may leave the interval between start and target (overshoot).

**Straight-line motions are exactly scalar motions.** `|uᵢ ṡ| ≤ v_maxᵢ` for all `i` is `|ṡ| ≤ V`, and likewise for
acceleration and jerk. So the fastest straight-line motion is the fastest scalar motion. (To be proved in Lean.)

**Together with `Time`.** The phase group and the time group finish together. The phase group enters the
intersection as one more axis, with the scalar problem's feasible set:

    T_S = min (Feasible_scalar ∩ ⋂_{i ∈ Time} Feasibleᵢ).

**Fallback.** If `P` is not collinear, or the scalar problem has no motion at any duration, every axis in `P` is
treated as `Time`. The second case can happen even when every axis alone has a motion: the scalar directional
conditions combine the tightest velocity and jerk limits, which may come from different axes. The trajectory must
report which mode was used.

Phase synchronization can be slower than time synchronization, never faster: a straight-line motion is a
synchronized motion. Example with `j_max = ∞`, rest to rest, `D = (10, 10)`, `v_max = (1, 100)`, `a_max = (10, 0.5)`:
time synchronization takes `10.1 s`; the straight line is limited by `V = 1` and `A = 0.5` and takes `12 s`.

## Mixed control interfaces

Axes with position and velocity control may be in the same `Time` group: the intersection is over each axis's own
feasible set. A phase group with mixed interfaces is not collinear.

## Errors

| Input or event | Result |
|---|---|
| `n = 0`, or arrays of different lengths | `ErrorInvalidInput` |
| any enabled axis invalid by the library spec's table | `ErrorInvalidInput` for the whole call, naming the lowest such axis |
| a disabled axis with non-finite `p0, v0, a0` | `ErrorInvalidInput` |
| the synchronized axes have no common duration | `ErrorInvalidInput` |
| an axis that ends before `T` would leave its velocity limit (above) | `ErrorSynchronizationCalculation` |
| `T > 7e3` (or a required duration above the cap) | `ErrorTrajectoryDuration` |

No partial result: on an error no axis gets a new trajectory.

## Guarantees

1. **Each enabled axis:** guarantees 1–3 of the library spec (limits at every instant, continuity, target), the
   target being reached at `T_S` for `Time` and `Phase` axes and at `Tᵢ*` for `None` axes, and limits holding on all of
   `[0, T]`. The reports and `validate_input` of the library spec apply per axis.
2. **Time:** `|T_computed − T_S| ≤ ε T_S + η`, and no motion of all axes in `S` with a shorter common duration exists.
3. **None:** `|Tᵢ_computed − Tᵢ*| ≤ ε Tᵢ* + η`.
4. **Phase:** every sample satisfies `|pᵢ(t) − p0ᵢ − uᵢ s(t)| ≤ β_line`, and `s` is time-optimal as in 2.
5. **Disabled:** the formulas above, within the sampling error.
6. **Deterministic**, and permuting the axes leaves `T` unchanged and permutes the motions the same way.

`ε, η, β_line` must be stated in the contract and proved.

## What is already proved

- `Trajectories.SyncGeneral` (jerk-limited position, symmetric limits): closedness, `sync_isLeast`, `sync_attained`,
  `max_tStar_le_tSync`, and `T_S = max Tᵢ*` rest to rest.
- `Trajectories.Sync` (acceleration-limited, rest to rest): the least common duration is the largest `Tᵢ*`.
- `PositionState1D.exists_motion_iff`: the feasible set of an acceleration-limited position axis from any state.
- Against Ruckig, the time-synchronized reference agrees on 10,000 cases (sync-ndof.md). No other mode has been
  compared.

Everything marked *to be proved* above, all of `TimeIfNecessary`, `None`, `Phase`, disabled axes, velocity control in
a group, and every float-level guarantee are unproved.

## Cases to test

| Case | Expected |
|---|---|
| the two blocked examples above | `T = 4`, both axes on target at `T` |
| rest to rest, 2–8 axes, `Time` | `T = max Tᵢ*` |
| random states, 2–8 axes, `Time` | common duration agrees with `tests/sync.py`; every axis passes guarantee 1 |
| the phase example above, `Time` and `Phase` | `10.1` and `12`; with `Phase`, `p₁(t) = p₂(t)` |
| collinear input with a negative `uᵢ` and one `uᵢ = 0` | straight line; the zero axis stays |
| collinear input, one component changed by 1 ulp | fallback to `Time`, reported |
| collinear, but the scalar problem has no motion at any duration | fallback to `Time`, reported |
| a `Time` axis, `D = 0.5` from rest, `vf = 0`, `af = 1`, and a `None` axis `D = 10` rest to rest, all limits `1` | `ErrorSynchronizationCalculation` |
| `TimeIfNecessary` with one axis at rest target and one moving target | the first at `T₁*`, the second in the group |
| `None` with `vf ≠ 0` on the faster axis | it passes its target, limits hold to `T` |
| `None`, position, `vf = 0`, `af = 1`, `v_max = 1`, and another axis more than 1 s longer | `ErrorSynchronizationCalculation` |
| one axis disabled with `a0 ≠ 0` and nonsense limits and target | no error; constant acceleration |
| all axes disabled | `T = 0` |
| one axis, any mode | the one-axis answer |
| axes permuted | same `T`, motions permuted |
| every row of the error table | that result, no trajectory |

## Open questions

- **Deciding feasibility exactly.** Comparing candidate roots of different axes, and testing whether an axis is
  feasible at another axis's root, are comparisons of algebraic numbers. At a jump, a wrong decision changes `T` by a
  lot. How to decide them exactly, at a bounded cost per call, is not known yet.
- **Tolerances near a contact.** At a contact the only motion is an extremal one; a rounded duration may have none.
  The contract must allow the endpoint error this causes, and it is not yet derived.
- **The candidate set without the directional conditions**, needed for states late in a trajectory.
- **Exact collinearity** is fragile: a direction computed in floating point is rarely exactly collinear, so it falls
  back to `Time`. A tolerance would need a new statement of what "straight" means.
- **Mixed modes:** whether a longer `None` axis stretches the synchronized group, and how a velocity-limit violation
  of a `None` axis is treated, are open questions for the tests against Ruckig.
- **Zero limits.** Zero limits are rejected with `ErrorInvalidInput` on enabled axes.
