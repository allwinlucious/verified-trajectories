# Spec: position control of one axis, rest to rest, under velocity and acceleration limits

Like [velocity-1dof.md](velocity-1dof.md), this file is the only input for writing an implementation. It says
what any correct answer must satisfy, not how to compute it.

## The problem

One axis must move a distance `D ≥ 0`, starting and ending at rest. Its velocity must stay within
`[−v_max, v_max]` and its acceleration within `[−a_max, a_max]`, with `v_max > 0` and `a_max > 0`.

A motion is its velocity `v(t)` on `[0, T]`, with `v(0) = v(T) = 0`. The acceleration limit is stated without
derivatives, as `|v(s) − v(r)| ≤ a_max · |s − r|`, which for a velocity is the same thing. The distance
covered is `∫₀ᵀ v`.

This first version is symmetric (the same limit for speeding up and braking) and rest to rest. Later versions
add a start and target velocity, and separate braking limits.

## The fastest motion

With `τ = v_max / a_max`, the time to reach `v_max`:

- If `D ≤ v_max² / a_max`, the axis never reaches `v_max`. The fastest motion is a **triangle**: full
  acceleration for `√(D / a_max)`, then full braking for as long. `T* = 2 √(D / a_max)`.
- Otherwise it is a **trapezoid**: full acceleration for `τ`, cruise at `v_max`, full braking for `τ`.
  `T* = D / v_max + v_max / a_max`.

Both are the profile `v(t) = min(v_max, a_max · t, a_max · (T* − t))`.

## Guarantees

`fastest(D, v_max, a_max) -> Profile`, for `D ≥ 0`, `v_max > 0`, `a_max > 0`:

1. **Within limits:** the profile's velocity stays in `[0, v_max]`, and its acceleration in `[−a_max, a_max]`.
2. **Rest to rest:** it starts and ends at velocity 0.
3. **Covers the distance:** it covers exactly `D` over the reals, and within `P_TOL` in `f64`.
4. **Time-optimal:** no motion within the limits covers `D` in less than `T*`.

Items 1 to 4 over the reals are proved in Lean: [`Trajectories.Position1D.fastest_isLeast`](../lean/Trajectories/Position1D.lean).
The Rattle contract bounds the returned binary64 time against the same real optimum in item 7 below.

**Which distances move.** `fastest` covers every `D`, also a subnormal one, to within a share of `D` itself (item 4 below). Until
2026-12-25 it answered `0 < D < 2⁻⁷⁴` (`5.3e-23`) with a profile of the right duration that did not move. For a requested duration
the contract compares the distance of the returned fields only to within `P_TOL(D)`, because an acceleration can be too small for
binary64; there the program moves too unless that acceleration rounds to 0, and item 8 says how.

| Constant | Value | Why |
|---|---|---|
| `P_TOL(D)` | `12·2⁻⁵³·D` for `D ≥ 2⁻⁷⁴`, and `2⁻⁷⁴` below | Relative distance tolerance of a requested duration; replaces fixed `1e-8`, which is below one ulp near `7e12`. Below `2⁻⁷⁴` the acceleration that a long duration needs can round to 0, so there the whole of `D` may be missed. The tolerance had a floor for every `D`, `1e-8` and then `2⁻⁶⁴`, until 2026-12-24, and a program that never moved for a `D` below the floor kept this clause ([the wrong program](../tests/attacks/position/src/lib.rt)). From `2⁻⁷⁴` on it is at least the feasibility margin (`8u`) and leaves room for the profile reaching the accepted point |
| fastest distance error | `10·2⁻⁵³·D` | What `fastest` keeps for every `D`, without a floor |
| peak allowance | `1 + 8·2⁻⁵³` | Relative velocity-peak allowance; replaces `1 + 1e-12`, and `1 + 10·2⁻⁵³` until 2026-12-25 |
| feasibility margin | `1 + 8·2⁻⁵³` (`1 + 2⁻⁵⁰`) | Room for a padded floating-point capacity test: `None` must hold whenever `D > (1 + 8u) C` |

## The profile

`fastest(D, v_max, a_max) -> Profile` and
`with_duration(t_f, D, v_max, a_max) -> Option<Profile>` return this binary64 record:

```
Profile { t: f64, r: f64, k: f64 }
phase durations (over the reals): r, t - 2r, r
phase accelerations:              k,      0, -k
```

The motion starts at `x = v = 0`. In a phase of acceleration `u`, at elapsed time `s`, its
velocity and position are `v_i + u s` and `x_i + v_i s + u s²/2`, with the next phase starting
at those end values. Zero-length phases are skipped. The peak velocity is `k r`, the end
velocity is exactly zero and the distance is `k r (t - r)`. The middle duration is derived
from the fields over the reals, so rounding a separate cruise field cannot change `t`.

## Two ends instead of a distance

An S-curve of the velocity ([jerk-velocity-1dof.md](jerk-velocity-1dof.md)) is this motion one derivative higher: the change of
the velocity is the distance, the acceleration limit is `v_max` and the jerk limit is `a_max`. There the two velocities are given,
and rounding their difference first would leave the capacity at `7e3 s` undecided. So `fastest(from, to, v_max, a_max)` takes both
ends, and `D = |to − from|` over the reals; from rest to rest the ends are `0` and `D`. The difference is rounded once for
the duration, a relative error of `2⁻⁵³` that the bounds below include, while the capacity is compared with the exact one.
`k` is the size of the acceleration; the caller gives it the sign of `to − from`.

`between(from, to, v_max, a_max)` is `fastest` with the inputs checked: an end that is not finite and a limit outside its range
are `ErrorInvalidInput`. Its clause `answer` states guarantees 1 to 7 for the fastest motion and that a refusal for the duration
means `T* > 7e3 s`; `exact` gives the answer as a function of the inputs.

## Inputs

The functions require finite f64 inputs in these ranges. Range endpoints are the
binary64 encodings of the literals.

| Input | Range |
|---|---|
| `D` | finite and `D ≥ 0`, including subnormals; no separate upper cap |
| `from`, `to` | any finite values, including subnormals |
| `v_max, a_max` | `L_LO ≤ limit < L_HI`, with `L_LO = 1e-6` and `L_HI = 1e9` (upper endpoint exclusive) |
| `t_f` (with_duration only) | `T_LO ≤ t_f ≤ T_HI`, with `T_LO = 1e-9` and `T_HI = 7e3` |

`L_LO` is kept because the proof needs the limits bounded away from zero: `Profiles.limit_lo`
bounds `v/a`, the square-root and quotient bounds stay finite, and `T_LO` is the duration proof's
positive lower bound (`Arithmetic.duration`). The old upper caps `D ≤ 2e3` and `1e13` are replaced.
A successful motion has `D ≤ v_max T* < 1e9 · 7e3 = 7e12`; if the least duration exceeds `T_HI`,
the call is rejected for its duration rather than for its displacement.

**Errors.** Non-finite inputs, `D < 0`, a limit outside `[L_LO, 1e9)`, or a requested `t_f < T_LO`
are `ErrorInvalidInput`. A valid input whose least trajectory duration exceeds `7e3 s`, or a
requested `t_f > 7e3 s`, is `ErrorTrajectoryDuration`. This holds for `with_duration` as well: the
error takes precedence over `None`, so that "too long for any accepted duration" is never reported
as "no profile of this duration". A valid `with_duration` request in `[T_LO, T_HI]` whose least
duration is within `7e3 s`, but for which no profile of exactly that duration exists, returns `None`.

**Range and bound status.** The [`position` crate](../rattle/position/NOTES.md) implements and proves this spec: the
accepted range, both errors, and guarantees 1 to 7 with the bounds above. It decides `D ≤ C` exactly, so
`with_duration` returns `Some` exactly when `D ≤ C`.

**One answer.** Items 1 to 7 do not say which ramp a motion of a requested duration has. So a version that starts at the full
acceleration for half of the ramp met all of them (`D = v_max = a_max = 1`, `t_f = 2.5`: `r = 0.5`, `k = 1` instead of `r = 1`, `k = 2/3`),
and so did one that does not move for a `D` below `2⁻⁷⁴` and a requested duration, where the program does unless the acceleration rounds to 0
([the wrong programs](../tests/attacks/position/src/lib.rt)). Since 2026-12-25 a clause `exact` on `fits`, `fastest`, `with_duration` and
`run_case` gives the result as a function of the inputs, word for word: item 8. No program changed.

**What the entry point states.** A caller of `run_case` (the binary) sees only `run_case`'s own contract, so all of the guarantees are stated there, in three clauses. `Checked` gives the
ranges, both errors and items 1 to 4, of item 4 only `P_TOL(D)`, for the fastest motion too: so it alone would allow one that does not move
for a `D` below `2⁻⁷⁴`. `exact` refuses that. `Least` gives the rest: for the fastest motion (`t_f = 0`), item 7 with item 6's
least time and `t = 0` when `D = 0`; for a requested duration, item 5's margin and item 6's capacity rule; and for a
refusal of the fastest motion for its duration, that the least time over the reals is above `7e3 s`. `exact` gives item 8. Until 2026-12-24
`run_case` stated `Checked` alone, which any profile of the right shape satisfied, however slow: for `D = 1`,
`v_max = a_max = 1` the profile `t = 7000, r = 1, k = 1/6999` passed. `fastest` proved the least time all along; its
caller did not repeat it.

The [`motion`](../rattle/motion/) library calls `between`, whose clause `answer` (`Between`, `Found`) states items 1 to 4 and 6 to 7 of the fastest
motion with all of item 4, and when it is refused.

## What the functions guarantee

The safety proof, proved first. Comparisons of polynomials and tolerances below are over the reals,
using the exact values denoted by the binary64 inputs and fields. Decimal tolerances are exact.

1. **Safe:** both functions are `#[total]`, terminate without panicking and return finite fields.
2. **Within limits:** `0 ≤ k ≤ a_max` exactly, and `k r ≤ (1 + 8·2⁻⁵³) v_max`. The peak product
   can round above the limit when a ramp time is rounded at full acceleration. This relative
   allowance applies only to velocity, and the peak bounds the entire profile.
3. **Sensible duration:** `0 ≤ t ≤ T_HI` and `0 ≤ 2r ≤ t`. On `Some`, `t = t_f` exactly.
   When `D = 0`, `r = k = 0`, and `fastest` also has `t = 0`.
4. **Reaches the target:** `|k r (t - r) - D| < P_TOL(D)`, where `P_TOL(D)` is `12·2⁻⁵³·D` for `D ≥ 2⁻⁷⁴` and
   `2⁻⁷⁴` below. For `fastest`, `|k r (t - r) - D| ≤ 10·2⁻⁵³·D` for every `D`, and `k = a_max` when `D > 0`. That it ends at
   velocity 0 is built into the profile, which brakes for as long as it speeds up: `k r - k r = 0` in the contract holds
   for any `k` and `r`, and says nothing about the numbers returned.
   Both endpoint velocities are zero exactly.
5. **Feasibility:** for `with_duration`, put `R = min(t_f/2, v_max/a_max)` and
   `C = a_max R (t_f - R)`. It returns `Some` whenever `D ≤ C`, and `None` whenever
   `D > (1 + 8·2⁻⁵³) C`. Either result is allowed in between, and every `Some` satisfies
   items 1–4. An implementation may pad a floating-point capacity test by less than the margin `8u`;
   an accepted `D` can exceed `C` by at most the margin, so the profile ending at it misses `D` by at
   most the margin times `D`, below `12u·D` (which also leaves room for rounding). This
   replaces the old inconsistent `4u·D`/`16u` pair; `docs/wide-limit-bounds.md` records how the
   bounds were derived.

The optimality proof is in AnTT in [the position crate](../rattle/position/NOTES.md).

6. **Real optimality and feasibility:** `Motion.fastest_isLeast` proves that the `T*`
   above is attained and least among all real motions, and that every longer duration
   admits a motion. These are Lean's `Position1D.fastest_isLeast` and
   `Position1D.exists_moves_iff`. For the requested time, `Motion.exists_moves_iff`
   also proves `t_f ≥ T*` iff `D ≤ C`. The `real_feasibility` clause of `with_duration`
   uses the same exact capacity as item 5.
7. **Float optimality:** `fastest` satisfies `|t - T*| ≤ 8·2⁻⁵² T* + η`, where
   `η = 2⁻¹⁰⁷⁴` accounts for absolute error under underflow. `with_duration` uses the
   exact requested time and the feasibility rule above. `Optimal` in the `found` clause of
   `fastest` pairs `Motion.IsLeast` and `Accurate` for one and the same real time.

8. **The gentlest of its kind, and one answer:** for a requested duration and `D > 0`, `r` is the longest ramp,
   `min(t_f/2, v_max/a_max)`, and `k = min(D / (r (t_f - r)), a_max)`, each operation rounded to nearest in binary64. A longer ramp needs a
   smaller acceleration for the same distance, so this is the least one up to rounding. All other results are fixed in the same way
   (`answered` in [`specs/Lib.antt`](../rattle/position/specs/Lib.antt)).

### Real motions in AnTT

[`Motion.Moves`](../rattle/position/specs/Motion.antt) uses position `x` and velocity `u`
on the Dedekind reals. It imposes Lean's endpoint, speed and Lipschitz conditions,
and `x(T) − x(0) = D`. To express the integral using interval inequalities, for
each `0 ≤ r ≤ s ≤ T` put `h = s − r` and `Δx = x(s) − x(r)`. It requires

- `Δx ≤ v_max h`,
- `|Δx − u(r) h| ≤ a_max h²/2`,
- `Δx ≤ u(s) h + a_max h²/2`.

Every Lean motion gives such an `x` by integrating its velocity. Integrate the
speed bound and the Lipschitz bounds from each endpoint to get the three
inequalities. Conversely, summing the second inequality over `n` equal pieces
of an interval of length `L` bounds the difference from the left Riemann sum
by `a_max L²/(2n)`. This tends to zero, and `u` is continuous. Thus the
displacement agrees with the integral. This correspondence is a mathematical
explanation of the two models. The AnTT proof works directly with the
inequalities and constructs both functions for its witnesses.

For a feasible prescribed duration with `D > 0`, Lean uses `k = a_max` and the
smaller root of `v² − a_max t_f v + a_max D = 0` as cruise velocity. AnTT
constructs another witness by waiting at rest for `t_f − T*` before the fastest motion.

## The program, for tests

The binary `position` reads whitespace-separated lines, skips blank lines and lines whose first
nonwhitespace character is `#`, and writes one result with the same ID per case. A line of another kind, with a column missing
or too many, or with a number that cannot be read stops the program with an error: a skipped case would go unnoticed.

```
in:   id position D v_max a_max 0 t_f
      id jerk v0 vf a_max j_max 0
out:  id ok t r k x_end v_end
      id none 0 0 0 0 0
      id ErrorInvalidInput 0 0 0 0 0
      id ErrorTrajectoryDuration 0 0 0 0 0
```

`t_f = 0` dispatches to `fastest`. Any other accepted `t_f` dispatches to `with_duration`.
A row `jerk` is a change of the velocity from `v0` to `vf`
([jerk-velocity-1dof.md](jerk-velocity-1dof.md)): `between(v0, vf, a_max, j_max)`, with the sign of `vf - v0` given to `k`, and
`v0 + (k*r)*(t-r)` for `x_end`.
Only `with_duration` can return `none`. The input numbers are any binary64 values, `inf` and
`nan` included, so that the rejections can be tested. For `ok`, compute
`x_end = (k*r)*(t-r)` in f64 with one round-to-nearest, ties-to-even per operation
and no fused operations, and report `v_end = 0`. Write numbers with shortest round-trip
or 17 significant digits. I/O and parsing are outside the verified functions.

## Checked by tests

The tests compare `T*` with Ruckig's duration, through its public API: position interface, one DoF,
`max_jerk` at its default (infinity), current and target velocity and acceleration 0.
The Ruckig harness parses the same case lines and reports its fastest result.
`tests/check.py position CASES RESULTS --strict` checks the binary's rows, recomputes
the end values, and checks the real limits, duration, distance, feasibility and optimum
with rational arithmetic. `tests/cases.py position --profiles` includes the
range corners, adjacent floats at regime and feasibility boundaries, subnormal distances and every
kind of rejected input.
