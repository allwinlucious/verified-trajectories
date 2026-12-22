# Spec: one library with an online control loop

A program drives a joint by asking, once per control cycle, where the joint should be next. This spec covers
ROADMAP: control-loop library. One library that validates the input, plans a motion, samples it at any time, replans when the
input changes, and reports errors instead of returning a wrong motion. It is stated for one axis. Many axes are
[many-axes-modes.md](many-axes-modes.md); limits that differ by direction, states outside the limits and duration
settings are [limits-and-durations.md](limits-and-durations.md).

**Status:** nothing here is built or proved yet; no binary accepts the new input range below. The
existing one-axis binaries still have the old range and old bounds. The library is released only after
the general any-state solver ([position-jerk-general-1dof.md](position-jerk-general-1dof.md)) is
proved. *Proof obligations* lists what must be proved, *Open questions* what is not decided.
Statements about the existing solvers refer to their own specs.

## The input

| Field | Meaning |
|---|---|
| `control` | `position` or `velocity` |
| `p0, v0, a0` | current position, velocity, acceleration |
| `pf, vf, af` | target position, velocity, acceleration |
| `v_max, a_max` | positive limits on `|v|` and `|a|` |
| `j_max` | positive limit on `|jerk|`, or `+∞` for none |

Velocity control ignores `p0` as a constraint (it is only where the sampled position starts; it has no range bound
beyond being finite), and ignores `pf` and `v_max`.

With `j_max = +∞` the acceleration may jump. It is then not part of the state: `a0` is ignored, so the sampled
acceleration can be passed back as it is, and `af` must be `0`.

**Ignored fields** (`pf` and `v_max` in velocity control, `a0` when `j_max = +∞`) are not validated and not compared.

## The problem

A **motion** of duration `T ≥ 0` is an acceleration `a` on `[0, T]` with `v(t) = v0 + ∫₀ᵗ a` and
`p(t) = p0 + ∫₀ᵗ v`, such that

- `|a(t)| ≤ a_max`; for finite `j_max` also `a(0) = a0`, `a(T) = af` and `|a(t) − a(s)| ≤ j_max |t − s|`;
- `v(T) = vf`;
- in position control also `|v(t)| ≤ v_max` for every `t`, and `p(T) = pf`.

The answer is a motion of the least duration `T*`. Each combination is an existing one-axis problem:

| Control | `j_max` | States | Spec |
|---|---|---|---|
| velocity | `+∞` | any `v0, vf` | [velocity-1dof.md](velocity-1dof.md), with `a_min = −a_max` |
| velocity | finite | any | [velocity-state-1dof.md](velocity-state-1dof.md) |
| position | `+∞` | any `v0, vf` | [position-state-1dof.md](position-state-1dof.md) |
| position | finite | any | [position-jerk-general-1dof.md](position-jerk-general-1dof.md) (binary open, one-axis general binary) |

The library has no other notion of a correct motion. Where a special case has its own verified solver (rest to
rest, zero boundary accelerations), the library may use it, provided the guarantees below hold.

The displacement is the **exact** difference `pf − p0`, not its rounded value. `T*` can jump when `D` crosses
a shape boundary (see the position specs), so solving for `fl(pf − p0)` can answer a different question.

## The trajectory

A successful calculation returns a **trajectory**: the initial state, the duration `T`, and a finite list of
phases. For finite `j_max` a phase is `(d, j)`: hold jerk `j` for time `d`. For `j_max = +∞` it is `(d, u)`:
hold acceleration `u` for time `d`. Over the reals this determines `p, v, a` at every `t` in `[0, T]`, exactly, by
integrating phase by phase. That real function is **the motion of the trajectory**; every guarantee is about it or
about its distance to the returned floating-point samples.

`T = Σ d`, summed over the reals.

## Sampling at any time

`sample(trajectory, t)` accepts a finite `t ≥ 0` and returns `(p, v, a)`. If the exact state at
`t` is not finite in binary64 (for example, the constant-acceleration continuation after `T`
overflows), it returns `ErrorInvalidInput` instead.

- For `0 ≤ t < T`: the motion of the trajectory at `t`, within an error bound (guarantee 6). With `j_max = +∞`, the
  acceleration at a boundary between phases is that of the later phase.
- For `t ≥ T`: the **exact target state** at `T`, continued at constant acceleration with `s = t − T`:
  `a = af` (`0` when `j_max = +∞`), `v = vf + af s`, and `p = pf + vf s + af s²/2` in position control, or
  `p = p_end + vf s + af s²/2` in velocity control, where `p_end` is the exact position of the motion at `T`. So a
  finished trajectory holds its exact target and nothing drifts. The step from the motion's limit at `T` to this
  state is at most `(E_p, E_v, E_a)`, with the acceleration component `E_a` only for finite `j_max`; guarantee 2
  allows it. These bounds are relative/ulp-floored from the solver's spec, not fixed decimals.

**No limit is promised after `T`.** If `af ≠ 0`, the velocity leaves the limits eventually; if `vf ≠ 0` in position
control, the axis moves past `pf`. A caller that keeps moving must give a new target.

`sample(trajectory, 0)` returns the current state as it was given (with `j_max = +∞`, `p0, v0` and the acceleration
of the first phase of positive length, or `0` if there is none).

## Position extrema

`extrema(trajectory)` returns the least and greatest position of the motion on `[0, T]`, each with a time at which
it is taken. Position is a polynomial of degree at most 3 in each phase, so the candidates are the phase ends and
the roots of the velocity.

## The online loop

A controller has a cycle time `δ`, finite, in `[1e-6, 1e3]` seconds. `update(input)` returns a result, and on
success the state for the next cycle.

1. The controller **recalculates** when it has no trajectory, or when the input differs, in any field that is not
   ignored, from the expected one: the input of the last calculation, with `p0, v0, a0` replaced by the last returned
   state. Numbers are compared for equality, with no tolerance. After a recalculation, the cycle count `k` is `0`.
2. It then sets `k := k + 1` and returns `sample(trajectory, k δ)`, sampled at the **exact** product `k δ`, not its
   rounded binary64 value. The time is computed from `k`, never by adding `δ` repeatedly, so rounding does not
   accumulate.
3. The result is `Working` while `k δ < T` and `Finished` once `k δ ≥ T` (exact comparison).

So an input passed back unchanged is never replanned. This matters: replanning from a rounded sample can return a
very different motion, because `T*` is not continuous in the state.

## The state a calculation starts from

Samples are rounded, and guarantee 1 lets a motion pass a limit by a relative `τ = 1e-12`. Two rules keep the
library from rejecting its own output.

**The stored state.** If the controller recalculates and `p0, v0, a0` (those not ignored) equal the last returned
sample exactly, the calculation starts from the **exact** state at `k δ` that guarantee 6 defines: the motion before
`T`, the held target continuation from `T` on. It does not start from the rounded numbers (for a phase-synchronized
group before `T` this is the stored scalar state together with the stored direction `u`,
[many-axes-modes.md](many-axes-modes.md)). Otherwise, and in any calculation without a controller, it starts from
the numbers as given. Call the result `x`, with settled speed `w = x.v + x.a |x.a| / (2 j_max)` (finite `j_max`).

**Effective limits.** A calculation uses `a_max' = max(a_max, |x.a|)` (finite `j_max`) and
`v_max' = max(v_max, |x.v|, |w|)`, where `|x.v|` and `|w|` enter only if they are at most `(1 + τ) v_max`. If `|x.a| > (1 + τ) a_max`, or in position control
`|x.v| > (1 + τ) v_max`, the state is an error (with recovery built, [limits-and-durations.md](limits-and-durations.md)
replaces this error by a recovery). Targets get no tolerance.

What is proved then: guarantees 2–5 hold with `v_max', a_max'` in place of `v_max, a_max`. In particular `T*` is the
optimum under the **effective** limits, which can be shorter than under the given ones when they differ. For a state
within the limits they do not differ. Guarantee 1 stays relative to the **given** limits, so the excess does not grow
from one replan to the next.

**The rest of the old trajectory.** A trajectory reaches its target only within `E_p, E_v`, so from a state late in it
there may be no exact motion to that same target, or only a long detour. So when a recalculation starts from the stored
state (`k δ` at most the old duration `T_old`), `control` and the target are unchanged, `j_max` is finite before and
after or `+∞` before and after, no limit is lower than before, and the timing settings have not become stricter
(`t_min` has not been raised, and the discretization setting is unchanged: same mode, and same `δ` when `Discrete`),
the rest of the stored trajectory satisfies guarantees 1–3. The library returns it, with `T = T_old − k δ`, unless
the solver finds a motion at least as short. Then guarantee 4 reads `T ≤ (1 + ε) T* + η` when `T*` exists. `t_min` is
not applied again to this rest. If `t_min` is raised or discretization changes, the rest is not kept: the calculation
plans normally under the new settings and returns a motion meeting them or the error of limits-and-durations.md.

In a synchronized group, the rests of its axes count together as one common duration, the group's old remaining time
`T_S,old − k δ` (the group's old synchronized duration minus `k δ`, not the whole trajectory's `T_old`, which a longer
`None` axis can set), each group axis's rest ending within `ε T_S,old + η` of it; the separately rounded phase sums do
not have to be bitwise equal. A `None` axis's rest is its own `T_old,i − k δ`, or `0` once that axis has ended. In
`Discrete` ([limits-and-durations.md](limits-and-durations.md)), a rest lasts `(K − k) δ` by cycle count: a
synchronized group's rest is `(K_S − k) δ` with the group's old cycle count `K_S`, a `None` axis's rest is
`(K_i − k) δ` with its own state's old count `K_i`, and a rest is `0` once that axis has ended.

## Errors

Every function is total: it never panics, hangs or reads out of bounds, for **every** bit pattern of its inputs.
A call returns either a success whose guarantees all hold, or one of these errors. On an error the output and the
controller's stored trajectory and cycle count are unchanged.

| Input or event | Result |
|---|---|
| any NaN or infinity in a state field, `v_max`, `a_max` or `t`; `j_max` NaN or `−∞` (ignored fields excepted) | `ErrorInvalidInput` |
| `v_max`, `a_max` or a finite `j_max` not positive (`v_max` is ignored in velocity control) | `ErrorInvalidInput` |
| a value outside the supported range (below) | `ErrorInvalidInput` |
| `|af| > a_max` | `ErrorInvalidInput` |
| `|x.a| > (1 + τ) a_max` (finite `j_max`) | `ErrorInvalidInput` until recovery is built ([limits-and-durations.md](limits-and-durations.md)); then a recovery |
| position control with `|vf| > v_max` | `ErrorInvalidInput` |
| position control with `|x.v| > (1 + τ) v_max` | `ErrorInvalidInput` until recovery is built; then a recovery |
| `j_max = +∞` with `af ≠ 0` | `ErrorInvalidInput` |
| no motion within the effective limits exists, for any duration, and no rest of an old trajectory applies | `ErrorInvalidInput`; with recovery built, a recovery; `ErrorInvalidInput` if the target fails its directional condition and no duration qualifies |
| `δ` not finite or outside its range (at construction) | `ErrorInvalidInput` |
| `t < 0` | `ErrorInvalidInput` |
| `sample` at a finite `t` whose exact state is not finite in binary64 (overflow) | `ErrorInvalidInput` |
| `T*` exists but exceeds `7e3` | `ErrorTrajectoryDuration` |

The result codes are `Working 0`, `Finished 1`, `ErrorInvalidInput −100`,
`ErrorTrajectoryDuration −101`. For one axis there is no other failure: `ErrorExecutionTimeCalculation` and
`ErrorSynchronizationCalculation` must never be returned, and that is part of the totality proof. With many axes one
case returns `ErrorSynchronizationCalculation`: an axis that would leave its velocity limit between the end of its own
motion and `T` ([many-axes-modes.md](many-axes-modes.md)).

"No motion exists" can only happen in jerk-limited position control. A motion exists for **every** displacement
when `|v0 + a0|a0|/(2 j_max)| ≤ v_max` and `|vf − af|af|/(2 j_max)| ≤ v_max`. Without these, some displacements
have one and others do not, and the library must decide exactly which. A state late in a trajectory can have
`v0 + a0|a0|/(2 j_max)` far above `v_max`; the rest of the old trajectory covers the case of an unchanged target.

**Supported range** (values as binary64 encodings of the literals): positive limits `v_max, a_max` and finite
`j_max` in `[1e-6, 1e9)` (upper endpoint exclusive); positions `p0, pf` and velocities `v0, vf` are finite binary64
values, using the exact real difference `pf − p0` in position control, and in position control `|v0|, |vf| ≤ v_max`;
accelerations obey `|a0|, |af| ≤ a_max` (with the effective limits below); cycle time `δ` stays in `[1e-6, 1e3]`;
every returned trajectory duration `T` is at most `7e3` s. Anything outside this range is rejected with
`ErrorInvalidInput`, and a valid input whose least duration exceeds `7e3 s` is `ErrorTrajectoryDuration`. The lower
limit `1e-6` and the cycle-time lower bound are kept because the arithmetic proofs need bounded nonzero divisors and
rounding terms. The old caps `|p0|, |pf| ≤ 1e9`, `|pf − p0| ≤ 1e4`, `|v0|, |vf| ≤ 2e3`/`1e6`, limits `≤ 1e6`, and
the old duration cap `1e13` are replaced. This accepted range is our own specification. No binary exists for this
library yet, so none accepts this range; the existing one-axis binaries still enforce their old narrower ranges
and old error bounds in their own specs, whose status paragraphs state those earlier ranges and bounds exactly.

## Checking input without planning

`validate_input(input, check_current_state_within_limits = false, check_target_state_within_limits = true)` returns
success, or `false` with a **reason**: the first rule broken, the field, and the axis. Rules are numbered and checked
in order. Within a rule, axes are checked lowest first, and on one axis fields are checked in the order
`p0, v0, a0, pf, vf, af, v_max, a_max, j_max, v_min, a_min`, then the global fields `t_min`, `δ` after all axes;
ignored fields are skipped. The named axis is the first breaking that rule (none for a global field). It never plans,
never changes the controller, and reads the numbers as given (no stored state, no `τ`).

| Rule | Checked | Condition |
|---|---|---|
| 1 | always | finiteness, positive limits, supported ranges, `af = 0` when `j_max = +∞`, and the input rules of [limits-and-durations.md](limits-and-durations.md): `v_min, a_min` negative and in range (`v_min` excepted in velocity control), `t_min` finite and `≥ 0`, and with `Discrete` a finite `δ` in `[1e-6, 1e3]`; ignored fields excepted |
| 2 | current switch on | `a_min ≤ a0 ≤ a_max`; in position control `v_min ≤ v0 ≤ v_max` and `v_min ≤ v0 + a0|a0|/(2 j_max) ≤ v_max` (finite `j_max`) |
| 3 | target switch on | `a_min ≤ af ≤ a_max`; in position control `v_min ≤ vf ≤ v_max` and `v_min ≤ vf − af|af|/(2 j_max) ≤ v_max` (finite `j_max`) |

With symmetric limits these are the absolute bounds; `v_min = −v_max` and `a_min = −a_max` by default. With both
switches on, success means a calculation from the numbers as given does not return `ErrorInvalidInput` and every limit
holds on all of `[0, T]` (to be proved). With a switch off, a calculation may still reject what `validate_input`
accepted. A stricter, two-sided current-state condition `|a| ≤ √(2 j_max (v_max − |v|))` rejects more states than rule
2; the comparison with Ruckig lists it as a known difference.

## What a calculation reports

| Output | Meaning |
|---|---|
| `new_calculation` | true exactly when this `update` recalculated (rule 1) |
| `time` | `k δ`, rounded to nearest: the time since the last calculation |
| `independent_min_durations` | per axis, its own least duration `Tᵢ*` from the planning state, without synchronization, `t_min` or discretization; `0` for a disabled axis. For an axis that keeps a rest of an old trajectory: the smaller of `Tᵢ*`, if it exists, and the time that rest still takes (the rest time if `Tᵢ*` does not exist) |

`get_first_time_at_position(trajectory, axis, position, time_after = 0)` returns the first time
`s = min { t ∈ [time_after, T] | p(t) = position }` of the trajectory's motion, or nothing if there is none. Whether
that set is empty is decided exactly, including a tangency; the returned time is within `ε s + η` of `s`. In position
control, if `position` equals `pf` exactly, `time_after ≤ T`, and no earlier time in `[time_after, T]` matches, the
result is the end time `T` (within the same error), even when the motion's `p(T)` is only within `E_p` of `pf`. A
non-finite `position`, a negative or non-finite `time_after`, or an axis out of range is `ErrorInvalidInput`.

## Guarantees

For every successful calculation from a valid input, with the effective limits and the exceptions of *The state a
calculation starts from*:

1. **Within limits at every instant** of `[0, T]`: a state already within the limits follows the solver's tight
   relative allowance from its own spec (around `10^-15 · limit`, not the old `10^-12`); where the effective-limit
   rule raises a limit, the motion uses that effective limit up to the same tight allowance and is at most the
   relative `τ` above the given limit. In position control `|v(t)|` obeys the analogous bound; every phase jerk
   satisfies `|j| ≤ j_max`. Each solver may promise a tighter bound.
2. **Continuity:** on `[0, T)` position and velocity are continuous; for finite `j_max` the acceleration is too. At `T`
   the trajectory changes to the held exact target of the sampling rule above, a step of at most `(E_p, E_v, E_a)`
   (`E_p = 0` in velocity control; acceleration component `E_a` only for finite `j_max`), the one exception. The
   motion starts at the planning state `x` exactly.
3. **Target reached:** `v(T)` is within `E_v` of `vf`, `a(T)` within `E_a` of `af` (finite `j_max`), and in position
   control `p(T)` within `E_p` of `pf`. `E_v, E_p, E_a` are scale-aware relative/ulp-floored bounds from the
   solver's spec (no fixed decimal such as `1e-8` that binary64 cannot hold at `1e9`; they grow with the values and
   extreme limit ratios and are stated in the contract).
4. **Time-optimal:** `|T − T*| ≤ ε T* + η` with the solver's constants, and `T*` is the least duration over all real
   motions.
5. **Sensible duration:** `d ≥ 0`, `T ≤ 7e3`, and `T = 0` when the current state equals the target state.
6. **Samples are accurate:** for every `t ≥ 0`, `|sample − exact state| ≤ (β_p, β_v, β_a)`, where the exact state is
   the motion on `[0, T)` and the held exact-target continuation on `[T, ∞)`, and the `β` are explicit functions of
   the input and `t`, stated in the contract and proved. So while the motion is on `[0, T)`, sampled velocity and
   acceleration are within their limits up to `β_v, β_a`.
7. **Extrema are true:** the returned minimum and maximum bound `p(t)` for every `t` in `[0, T]`, within `β_p`, and each
   is attained, within `β_p`, at the returned time.
8. **Deterministic:** equal inputs and equal stored state give bitwise equal outputs on the same binary.
9. **Reports:** `independent_min_durations` within `ε` times its value defined above `+ η` (for a kept rest, the
   smaller of `Tᵢ*` and the rest time, or the rest time when `Tᵢ*` does not exist); `new_calculation`, `time`,
   `get_first_time_at_position` and `validate_input` as defined above.

## Proof obligations

Over the reals unless stated. None of these is proved yet.

1. **A tail is a motion.** For a motion of duration `T` and `0 ≤ t ≤ T`, its restriction to `[t, T]` is a motion
   from the state at `t` to the same target.
2. **Replanning agrees with the plan.** If `T*` is the optimum from `x0`, and `x(t)` is the state at `t` on an optimal
   motion, then the optimum from `x(t)` to the same target is `T* − t`. Proof sketch: obligation 1 gives `≤`; a
   faster motion from `x(t)`, joined after the first `t` seconds, would beat `T*`. (Joining keeps the jerk bound
   because both sides have the same acceleration at the junction.)
3. **The loop without new input** returns the states of one trajectory (guarantee 6) at `δ, 2δ, …`, reports
   `Finished` at the first `k δ ≥ T`, and never recalculates.
4. **Extrema:** the candidates above contain a minimizer and a maximizer.
5. **Tolerance:** under the effective limits, a solver adds no excess of its own beyond its tight relative
   allowance from its spec (rather than the old `(1 + 1e-12)` times its input limit, which was not enough when the
   input is already an effective limit); only the state-acceptance tolerance `τ` permits a state past a given limit.
6. **The rest of a trajectory** satisfies guarantees 1–3 under limits that are no lower.
7. **Stored state:** the solvers must start from it exactly. It is not binary64, and the existing binaries take only
   binary64.
8. **Float level:** guarantees 1–9 for the compiled library, including the exact `pf − p0`, sampling, extrema and
   totality over all bit patterns.

## What must be trusted

Two deliverables ship side by side: the verified control program, with a verdict on its MIR, and an
importable C++/Python library that carries the proved contracts of `motion` but **no verdict on the shared
library**. The latter is labelled as such, so users know which artifact has the whole-program proof. The C
and C++ wrappers, the Python `ctypes` binding, the C calling convention, and the caller's use of the result
are outside the proofs unless proved otherwise. The README's trust section must list exactly which code is
unverified.

## Cases to test

Each row is checked in exact arithmetic on the returned phases.

| Case | Expected |
|---|---|
| position, `0 → 1`, at rest, `v_max = a_max = 1`, `j_max = ∞` | `T = 2`; extrema `p = 0` at `t = 0`, `p = 1` at `t = 2` |
| position, `pf = p0`, `v0 = 1`, `vf = 0`, `v_max = a_max = 1`, `j_max = ∞` | overshoots to `p0 + 0.5` at `t = 1` and returns; `T = 1 + √2` |
| current state equals target, at rest | `T = 0`, `Finished`, state unchanged |
| loop on each of the four solver rows until `Finished`, feeding the whole sample back | one calculation only; every sample within limits; last state on target |
| the same loop, target changed halfway, settled speed within `(1 + τ) v_max`, new target valid | one more calculation, from the stored state, without an error |
| the same loop, current position perturbed by 1 ulp | a recalculation |
| jerk-limited, on the ramp into a cruise at `v_max`, target moved farther | accepted; planned from the stored state |
| late in a trajectory arriving at `vf = v_max` with `af > 0`, `a_max` doubled, target unchanged | success, `T` at most the old remaining time |
| late in a trajectory, target unchanged, `t_min` raised or `Discrete` switched on mid-motion | rest not kept; new plan meets new timing or `ErrorInvalidInput` |
| a current state past a limit by less than `τ` relative; by `1e-9` relative | accepted; `ErrorInvalidInput` until recovery is built ([limits-and-durations.md](limits-and-durations.md)), then a recovery |
| `validate_input` with each pair of switches, one broken rule at a time | the reason names that rule, field and axis |
| `validate_input` with two broken fields on one axis | names the earlier field in the declared field order |
| `new_calculation` and `time` over a loop with one target change | true on the first and the changed cycle; `time = k δ` |
| `independent_min_durations`, one axis | equals `T` when there is no `t_min`, discretization or kept rest; for a kept rest, the smaller of `Tᵢ*` (if it exists) and the rest time |
| `get_first_time_at_position` at a tangency, a repeated position, `pf` itself at `T`, one never reached, after `time_after` | the first time, or nothing; `pf` with no earlier match returns `T` |
| `sample` at `0` (including a zero-length first phase), at every phase boundary, at `T`, beyond `T` | matches the rules above; after `T` the exact target continuation, with no drift |
| every row of the error table, plus NaN, `±∞`, `−0.0`, subnormals, range ends | the listed code; output unchanged |
| random bit patterns in every field | an error or a success that passes the applicable guarantees (with recovery built, limits-and-durations.md's where it recovers); never a crash |
| velocity control from `v0 = 5000` to `vf = 0`, and a large finite `p0` | accepted, no `ErrorInvalidInput` |
| `p0 = 1`, `pf = 1e-20`, whose f64 difference is inexact | planned for the exact `pf − p0` |
| acceptance: a C++ and a Python program drive a simulated joint | every commanded state passes guarantees 1 and 3 |

## Open questions

- **Noise.** A measured state differs from the expected one in the last bits or by sensor noise. The library then
  recalculates, and near a jump of `T*` may command a long detour, or, past a limit by more than `τ` or with no motion
  left, an error. Only exact feedback of the samples is protected. With `t_min`, every recalculation counts `t_min`
  from now again, so with a measured state that keeps changing each cycle the axis can be held back forever and never
  arrive.
- **Size of the stored state.** Each replan from the stored state adds digits to the exact numbers, without bound over a
  long run. How to keep it in bounded memory, and give it to a solver, is not known.
- **After `T`.** Constant acceleration is simple and exact, but leaves the limits if `af ≠ 0`. Returning a braking
  motion instead is possible with [brake-1dof.md](brake-1dof.md). This behavior has not been compared with Ruckig.
- **The bounds `β`, `E_p`, `E_v`, `E_a` with large positions** are not yet derived in the contracts. They must be
  relative/ulp-floored: a position near `1e9` has an ulp of about `1.2e-7`, so `β_p` cannot be a fixed `1e-8`
  there; `docs/wide-limit-bounds.md` gives achievable forms for the existing solvers.
- **Packaging (decided).** The importable C++/Python library ships without a verdict, labelled as such, beside
  the verified control program; see *What must be trusted* and `docs/calling-from-python-and-cpp.md`. A program
  spoken to over a pipe alone would not meet the real-time goal.
- **Time per call** has no proved bound. A real-time loop needs one; at least a measured one.
- **Ranges.** The general jerk-limited solver does not exist yet, so its precise error constants are unknown.
  Under the accepted range, a state late in a long motion can have a remaining stopping time above `7e3`, making a
  replan `ErrorTrajectoryDuration`; the same can happen after a recovery. The displacement no longer has the old
  `|pf − p0| ≤ 1e4` cap; the sample error bounds at large positions remain to be derived. Error tolerances are
  now relative/ulp-floored per the related specs: at limits near `1e9`, relative limit allowances are around
  `10^-15 · limit` rather than `10^-12 · limit`, and fixed `1e-8` decimals are replaced by scale-aware bounds
  (see `docs/wide-limit-bounds.md`). The current binaries still have the old range and the old bounds.
