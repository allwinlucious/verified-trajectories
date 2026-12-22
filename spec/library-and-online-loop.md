# Spec: one library with an online control loop

A program drives a joint by asking, once per control cycle, where the joint should be next. This spec covers
ROADMAP: control-loop library. One library that validates the input, plans a motion, samples it at any time, replans when the
input changes, and reports errors instead of returning a wrong motion. It is stated for one axis. Many axes are
[many-axes-modes.md](many-axes-modes.md); limits that differ by direction, states outside the limits and duration
settings are [limits-and-durations.md](limits-and-durations.md).

**Status:** nothing here is built or proved yet; no binary accepts the new input range below.
*Proof obligations* lists what must be proved, *Open questions* what is not decided. Statements about
the existing solvers refer to their own specs.

## The input

| Field | Meaning |
|---|---|
| `control` | `position` or `velocity` |
| `p0, v0, a0` | current position, velocity, acceleration |
| `pf, vf, af` | target position, velocity, acceleration |
| `v_max, a_max` | positive limits on `|v|` and `|a|` |
| `j_max` | positive limit on `|jerk|`, or `+∞` for none |

Velocity control ignores `p0` as a constraint (it is only where the sampled position starts), and ignores `pf` and
`v_max`.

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

`sample(trajectory, t)` accepts a finite `t ≥ 0` and returns `(p, v, a)`.

- For `0 ≤ t ≤ T`: the motion of the trajectory at `t`, within an error bound (guarantee 6). With `j_max = +∞`, the
  acceleration at a boundary between phases is that of the later phase, and at `t = T` it is `0`, as after `T`.
- For `t > T`: constant acceleration from the motion's end state: `a = a_end`, `v = v_end + a_end s`,
  `p = p_end + v_end s + a_end s²/2`, with `s = t − T`. (`a_end` is `af` up to guarantee 3, and `0` when
  `j_max = +∞`.)

**No limit is promised after `T`.** If `a_end ≠ 0`, the velocity leaves `±v_max` eventually; if `vf ≠ 0` in position
control, the axis moves past `pf`. A caller that keeps moving must give a new target.

`sample(trajectory, 0)` returns the current state as it was given (with `j_max = +∞`, `p0, v0` and the first
phase's acceleration, or `0` if there is no phase).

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
2. It then sets `k := k + 1` and returns `sample(trajectory, k δ)`. The time is computed from `k`, never by adding
   `δ` repeatedly, so rounding does not accumulate.
3. The result is `Working` while `k δ < T` and `Finished` once `k δ ≥ T` (exact comparison).

So an input passed back unchanged is never replanned. This matters: replanning from a rounded sample can return a
very different motion, because `T*` is not continuous in the state.

## The state a calculation starts from

Samples are rounded, and guarantee 1 lets a motion pass a limit by a relative `τ = 1e-12`. Two rules keep the
library from rejecting its own output.

**The stored state.** If the controller recalculates and `p0, v0, a0` (those not ignored) equal the last returned
sample exactly, the calculation starts from the **exact** state of the stored motion at the time `k δ` that was
sampled, not from the rounded numbers. Otherwise, and in any calculation without a controller, it starts from the
numbers as given. Call the result `x`, with settled speed `w = x.v + x.a |x.a| / (2 j_max)` (finite `j_max`).

**Effective limits.** A calculation uses `a_max' = max(a_max, |x.a|)` (finite `j_max`) and
`v_max' = max(v_max, |x.v|, |w|)`, where `|x.v|` and `|w|` enter only if they are at most `(1 + τ) v_max`. If `|x.a| > (1 + τ) a_max`, or in position control
`|x.v| > (1 + τ) v_max`, the state is an error. Targets get no tolerance.

What is proved then: guarantees 2–5 hold with `v_max', a_max'` in place of `v_max, a_max`. In particular `T*` is the
optimum under the **effective** limits, which can be shorter than under the given ones when they differ. For a state
within the limits they do not differ. Guarantee 1 stays relative to the **given** limits, so the excess does not grow
from one replan to the next.

**The rest of the old trajectory.** A trajectory reaches its target only within `E_p, E_v`, so from a state late in it
there may be no exact motion to that same target, or only a long detour. So when a recalculation starts from the stored
state (`k δ` at most the old duration `T_old`), `control` and the target are unchanged, and no limit is lower than
before, the rest of the stored trajectory satisfies guarantees 1–3. The library returns it, with `T = T_old − k δ`,
unless the solver finds a motion at least as short. Then guarantee 4 reads `T ≤ (1 + ε) T* + η` when `T*` exists.

## Errors

Every function is total: it never panics, hangs or reads out of bounds, for **every** bit pattern of its inputs.
A call returns either a success whose guarantees all hold, or one of these errors. On an error the output and the
controller's stored trajectory and cycle count are unchanged.

| Input or event | Result |
|---|---|
| any NaN or infinity in a state field, `v_max`, `a_max` or `t`; `j_max` NaN or `−∞` (ignored fields excepted) | `ErrorInvalidInput` |
| `v_max`, `a_max` or a finite `j_max` not positive (`v_max` is ignored in velocity control) | `ErrorInvalidInput` |
| a value outside the supported range (below) | `ErrorInvalidInput` |
| `|x.a| > (1 + τ) a_max` (finite `j_max`) or `|af| > a_max` | `ErrorInvalidInput` |
| position control with `|x.v| > (1 + τ) v_max` or `|vf| > v_max` | `ErrorInvalidInput` |
| `j_max = +∞` with `af ≠ 0` | `ErrorInvalidInput` |
| no motion within the effective limits exists, for any duration, and no rest of an old trajectory applies | `ErrorInvalidInput` |
| `δ` not finite or outside its range (at construction) | `ErrorInvalidInput` |
| `t < 0` | `ErrorInvalidInput` |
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
`j_max` in `[1e-6, 1e9)` (upper endpoint exclusive; the old upper cap was `1e6`); positions `p0, pf` and velocities
`v0, vf` are finite binary64 values with exact finite `pf − p0` in position control, and in position control
`|v0|, |vf| ≤ v_max`; accelerations obey `|a0|, |af| ≤ a_max` (with the effective limits below); cycle time `δ`
stays in `[1e-6, 1e3]`; every returned trajectory duration `T` is at most `7e3` s. The old caps `|p0|, |pf| ≤ 1e9`,
`|pf − p0| ≤ 1e4`, and `|v0|, |vf| ≤ 2000`, and the old duration cap `1e13`, are replaced. Anything outside this
range is rejected with `ErrorInvalidInput`, and a valid input whose least duration exceeds `7e3 s` is
`ErrorTrajectoryDuration`. The lower limit `1e-6` and the cycle-time lower bound are kept because the arithmetic
proofs need bounded nonzero divisors and rounding terms. No binary exists for this library yet, so none accepts
this range; the existing one-axis binaries still enforce their old narrower ranges in their own specs.

## Checking input without planning

`validate_input(input, check_current_state_within_limits = false, check_target_state_within_limits = true)` returns
success, or `false` with a **reason**: the first rule broken, the field, and the axis (the lowest one). It never plans,
never changes the controller, and reads the numbers as given (no stored state, no `τ`).

| Checked | Rules |
|---|---|
| always | finiteness, positive limits, supported ranges, `af = 0` when `j_max = +∞`, ignored fields excepted |
| current switch on | `|a0| ≤ a_max`; in position control `|v0| ≤ v_max` and `|v0 + a0|a0|/(2 j_max)| ≤ v_max` |
| target switch on | `|af| ≤ a_max`; in position control `|vf| ≤ v_max` and `|vf − af|af|/(2 j_max)| ≤ v_max` |

With both switches on, success means a calculation from the numbers as given does not return
`ErrorInvalidInput` and every limit holds on all of `[0, T]` (to be proved). With a switch off, a calculation may
still reject what `validate_input` accepted. A stricter, two-sided current-state condition
`|a| ≤ √(2 j_max (v_max − |v|))` rejects more states than the rule above; the comparison with Ruckig lists it as a
known difference.

## What a calculation reports

| Output | Meaning |
|---|---|
| `new_calculation` | true exactly when this `update` recalculated (rule 1) |
| `time` | `k δ`, rounded to nearest: the time since the last calculation |
| `independent_min_durations` | per axis, its own least duration `Tᵢ*` from the planning state, without synchronization, `t_min` or discretization; `0` for a disabled axis |

`get_first_time_at_position(trajectory, axis, position, time_after = 0)` returns the first time
`s = min { t ∈ [time_after, T] | p(t) = position }` of the trajectory's motion, or nothing if there is none. Whether
that set is empty is decided exactly, including a tangency; the returned time is within `ε s + η` of `s`. A non-finite
`position`, a negative or non-finite `time_after`, or an axis out of range is `ErrorInvalidInput`.

## Guarantees

For every successful calculation from a valid input, with the effective limits and the exceptions of *The state a
calculation starts from*:

1. **Within limits at every instant** of `[0, T]`: `|a(t)| ≤ (1 + 1e-12) a_max`; every phase jerk satisfies
   `|j| ≤ j_max`; in position control `|v(t)| ≤ (1 + 1e-12) v_max`. Each solver may promise a tighter bound.
2. **Continuity:** position and velocity are continuous; for finite `j_max` the acceleration is too. The motion starts
   at the planning state `x` exactly.
3. **Target reached:** `v(T)` is within `E_v` of `vf`, `a(T)` within `1e-8` of `af` (finite `j_max`), and in position
   control `p(T)` within `E_p` of `pf`. `E_v` and `E_p` are those of the solver's spec (at least `1e-8`; they grow at
   extreme limit ratios, and the library must state them, not only `1e-8`).
4. **Time-optimal:** `|T − T*| ≤ ε T* + η` with the solver's constants, and `T*` is the least duration over all real
   motions.
5. **Sensible duration:** `d ≥ 0`, `T ≤ 7e3`, and `T = 0` when the current state equals the target state.
6. **Samples are accurate:** for `0 ≤ t ≤ T`, `|sample − exact motion| ≤ (β_p, β_v, β_a)`, where the `β` are explicit
   functions of the input, stated in the contract and proved. So sampled velocity and acceleration are within their
   limits up to `β_v, β_a`.
7. **Extrema are true:** the returned minimum and maximum bound `p(t)` for every `t` in `[0, T]`, within `β_p`, and each
   is attained, within `β_p`, at the returned time.
8. **Deterministic:** equal inputs and equal stored state give bitwise equal outputs on the same binary.
9. **Reports:** `independent_min_durations` within `ε Tᵢ* + η`; `new_calculation`, `time`,
   `get_first_time_at_position` and `validate_input` as defined above.

## Proof obligations

Over the reals unless stated. None of these is proved yet.

1. **A tail is a motion.** For a motion of duration `T` and `0 ≤ t ≤ T`, its restriction to `[t, T]` is a motion
   from the state at `t` to the same target.
2. **Replanning agrees with the plan.** If `T*` is the optimum from `x0`, and `x(t)` is the state at `t` on an optimal
   motion, then the optimum from `x(t)` to the same target is `T* − t`. Proof sketch: obligation 1 gives `≤`; a
   faster motion from `x(t)`, joined after the first `t` seconds, would beat `T*`. (Joining keeps the jerk bound
   because both sides have the same acceleration at the junction.)
3. **The loop without new input** returns the states of one motion at `δ, 2δ, …`, reports `Finished` at the first
   `k δ ≥ T`, and never recalculates.
4. **Extrema:** the candidates above contain a minimizer and a maximizer.
5. **Tolerance:** under the effective limits, a solver adds no excess of its own beyond `(1 + τ)` times the **given**
   limits. The existing binaries promise `(1 + 1e-12)` times their **input** limit, which is not enough when the input
   is already an effective limit.
6. **The rest of a trajectory** satisfies guarantees 1–3 under limits that are no lower.
7. **Stored state:** the solvers must start from it exactly. It is not binary64, and the existing binaries take only
   binary64.
8. **Float level:** guarantees 1–9 for the compiled library, including the exact `pf − p0`, sampling, extrema and
   totality over all bit patterns.

## What must be trusted

The C++ and Python bindings, the C calling convention, and the caller's use of the result are outside the proofs
unless proved otherwise. The README's trust section must list exactly which code is unverified.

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
| a current state past a limit by less than `τ` relative; by `1e-9` relative | accepted; `ErrorInvalidInput` |
| `validate_input` with each pair of switches, one broken rule at a time | the reason names that rule, field and axis |
| `new_calculation` and `time` over a loop with one target change | true on the first and the changed cycle; `time = k δ` |
| `independent_min_durations`, one axis | equals `T` when there is no `t_min` or discretization |
| `get_first_time_at_position` at a tangency, a repeated position, one never reached, after `time_after` | the first time, or nothing |
| `sample` at `0`, at every phase boundary, at `T`, beyond `T` | matches the rules above |
| every row of the error table, plus NaN, `±∞`, `−0.0`, subnormals, range ends | the listed code; output unchanged |
| random bit patterns in every field | an error or a success that passes guarantees 1–5; never a crash |
| `p0 = 1`, `pf = 1e-20`, whose f64 difference is inexact | planned for the exact `pf − p0` |
| acceptance: a C++ and a Python program drive a simulated joint | every commanded state passes guarantees 1 and 3 |

## Open questions

- **Noise.** A measured state differs from the expected one in the last bits or by sensor noise. The library then
  recalculates, and near a jump of `T*` may command a long detour, or, past a limit by more than `τ` or with no motion
  left, an error. Only exact feedback of the samples is protected.
- **Size of the stored state.** Each replan from the stored state adds digits to the exact numbers, without bound over a
  long run. How to keep it in bounded memory, and give it to a solver, is not known.
- **After `T`.** Constant acceleration is simple and exact, but leaves the limits if `af ≠ 0`. Returning a braking
  motion instead is possible with [brake-1dof.md](brake-1dof.md). This behavior has not been compared with Ruckig.
- **The bounds `β`, `E_p`, `E_v` with large positions** are not yet derived. A position near `1e9` has an ulp of about
  `1.2e-7`, so the sample bound `β_p` cannot be `1e-8` there.
- **Packaging.** Whether Rattle can produce a library callable from C (and so from Python), or only a program, is not
  yet known. A program spoken to over a pipe would not meet the real-time goal.
- **Time per call** has no proved bound. A real-time loop needs one; at least a measured one.
- **Ranges.** The general jerk-limited solver does not exist yet, so its precise error constants are unknown.
  Under the new range, a state late in a long motion can have a remaining stopping time above `7e3`, making a
  replan `ErrorTrajectoryDuration`; the same can happen after a recovery. The old `|pf − p0| ≤ 1e4` example is
  replaced by this duration-cap limit, and the sample error bounds at large positions remain to be derived.
  At limits near `1e9`, relative limit allowances of `1e-12` become `1e-3` absolute and the old absolute
  tolerances are below one ulp at `1e9`; `docs/input-range-work.md` lists them.
