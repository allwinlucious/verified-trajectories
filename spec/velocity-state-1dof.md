# Spec: velocity control of one axis from any state, under acceleration and jerk limits

The axis moves from any start state `(v0, a0)` to any target state `(vf, af)` under `|a| ≤ a_max` and
`|jerk| ≤ j_max`, where `a_max > 0`, `j_max > 0`, `|a0| ≤ a_max` and `|af| ≤ a_max`. There is no velocity
limit; the problem generalizes [jerk-velocity-1dof.md](jerk-velocity-1dof.md)
and the unconstrained optimum of [brake-1dof.md](brake-1dof.md).

## The problem

A **motion** of duration `T ≥ 0` from `(v0, a0)` to `(vf, af)` is an acceleration `a(t)` on `[0, T]` such that:

- `a(0) = a0` and `a(T) = af`,
- `|a(s)| ≤ a_max` for every `s ∈ [0, T]`,
- `|a(s) − a(r)| ≤ j_max · |s − r|` for every `r, s ∈ [0, T]` (the jerk limit, stated without derivatives), and
- `v0 + ∫₀ᵀ a(s) ds = vf`.

Let `Δv = vf − v0`.

## Envelopes and the direct ramp

Every motion of duration `T` needs at least the time to ramp linearly from `a0` to `af` at full jerk:

    T_min = |af − a0| / j_max

At `T = T_min`, the acceleration is uniquely forced to be the direct full-jerk ramp from `a0` to `af`, whose
velocity change is

    Δv_direct = (a0 + af) · |af − a0| / (2 j_max) = (2 · max(a0, af)² − a0² − af²) / (2 j_max).

For any `T ≥ T_min`, the jerk limit, the acceleration bound and the two endpoint values confine every motion
pointwise between two piecewise-linear envelopes:

    H_T(s) = max(−a_max, a0 − j_max · s, af − j_max · (T − s))
      ≤  a(s)  ≤
    G_T(s) = min( a_max, a0 + j_max · s, af + j_max · (T − s))

Therefore every motion of duration `T` satisfies `∫₀ᵀ H_T ≤ Δv ≤ ∫₀ᵀ G_T`. Conversely, because there is no
velocity limit, both `G_T` and `H_T` satisfy all limits and endpoint accelerations whenever `T ≥ T_min`, and
they are mirror images: `H_T(a0, af) = −G_T(−a0, −af)`.

## The fastest motion: closed-form `T*`

The least duration `T*` is attained by `G_{T*}` (when `Δv ≥ Δv_direct`) or `H_{T*}` (when `Δv ≤ Δv_direct`),
covering all shape cases (zero-duration, single direct ramp, unsaturated two-ramp triangle, saturated
ramp–hold–ramp, and acceleration reversals):

1. **Direct ramp (`Δv = Δv_direct`):**
   A single ramp at full jerk `sign(af − a0) · j_max` (empty when `a0 = af`, so `T* = 0` at `v0 = vf, a0 = af`).

       T* = |af − a0| / j_max

2. **Upper envelope (`Δv > Δv_direct`):**
   Let `q⁺ = j_max · Δv + (a0² + af²) / 2`. Since `Δv > Δv_direct`, `q⁺ > max(a0, af)² ≥ 0`, so `p = √q⁺ > max(a0, af)`
   and `p > 0`.

   - **Unsaturated (`q⁺ ≤ a_max²`), two ramps (`+j_max` to `p`, then `−j_max` to `af`):**

         T* = (2 √q⁺ − a0 − af) / j_max = (p − a0) / j_max + (p − af) / j_max

   - **Saturated (`q⁺ > a_max²`), ramp–hold–ramp (`+j_max` to `+a_max`, hold `+a_max`, `−j_max` to `af`):**

         T* = Δv / a_max + ((a_max − a0)² + (a_max − af)²) / (2 j_max · a_max)
            = (a_max − a0) / j_max + (q⁺ − a_max²) / (j_max · a_max) + (a_max − af) / j_max

3. **Lower envelope (`Δv < Δv_direct`):**
   Mirror image of case 2 with `(−Δv, −a0, −af)`. Let `q⁻ = −j_max · Δv + (a0² + af²) / 2 > min(a0, af)² ≥ 0`.

   - **Unsaturated (`q⁻ ≤ a_max²`), two ramps (`−j_max` to `−√q⁻`, then `+j_max` to `af`):**

         T* = (2 √q⁻ + a0 + af) / j_max

   - **Saturated (`q⁻ > a_max²`), ramp–hold–ramp (`−j_max` to `−a_max`, hold `−a_max`, `+j_max` to `af`):**

         T* = −Δv / a_max + ((a_max + a0)² + (a_max + af)²) / (2 j_max · a_max)

### Reversals, discontinuity and special cases

- **Acceleration reversals** need no separate branch: when `a0` points away from the desired velocity change
  (e.g. `a0 < 0` with `Δv > Δv_direct`), the ramp from `a0` to `p > 0` (or `+a_max`) crosses zero acceleration
  automatically; similarly on the second ramp when `af` has the opposite sign.
- **Discontinuity at `Δv = Δv_direct` when `a0` and `af` share a strict sign:** if `max(a0, af) < 0`, the peak
  `(a0 + af + j_max T) / 2` of `G_T` starts negative at `T_min`, so `∫₀ᵀ G_T` first decreases below `Δv_direct`
  before turning upward and crossing `Δv_direct` again at `T = (−a0 − af + 2|max(a0, af)|) / j_max > T_min`.
  Consequently, `T*` jumps upward as `Δv` crosses `Δv_direct` from below to above (and symmetrically for
  `min(a0, af) > 0` as `Δv` crosses `Δv_direct` from above to below). For example, with `a0 = af = −2`, `j_max = 1`,
  `a_max = 10`: `T* = 0` at `Δv = 0`, `T* → 0` as `Δv → 0⁻`, and `T* → 8` as `Δv → 0⁺`.
- **Specializations:**
  - `v0 = vf` and `a0 = af = 0`: `T* = 0`.
  - `a0 = af = 0`: `T*` reduces to the S-curve optimum of [jerk-velocity-1dof.md](jerk-velocity-1dof.md).
  - `vf = af = 0`: `T*` reduces to the unconstrained braking optimum `Brake.optimal_stop` of
    [brake-1dof.md](brake-1dof.md).
  - **Mirror symmetry:** negating `(v0, a0, vf, af)` leaves `T*` unchanged.
  - **Time-reversal symmetry:** replacing `(v0, a0, vf, af)` with `(−vf, af, −v0, a0)` leaves `T*` unchanged.

## Guarantees

For every `a_max > 0`, `j_max > 0`, `|a0| ≤ a_max`, `|af| ≤ a_max`, and arbitrary `v0, vf ∈ ℝ`:

1. **Attainment:** a motion of duration `T*` exists within `|a| ≤ a_max` and `|jerk| ≤ j_max`, starting at
   `(v0, a0)` and ending at `(vf, af)`.
2. **Time-optimality:** no admissible motion has duration strictly less than `T*`; `T*` is the least element
   of the set of feasible durations.
3. **Symmetry and consistency:** `T*` is invariant under state negation, equals `0` at `(v0, 0) → (v0, 0)`,
   equals `Jerk1D.tStar |vf − v0| a_max j_max` when `a0 = af = 0`, and equals the least duration of
   `Brake.Allowed` when `vf = af = 0`.

Items 1 to 3 over the reals are proved in Lean: `Trajectories.VelocityState1D.exists_motion`,
`Trajectories.VelocityState1D.fastest_isLeast`, `tStar_mirror`, `tStar_self_zero`, `tStar_zero_accel`, and
`tStar_brake_isLeast` in [`VelocityState1D.lean`](../lean/Trajectories/VelocityState1D.lean). They are the case of
equal limits of `Trajectories.Ramp`, where the acceleration limits, and the jerk limits too, may differ by direction
([limits-and-durations.md](limits-and-durations.md#without-a-jerk-limit)).

## Checked by tests

[`tests/check.py`](../tests/check.py) (`selftest velocity_state`) evaluates `T*` with an exact rational direct-ramp branch decision
followed by 50-digit decimal arithmetic on 20,000 random states plus 310 edge cases (zero-time rest, braking,
S-curves including translated float differences, acceleration reversals, shape-case and saturation boundaries,
jump discontinuities including sub-50-digit perturbations, zero-duration collapse, and exact `|a0| = a_max`
or `|af| = a_max`):

- **Exact math self-test (`python tests/check.py selftest velocity_state`):** on all 20,310 cases, verifies mirror and time-reversal
  symmetry, specialization identities against `Brake` and `Jerk1D`, exact envelope attainment and optimality
  against `∫ H_T` and `∫ G_T`, explicit 3-phase ramp–hold–ramp profile reconstruction, and checker integrity
  against empty, truncated, duplicated, unknown, and nonzero-on-zero outputs.
- **Comparison against Ruckig (`oracle/ruckig` `vstate` kind, velocity interface, one DoF):**
  - Across 20,307 of 20,310 cases, Ruckig's duration agrees with `T*` within **1.82 ulp** relative to
    `T* + (|a0| + |af|) / j_max`, and every case reaches `(vf, af)` within `1e-8`.
  - **Known difference — direct-ramp jump discontinuity (2 cases):** when `a0` and `af` share a strict sign
    and `|Δv − Δv_direct|` is below floating-point tolerance, the real `T*` jumps onto the reversed envelope
    while Ruckig returns the direct ramp `T_min`:
    - `(0, 0.5) → (float(1/3), 1.5)` at `a_max = 2, j_max = 3` (`|Δv − Δv_direct| = 1.85e-17`, `T* = 1` vs
      Ruckig `1/3` s);
    - `(2⁻²⁰⁰, 2) → (1.5, 1)` at `a_max = 10, j_max = 1` (`|Δv − Δv_direct| = 2⁻²⁰⁰`, `T* > 5` vs Ruckig `1` s).
  - **Known difference — zero-duration collapse (1 case):** for `(v0, a0) = (0, 1)` to `(vf, af) = (1e-16, 1)`
    at `a_max = 2, j_max = 1`, the exact `T* ≈ 1e-16` s, while Ruckig treats the `1e-16` velocity difference as
    already at the target and returns duration `0` (`v_end = 0`, `a_end = 1`).
  - **Known difference — floating-point cancellation when `T* ≪ (|a0| + |af|) / j_max` (4 cases on arm64,
    6 on x86-64):** when `a0` and `af` share a sign and `T*` is small compared to `|a0 + af| / j_max`,
    subtracting `|a0 + af|` from `2 √q` in binary64 loses relative precision (up to `127 ulp` on the 20,000
    random cases and `1.9e6 ulp` on the `Δv = −1e-6` boundary case at `a0 = af = −2`), while remaining within
    **0.42 ulp** of `T* + (|a0| + |af|) / j_max`.

[`tests/range_test.py`](../tests/range_test.py) (`velocity_state`) checks the built binary against this spec
over its whole range, with exact fractions: which inputs are refused and every guarantee of an accepted profile.

## Binary64 inputs and profile

All six inputs are finite binary64 numbers. Both velocities are finite with no
separate cap, both accelerations lie in `[-a_max, a_max]`, and both positive
limits lie in `[L_LO, 1e9)` with `L_LO = 1e-6` (upper endpoint exclusive).
`L_LO` is kept because the exact proof `Limit` and `Bridge` estimates need the
limits bounded away from zero: the `a/j` ratios, `timeBound`, and the dyadic
rounding allowance are controlled only with a positive lower bound. The old
`|v0|, |vf| ≤ 2000` cap, upper limit `1e6`, and duration cap `1e13` are
replaced. Subnormals are allowed, including differences of adjacent velocities.
The direct-ramp decision uses the exact values of both velocities, up to [the tolerance at the jump](#near-a-jump-of-t).

**Errors.** Non-finite values, a limit outside `[L_LO, 1e9)`, or
`|a0| > a_max` or `|af| > a_max` are `ErrorInvalidInput`. An input whose least
trajectory duration exceeds `7e3 s` is `ErrorTrajectoryDuration`, except [near a jump](#near-a-jump-of-t).

**Range and bound status.** The [`velocity_state`](../rattle/velocity_state/NOTES.md) crate implements and
proves this whole spec (2026-12-23): the range, both errors and the accuracy bounds below, with no axioms or
unproved modules. `ErrorInvalidInput` is returned exactly when the input is not valid. `ErrorTrajectoryDuration` is
returned for a valid input only when `T* > 7e3`, compared exactly over the dyadic rationals. The converse is not
stated: [near a jump](#near-a-jump-of-t) such an input can have an answer. The accuracy bounds are relative or ulp-floored
(write `u = 2⁻⁵³`): acceleration at most `(1 + 2⁻⁵¹) a_max` (`(1 + 4u) a_max`; exact `a_max` is false because
each ramp time can round down by one ulp, exceeding it by up to `2.93u` in the sample), final acceleration error
at most `2⁻⁵¹·a_max = 4u·a_max`, and final velocity error at most
`4·2⁻⁵²·a_max·T + 8·2⁻¹⁰⁷⁴·max(1, a_max)` (`8u·a_max·T` with a limit-scaled underflow term), with `T` the
returned total duration.

`fastest(v0, a0, vf, af, a_max, j_max)` returns three durations and a signed
jerk `k`. Apply jerks `k, 0, -k` for `d1, d2, d3` respectively. A zero duration
has no effect. An input that is refused gets no profile, only its error. For elapsed time s in a phase of jerk u, propagate
`a' = a + u s`, `v' = v + (a + a') s / 2` from that phase's initial state.

The program reads whitespace-separated rows, skipping blank and comment
(`#`) lines. It writes one row per case, with round-trippable binary64 fields.

    id vstate v0 a0 vf af a_max j_max
    id ok d1 d2 d3 k v_end a_end
    id ErrorInvalidInput 0 0 0 0 0 0
    id ErrorTrajectoryDuration 0 0 0 0 0 0

The last two fields are diagnostics. Replay all three phases with separate
binary64 operations `next_a = a + u*d`, `next_v = v + (a + next_a)*(d*0.5)`.
The guarantees below use exact real propagation of the returned fields.

## Binary64 guarantees

**Safe.** `fastest` is `#[total]`. It takes any six binary64 words, terminates
without panicking, and returns the stated error or a profile satisfying both
phases. The solver uses exact comparisons to select binary64 durations. Only a [nearby answer](#near-a-jump-of-t)
is checked at run time. Parsing and printing are outside the solver contract.

The safety proof requires finite fields, nonnegative durations, total time
`T = d1 + d2 + d3 ≤ 7e3`, and zero time for identical states. At every instant
`|jerk| ≤ j_max` and `|a| ≤ (1 + 2⁻⁵¹) a_max` (`(1 + 4u) a_max` with
`u = 2⁻⁵³`). The relative allowance is needed because each ramp time is
rounded down by up to one ulp, so when the end state is at `±a_max` the exact
end state can pass the limit; the observed worst excess is `2.93u·a_max`, and
the old `1 + 1e-12` allowance was looser proof slack. The final acceleration
error is at most `2⁻⁵¹·a_max` (`4u·a_max`). The final velocity error is at
most `4·2⁻⁵²·a_max·T + 8·2⁻¹⁰⁷⁴·max(1, a_max)` (`8u·a_max·T` with the
limit-scaled underflow term; subnormal durations make the error about
`a_max·2⁻¹⁰⁷⁴`, which a fixed `4η` term missed by `~10⁵`), with `T` the
returned total duration. The duration term replaces the old
`max(1e-8, 3e-15 a_max²/j_max)` formula: long holds and ramps at large scales
accumulate binary64 grid quantization of order `a_max·T`, which that old
formula missed by up to thousands of times in the wide-limit sample; at
`a_max = 1e9, T = 7e3` the new allowance is about `0.00622 m/s`
(`docs/wide-limit-bounds.md`). An input whose least duration exceeds `7e3 s` is
rejected with `ErrorTrajectoryDuration` instead of returning a profile.

The velocity allowance scales with `a_max` and `T`, not with the change asked
for: for a small change under a large acceleration limit it can exceed the
change itself, and then this clause does not rule out leaving the velocity
where it was.

Phase times are rounded down, so an accepted profile's `T` never exceeds
`T*`, nor therefore `7e3`.

**Exact motion.** The bounds above are not enough. They are relative to the limits, so for a small move a profile
can have the right duration, keep every bound and still not make the move. From rest at `v = 0` to rest at `v = 1e-14`, with
`a_max = 5e8` and `j_max = 1`, the
fastest profile takes `2e-7 s` and the final velocity may be off by `8.9e-14`. Standing still for `2e-7 s`, or
making the whole move in the wrong direction, meets **Safe** and the duration bound.
[`tests/attacks/velocity_state`](../tests/attacks/velocity_state/src/lib.rt) has such programs, proved against those promises.

So a returned profile also has to come from an exact motion. There are real phase times `r, h, s ≥ 0` such that

- jerks `k, 0, −k` for `r, h, s` lead from the start state to the target exactly, with `|a| ≤ a_max`,
- `r + h + s` is the least duration `T*`, and
- `d1`, `d2` and `d3` are `r`, `h` and `s` rounded down to binary64: `d1 ≤ r`, and the next word above `d1` is
  above `r`.

The only error left is that of rounding three times, for a move of any size. The words are also given directly, as
the answers of exact rational comparisons, together with the sign of `k`.

The optimality proof compares T with the same attained real minimum T* as
`VelocityState1D.fastest_isLeast`. The required bound is
`|T − T*| ≤ ε T* + η`, where `ε = 2⁻⁵²` and `η = 3 · 2⁻¹⁰⁷⁴`.
The absolute allowance covers rounding the three separate durations near
underflow. It holds for the exact `Δv = vf − v0`, or near a jump as follows.

### Near a jump of `T*`

`T*` jumps where `Δv` crosses `Δv_direct` and both accelerations are strictly on the same side of 0. A target
computed in binary64 often lies a rounding error on the far side of the jump. The least motion for exactly that
target is then a long detour, although a short motion ends a rounding error away. So there, and only there, a
rounding error of the target is allowed. No other bound changes (owner's decision, 2026-12-24).

Write `T*(Δv)` for the least time at `Δv`. A returned profile of duration `T` satisfies one of:

1. **Exact:** `T*(Δv) ≤ 7e3` and `T` is accurate as above to `T*(Δv)`.
2. **Nearby:** `T*(e) ≤ 7e3` and `T` is accurate as above to `T*(e)` for the one `e` below, where all of these hold:
   - **Jump.** `a0` and `af` are both positive and `Δv < Δv_direct`, or both negative and `Δv_direct < Δv`.
   - **Only the direct ramp.** `e` is the velocity change of the direct ramp itself: where that is no binary64 number, the next one on the side away
     from `Δv`. No other number is ever allowed.
   - **Height.** The least time really jumps there: for the next binary64 number on the side of `Δv`, every motion takes at least `(1 + 2⁻¹⁰) T`.
   - **Rounding.** `|e − Δv| ≤ 2⁻⁴⁹ (|v0| + |vf|)` and `|e − Δv| ≤ 2⁻¹⁰ |Δv|`.
     Neither a limit nor a duration is in this bound.
   - **End.** `|e − Δv|` is at most the end tolerance above, and the profile ends within that tolerance of `Δv`, not only of `e`.
   - **Gain.** Every motion for `Δv` itself takes at least `(1 + 2⁻¹⁰) T`.

Everywhere else `e = Δv`. In particular no other target is ever allowed when `a0` or `af` is 0 or
they have opposite signs, such as from rest to rest. For `a0 = af` and a tiny step against their direction, where the short
motion takes almost no time, the exact answer, the long way round, always stays: the direct ramp is no motion at all, so `e` would be 0.

`T` is never above the least time for `Δv` by more than the accuracy in 1. `ErrorTrajectoryDuration` still implies
`T*(Δv) > 7e3`, but such an input can also get a nearby answer of at most `7e3 s`.

**Why each condition is there.** The first version of this section, of the same day, asked only for **End** and **Gain**. The end tolerance
grows with the limit, so for a small move under a large limit it is larger than the whole move, and a motion the wrong way, one that
stops half-way and no motion at all met that contract. The second version asked for **Jump** and for `e` anywhere on the near side, within
`2⁻⁵⁰` of the move's size with `|v0| + |vf|` in it. A second review showed that this still admits wrong answers, for two reasons:

- With end accelerations of `1e-100` the least time jumps by some `1e-94 s`. That is a jump, but the gain of `2⁻¹⁰` came from the
  ordinary slope of `T*`. **Height** now asks the jump itself to be that high, and with **Only the direct ramp** nothing but the jump can give the gain.
- Between two velocities near `2³¹` that differ by one step, `2⁻²²`, a rounding error of the velocities is larger than the move. The second part of **Rounding** now
  keeps `e` within a thousandth of `Δv`.

**What a move of a few steps can still do.** By the second part of **Rounding** `e` has the sign of `Δv` and nearly its length, so a nearby answer never goes the
wrong way, stops half-way or goes twice as far. It never takes no time either: that needs `e = 0`, which **Rounding** allows only for `Δv = 0`, and then `Δv` is not past `e`. A move of fewer than `2¹⁰` steps of the larger end can only be answered for an `e` that is less than one step away.

**Why `|v0| + |vf|` is needed.** A difference of two large velocities is itself rounded. Example ([velocity control](velocity-state-1dof.md)): `v0 = 1`, `vf = 1.015`, `a0 = 0.1`, `af = 0.2`, `a_max = 100`,
`j_max = 1`. The direct ramp changes the velocity by 0.015, but `1 + 0.015` is rounded down by `9.8e-17`. That is 29 times `2⁻⁵² · 0.015`, so no bound
relative to the change alone covers it, and the exact answer is a detour. The same change from `v0 = 0` gets that detour.

[`tests/attacks/`](../tests/attacks/) keeps the wrong programs of both reviews. For any input, not only the examples, a proof there says that an answer which
saves `2⁻¹⁰` of the time is refused when the direct ramp ends further from `Δv` than `2⁻¹⁰ |Δv|`.

The solver tries `e` where a floating-point estimate places the input next to a jump, and decides
everything else by exact comparisons. That it finds every nearby answer is tested, not proved.

**The answer word by word, near a jump.** The exact motion above, its rounding and the words hold for one number `e`: `Δv` itself, or a nearby `e` as in 2.
So a nearby answer is fixed word by word too: as the answer for its `e`. Claimed for `Δv` alone they would be false
here. They are therefore one clause, so that the same `e` serves both, and with `e = Δv` it says what they said before
the tolerance. A refusal is always one for `Δv` itself.

### Real motions in AnTT

[`Changes`](../rattle/velocity_state/specs/Motion.antt) fixes the signed
velocity increment `d = vf − v0` and both endpoint accelerations. On every
subinterval `[x,y]` it imposes the acceleration and Lipschitz bounds above.
It relates acceleration `f` to velocity `v` by affine comparison. For all
real `w,m,b`, if `w f(s) ≤ m s + b` throughout that subinterval, then
`w (v(y) − v(x)) ≤ (y − x) (m (x + y)/2 + b)`.

Every Lean motion gives such a path by taking `v(s) = v0 + ∫₀ˢ f`.
Lipschitz continuity makes the integral well-defined, and integrating the
pointwise inequality gives the comparison, including for negative weights.
Thus the AnTT lower bound applies to every Lean competitor. For attainment
AnTT constructs a continuous piecewise linear acceleration with a quadratic
primitive on each phase, which also gives a motion in the integral model.
Negating both functions transfers attainment and the lower bound between
the two orientations without changing time.
