# Spec: rest-to-rest position control under velocity, acceleration and jerk limits

The axis moves a distance `D ≥ 0`, starting and ending at rest with zero acceleration, under `|v| ≤ v_max`,
`|a| ≤ a_max` and `|jerk| ≤ j_max`. This is the central one-axis problem, with symmetric limits.

A motion is its acceleration `a(t)` on `[0, T]`: `a(0) = a(T) = 0`, `|a| ≤ a_max`, `|a(s) − a(r)| ≤ j_max |s − r|`,
velocity `v(t) = ∫₀ᵗ a` with `|v| ≤ v_max` and `v(T) = 0`, and `∫₀ᵀ v = D`.

## The fastest motion

Let `t_r(w)` be the fastest time to change velocity by `w` under the acceleration and jerk limits: the S-curve
time of [jerk-velocity-1dof.md](jerk-velocity-1dof.md), `2√(w/j)` or `w/a + a/j`. The fastest motion:
1. Rises on that S-curve to a peak velocity `vp`.
2. Cruises at `vp`.
3. Falls on the mirror S-curve.

The rise and the fall together cover `vp · t_r(vp)`. So:

- if `v_max · t_r(v_max) ≤ D`: `vp = v_max` and `T* = t_r(v_max) + D / v_max`;
- otherwise there is no cruise, `vp` solves `vp · t_r(vp) = D` (`vp = (D √j / 2)^{2/3}` if that is at most `a²/j`, else
  `vp = (−a²/j + √(a⁴/j² + 4 a D)) / 2`), and `T* = 2 t_r(vp)`.

These are the 7-phase S-curve and its shorter forms (no constant acceleration, no cruise, or neither).

## Guarantees

1. **Within limits:** velocity, acceleration and jerk stay within their limits.
2. **Rest to rest:** velocity and acceleration are 0 at both ends.
3. **Covers `D`:** within `8·2⁻⁵³·D` in `f64`, relative to `D` for every move, however short.
4. **Time-optimal:** no motion within the limits takes less than `T*`.

**Item 3 in the program's contract.** It compares the distance over the reals, not in `f64`. The clause `answer` has a floor of
`1e-8`, which is the whole bound for every `D` below about `1.1e7`, so alone it would admit a profile that does not move for `D < 1e-8`. The clause
`arrives` has no floor and refuses that (item 5 of [what `fastest` guarantees](#what-fastest-guarantees)).

## Proof (Lean, [`Trajectories.PositionJerk1D`](../lean/Trajectories/PositionJerk1D.lean), ROADMAP: 7-phase jerk-limited)

Let `M = max v` on `[0, T]`.

- **The S-curve envelope.** For every `t`, `v(t) ≤ S_M(t)`, the velocity of the fastest S-curve to `M` (`S_M(t) = M`
  after `t_r(M)`). Proof: let `α = a(t)`. If `α ≥ j (t_r − t)`, the jerk limit keeps `a ≥ α − j (s − t)`, so
  `v` rises by at least `α² / 2j` within `α / j`. Since `v` never passes `M`, `M − v(t) ≥ α²/2j ≥ j (t_r − t)²/2`, which is at
  least the S-curve's own remaining rise. Otherwise `a(s) ≤ min(a_max, j s, α + j (t − s)) ≤ min(a_max, j s, j (t_r − s))`
  for `s ≤ t`, which is the S-curve's acceleration, so `v(t) ≤ S_M(t)`. By symmetry, `v(t) ≤ S_M(T − t)`.
- **Consequences.** `v` reaches `M`, so `T ≥ 2 t_r(M)`. Integrating the envelope gives `D ≤ M (T − t_r(M))`.
- **Minimizing over `M ≤ v_max`.** `T ≥ max(2 t_r(M), t_r(M) + D/M)`, and that is at least `T*`, because
  `t_r(M)/M` is nonincreasing.

## The profile

`fastest(D, v_max, a_max, j_max) -> Profile` returns this binary64 record:

```
Profile { r: f64, h: f64, c: f64, k: f64 }
phase durations: r, h,  r, c,  r, h, r
phase jerks:     k, 0, -k, 0, -k, 0, k
```

The start is `x = v = a = 0`. In a phase of jerk `u), at elapsed time `s`,
`a = a_i + u s`, `v = v_i + a_i s + u s²/2` and
`x = x_i + v_i s + a_i s²/2 + u s³/6`. Carry the exact end values to the next
phase and skip zero-length phases. The real total time is `T = 4r + 2h + c`.
The peak absolute acceleration is `A = k r`, the rise time is `R = 2r + h`,
the peak velocity is `W = A (r + h)`, and `x_end = W (R + c)`. The mirror
phases give `v_end = a_end = 0` exactly.

The API exposes `fastest`. The current Lean module proves attainment at `T*`
and its lower bound without a theorem characterizing all feasible durations.

## Inputs

`fastest` requires finite f64 inputs in these ranges. Range endpoints are
the binary64 encodings of the literals.

| Input | Range |
|---|---|
| `D` | finite and `D ≥ 0`, including subnormals; no separate upper cap |
| `v_max, a_max, j_max` | `L_LO ≤ limit < L_HI`, with `L_LO = 1e-6` and `L_HI = 1e9` (upper endpoint exclusive) |
| output duration | at most `T_HI = 7e3` seconds |

`L_LO` is kept because the proof needs strictly positive limits bounded away from zero: it keeps
the closed-form regime quotients, discriminants, cube-root and square-root bounds (`limit_lo` and
the `Validation`/`Candidate` arithmetic estimates) finite and their reciprocals controlled. The old
caps `D ≤ 2e3` and `1e6` are replaced. A successful move has `D ≤ v_max T* < 1e9 · 7e3 = 7e12`.
The least duration is now required to be at most `7e3 s`; if it is larger, the call is rejected for
its duration.

**Errors.** Non-finite values, `D < 0`, or a limit outside `[L_LO, 1e9)` are `ErrorInvalidInput`.
A valid input whose least trajectory duration exceeds `7e3 s` is `ErrorTrajectoryDuration`.

**Range and bound status.** The `position_jerk` binary implements this range, these errors and the bounds below,
and its proofs cover them down to IEEE 754 rounding. The duration error is exact in both directions: an answer comes
with a proof that `T* ≤ 7e3 s`, a refusal with a proof that `T* > 7e3 s`. Where the float duration of the closed form
exceeds `6999 s`, the question is decided in exact arithmetic, and times that rounding carries past `7e3 s` are cut
back to it. Invalid input is refused exactly when an input is outside the range.

## What `fastest` guarantees

The safety proof, proved first. Comparisons of polynomials and tolerances below are over the reals
using the exact values denoted by the binary64 inputs and fields. Decimal tolerances are exact.

1. **Safe:** `#[total]`, terminates without panicking and returns finite fields.
2. **Within limits:** `0 ≤ k ≤ j_max` exactly, `A ≤ (1 + 5·2⁻⁵³) a_max` and
   `0 ≤ W ≤ (1 + 5·2⁻⁵³) v_max`. Rounding ramp and hold times can push the
   corresponding peak products above the limits. The peaks bound every phase, with
   velocity nonnegative throughout.
3. **Sensible duration:** `r, h, c ≥ 0` and `T ≤ T_HI`. For `D = 0` all four fields are zero.
4. **Reaches the target:** `|W(R + c) - D| < max(1e-8, 8·2⁻⁵³·D)`, with exact zero initial and final
   velocity and acceleration.
5. **Every move moves:** `|W(R + c) - D| ≤ 8·2⁻⁵³·D` with no absolute part, and `k = j_max` when `D > 0`
   (`specs.Arrives`, the contract `arrives` of `fastest` and `run_case`). Reason: item 4 alone allows an end error of
   `1e-8`, which is more than the whole of a shorter move. A program that returned the right times with `k = 0` met
   items 1 to 4 and 6 and 7 for every `D < 9.9e-9` while the axis stood still
   ([`tests/attacks/position_jerk`](../tests/attacks/position_jerk/src/lib.rt)). Item 5 is stronger than item 4, which
   stays because callers use it.

The optimality proof, proved in AnTT as `specs.Optimal`, part of the contract `outcome` of `fastest`:

6. **Real optimality:** `PositionJerk1D.fastest_isLeast` (Lean) and `Motion.fastest_isLeast` with
   `Optimality.exists_isLeast` (AnTT) prove that `T*` is attained and is least among all real motions
   (`specs.Motion.IsLeast`). AnTT states `specs.Motion.Moves` over the constructive Dedekind reals `ℝ`
   with uniformly continuous acceleration `a` and velocity `v = antiderivative 𝟘 T a` and Riemann
   integral `∫`, avoiding a Lebesgue integral and classical choice. Every Lean `PositionJerk1D.Moves`
   motion is covered: the jerk bound `|a(s) − a(r)| ≤ j_max |s − r|` makes `a` Lipschitz (hence
   uniformly continuous), the acceleration bound `|a| ≤ a_max` makes `v` Lipschitz (hence uniformly
   continuous), and the Riemann and Lebesgue integrals agree on uniformly continuous functions.
7. **Float optimality:** `|T − T*| ≤ 8·2⁻⁵² T* + η`, where `η = 2⁻¹⁰⁷⁴` accounts for absolute error
   under underflow (`specs.Accurate`). `Candidate` proves that the rounded times `(r, h, c)` are an
   exact `Optimum` for the same distance `D` and nearby limits `(v', a', j')` within factors `σ`, `σ²`,
   `σ³` (`σ = 1 + 2⁻⁴⁹ = 1 + 8·2⁻⁵²`), and `Optimality.Moves-scale` scales admissible motions by `σ`
   in both directions to bound `|T − T*| ≤ (σ − 1) T*`.
8. **One result per input:** the result is a function of the arguments that the crate's specs define (`quickest`,
   `answered`; the clause `exact` of `fastest` and `run_case`), refusals included. Reason: items 1 to 7 are allowances, so
   two results could meet them all: the times can be traded where the duration is flat, and a move of 0 m could have
   a jerk of -0.0. The cube root is the binary64 number nearest to the real root, and there is one. So
   [equal input bits give equal result bits](determinism-and-running-time.md#deterministic). The item adds no promise
   about the motion, and nothing is promised about bits across versions. Added on 2026-12-24.

Over the reals, the optimal profile has `k = j_max` for `D > 0` (the contract states only `k ≤ j_max`), `r = min(a_max/j_max, sqrt(vp/j_max))`,
`h = max(0, vp/a_max - r)` and `c = max(0, D/v_max - t_r(v_max))`, where `vp` is the peak velocity of the section
"The fastest motion".

## The program, for tests

The binary `position_jerk` reads whitespace-separated lines, skips blank lines and lines whose first
nonwhitespace character is `#`, and writes one result with the same ID per case. A line of another kind, with a column missing
or too many, or with a number that cannot be read stops the program with an error: a skipped case would go unnoticed.

```
in:   id position D v_max a_max j_max 0
out:  id ok r h c k x_end v_end a_end
```

The last input column is reserved and must be zero. Compute `x_end = ((k*r)*(r+h))*((2*r+h)+c)`
in f64 with one round-to-nearest, ties-to-even per operation and no fused operations.
Report `v_end = a_end = 0`. A refused case is written as `id ErrorInvalidInput 0 0 0 0 0 0 0` or
`id ErrorTrajectoryDuration 0 0 0 0 0 0 0`. Write numbers with shortest round-trip or 17 significant digits.
I/O and parsing are outside the verified function.

## Checked by tests

[`tests/check.py`](../tests/check.py) with `position_jerk --oracle` compares `T*` with Ruckig's duration (position interface, one DoF, rest
to rest, `max_jerk` set). On 20,048 moves Ruckig is within **2.99 ulp** of `T*`, reaches `D` within `1e-8`, and keeps its
velocity within `v_max`.

`tests/check.py position_jerk CASES RESULTS` strictly checks the binary's rows, recomputes
the end values, and checks the real whole-profile limits, total duration, distance and optimum with
rational arithmetic. `tests/cases.py position_jerk --profiles` includes the bound corners, the floats
adjacent to both kinds of regime boundaries, and subnormal distances. The Ruckig comparison above was made on the
earlier range; [docs/ruckig-comparison.md](../docs/ruckig-comparison.md) has the one over this range.

[`tests/range_test.py`](../tests/range_test.py) (`position_jerk`) runs the binary at the edges of this range and across
it, including distances within a few ulps of the longest move on both sides, and judges every row, errors included,
with `tests/check.py`: 31,290 cases for each of three seeds, no failures, worst duration error
`1.27·2⁻⁵²·T*`.
