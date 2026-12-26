# Spec: the fastest recovery of one axis from a state outside its limits

An axis has the velocity limits `v_min < 0 < v_max`, the acceleration limits `a_min < 0 < a_max` and the jerk
limit `j > 0`. Its current state `(v0, a0)` may be outside them: too fast, or accelerating too hard. A **recovery**
is the first part of its motion, which brings the state back to where the limits can be kept from then on. This
spec is the program for one axis: the least duration `T_r` of a recovery and a profile of that duration. What a
recovery must satisfy, when a motion starts with one, and what follows it, are in
[limits-and-durations.md](limits-and-durations.md), section 2; this spec repeats only what the program needs.

## The problem

A state `(v, a)` is **within the limits** when `a_min ≤ a ≤ a_max`, `v_min ≤ v ≤ v_max` and
`v_min ≤ v + a|a|/(2j) ≤ v_max`. The last number is the **settled speed**: the velocity that the axis has when its
acceleration has gone to zero at full jerk. From a state within the limits the limits can be kept.

A **recovery** of duration `T ≥ 0` from `(v0, a0)` is an acceleration `a(t)` on `[0, T]`, with the velocity
`v(t) = v0 + ∫₀ᵗ a`, such that

1. **Jerk:** `|a(t) − a(s)| ≤ j |t − s|`.
2. **Acceleration gets no worse:** `min(a_min, a0 + j t) ≤ a(t) ≤ max(a_max, a0 − j t)`.
3. **Velocity goes no further out than it must:**
   `min(v_min, v0 − max(−a0, 0)²/(2j)) ≤ v(t) ≤ max(v_max, v0 + max(a0, 0)²/(2j))`.
4. **Ends within the limits:** `(v(T), a(T))` is within the limits.

`T_r` is the least duration of a recovery (condition 5 of section 2). The position is not constrained.

## The fastest recovery

The **mirror image** of a state and its limits negates the state and swaps the negated limits:
`(v0, a0, v_min, v_max, a_min, a_max) ↦ (−v0, −a0, −v_max, −v_min, −a_max, −a_min)`. A recovery of one is the
negated recovery of the other, so both have the same `T_r`.

A state within the limits has `T_r = 0`. Any other state **falls** or **rises**. It falls when `a0 > a_max`, or
when `a_min ≤ a0 ≤ a_max` and the velocity or the settled speed is above `v_max`. It rises when its mirror image
falls. When the velocity range is wide (below), a state outside the limits does exactly one of the two.

The fastest recovery of a state that falls lets the acceleration fall at full jerk, `a(t) = a0 − j t`, for a time
`r`, and then holds it for a time `h`; `T_r = r + h`. Write

    w = 2j (v0 − v_max) + a0²          2j times the excess of v0 + a0²/(2j) over v_max
    u = 2j (v0 − v_min) + a0² − a_max²  2j times (v₁ − v_min), v₁ the velocity when the acceleration is a_max

| shape | when | ramp `r` | hold `h` | ends at |
|---|---|---|---|---|
| steep | `a0 > a_max`, `u ≤ 0` | `(a0 − a_max)/j` | `−u / (2 j a_max)` | `a = a_max`, `v = v_min` |
| only the acceleration | `a0 > a_max`, `u > 0`, `w ≤ 0` | `(a0 − a_max)/j` | `0` | `a = a_max` |
| through zero | otherwise, `w ≤ a_min²` | `(a0 + √w)/j` | `0` | `a = −√w`, `v = v_max` |
| held | otherwise, `w > a_min²` | `(a0 − a_min)/j` | `(w − a_min²) / (−2 j a_min)` | `a = a_min`, `v = v_max` |

In the last two rows `w > 0`. A state that rises has the phases of its mirror image, with the acceleration rising
at full jerk. Examples with `v_max = a_max = j = 1`, `v_min = a_min = −1`: `(2, 0)` is held, `r = 1`, `h = 0.5`,
`T_r = 1.5`; `(0, 2)` is held, `r = 3`, `h = 0.5`, `T_r = 3.5`; `(1.25, 0.5)` goes through zero in
`0.5 + √0.75 s`; `(−1, 2)` has only the acceleration outside, `T_r = 1`; `(−3, 2)` is steep, `r = 1`, `h = 0.5`.

**Wide velocity range.** The table is the fastest recovery when the velocity range holds a ramp from either
acceleration limit to zero:

    2j (v_max − v_min) ≥ max(a_max, |a_min|)².

For a narrower range no explicit fastest recovery is proved (section 2), and the program refuses the limits.

Over the reals this is `Recovery.recoveryTime_isLeast` in
[`RecoveryCases.lean`](../lean/Trajectories/RecoveryCases.lean): with `Wide`, `recoveryTime` is the least element
of the durations of recoveries, for every state. Its cases are the table and its mirror image
(`recovery_steep`, `recovery_accel`, `recovery_above` and their mirrors).

## Binary64 inputs and profile

All seven inputs are binary64 numbers. The state `(v0, a0)` is any finite pair, with no cap. The positive limits
`v_max`, `a_max` and `j_max` lie in `[L_LO, 1e9)` with `L_LO = 1e-6` (as its binary64 value; the upper end is
excluded). The negative limits `v_min` and `a_min` have a size in the same range.

**Errors**, decided exactly on the binary64 values, in this order:

- `ErrorInvalidInput`: a number that is not finite, or a limit outside its range.
- `ErrorVelocityRange`: valid inputs whose velocity range is not wide, `2j (v_max − v_min) < max(a_max, |a_min|)²`.
  The refusal does not depend on the state. It is an error of its own because the limits are valid ones: what is
  missing is a proved profile.
- `ErrorTrajectoryDuration`: valid inputs with a wide range whose least recovery takes more than `7e3 s`. An input
  with `T_r = 7e3` exactly is accepted.

`recover(v0, a0, v_min, v_max, a_min, a_max, j_max)` returns two durations and a flag. The acceleration changes at
full jerk for `d1`, falling unless the flag says rising, and is held for `d2`. A state within the limits gets two
zeros and the flag for falling. The profile is the two-phase table above with each ideal phase rounded to
binary64.

The text program reads whitespace-separated rows, skipping blank and comment (`#`) lines, and writes one row per
case with round-trippable binary64 fields:

    id recovery v0 a0 v_min v_max a_min a_max j_max
    id ok d1 d2 k v_end a_end
    id ErrorInvalidInput 0 0 0 0 0
    id ErrorVelocityRange 0 0 0 0 0
    id ErrorTrajectoryDuration 0 0 0 0 0

`k` is the jerk of the first phase: `−j_max` falling, `+j_max` rising. The last two fields are diagnostics: the
replay of both phases with the binary64 operations `next_a = a + u*d`, `next_v = v + (a + next_a)*(d*0.5)`. The
guarantees use exact real propagation of `d1`, `d2` and the flag.

## Binary64 guarantees

**Safe.** `recover` is `#[total]`: it takes any seven binary64 words, terminates without panicking, and returns
the stated error or a profile. Every decision (which error, falls or rises, which shape, longer than `7e3 s`) is
an exact comparison of rationals; there is no tolerance and no runtime acceptance test.

For a returned profile, in the orientation of its flag (for a rising one, read the following for the mirror
image), write `a₁ = a0 − j d1`, `v₁ = v0 + (a0 + a₁) d1 / 2`, `v₂ = v₁ + a₁ d2` for the exact end of the ramp and
of the hold, `T = d1 + d2`, and

    gap(x) = 2⁻⁵² x + 2⁻¹⁰⁷⁴                          what rounding a duration down to x can have taken from it
    slip   = j gap(d1)                                 2⁻⁵² of the change j d1 that the ramp makes
    tol    = (|a₁| + slip) (2 gap(d1) + gap(d2)) + slip d2

Then:

- `d1, d2 ≥ 0` are finite and `T ≤ 7e3`.
- A state within the limits is not moved: both words are 0 and the flag says falling. Neither word ever has a sign, so no
  phase is `−0.0`. (Until 2026-12-24 the contract said `T = 0` only, which `−0.0` and the other flag also met.)
- The jerk is `±j_max` or zero, exactly (condition 1).
- Conditions 2 and 3 hold at the end of the ramp exactly: `min(a_min, a0 + j d1) ≤ a₁ ≤ max(a_max, a0 − j d1)`, and
  `v₁` is within the bounds of condition 3. On the ramp the acceleration is monotone, and on the hold it is `a₁`.
- The end is within the limits up to two allowances (condition 4):
  `a_min ≤ a₁ ≤ a_max + slip`, `v_min − tol ≤ v₂ ≤ v_max + tol`, and
  `v_min − tol ≤ v₂ + a₁|a₁|/(2j) ≤ v_max + tol`.

Every allowance is a multiple of what rounding can have taken from the two phases of the returned profile itself.
`slip` is relative to the change of acceleration that the ramp really makes, and `tol` to the acceleration that the
profile really ends with: the two roundings at an acceleration of at most `|a₁| + slip`, and the slip over the
hold. Nothing is relative to a limit or to the largest number of the input, so a small excess gets a small
allowance however large the other limits are. Both phases are rounded down, so the ramp never passes below `a_min`
and the acceleration ends on the side it came from.

**Pinned.** There are real `r*, h* ≥ 0` that are an exact fastest recovery: the ramp for `r*` and the hold for `h*`
keep conditions 2 and 3 at the end of the ramp, end within the limits with no allowance, and `r* + h*` is at most
the duration of every recovery. The returned phases are these, each rounded down on its own:

    d1 ≤ r* ≤ d1 + gap(d1),      d2 ≤ h* ≤ d2 + gap(d2).

So time cannot be moved between the ramp and the hold. The clause on the end state does not say that by itself:
where a ramp ends through zero on `v_max`, holding its last `δ` seconds instead moves the end velocity by `j δ²/2`
only, which stays inside `tol` for `δ` far above one rounding. The profile of the table above is such a recovery;
it is the only one of the ramp-and-hold form, which the checker uses and the contract does not state.

Why the allowances are these: the first contract of this program had them relative to
`max(|a0|, a_max, |a_min|)`, and bounded only the total duration. A review found valid inputs with one large limit
and a small excess for which a program that never ramps, never moves, stops the ramp early or ramps the wrong way
met it. Those answers are kept as tests (`FAULTS` in `tests/test_recovery_checker.py`): each is refused by the
clause on the end state alone and by *Pinned* alone.

**Fastest.** There is a real `T_r` that is the least duration of a recovery (conditions 1 to 4 over the reals,
with no allowance), `T_r ≤ 7e3`, and

    |T − T_r| ≤ ε_r T_r + η_r,     ε_r = 2⁻⁵²,  η_r = 2·2⁻¹⁰⁷⁴.

These are the constants `ε_r, η_r` of guarantee 2 of limits-and-durations.md for a fresh recovery of one axis.
`ErrorTrajectoryDuration` is returned exactly when that least duration is above `7e3`.

**One result per input.** The clause `exact` says that the result is `answered` of the seven words, a function that the
crate's specs define: the phases, the flag and every refusal. So
[equal input bits give equal result bits](determinism-and-running-time.md#deterministic). The clauses above left one
thing open, the flag of a profile without a ramp: a program that answers "rising" for an axis at rest within symmetric
limits is proved to meet them ([`flipped`](../tests/attacks/recovery/src/attack.rt)). The clause adds no promise about
the motion, and nothing is promised about bits across versions.

**Steps.** The search for a phase tries at most 93 words, whatever the input. That is a clause of `search`, which
counts its probes and returns the count; `recover` runs at most two searches (read from the code) and drops the counts. Both were
added on 2026-12-24. The work for one word, the loops over the limbs of the exact numbers, has no proved bound.

### Real recoveries in AnTT

[`Recovers`](../rattle/recovery/specs/Motion.antt) states conditions 1 to 4 for a pair of functions: the
acceleration `f` and the velocity `v`, with `f(0) = a0` and `v(0) = v0`. Velocities are compared after
multiplying by `2j`, so no clause divides. On every subinterval `[x, y]` of `[0, T]` the jerk limit holds between
the ends, and `v` is the integral of `f` by affine comparison: for all real `w, m, b`, if `w f(s) ≤ m s + b`
throughout `[x, y]` then `w (v(y) − v(x)) ≤ (y − x)(m (x + y)/2 + b)`.

Every recovery of Lean's [`Recovers`](../lean/Trajectories/Recovery.lean) gives one of these by taking
`v(t) = v0 + ∫₀ᵗ a`: the acceleration is Lipschitz, so the integral exists, and integrating the pointwise
inequality gives the comparison, for negative weights too. So the lower bound proved in AnTT holds for every
Lean recovery. The profile that AnTT constructs is continuous and piecewise linear with a quadratic primitive on
each phase, which is a recovery in the integral model as well. So `T_r` here is `recoveryTime` there.

## Checked by tests

[`tests/check_recovery.py`](../tests/check_recovery.py) makes the cases and checks every answer of the built
program with exact fractions and exact signs of `p + q√x`: which of the three errors is returned, and for a
profile the clauses of *Safe* on the motion of the returned numbers (with the allowances above and no closed
form), *Pinned* for each phase against the table above computed from this spec, and the bound of *Fastest*. It
fails on an empty file of cases, a repeated id, and a missing or extra answer.
The cases are the worked cases of limits-and-durations.md, states on the limits and one binary64 step outside, every
shape and both orientations with their edges, asymmetric limits, recoveries of exactly `7e3 s` and one step more,
the smallest and largest limits, narrow velocity ranges, invalid rows, and random limits over the whole range with
states inside, near an edge of a shape, and far outside.

On the 20,080 generated cases the built program has no wrong answer: 9,709 recoveries (4,827 falling, 4,882
rising), 2,289 states within the limits, 1,032 invalid rows, 2,534 narrow velocity ranges and 4,516 recoveries
longer than `7e3 s`. On 200,080 cases of another seed (`cases 200000 7`) it has none either.

[`tests/test_recovery_checker.py`](../tests/test_recovery_checker.py) checks the checker: it accepts the right
answers and refuses the answers of wrong programs. Those are the seven of the review (ramps the wrong way, holds
an acceleration that had to fall, never ramps with asymmetric and with symmetric limits, never moves with either
flag, stops the ramp at zero), each of which is shown to meet the first contract and to fail the clause on the end
state and *Pinned* separately; time moved from the ramp to the hold, from one binary64 step up to a tenth of a
second; a phase two steps short or one step long; and one that stops early, holds too long, takes a slower
recovery, swaps the sign, refuses a valid input, or accepts a recovery of `1e300 s`. One test reads the
allowances in `specs/Checks.antt` and fails if they are no longer the ones the checker has.

### Comparison with Ruckig

Ruckig has no call that returns a recovery alone. The `recovery` kind of
[`oracle/ruckig/harness.cpp`](../oracle/ruckig/harness.cpp) gives it the state as the current state of a one-axis
move in position control, with minimum and maximum limits, to a target at rest; it uses the public interface only
(`calculate`, `get_duration`, `at_time`). `tests/check_recovery.py ruckig` writes the rows and `against` compares.

The harness samples the returned trajectory and reports the time from which the velocity, the acceleration and the
settled speed stay within the limits: the last sample outside, then bisection. A state outside by less than `1e-9`
of a range counts as inside. The samples are 20,000 equal steps over the trajectory, steps that grow by 0.1 % from
`1 ns`, and 20,000 equal steps over `[0, 2 T_r]`. So near `T_r` the samples are `T_r/10⁴` apart, and at any time
`t` at most `t/10³`; a stretch outside the limits that is shorter than both is not seen. Until that time, at
20,000 equal steps and at the samples above, it reports how far the trajectory passes bound 2 and bound 3, how far
it starts from `(v0, a0)`, and by how much the acceleration changes between neighbouring samples beyond what the
jerk limit allows (condition 1 at the samples).

The comparison takes the 3,814 generated cases with limits in `[1e-2, 1e3]` and `T_r` between `1 ms` and `100 s`,
each with a target `1000 s` of travel ahead at the velocity limit and one behind: 7,628 runs.

| What is outside | Runs | Within the limits from `T_r` | Outside by less than the sampling tolerance | Error `−110` |
|---|---:|---:|---:|---:|
| the acceleration | 5,480 | 5,100 | 88 | 292 |
| the velocity, not the acceleration | 1,722 | 1,613 | 44 | 65 |
| only the settled speed | 426 | 128 | 280 | 18 |

"From `T_r`" is within `1e-6 max(T_r, 1 s)`. In the next column the state is so little outside that the sampling
takes it as inside sooner; each of those runs is no earlier than the least recovery time for the limits moved out
by the tolerance. So wherever Ruckig returned a trajectory, the trajectory is back within the limits at `T_r`, for
either target, and at the samples it keeps the jerk limit and bounds 2 and 3 (each within `1e-9` of the largest
acceleration, or velocity, of the case): it starts with a fastest recovery in the sense of this spec. No run is
within the limits before `T_r` and none after.

`against` fails if a run or a case is missing or repeated, if a row has a field that is not a finite nonnegative
number or times out of order, if this program has no profile for a compared case, if Ruckig returns an error for
more than a tenth of the runs, or if a trajectory that keeps conditions 1 to 3 at the samples is within the limits
before the least recovery time of the widened limits: the last would contradict the proved least duration. A
trajectory that is within the limits later is reported and does not fail: nothing here says that Ruckig's
trajectories begin with a fastest recovery.

Known differences:

- 375 runs (4.9 %) returned Ruckig's error `−110` and no trajectory. This program returns a recovery for each of
  those states. Why Ruckig refuses them was not examined.
- Narrow velocity ranges, which this program refuses with `ErrorVelocityRange`, and recoveries longer than `100 s`
  or shorter than `1 ms` were not compared.
- What Ruckig does after `T_r` (the end state it picks and the rest of the motion) is not part of this spec.

## Not in this spec

- The motion after the recovery, the choice among end states of a fastest recovery, a kept rest and `t_min`
  (limits-and-durations.md, section 2). The library uses this crate for starts outside the limits, and
  [start-outside.md](start-outside.md) says what it does after the recovery.
- Velocity ranges that are not wide.
- Infinite `j_max`, and velocity control (where only the acceleration can be outside): the program takes finite
  limits of position control with a jerk limit.
