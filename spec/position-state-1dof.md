# Spec: position control of one axis from any state, under velocity and acceleration limits

Like [position-1dof.md](position-1dof.md), this file is the contract for the mathematical problem and its
solution. The first sections specify the problem over the reals; *Binary64 inputs and profile* onwards
specify the verified binary built from them.

## The problem

One axis starts at position `p0` with velocity `v0` and must reach target position `pf` with velocity `vf`,
under symmetric velocity and acceleration limits `|v| ≤ v_max` and `|a| ≤ a_max` (no jerk limit), where
`v_max > 0`, `a_max > 0`, `|v0| ≤ v_max` and `|vf| ≤ v_max`.

Write `D = pf − p0` for the signed displacement. A motion of duration `T ≥ 0` is a velocity function `v(t)` on
`[0, T]` satisfying:

- **Endpoints:** `v(0) = v0` and `v(T) = vf`.
- **Velocity limit:** `|v(s)| ≤ v_max` for every `s ∈ [0, T]`.
- **Acceleration limit:** `|v(s) − v(r)| ≤ a_max · |s − r|` for all `r, s ∈ [0, T]` (Lipschitz continuity
  with constant `a_max`, which is `|a| ≤ a_max` almost everywhere without assuming a derivative exists).
- **Displacement:** `p(t) = p0 + ∫₀ᵗ v(s) ds` starts at `p(0) = p0` and reaches `p(T) = pf`, equivalently
  `∫₀ᵀ v(s) ds = D`.

## Who answers it

Since 2026-12-26 there is no solver for this problem alone. It is the problem of [velocity-state-1dof.md](velocity-state-1dof.md)
one derivative lower ([limits-and-durations.md](limits-and-durations.md#without-a-jerk-limit)): put the displacement `D` for the
change of velocity, the speeds `v0`, `vf` for the accelerations `a0`, `af`, `v_max` for `a_max` and `a_max` for `j_max`.
[`velocity_state`](../rattle/velocity_state/NOTES.md#position-control-without-a-jerk-limit) answers both, so that one program and one proof
have to be right instead of two copies, and what is proved of one also holds for the other. New here is a limit on the steps of the exact numbers.

- `between(d, p0, pf, v0, vf, v_max, a_max)` takes the exact displacement `d`, which need not be a binary64 number. The library's
  [`plan`](library-and-online-loop.md) and [`unlimited`](unlimited-and-zero-limits.md) call it. It does
  not check its inputs: the caller has made sure that the limits are in range, that the speeds are finite and within `v_max`, and that the bound
  that `d` carries on the size of its exponent is at most 2,148, as it is for the difference of two binary64 numbers.
- `fastest(0, v0, D, vf, v_max, a_max)` is the same for a binary64 `D`: the change from 0 to `D`. It takes any
  binary64 words and refuses those outside the domain below with `ErrorInvalidInput`. The rows `pstate` of its text program do this.

Limits on the work are clauses of the two functions that count, which `between` and `fastest` call. `between_counted` tries at most 837 words, as the earlier solver did, and takes at most
4,241,172 steps **if `d` has at most 18 limbs**, as the difference of two binary64 numbers has; for a longer `d` no limit of steps is stated.
`fastest_counted` tries at most 837 words and takes at most 4,241,982 steps for any input, the checks of the input included.

What is promised here did not change, nor did the inputs that are accepted. The earlier solver, the crate `position_state`, gave the same text
for 118,208 rows, 44,975 of them refusals. The `fastest(D, v0, vf, v_max, a_max)` of the sections below stands for that call.

## Velocity envelopes

For any motion of duration `T`, the acceleration limit at the endpoints forces

    T ≥ T_min := |vf − v0| / a_max,

and at every instant `s ∈ [0, T]` the velocity lies between the lower and upper envelopes

    H_T(s) = max(−v_max, v0 − a_max · s, vf − a_max · (T − s))
    G_T(s) = min( v_max, v0 + a_max · s, vf + a_max · (T − s))

so `H_T(s) ≤ v(s) ≤ G_T(s)`. Whenever `T ≥ T_min`, both `H_T` and `G_T` satisfy the endpoint, velocity and
acceleration constraints themselves. Their displacements are

    D_max(T) = ∫₀ᵀ G_T(s) ds =
      a_max · T² / 4 + (v0 + vf) · T / 2 − (vf − v0)² / (4 a_max)      if T ≤ T_sat⁺,
      v_max · T − ((v_max − v0)² + (v_max − vf)²) / (2 a_max)           if T ≥ T_sat⁺,

    D_min(T) = ∫₀ᵀ H_T(s) ds = −D_max(T; −v0, −vf),

where `T_sat⁺ = (2 v_max − v0 − vf) / a_max` and `T_sat⁻ = (2 v_max + v0 + vf) / a_max` are the durations at
which `G_T` first reaches `+v_max` and `H_T` first reaches `−v_max`.

At `T = T_min`, `H_{T_min} = G_{T_min}` is the single full-acceleration ramp from `v0` to `vf`, covering

    D_ramp = (v0 + vf) · |vf − v0| / (2 a_max).

The saturation displacements at `T_sat⁺` and `T_sat⁻` are

    D_sat⁺ = (2 v_max² − v0² − vf²) / (2 a_max),
    D_sat⁻ = (v0² + vf² − 2 v_max²) / (2 a_max),

with `D_sat⁻ ≤ D_ramp ≤ D_sat⁺` for every state within `|v0|, |vf| ≤ v_max`.

## The fastest motion

Comparing `D` with `D_ramp`, `D_sat⁺` and `D_sat⁻` partitions all states into five shape cases:

1. **Single ramp (`D = D_ramp`):** full acceleration of constant sign from `v0` to `vf` (zero duration if
   `v0 = vf`, including `D = 0, v0 = vf ≠ 0`, where the axis is already at `(pf, vf)` and the first positive
   feasible duration is the return loop `4 |v0| / a_max`; see *Feasible durations*).

       T* = T_min = |vf − v0| / a_max.

2. **UP–DOWN triangle (`D_ramp < D ≤ D_sat⁺`):** accelerate at `+a_max` to peak velocity
   `v_peak = √(a_max · D + (v0² + vf²) / 2) ∈ (|max(v0, vf)|, v_max]`, then decelerate at `−a_max` to `vf`.
   Attained by `G_{T*}`.

       T* = (2 √(a_max · D + (v0² + vf²) / 2) − v0 − vf) / a_max.

3. **UP–HOLD–DOWN trapezoid (`D > D_sat⁺`):** accelerate at `+a_max` to `+v_max`, cruise at `+v_max`, then
   decelerate at `−a_max` to `vf`. Attained by `G_{T*}`.

       T* = D / v_max + ((v_max − v0)² + (v_max − vf)²) / (2 a_max · v_max).

4. **DOWN–UP triangle (`D_sat⁻ ≤ D < D_ramp`):** decelerate at `−a_max` to trough velocity
   `v_trough = −√((v0² + vf²) / 2 − a_max · D) ∈ [−v_max, −|min(v0, vf)|)`, then accelerate at `+a_max` to `vf`.
   Attained by `H_{T*}`.

       T* = (2 √((v0² + vf²) / 2 − a_max · D) + v0 + vf) / a_max.

5. **DOWN–HOLD–UP trapezoid (`D < D_sat⁻`):** decelerate at `−a_max` to `−v_max`, cruise at `−v_max`, then
   accelerate at `+a_max` to `vf`. Attained by `H_{T*}`.

       T* = −D / v_max + ((v_max + v0)² + (v_max + vf)²) / (2 a_max · v_max).

Overshoot-and-return moves are not separate formulas: they fall directly into cases 2–5. For example, when
`v0 > 0`, `vf = 0`, and `0 ≤ D < v0² / (2 a_max)` (so braking to rest covers `D_ramp = v0² / (2 a_max) > D`,
including `D = 0, v0 > 0, vf = 0`), the optimal motion is case 4 or 5 (`H_{T*}`): it brakes past `pf`,
reverses to negative velocity `v_trough < 0` (or `−v_max`), and accelerates back to `(pf, 0)`. Likewise,
starting away from the target (`v0 · D < 0`) falls directly into whichever of cases 1–5 matches the sign of
`D − D_ramp` (for example, `v0 < 0, D > 0` with `vf ≤ −v0` has `D > D_ramp` and uses case 2 or 3, `G_{T*}`).

**Symmetries and special cases:**

- **Rest to rest (`v0 = vf = 0`, `D ≥ 0`):** `D_ramp = 0` and `D_sat⁺ = v_max² / a_max`, so `T*` reduces to
  [position-1dof.md](position-1dof.md): `2 √(D / a_max)` for `D ≤ v_max² / a_max` and `D / v_max + v_max / a_max`
  otherwise.
- **Mirror symmetry:** negating `(D, v0, vf)` leaves `T*` unchanged and swaps the upper and lower envelopes.
- **Time reversal:** swapping `(v0, vf)` leaves `T*` unchanged (`v(t) ↦ v(T − t)`).
- **Discontinuity at `D = D_ramp` for same-sign velocities:** when `v0 > 0` and `vf > 0`, `T*` equals `T_min`
  at `D = D_ramp`, but as `D → D_ramp⁻` it approaches `(v0 + vf + 2 min(v0, vf)) / a_max > T_min` (the axis
  must brake through zero, reverse and return). Symmetrically, when `v0 < 0` and `vf < 0`, `T*` jumps up as
  `D` rises past `D_ramp`.

## Feasible durations

Unlike rest-to-rest moves, **not every duration `T ≥ T*` is feasible.** Because the set of velocity profiles
satisfying the endpoint and kinematic limits on `[0, T]` is convex and contains `H_T` and `G_T`, a motion of
duration `T` exists **if and only if**

    T ≥ T_min   and   D_min(T) ≤ D ≤ D_max(T).

Equivalently, the set of all feasible durations is either `[T*, ∞)` or the union of two closed intervals
`[T*, T_1] ∪ [T_2, ∞)` separated by a single open **blocked interval** `(T_1, T_2)`:

- When `v0 > 0`, `vf > 0` and `D_ramp ≤ D < (v0² + vf²) / (2 a_max)`, the blocked interval is `(T_1, T_2)` with

      T_1 = (v0 + vf − 2 √((v0² + vf²) / 2 − a_max · D)) / a_max,
      T_2 = (v0 + vf + 2 √((v0² + vf²) / 2 − a_max · D)) / a_max,

  where `T* ≤ T_1 < T_2` (with `T* = T_1 = T_min` when `D = D_ramp`).
- Symmetrically, when `v0 < 0`, `vf < 0` and `−(v0² + vf²) / (2 a_max) < D ≤ D_ramp`, the blocked interval is
  `(T_1, T_2)` with

      T_1 = (−(v0 + vf) − 2 √((v0² + vf²) / 2 + a_max · D)) / a_max,
      T_2 = (−(v0 + vf) + 2 √((v0² + vf²) / 2 + a_max · D)) / a_max.

  In particular, for `D = 0` and `v0 = vf ≠ 0` (either sign), `T* = T_1 = 0` is isolated and the feasible
  durations are `{0} ∪ [4 |v0| / a_max, ∞)`: the first positive feasible duration is the return loop
  `4 |v0| / a_max`.

- In all other cases (including whenever `v0 · vf ≤ 0`), every `T ≥ T*` is feasible.

Intuitively, a blocked interval occurs when both `v0` and `vf` have the same strict sign `σ = sign(v0) = sign(vf)`
and the displacement in that common direction, `σ · D`, is at least the direct-ramp displacement `σ · D_ramp`
and strictly less than the natural stopping-plus-restarting displacement `(v0² + vf²) / (2 a_max)`: for
intermediate durations `T ∈ (T_1, T_2)`, even full braking down and full acceleration back up cannot dip low
enough to avoid covering more than `σ · D`, until `T ≥ T_2` leaves enough time to cross zero and backtrack.

## Guarantees

For every `D, v0, vf ∈ ℝ`, `v_max > 0`, `a_max > 0` with `|v0| ≤ v_max` and `|vf| ≤ v_max`:

1. **Attained within limits:** there exists a motion of duration `T*` satisfying the endpoints, velocity limit
   `|v| ≤ v_max`, Lipschitz acceleration limit `|v(s) − v(r)| ≤ a_max · |s − r|`, and displacement `∫₀^{T*} v = D`
   (attained by `G_{T*}` when `D ≥ D_ramp` and `H_{T*}` when `D < D_ramp`).
2. **Time-optimal:** no motion within the limits covers `D` in less than `T*`.
3. **Exact duration feasibility:** a motion of duration `T` exists if and only if `T ≥ T_min` and
   `D_min(T) ≤ D ≤ D_max(T)`, equivalently `T ≥ T*` and `T` is not in the blocked interval `(T_1, T_2)` above.
4. **Symmetries and rest-to-rest reduction:** `T*` is invariant under `(D, v0, vf) ↦ (−D, −v0, −vf)` and under
   `(v0, vf) ↦ (vf, v0)`, and agrees with `Position1D.tStar` when `v0 = vf = 0` and `D ≥ 0`.

All four guarantees over the reals are proved in Lean in
[`Trajectories.PositionState1D`](../lean/Trajectories/PositionState1D.lean):
`exists_motion`, `fastest_isLeast`, `exists_motion_iff_envelopes`, `exists_motion_iff`, `tStar_neg`,
`tStar_swap`, and `tStar_rest`. They are the case of equal limits of `Trajectories.Ramp`, where the limits may
differ by direction ([limits-and-durations.md](limits-and-durations.md#without-a-jerk-limit)).

## Binary64 inputs and profile

All five inputs are finite binary64 numbers. The signed displacement `D` is
finite with no separate cap, both endpoint velocities are finite and satisfy
`|v0| ≤ v_max` and `|vf| ≤ v_max`, and both positive limits lie in
`[L_LO, 1e9)` with `L_LO = 1e-6` (upper endpoint exclusive). `L_LO` is kept
because the exact proof `Limit` and `Bridge` estimates need the limits bounded
away from zero; the dyadic horizons, `a/j` ratios, and `timeBound` rely on it.
The old `|D| ≤ 10000`, upper limit `1e6`, and duration cap `1e13` are replaced.
Subnormals are allowed, including a subnormal `D` and subnormal differences
`vf − v0`. The single-ramp decision at `D = D_ramp` uses the exact binary64
values of all inputs. A subnormal `D` on the overshoot side of `D_ramp` for
same-sign velocities selects the return loop, unless
[the tolerance at the jump](#near-a-jump-of-t) allows the direct ramp.

**Errors.** Non-finite values, a limit outside `[L_LO, 1e9)`, or
`|v0| > v_max` or `|vf| > v_max` are `ErrorInvalidInput`. An input whose least
trajectory duration exceeds `7e3 s` is `ErrorTrajectoryDuration`, except [near a jump](#near-a-jump-of-t). A successful
move satisfies `|D| ≤ v_max T* < 1e9 · 7e3 = 7e12`.

**Range and bound status.** The rows `pstate` of the `velocity_state` binary implement this range, these errors and the bounds
below, and the proof covers them ([notes](../rattle/velocity_state/NOTES.md#position-control-without-a-jerk-limit)). The bounds are
relative/ulp-floored (write `u = 2⁻⁵³`): velocity at most
`(1 + 2⁻⁵¹) v_max` (`(1 + 4u) v_max`; exact `v_max` fails because each ramp
time can round down by one ulp, exceeding it by up to `2.41u` in the sample),
final velocity error at most `2⁻⁵¹·v_max + 8·2⁻¹⁰⁷⁴·max(1, v_max)`, and final
position error at most
`4·2⁻⁵²·v_max·T + 8·2⁻¹⁰⁷⁴·max(1, v_max)`, with `T` the returned total
duration. They follow `docs/wide-limit-bounds.md` and the owner's
relative-allowance decision, and replace the earlier `(1 + 1e-12) v_max`,
fixed `1e-8` and `max(1e-8, 3e-15 v_max²/a_max)` allowances.

`fastest(D, v0, vf, v_max, a_max)` returns three durations `d1, d2, d3` and a
signed acceleration `k`. Apply accelerations `k, 0, −k` for `d1, d2, d3`
respectively; `k` is `+a_max` or `−a_max` (or either when all durations are
zero). A zero duration has no effect. For elapsed time `s` in a phase of
acceleration `u`, propagate `v' = v + u·s` and
`p' = p + (v + v')·s/2` from that phase's initial state, starting at
`(p, v) = (0, v0)`.

The program reads whitespace-separated rows, skipping blank and comment
(`#`) lines. It writes one row per case, with round-trippable binary64 fields.

    id pstate D v0 vf v_max a_max
    id ok d1 d2 d3 k p_end v_end
    id ErrorInvalidInput 0 0 0 0 0 0
    id ErrorTrajectoryDuration 0 0 0 0 0 0

The last two fields are diagnostics. Replay all three phases with separate
binary64 operations `next_v = v + u*d`, `next_p = p + (v + next_v)*(d*0.5)`,
starting from `(0, v0)`. The guarantees below use exact real propagation of
the returned fields.

## Binary64 guarantees

**Safe.** `fastest` is `#[total]`. It takes any five binary64 words and
terminates without panicking. It answers `ErrorInvalidInput` exactly when they
are not a valid input, `ErrorTrajectoryDuration` for a valid input only when
`T* > 7e3`, and otherwise a profile satisfying both phases.
The solver uses exact comparisons to select binary64 durations. Only a [nearby answer](#near-a-jump-of-t) is
checked at run time, and there is no `with_duration` solver: see below. Parsing and
printing are outside the solver contract.

The safety proof requires finite fields, nonnegative durations, total time
`T = d1 + d2 + d3 ≤ 7e3`, and zero time when `D = 0` and `v0 = vf` (the axis
is already at `(pf, vf)`; the return loop of *Feasible durations* is the
least *positive* feasible duration, not the optimum). At every instant
`|acceleration| ≤ a_max` (each phase acceleration is `k`, `0` or `−k`) and
`|velocity| ≤ (1 + 2⁻⁵¹) v_max` (`(1 + 4u) v_max` with `u = 2⁻⁵³`). The
relative allowance is needed because each ramp time is rounded down by up to
one ulp; when the end state sits at `±v_max`, the exact end velocity can pass
the limit, by up to `2.41u·v_max` in the sample, and the old `1 + 1e-12`
allowance was looser proof slack. The final velocity error is at most
`2⁻⁵¹·v_max + 8·2⁻¹⁰⁷⁴·max(1, v_max)` (`4u·v_max` with the limit-scaled
underflow term). The final position (displacement) error is at most
`4·2⁻⁵²·v_max·T + 8·2⁻¹⁰⁷⁴·max(1, v_max)` (`8u·v_max·T`), with `T` the
returned total duration. This duration term replaces the old
`max(1e-8, 3e-15 v_max²/a_max)` formula, which missed the long-hold/ramp
quantization by up to thousands of times in the wide-limit sample; at
`v_max = 1e9, T = 7e3` the new allowance is about `0.00622 m`. The old fixed
`1e-8` floor is also below one binary64 ulp at displacement `7e12` (`9.77e-4`).
An input whose least duration exceeds `7e3 s` is rejected with
`ErrorTrajectoryDuration` instead of returning a profile.

**Exact motion.** The bounds above are not enough. They are relative to the limits, so for a small move a profile
can have the right duration, keep every bound and still not make the move. From rest to rest over `D = 1e-14`, with
`v_max = 5e8` and `a_max = 1`, the
fastest profile takes `2e-7 s` and the final position may be off by `8.9e-14`. Standing still for `2e-7 s`, or
making the whole move in the wrong direction, meets **Safe** and the duration bound.
[`tests/attacks/velocity_state`](../tests/attacks/velocity_state/src/lib.rt) has such programs, proved against those promises.

So a returned profile also has to come from an exact motion. There are real phase times `r, h, s ≥ 0` such that

- accelerations `k, 0, −k` for `r, h, s` lead from the start state to the target exactly, with `|v| ≤ v_max`,
- `r + h + s` is the least duration `T*`, and
- `d1`, `d2` and `d3` are `r`, `h` and `s` rounded down to binary64: `d1 ≤ r`, and the next word above `d1` is
  above `r`.

The only error left is that of rounding three times, for a move of any size. The words are also given directly, as
the answers of exact rational comparisons, together with the sign of `k`.

The optimality proof compares `T` with the same attained real minimum `T*` as
`PositionState1D.fastest_isLeast`. The required bound is
`|T − T*| ≤ ε T* + η`, where `ε = 2⁻⁵²` and `η = 3 · 2⁻¹⁰⁷⁴`.
The absolute allowance covers rounding the three separate durations near
underflow. It holds for the exact `D`, or near a jump as follows.

### Near a jump of `T*`

`T*` jumps where `D` crosses `D_ramp` and both velocities are strictly on the same side of 0. A target
computed in binary64 often lies a rounding error on the far side of the jump. The least motion for exactly that
target is then a long detour, although a short motion ends a rounding error away. So there, and only there, a
rounding error of the target is allowed. No other bound changes (owner's decision, 2026-12-24).

Write `T*(D)` for the least time at `D`. A returned profile of duration `T` satisfies one of:

1. **Exact:** `T*(D) ≤ 7e3` and `T` is accurate as above to `T*(D)`.
2. **Nearby:** `T*(e) ≤ 7e3` and `T` is accurate as above to `T*(e)` for the one `e` below, where all of these hold:
   - **Jump.** `v0` and `vf` are both positive and `D < D_ramp`, or both negative and `D_ramp < D`.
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
`T*(D) > 7e3`, but such an input can also get a nearby answer of at most `7e3 s`.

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
Measured with targets computed in binary64 at the end of a direct ramp: with positions up to 10, 4,499 of 167,376 short answers past the ramp
are allowed only by `|p0| + |pf|`; with positions up to 1000, 3,889 of 80,167.

[`tests/attacks/`](../tests/attacks/) keeps the wrong programs of both reviews. For any input, not only the examples, a proof there says that an answer which
saves `2⁻¹⁰` of the time is refused when the direct ramp ends further from `D` than `2⁻¹⁰ |D|`.

The solver tries `e` where a floating-point estimate places the input next to a jump, and decides
everything else by exact comparisons. That it finds every nearby answer is tested, not proved.

**The answer word by word, near a jump.** The exact motion above, its rounding and the words hold for one number `e`: `D` itself, or a nearby `e` as in 2.
So a nearby answer is fixed word by word too: as the answer for its `e`. Claimed for `D` alone they would be false
here. They are therefore one clause, so that the same `e` serves both, and with `e = D` it says what they said before
the tolerance. A refusal is always one for `D` itself.

### No `with_duration` in this crate

Unlike [position-1dof.md](position-1dof.md), feasible durations here are not
`[T*, ∞)`: *Feasible durations* above shows they can be
`[T*, T_1] ∪ [T_2, ∞)` with a blocked interval `(T_1, T_2)`, characterized
exactly by guarantee 3 and Lean's `exists_motion_iff`. A feasible `T > T*`
always has a three-phase motion that ramps to a cruise level `w`, holds it
and ramps to `vf`. Its two ramps can have the same sign (for example
`(+a, 0, +a)` for `v0=0, vf=1, v_max=a_max=1, D=1, T=3`). This crate's format
fixes the last acceleration to `−k`, so it cannot return them. Adding
`with_duration` needs a format with an independent last sign and a
feasibility contract matching `exists_motion_iff` (blocked interval
included); it is left out of this crate. The fastest solver's optimality proof
guarantee is unaffected: it only claims `T*`, at which the envelope motion
is three-phase.

### Real motions in AnTT

[`Changes`](../rattle/velocity_state/specs/Motion.antt) fixes the signed
displacement `d` and both endpoint velocities. On every subinterval `[x,y]`
it imposes the velocity and Lipschitz bounds above. It relates velocity `f`
to position `v` by affine comparison. For all real `w,m,b`, if
`w f(s) ≤ m s + b` throughout that subinterval, then
`w (v(y) − v(x)) ≤ (y − x) (m (x + y)/2 + b)`.

Every Lean motion gives such a path by taking velocity `f` as Lean's `v` and
`v(s) = ∫₀ˢ f`. Lipschitz continuity makes the integral well-defined, and
integrating the pointwise inequality gives the comparison, including for
negative weights. Thus the AnTT lower bound applies to every Lean
competitor. For attainment AnTT constructs a continuous piecewise linear
velocity with a quadratic primitive on each phase, which also gives a motion
in the integral model. Negating both functions transfers attainment and the
lower bound between the two orientations without changing time.

## Checked by tests

[`tests/check.py`](../tests/check.py) (`selftest position_state`) checks `T*` and the blocked-interval formula against Ruckig's public
position-control API (`oracle/ruckig/harness.cpp`, kind `pstate D v0 vf v_max a_max`, `max_jerk` left at
infinity, current and target accelerations 0) on 20,000 random states plus 352 edge cases covering all five
shapes, rest-to-rest moves, `D = 0`, moving away from the target, overshoot-and-return, exact `±v_max`
endpoints, regime boundaries, mirror symmetry and time reversal, plus 1,513 prescribed-duration cases probing
the blocked interval:

- **Main agreement:** of the 20,352 minimum-time cases, 18,273 lie outside the `|D − D_ramp| ≤ 1e-12 · max(1, |D_ramp|)`
  band and 2,079 lie inside it. Exact counts inside the band depend slightly on platform floating-point contraction
  (non-FMA on x86-64 vs FMA on arm64): Ruckig agrees with the spec on **19,797** cases on x86-64 (**19,800** on
  arm64) — all 18,273 outside the band plus 1,524 (1,527 on arm64) inside it — and on all 1,513 prescribed-duration
  cases around the blocked interval, with **0 unexpected disagreements** on both platforms. Across the agreeing
  cases the worst relative difference on `T*` is **133 ulp** (82.8 ulp across the 18,273 outside-band cases on
  both platforms, from binary64 cancellation in `2 √(…) − v0 − vf`), and on the blocked-interval `minimum_duration`
  check the worst relative difference is `1.22e-15` on x86-64 (`8.72e-16` on arm64) with endpoints within `1e-8`.
- **Known differences with Ruckig inside `|D − D_ramp| ≤ 1e-12 · max(1, |D_ramp|)`** (555 cases on x86-64; 552 on arm64):
  1. **Discontinuity tolerance for same-sign velocities (`v0 · vf > 0`, `(D − D_ramp) · v0 < 0`, 524 cases on x86-64 / 526 on arm64):**
     when `D` lies within binary64 rounding of `D_ramp` on the discontinuous overshoot side (including subnormal
     `D = ∓5e-324` when `v0 = vf = ±3`), the exact real `T*` jumps discontinuously from `T_min` to
     `(±(v0 + vf) + 2 min(|v0|, |vf|)) / a_max`, whereas Ruckig returns the single-ramp duration `T_min` with
     final position `D_ramp` (within its internal position tolerance of `D`).
  2. **Subnormal underflow on the continuous side (`v0 · vf > 0`, `(D − D_ramp) · v0 ≥ 0`, 6 cases):** when
     `v0 = vf = ±3` and `D = ±5e-324` on the continuous side of `D_ramp = 0`, the exact real duration is
     `T* = |D| / |v0| ≈ 1.67e-324` (which rounds to binary64 `0.0`), and Ruckig returns `T = 0` with final
     position `0`.
  3. **Square-root singularity tolerance (`v0 = 0` or `vf = 0`, 5 cases):** at `D = nextafter(D_ramp)` on the
     overshoot side, `T* − T_min` scales as `√|D − D_ramp| ~ 1e-8`, whereas Ruckig returns `T_min` with final
     position `D_ramp` (1 ulp from `D`).
  4. **Ruckig calculation failure near `D_ramp` for opposite-sign velocities (`v0 · vf < 0`, 19 cases on x86-64 / 15 on arm64):**
     when `D` is the binary64-rounded input nearest `D_ramp` (differing from exact `D_ramp` by at most 0.5 ulp,
     so near a valid single ramp rather than exactly on it) with `v0 · vf < 0`, Ruckig returns error code `-110`
     (`ErrorExecutionTimeCalculation`), even though a valid motion exists with smooth `T* ≈ T_min`.
  5. **Long-way return loop on the continuous side (`v0 · vf > 0`, `(D − D_ramp) · v0 ≥ 0`, 1 case on x86-64 / 0 on arm64):**
     when `D` is the binary64 rounding of `D_ramp` slightly on the continuous side (e.g., `p08836`), non-FMA
     rounding on x86-64 flips Ruckig's internal side test across `D_ramp` so it returns the valid return-loop
     duration `(|v0 + vf| + 2 min(|v0|, |vf|)) / a_max` instead of `T_min` (reaching `(D, vf)` accurately).
