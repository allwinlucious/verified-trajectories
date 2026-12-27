# Spec: jerk-limited position control between moving states (1 DoF)

The axis starts at `(p0, v0, 0)` and ends at `(pf, vf, 0)`. Write `D = pf − p0`
and abbreviate the positive limits `v_max, a_max, j_max` as `V, A, J`. Assume
`|v0|, |vf| ≤ V`. A motion of duration `T ≥ 0` has continuous position `p`,
velocity `v` and acceleration `a` on `[0, T]`, with `v = v0 + ∫₀ᵗ a` and
`p = p0 + ∫₀ᵗ v`. It satisfies the endpoint states and, throughout the interval,
`|v(t)| ≤ V`, `|a(t)| ≤ A` and `|a(s) − a(t)| ≤ J |s − t|`. The integral
definition includes the zero-duration motion when the two states coincide.

## Who answers it

Since 2026-12-26 [`position_jerk_general`](position-jerk-general-1dof.md) answers this problem, as its case `a0 = af = 0`. Until then it had a solver of its
own, the crate `position_jerk_state`, whose last version is at commit
[39a607e7](https://github.com/allwinlucious/verified-trajectories/tree/39a607e7/rattle/position_jerk_state). The reason: the general solver is faster on
the same inputs, 3.7 µs a call against 7.8 (20,046 generated cases, end to end on one x86-64 machine), and a second solver is a second program,
contract and proof to keep. What changes, for the limits that the solver is given:

| | `position_jerk_state` | `position_jerk_general` |
|---|---|---|
| time | `T*` within `2⁻⁵² T* + 4·2⁻¹⁰⁷⁴` | `T*` within `2⁻⁵² T* + 2⁻¹⁰⁷⁴ / j_max` |
| `|a|` at most | `(1 + 2⁻⁵¹) a_max` | `a_max` |
| `|v|` at most | `(1 + 2⁻⁵¹) v_max` | `(1 + 2⁻⁴³) v_max` |
| final velocity off by at most | `2⁻⁴⁹ v_max`, plus underflow | `2⁻⁴³ v_max` |
| final position off by at most | `2⁻⁴⁹ v_max T`, plus underflow | `2⁻⁴³ v_max T`, plus underflow |
| refused as longer than `7000 s` | exactly if `T* > 7000 s`, or for some moves within `1.6e-12 s` below; next to a jump of `T*` a shorter answer may come instead | exactly if `T* > 7000 s`; next to a jump of `T*` a shorter answer may come instead |
| next to a jump of `T*` | may end where the direct ramp does | may end where [one of five motions](position-jerk-general-1dof.md#near-a-jump-of-t) does, the direct ramp among them |

The library's `plan` gives the solver the caller's limits, or raised ones: `v_max` for a start that is past it by at most a relative `10⁻¹²`, and all three by at most a
relative `2⁻⁴²` against a detour ([the rule](library-and-online-loop.md#a-start-that-misses-a-limit-by-its-rounding)). The bounds above then hold for the raised limits, so `|a| ≤ a_max` holds for the caller's own limit only
where nothing was raised.

`2⁻⁴³` of the speed limit times the duration is `1.1e-13` of it: 0.1 pm for a second at 1 m/s. The general solver also bounds its errors by the
speeds of the motion itself, not only by the limit.

This page keeps the mathematics of the problem, which Lean proves and other specs use, and the profile and bounds of the former binary.

## Velocity ramps and displacement envelopes

The fastest zero-boundary-acceleration ramp over a velocity difference `w ≥ 0`
is the S-curve of [jerk-velocity-1dof.md](jerk-velocity-1dof.md). Its time is

    r(w) = 2√(w/J)             if w ≤ A²/J
         = w/A + A/J           otherwise.

From velocity `u` to `z`, put `r = r(|z − u|)`. The acceleration at elapsed
time `s ∈ [0, r]` is `sign(z − u) min(A, Js, J(r − s))`. The velocity is
monotone and the acceleration time-symmetric, so the two velocities at `s`
and `r − s` sum to `u + z`. The displacement is `(u + z) r/2`.
Each side of a profile independently reaches `A` in magnitude if the velocity
change is at least `A²/J`; a constant-acceleration phase has positive length
only above that boundary.

For `m ∈ [max(v0, vf), V]` define the two-ramp time and displacement:

    R(m) = r(m − v0) + r(m − vf)
    B(m) = ((m + v0) r(m − v0) + (m + vf) r(m − vf))/2.

Let `T₀ = r(|vf − v0|)` and `D₀ = (v0 + vf) T₀/2`. No duration below `T₀`
is possible. At `T₀`, both displacement envelopes give `D₀` (a direct ramp).

For `T ≥ T₀`, the largest possible displacement `U(T; v0, vf)` is obtained by
ramping from `v0` to `m`, cruising at `m` for `T − R(m)`, and ramping to `vf`.
Take `m = V` if `T ≥ R(V)`; otherwise take the unique `m` with `R(m) = T`.
Thus `U = B(m) + m (T − R(m))`. The smallest possible displacement is
`L(T; v0, vf) = −U(T; −v0, −vf)`, obtained by a trough, with cruise at `−V`
when there is extra time after reaching it.

### Why the envelopes are exact

For an admissible motion let `M = max v`. At a time of maximum the acceleration
is zero (by the endpoint condition or the interior maximum condition).
The ramp lower bounds on either side give `R(M) ≤ T`. In addition, `v` cannot
exceed the S-curve from `v0` to `M`, extended by a constant at `M`, or its
time-reversed counterpart from `vf`. To see the first bound, let `r = r(M − v0)`
and consider `t ≤ r`. If `a(t) ≤ J(r − t)`, then on `[0,t]` the admissible
acceleration is bounded above by `min(A, Js, J(r − s))`, the ramp acceleration.
Otherwise the jerk bound forces a rise of at least `a(t)²/(2J)` over the next
`a(t)/J` seconds. That interval fits because `a(T) = 0`. The rise is at least
`J(r − t)²/2`, which bounds the ramp's remaining rise from above, so again the
motion is below the ramp. The second bound follows by reversing the velocity
in time. This is the shifted S-curve envelope from
[position-jerk-1dof.md](position-jerk-1dof.md).

The bounding ramps do not overlap because `R(M) ≤ T`. Integrating their
pointwise minimum gives

    F(M) = M T − ((M − v0) r(M − v0) + (M − vf) r(M − vf))/2.

Where differentiable, `F′(M) ≥ T − R(M) ≥ 0`, since `w r′(w) ≤ r(w)`.
Continuity extends this monotonicity to the endpoints. Hence `F(M) ≤ F(m)`
for the largest permitted `m`; the explicit profile attains `F(m) = U`.
Reflection gives the lower bound and its witness.

## Feasible durations and the fastest motion

For any `T ≥ T₀`, **exactly** the displacements in `[L(T), U(T)]` are feasible.
If the bounds coincide, either extremal profile suffices. Otherwise take
`λ = (D − L)/(U − L)` and acceleration `(1 − λ) a_lower + λ a_upper`.
Integration gives the same convex combination of velocities and positions,
hence displacement `D`. Both endpoint states are preserved except for the
desired change in final position, and the triangle inequality preserves all
three bounds. The feasible duration set can have gaps. For example, with
`v0 = vf = 1`, `V = A = 2`, `J = 1` and `D = 7/4`, durations `2` and `6` are
feasible but `4` is not (`L(4) = 2`).

- If `D = D₀`, `T* = T₀`, including `T* = 0` for identical states.
- If `D < D₀`, negate `D, v0, vf` and solve the case below.
- If `D > D₀` and `D ≥ B(V)`, `T* = R(V) + (D − B(V))/V`.
- Otherwise `T* = R(m)` at the **first** root of `B(m) = D` on
  `(max(v0, vf), V)`. No cruise is needed.

For the upper-envelope case, initially `U(T₀) < D`; the first crossing is
feasible because `L ≤ U` and is optimal because earlier times have `U < D`.
For clarity, the uncapped envelope can decrease initially, but then strictly
increases after its minimum. In fact set `wᵢ = m − vᵢ` and
`b = ½∑ᵢ (r(wᵢ) − wᵢ r′(wᵢ)) ≥ 0`. Differentiation gives
`dU/dT = m + b/R′(m)`. Here `b` is nondecreasing and `R′` is positive and
nonincreasing, by concavity of `r`, so the derivative is strictly increasing
before the cap. After the cap the slope is the positive constant `V`.
This also justifies bracketing the no-cruise root without assuming that
feasibility itself is monotone in time.

In the no-cruise case with both velocity changes at least `c = A²/J`, the
root is explicit. Substituting the linear ramp times gives

    m = −c/2 + √(c²/4 + A D + (v0² + vf²)/2 − c (v0 + vf)/2).

Use this root only if it lies in the stated peak interval and both changes
are at least `c`. The smaller quadratic root cannot be the increasing crossing.
The same equation `B(m) = D` works across all ramp boundaries.

## Guarantees and proof

The extremal profile stays within limits and attains `T*`; no admissible
motion takes less time. Velocities and displacements are signed, so the same
formulas include initial motion away from the target and overshooting before
returning to it (e.g. `D > 0`, `vf < 0`). Negating `(D, v0, vf)` leaves `T*`
unchanged. Reversing time and reflecting position about the midpoint swaps
`v0` and `vf` without changing `D` or `T*`. With `v0 = vf = 0` the formulas
reduce to the closed forms in [position-jerk-1dof.md](position-jerk-1dof.md).

As `J` increases, `T*` is nonincreasing because the admissible sets expand.
The ramp times converge to `w/A`, and the crossing formulas give the
acceleration-only optimum when `D` differs from its direct-ramp displacement.
An isolated optimum need not be approached at that displacement. For example
`v0 = 1`, `vf = 2`, `A = 1`, `V = 3`, `D = 3/2` gives an acceleration-only
direct ramp of duration `1`; its next feasible duration is `5` (the lower
envelope reaches a trough of `−1`). Any finite `J` rules out the direct ramp,
and the finite-jerk optima tend to `5`, as their trough ramps converge.

[The Lean proof](../lean/Trajectories/PositionJerkState1D.lean) establishes
`exists_motion` and `fastest_isLeast` over all admissible accelerations.
It specializes the [general least-time theorem](../lean/Trajectories/PositionJerkGeneral1D.lean)
to zero endpoint accelerations. `tStar_zero_accel` identifies that time with the formula here.
The formula takes the least root on the **closed** peak interval, so the direct ramp
and a zero-length cruise at the speed limit are included. If there is no
root it uses the cruise formula. The lower bound uses `F(M)` and continuity:
any feasible time below `R(V)` brackets a root with `R(m) ≤ T`. The full
duration characterization above uses the additional interpolation argument.

## Inputs, profile and bounds in binary64

They are those of [position-jerk-general-1dof.md](position-jerk-general-1dof.md) with `a0 = af = 0`. The profile, the bounds and the algorithm of the former
solver are in [this page at commit 39a607e7](https://github.com/allwinlucious/verified-trajectories/blob/39a607e7/spec/position-jerk-state-1dof.md#binary64-inputs-and-profile).

## Real motions in AnTT

[`Moves`](https://github.com/allwinlucious/verified-trajectories/blob/39a607e7/rattle/position_jerk_state/specs/Motion.antt) fixes the signed
displacement `d` and both endpoint velocities. On every subinterval
`[x, y]` it imposes the acceleration and Lipschitz bounds and relates
acceleration `f` to velocity `u` and position `p` by affine comparison:
whenever `w·f(s) ≤ m·s + b` throughout the subinterval,
`w·(u(y) − u(x)) ≤ (y−x)·(m(x+y)/2 + b)` and
`w·(p(y) − p(x)) ≤ w·u(x)·(y−x) + m(y−x)²(2x+y)/6 + b(y−x)²/2`.

Every Lean motion gives such a path by taking `u(s) = v0 + ∫₀ˢ f` and
`p(s) = ∫₀ˢ u`. Lipschitz continuity makes the integrals well-defined, and
integrating the pointwise inequality twice gives both comparisons,
including for negative weights. Thus the AnTT lower bound applies to every
Lean competitor. For attainment AnTT builds a continuous piecewise-linear
acceleration whose velocity is piecewise quadratic and position piecewise
cubic on the seven phases, which also gives a motion in the integral
model. Negating all three functions transfers attainment and the lower
bound between the two orientations of the direct-ramp jump without
changing time.

## Checked by tests

[`tests/range_test.py`](../tests/range_test.py) (`range position_jerk_general` and `edges position_jerk_general`) runs the built binary
of [the general solver](position-jerk-general-1dof.md) on moves without end accelerations too, at the edges of the range and
across it, and judges every answer against that spec with exact fractions: no failures in 27,916 such cases.
[`tests/test_found_rows.py`](../tests/test_found_rows.py) asks the targets next to a jump and the least times next to 7000 s again.

[`tests/check.py`](../tests/check.py) (`selftest position_jerk_state`) compares `D` with `D₀` exactly on the
binary64 inputs, then evaluates the ramp equations and bisects the crossing
in 50-digit Decimal arithmetic. It checks the shape cases, both symmetries,
the rest-to-rest specialization, a feasible-duration gap and both large-jerk
behaviors above.

CI runs `cases`, the [Ruckig harness](../oracle/ruckig/harness.cpp) in position
mode with zero boundary accelerations, then `check --strict`. On 20,000 seeded
random cases and 46 edge cases, both arm64 and amd64 returned the same four
known differences:

- `D = 0`, `V = 1`, `A = 2`, `J = 1`, `v0 = vf` equal to `1`, `−1` or `1/2`:
  `T* = 0`. Ruckig returned a loop through `−v0` at the midpoint, taking
  `4√2`, `4√2` and `4` seconds respectively. At rest it returned zero.
- `v0 = 1/2`, `vf = 3/2`, `V = A = 3`, `J = 9`: the binary64 input
  `D = 0.6666666666666666` is just **below** `D₀ = 2/3`. Ruckig returned the
  direct-ramp time `≈ 2/3`. The exact input lies across the jump, requiring
  `T* ≈ 1.4609919226354126`. This was the largest relative error for positive
  `T*`, about `0.543689`.

The worst relative error otherwise was `9.40419 × 10⁻¹⁵` (`pj05738_random`).
The checker requires relative error at most `1000 · 2⁻⁵²` (exact zero when
`T* = 0`), except for the specific inputs, durations and midpoint velocities
above. It also checks success, midpoint speed and final position in every case.
