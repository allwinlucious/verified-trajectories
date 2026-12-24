# Spec: jerk-limited position control between moving states (1 DoF)

The axis starts at `(p0, v0, 0)` and ends at `(pf, vf, 0)`. Write `D = pf − p0`
and abbreviate the positive limits `v_max, a_max, j_max` as `V, A, J`. Assume
`|v0|, |vf| ≤ V`. A motion of duration `T ≥ 0` has continuous position `p`,
velocity `v` and acceleration `a` on `[0, T]`, with `v = v0 + ∫₀ᵗ a` and
`p = p0 + ∫₀ᵗ v`. It satisfies the endpoint states and, throughout the interval,
`|v(t)| ≤ V`, `|a(t)| ≤ A` and `|a(s) − a(t)| ≤ J |s − t|`. The integral
definition includes the zero-duration motion when the two states coincide.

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
It takes the least root on the **closed** peak interval, so the direct ramp
and a zero-length cruise at the speed limit are included. If there is no
root it uses the cruise formula. The lower bound uses `F(M)` and continuity:
any feasible time below `R(V)` brackets a root with `R(m) ≤ T`. The full
duration characterization above uses the additional interpolation argument.

## Binary64 inputs and profile

All six inputs are finite binary64 numbers. The displacement `D = pf − p0` is
finite with no separate cap (subnormals included), all three limits
`v_max, a_max, j_max` lie in `[L_LO, 1e9)` with `L_LO = 1e-6` (upper endpoint
exclusive), and `|v0|, |vf| ≤ v_max`. `L_LO` is kept because the proof needs
the limits bounded away from zero: `Bridge` uses the lower bound for the
ramp-rate bounds (`α_floor`, `ramp_time`), the exact dyadic operations, and
the rounding allowances. The old `|D| ≤ 2000`, upper limit `1e6`, and duration
cap `1e13` are replaced. Subnormal differences of adjacent velocities and
displacements are allowed. The side of the direct-ramp jump (`D` against `D₀`)
and of every ramp-regime boundary is decided on the exact binary64 values,
never on rounded quotients; the side of the jump has [a tolerance](#near-a-jump-of-t).

**Errors.** Non-finite values, a limit outside `[L_LO, 1e9)`, or
`|v0| > v_max` or `|vf| > v_max` are `ErrorInvalidInput`. An input whose least
trajectory duration exceeds `7e3 s` is `ErrorTrajectoryDuration`, except [near a jump](#near-a-jump-of-t). A successful
move satisfies `|D| ≤ v_max T* < 1e9 · 7e3 = 7e12`.

**Range and bound status.** The `position_jerk_state` binary implements this range, these errors and the bounds
below, and the proof covers them ([notes](../rattle/position_jerk_state/NOTES.md), 2026-12-23). The bounds are
relative/ulp-floored (write `u = 2⁻⁵³`): acceleration and velocity at most `(1 + 2⁻⁵¹) a_max` and
`(1 + 2⁻⁵¹) v_max` (`2⁻⁵¹ = 4u`), final velocity error at most `8·2⁻⁵²·v_max + 1e7·2⁻¹⁰⁷⁴·max(1, v_max)`, and final
position error at most `8·2⁻⁵²·v_max·T + 8·2⁻¹⁰⁷⁴·max(1, v_max)`, with `T` the returned total duration. They follow
`docs/wide-limit-bounds.md` and the owner's relative-allowance and limit-scaled-underflow decisions, and replace the
earlier `1 + 1e-12` allowances, the fixed `2e-9` velocity bound and the position bound `1e-9 + 1e-14·v_max·T`.
Outputs whose phases sum to more than `T_HI` are refused even when the least duration is a little under it: the
phases are rounded one by one, so a move within the duration bound of `7e3 s` (about `1.6e-12 s` below) may be
`ErrorTrajectoryDuration`. This happens: `pjstate 2437862780.7531767 0 0 677184.1057647713 201.1836321345132
5.91716565101509` has `T*` `6.9e-13 s` below the cap and is refused, because a hold computed from a rise that was
rounded down can be longer than the exact one. The clause **Rounded** below keeps the refusals to these cases.

`fastest(D, v0, vf, v_max, a_max, j_max)` returns five durations
`(r1, h1, c, r2, h2)` and a signed jerk `k = ±j_max` (zero only for the zero
profile). Apply the seven phases with durations
`r1, h1, r1, c, r2, h2, r2` and jerks `k, 0, −k, 0, −k, 0, k`, starting from
`(0, v0, 0)`. The first three phases are the S-curve ramp from `v0` to the
peak velocity, `c` cruises there, and the last three ramp down to `vf`.
A zero duration has no effect. In a phase of jerk `u` and length `s`,
`a′ = a + u s`, `v′ = v + (a + a′) s/2` and
`p′ = p + v s + a s²/2 + u s³/6` over the reals. The total time is
`T = 2r1 + h1 + c + 2r2 + h2`. Set `T_HI = 7e3`; outputs with `T > T_HI` are
rejected with `ErrorTrajectoryDuration`.

The program reads whitespace-separated rows, skipping blank and comment
(`#`) lines, and writes one row per case with round-trippable binary64 fields:

    id pjstate D v0 vf v_max a_max j_max
    id ok r1 h1 c r2 h2 k p_end v_end a_end

The last three fields are diagnostics. Replay all seven phases in binary64
with separate operations per phase: `next_a = a + u*d`,
`next_v = v + (a + next_a)*(d*0.5)` and
`next_p = p + (v + next_v)*(d*0.5)`, in that order. The position diagnostic
`p_end` uses trapezoidal integration even on phases with quadratic velocity.
The guarantees below refer to `p(T), v(T), a(T)` obtained by exact real
propagation of the returned phases. Parsing, printing and the diagnostics
are outside the solver contract.

## Binary64 guarantees

**Safe.** `fastest` is `#[total]` and terminates without panicking for all
input words. Callers can invoke it without proving `Inputs`. Its postcondition
guarantees both phases when `Inputs` holds. The solver
uses exact comparisons on the binary64 values (decoded as dyadic rationals)
to select every duration. Only a [nearby answer](#near-a-jump-of-t) is checked at run time.

The safety proof requires finite fields, nonnegative durations and total time
`T ≤ T_HI`, with `T = 0` when `D = 0` and `v0 = vf`. At every instant
`|jerk| ≤ j_max` (the jerk is `0` or `±j_max`),
`|a| ≤ (1 + 2⁻⁵¹) a_max` and `|v| ≤ (1 + 2⁻⁵¹) v_max`; the peaks bound every
phase because acceleration is linear and velocity monotone inside each ramp
(the old `1 + 1e-12` allowances were loose proof slack; the relative
`2⁻⁵¹ = 4u` allowance covers the up to `2.9u` overshoot from separately
rounded ramp times). Exact integration of the returned phases gives

- `a(T) = 0`
- `|v(T) − vf| ≤ 8·2⁻⁵² · v_max + 1e7 · 2⁻¹⁰⁷⁴ · max(1, v_max)`
- `|p(T) − D| ≤ 8·2⁻⁵² · v_max · T + 8 · 2⁻¹⁰⁷⁴ · max(1, v_max)`.

These bounds are independent of unused acceleration capacity. For example,
`pjstate 0.5 0 0.015625 1 1e6 0.0000152587890625` takes 64 seconds. The
direct ramp reaches both targets exactly. Staying at rest for the same
time violates both bounds, even with the large acceleration limit.

**Arrives.** The two bounds above scale with `v_max`, so by themselves they allow a wrong answer to a small move. For
`pjstate 4.76837158203125e-7 0 0 536870912 1 1.9073486328125e-6`, whose `T*` is 2 s, standing still for 2 s misses the
target by all of `D`, and the position bound allows four times that. The contract therefore also bounds the errors by
the move itself. With `s = max(|v0|, |vf|, |v_peak|)`, where `v_peak = v0 + k r1 (r1 + h1)` is the peak of the returned
profile,

- `|v(T) − vf| ≤ 8·2⁻⁵² · s + 2⁻¹⁰⁰⁰`
- `|p(T) − D| ≤ 8·2⁻⁵² · s · T + 2⁻¹⁰⁰⁰`.

From rest to rest, standing still has `s = 0`, so it is refused for every `|D| > 2⁻¹⁰⁰⁰`, whatever the limits.

**Rounded.** The contract also promises the answer word by word: the five durations are the words that the algorithm
below names for the exact optimal peak, and `ErrorTrajectoryDuration` means that `T* > 7e3 s`, or that exactly these
words sum to more than `7e3 s`. For one sign this leaves nothing open: two profiles that meet it are the same words. Only a
move that is exactly the direct ramp can be written with either sign, as the first or as the second ramp; the holds of these
two may then differ, by at most `2⁻⁵⁰` of the rise.
The reason is the refusal. A bound on the duration alone lets a program refuse every move with `T*` within `1.6e-12 s`
of the cap, also `pjstate 7000 1 1 1 1 1`, which takes exactly 7000 s and has an exact answer.

**Position limitation.** The scaled allowance can exceed
the requested displacement. The old example
`pjstate 1 -1000000 -1000000 1000000 1e-6 1e-6` had diagnostic `p_end = 1`,
exact replay `p(T) ≈ −180.00755269654547`, and allowance about 40,000 from
`T ≈ 4·10¹²`; under the new duration cap it is rejected with
`ErrorTrajectoryDuration` because `T > 7e3`. At the new extreme
`v_max = 1e9`, `T = 7e3`, the new relative allowance
`8·2⁻⁵² · v_max · T` is about `0.0124 m` (the range test below used at most `0.56` of the position allowance);
the velocity allowance `8·2⁻⁵²·v_max ≈ 1.78e-6` replaces the fixed `2e-9`
that is only `0.0168` binary64 ulp at `v = 1e9`. `docs/wide-limit-bounds.md`
gives the evidence and proof changes.

The optimality proof compares `T` with the same attained real minimum `T*` as
`PositionJerkState1D.fastest_isLeast`. The required bound is
`|T − T*| ≤ ε·T* + η`, where `ε = 2⁻⁵²` and `η = 4·2⁻¹⁰⁷⁴`. It holds for the exact `D`, or
[near a jump](#near-a-jump-of-t) for a displacement a rounding error away.

Neither constant can be lowered this way:

- `D = 3 + 2⁻⁵¹`, `v0 = vf = v_max = 3`, `a_max = j_max = 1` has a relative
  error above `2⁻⁵³`;
- `D = 2⁻¹⁰⁷⁴`, `v0 = vf = 0.2501`, `v_max = a_max = j_max = 1` has an error
  above `ε·T* + 3·2⁻¹⁰⁷⁴`.

The ulp report divides the absolute time error by the spacing at `T*`
rounded to binary64. For `pjstate 1.9999999999999998 0 0 2 1 1`, `T*`
rounds up to 4, where the spacing doubles. The returned time is the
predecessor of 4, so the report gives about 0.33333333 ulp.

### Near a jump of `T*`

`T*` jumps where `D` crosses the direct ramp's displacement `D₀` and both velocities are strictly on the same side of 0. A target
computed in binary64 often lies a rounding error on the far side of the jump. The least motion for exactly that
target is then a long detour, although a short motion ends a rounding error away. So there, and only there, a
rounding error of the target is allowed. No other bound changes (owner's decision, 2026-12-24).

Write `T*(D)` for the least time at `D`. A returned profile of duration `T` satisfies one of:

1. **Exact:** `T*(D) ≤ 7e3` and `T` is accurate as above to `T*(D)`.
2. **Nearby:** `T*(e) ≤ 7e3` and `T` is accurate as above to `T*(e)` for the one `e` below, where all of these hold:
   - **Jump.** `v0` and `vf` are both positive and `D < D₀`, or both negative and `D₀ < D`.
   - **Only the direct ramp.** `e` is the displacement of the direct ramp itself: where that is no binary64 number, the next one on the side away
     from `D`. No other number is ever allowed.
   - **Height.** The least time really jumps there: for the next binary64 number on the side of `D`, every motion takes at least `(1 + 2⁻¹⁰) T`.
   - **Rounding.** `|e − D| ≤ 2⁻⁴⁹ (|p0| + |pf|)` and `|e − D| ≤ 2⁻¹⁰ |D|`. For a displacement alone, not a difference of two positions, `|p0| + |pf|` is `|D|`.
     Neither a limit nor a duration is in this bound.
   - **End.** `|e − D|` is at most the end tolerance above, and the profile ends within that tolerance of `D`, not only of `e`.
   - **Gain.** Every motion for `D` itself takes at least `(1 + 2⁻¹⁰) T`.

Everywhere else `e = D`. In particular no other target is ever allowed when `v0` or `vf` is 0 or
they have opposite signs, such as from rest to rest. For `v0 = vf` and a tiny step against their direction, where the short
motion takes almost no time, the exact answer, the long way round, always stays: the direct ramp is no motion at all, so `e` would be 0.

`T` is never above the least time for `D` by more than the accuracy in 1. `ErrorTrajectoryDuration` still implies
`T*(D) > 7e3`, up to the rounding of the phases above, but such an input can also get a nearby answer of at most `7e3 s`.

**Why each condition is there.** The first version of this section, of the same day, asked only for **End** and **Gain**. The end tolerance
grows with the limit, so for a small move under a large limit it is larger than the whole move, and a motion the wrong way, one that
stops half-way and no motion at all met that contract. The second version asked for **Jump** and for `e` anywhere on the near side, within
`2⁻⁵⁰` of the move's size with `|p0| + |pf|` in it. A second review showed that this still admits wrong answers, for two reasons:

- With end speeds of `1e-100` the least time jumps by some `1e-94 s`. That is a jump, but the gain of `2⁻¹⁰` came from the
  ordinary slope of `T*`. **Height** now asks the jump itself to be that high, and with **Only the direct ramp** nothing but the jump can give the gain.
- Between two positions near `2³¹` that differ by one step, `2⁻²²`, a rounding error of the positions is larger than the move. The second part of **Rounding** now
  keeps `e` within a thousandth of `D`.

**What a move of a few steps can still do.** By the second part of **Rounding** `e` has the sign of `D` and nearly its length, so a nearby answer never goes the
wrong way, stops half-way or goes twice as far. It never takes no time either: that needs `e = 0`, which **Rounding** allows only for `D = 0`, and then `D` is not past `e`. A move of fewer than `2¹⁰` steps of the larger end can only be answered for an `e` that is less than one step away.

**Why `|p0| + |pf|` is needed.** A difference of two large positions is itself rounded. Example ([velocity control](velocity-state-1dof.md)): `v0 = 1`, `vf = 1.015`, `a0 = 0.1`, `af = 0.2`, `a_max = 100`,
`j_max = 1`. The direct ramp changes the velocity by 0.015, but `1 + 0.015` is rounded down by `9.8e-17`. That is 29 times `2⁻⁵² · 0.015`, so no bound
relative to the change alone covers it, and the exact answer is a detour. The same change from `v0 = 0` gets that detour.

[`tests/attacks/`](../tests/attacks/) keeps the wrong programs of both reviews. For any input, not only the examples, a proof there says that an answer which
saves `2⁻¹⁰` of the time is refused when the direct ramp ends further from `D` than `2⁻¹⁰ |D|`.

The solver tries `e` where a floating-point estimate places the input next to a jump, and decides
everything else by exact comparisons. That it finds every nearby answer is tested, not proved.

**The answer word by word, near a jump.** **Arrives** and **Rounded** hold for one number `e`: `D` itself, or a nearby `e` as in 2.
So a nearby answer is fixed word by word too: as the answer for its `e`. Claimed for `D` alone they would be false
here. They are therefore one clause, so that the same `e` serves both, and with `e = D` it says what they said before
the tolerance. A refusal is always one for `D` itself.

## Algorithm

The solver bisects over binary64 words and decides each probe exactly.
It rounds the rises and cruise down, then computes each hold using the
already rounded rise. The peak velocity is never rounded. Rounding it first and then
rounding the durations computed from it compounds two errors in each ramp,
and near a ramp-regime boundary the second is a square root of the first.

In the orientation `D ≥ D₀` let `m*` be the optimal peak. There are three
cases: the direct ramp (`D = D₀`, `m* = max(v0, vf)`), a cruise
(`D ≥ B(V)`, `m* = V`), and otherwise the root of `B(m) = D`. A trial peak
`m` is at most `m*` exactly when `m ≤ cap`, or, in the root case only, when
`B(m) ≤ D`; `cap` is `V` for a cruise and `max(v0, vf)` otherwise. For each
end velocity `vᵢ`:

- `full` is the last word with `j_max · full ≤ a_max`;
- `r` is the last word up to `full` whose peak `vᵢ + j_max r²` is at most `m*`;
- `h` is, when `r = full`, the last word whose peak `vᵢ + j_max r (r + h)`
  is at most `m*`, and `0` otherwise.

`c` is the last word with `B(V) ≤ D − V c` in the cruise case and `0`
otherwise. At the saturation boundary the rounded rise can leave room
for a positive hold even when the real optimum has none. For
`pjstate 1 0 0 1 3 9` both exact rises are `1/3` and both exact holds
are zero. With `r = 0.33333333333333331`, each hold is
`3.7007434154171883e-17`. The time bound applies to the sum of the phases.

One rule is added for the velocity limit. Each rise is rounded down on its own, so the first ramp can fall further
short of the peak than the second, and the end of a move to `vf = −V` can pass below `−(1 + 2⁻⁵¹) V`. For
`pjstate 1 -0.9999999999999999 -1 1 10 1.9999999999999991` the durations above end `7u` beyond `V`, more than the
`4u` allowed. So when `vf < −V/2` the solver computes exactly the velocity the rounded ramps end at, and if it is
below the floor it takes as the first hold the last word `h` whose peak `v0 + j_max r (r + h)` is at most `m*`, also
when `r` is below `full` (and at least `2⁻¹⁰⁰⁰ s`). The added time is within the duration bound.

The duration cap is decided before the search, exactly: when `(4jV + 2A²)/(AJ) + |D|/V ≤ 6999` the move is shorter
than the cap with no further test; otherwise by the direct ramp's duration, by the lag of the cruising profile's ramps
behind `V`, or by the displacement of the peak whose two ramps last `7e3 s`. The rounded phases are then summed.

Why the bound holds. Write `w = m* − vᵢ`, and `σ, κ` for the exact jerk and
hold durations of that ramp, so `w = j σ (σ + κ)`. When the ramp saturates,
`r` and `σ` differ by less than one unit of `r`, and the identity
`j r (r + h) ≤ j σ (σ + κ)` turns that into `|2r + h − (2σ + κ)| ≤ ε (2σ + κ)`
plus at most one smallest step for `h`. Otherwise `2r` is short of `2σ` by at
most `ε·2σ` and two smallest steps. In the cruise case `w` is a difference of
two binary64 numbers, so it is zero or at least `2⁻¹⁰⁷⁴`, which makes `σ` a
normal number: the ramps then cost at most one step each and `c` one more.
Either way the absolute term is at most four steps.

### Real motions in AnTT

[`Moves`](../rattle/position_jerk_state/specs/Motion.antt) fixes the signed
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

[`tests/range_test.py`](../tests/range_test.py) (`range position_jerk_state`) runs the built binary on 58,711 cases at
the edges of the range and across it and judges every answer against this spec with exact fractions: no failures.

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
