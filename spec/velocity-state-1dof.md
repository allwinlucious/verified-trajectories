# Spec: velocity control of one axis from any state, under acceleration and jerk limits

The axis moves from any start state `(v0, a0)` to any target state `(vf, af)` under `|a| ≤ a_max` and
`|jerk| ≤ j_max`, where `a_max > 0`, `j_max > 0`, `|a0| ≤ a_max` and `|af| ≤ a_max`. There is no velocity
limit; the problem generalizes [jerk-velocity-1dof.md](jerk-velocity-1dof.md)
and the unconstrained optimum of [brake-1dof.md](brake-1dof.md). Its solver also answers
[position control without a jerk limit](position-state-1dof.md#who-answers-it), the same problem one derivative lower.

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

## Limits per direction

ROADMAP: limits per direction ([limits-and-durations.md](limits-and-durations.md), section 1; issue 111).

**What changes.** The acceleration limit is given for each direction: `a_min < 0 < a_max`, and a motion keeps

    a_min ≤ a(s) ≤ a_max

in place of `|a(s)| ≤ a_max`. The jerk limit stays one number. The start and the target have to lie within the new
limits: `a_min ≤ a0 ≤ a_max` and `a_min ≤ af ≤ a_max`. Nothing else of the problem changes, and with `a_min = −a_max`
it is the problem above.

**Why.** A drive often brakes harder than it speeds up, or the reverse, and a gravity-loaded joint has less
acceleration to spare upwards than downwards. With one limit for both directions the smaller one has to be given, and
every motion in the other direction is slower than it needs to be.

**The least time.** Write `N = |a_min|` and `P = a_max`. Velocity control is the ramp problem of
[limits-and-durations.md](limits-and-durations.md#without-a-jerk-limit) for the acceleration, with both rates `j_max`.
Its least time is the closed form above with the limit of the direction in which the acceleration is pushed:

- `Δv > Δv_direct`: case 2 with `P` for `a_max`. The acceleration rises to `min(P, √q⁺)`.
- `Δv < Δv_direct`: case 3 with `N` for `a_max`. The acceleration falls to `−min(N, √q⁻)`.
- `Δv = Δv_direct`: the direct ramp, as before. Neither `Δv_direct` nor `T_min` depends on the acceleration limits.

Proved over the reals in Lean (`Trajectories.Ramp.fastest_isLeast`, with `lo = a_min`, `hi = a_max` and
`up = down = j_max`).

- **Mirror symmetry** now swaps the limits: negating `(v0, a0, vf, af)` and replacing `(a_min, a_max)` by
  `(−a_max, −a_min)` leaves `T*` unchanged.
- **Time reversal** `(v0, a0, vf, af) → (−vf, af, −v0, a0)` keeps the limits and leaves `T*` unchanged.
- **The jump of `T*`** is where it was: where `Δv` crosses `Δv_direct` and both end accelerations are strictly on the
  same side of 0. Only its height changes, because the detour uses the limit of the other direction and can hold there.

**One program for both.** The solver takes the two limits as `N` and `P` and uses `P` where the first jerk is
positive and `N` where it is negative. Everything else is as above. With `N = P` each direction uses the same number
as before, so every comparison has the same operands and **the answer for equal limits is the same, bit for bit**.
`fastest(v0, a0, vf, af, a_max, j_max)` is this program called with `N = P = a_max`, and its contract above is proved
from the contract below. No second solver exists.

### Binary64 inputs and profile, with limits per direction

`fastest_directional(v0, a0, vf, af, a_min, a_max, j_max)` takes seven binary64 words and returns the same profile:
three durations and the sign of the first jerk.

**Errors.** `ErrorInvalidInput` if a value is not finite, if `a_max` or `j_max` is outside `[L_LO, 1e9)`, if `a_min`
is not negative or `|a_min|` is outside `[L_LO, 1e9)`, or if `a0` or `af` is outside `[a_min, a_max]`.
`ErrorInvalidInput` is returned exactly then. `ErrorTrajectoryDuration` as above: only when `T* > 7e3 s` for the given
`Δv`, compared exactly.

The program reads one more kind of row and answers in the same form:

    id vdir v0 a0 vf af a_min a_max j_max

### Binary64 guarantees, with limits per direction

Every guarantee above holds with the limits per direction in the place of `a_max`, as follows. Write `W = max(N, P)`.

- **Fastest.** The least time `T*` is the least duration of all motions with `a_min ≤ a(s) ≤ a_max`, and `T` is as
  accurate to it as above: `|T − T*| ≤ ε T* + 3η` with `ε = 2⁻⁵²`. One exception: for a profile whose last ramp is
  shortened (below), `ε = 2⁻⁵¹`. Near a jump the rule above applies unchanged, with these motions.
- **Exact motion.** There are real phase times `r, h, s` whose jerks `k, 0, −k` lead from the start to the target
  exactly within `a_min ≤ a ≤ a_max`, `r + h + s = T*`, and `d1, d2` are `r, h` rounded down. `d3` is `s` rounded
  down, or shorter where the rule below says so. The words are also given directly as the answers of exact
  comparisons, with the limit of the direction of `k`.
- **The limit of the direction is kept exactly.** The acceleration after the first ramp, `a0 + k d1`, is not past
  the limit of its direction, with no allowance: `a0 + k d1 ≤ a_max` for `k > 0` and `a_min ≤ a0 + k d1` for `k < 0`.
  The first ramp is rounded down, so it stops at or before the ideal peak. Every acceleration of the profile lies
  between this value and the lesser (for `k < 0` the greater) of `a0` and the final acceleration, which is `af` up to
  the error below.
- **Each limit keeps its own allowance.** The other limit, the one against the direction of `k`, is kept up to
  `2⁻⁵¹` of itself: `a_min (1 + 2⁻⁵¹) ≤ a` for `k > 0` and `a ≤ a_max (1 + 2⁻⁵¹)` for `k < 0`, at every instant of
  the profile. With the bullet before, every acceleration of the profile lies in
  `[a_min (1 + 2⁻⁵¹), a_max (1 + 2⁻⁵¹)]`: the allowance of [limits-and-durations.md](limits-and-durations.md), for
  each limit relative to that limit and not to the larger one.
- **The last ramp is shortened where it would end past that allowance.** Write `L` for the size of the other limit
  (`N` for `k > 0`, `P` for `k < 0`) and `k̂ = ±1` for the sign of `k`. The last ramp lowers `k̂·a` from its value
  `k̂ a0 + j_max d1` after the first ramp, and it may lower it by at most

      fall = k̂ a0 + j_max d1 + L + 2⁻⁵¹ L

  computed exactly from the returned `d1`. Let `q` be `s` rounded down. If `j_max q ≤ fall`, then `d3 = q`.
  Otherwise `d3` is the greatest binary64 number below `q` with `j_max d3 ≤ fall`: the longest last ramp that keeps
  the allowance. So `d3` is one fixed word in both cases, and a program is not free to shorten more or less.

  *Why it is needed.* The two ramps are rounded down separately, each by up to `2⁻⁵²` of its own change of
  acceleration, so the final acceleration `a0 + k (d1 − d3)` misses `af` by up to `2⁻⁵¹ W`. For `af = a_min` after a
  ramp up to near `a_max` it would end past `a_min` by that much. With `N` and `P` of a similar size that is about the
  allowance. With `N` many orders below `P` it is not: for `a_min = −1e-6` and `a_max` near `1e9` the unshortened
  profile ends at `−1.22e-6`, 22 % past `a_min` (found by a review; the cases are in the checker).

  *What it costs.* A shortened last ramp is still at most `2⁻⁵²` of itself and `2⁻⁵²` of the first ramp below `s`, so
  the duration is accurate to `ε = 2⁻⁵¹` in place of `2⁻⁵²`, and **Safe** below holds unchanged. The final acceleration
  then lies within the allowance, less than one step of `d3` (`j_max` times the spacing of binary64 numbers at `d3`)
  from its edge.

  *Where it happens.* Only where `L` is the smaller of the two limits: for `L ≥` the limit of the direction of `k`
  the rounding of the first ramp is within the allowance of `L`, so `j_max q ≤ fall` always (proved). In particular
  **never for `N = P`**, where `d3 = q` as before.

  *The row.* All of this is about the returned durations, propagated exactly. The diagnostic `a_end` of a row is a
  replay in binary64 and has the rounding of its own operations, steps of about `2⁻⁵³` of the peak: with the limits
  far apart it can read past the smaller limit where the profile is not.
- **Safe.** As above with `W` for `a_max` in the allowances: final acceleration error at most `2⁻⁵¹ W` and final
  velocity error at most `4·2⁻⁵²·W·T + 8·2⁻¹⁰⁷⁴·max(1, W)`. The larger limit is needed because a ramp can cross the
  whole range from `a_min` to `a_max`, so its rounding is relative to `N + P ≤ 2W`. These two allowances are relative
  to the limits, as they were, and say little about a small move: **Exact motion**, the exact limit of the direction
  and the rule for `d3` are what pin the answer.

For `N = P` these are the guarantees above, word for word, and that is how the contract of `fastest` is proved.

**A wrong limit is refused by the contract.** A program that uses `a_max` in both directions is too fast when
`N < P` and the acceleration has to fall to `−N`: it leaves the limits, and its `T` is below `T*`. One that uses the
smaller limit in both directions is too slow in the other direction. One that never shortens the last ramp ends past
the smaller limit in the case above. [`tests/attacks/velocity_state`](../tests/attacks/velocity_state)
keeps all three as programs that the contract refuses.

### Real motions in AnTT, with limits per direction

[`ChangesIn`](../rattle/velocity_state/specs/Motion.antt) takes the two limits: on every subinterval the acceleration
lies in `[−N, P]`. Negating both functions turns a motion within `[−N, P]` into one within `[−P, N]`, so the lower
bound and the attained motion carry over between the two orientations with the limits swapped.

## The protective stop under limits per direction

ROADMAP: limits per direction, the protective stop (issue 153).

**The problem.** From `(v0, a0)` to rest, `v = 0` and `a = 0`, in the least time, within

    v_min ≤ v(s) ≤ v_max,    a_min ≤ a(s) ≤ a_max,    |jerk| ≤ j_max,    v_min < 0 < v_max,    a_min < 0 < a_max

at every instant. There is no prescribed final position. [brake-1dof.md](brake-1dof.md) is this problem for one limit of
the velocity and one of the acceleration, each for both directions.

**The choice.** There were two ways: extend the exact stop of [brake-1dof.md](brake-1dof.md), or use the solver above
with the target `(0, 0)`. The second is chosen.

- The solver above has the acceleration limits per direction already. Its motion to rest is the fastest one without any
  velocity limit, and below it is shown that this motion never leaves the velocity limits. So no second solver and no second
  proof of the least time is needed, only a test of the start and one more proved clause.
- The program of brake-1dof.md rounds to nearest and tests the result in floating point. Those tests and their proofs
  use that one number limits both directions.
- **With equal limits nothing changes:** the program `brake` stays as it is, bit for bit, and so do the stops of the library and of
  the control loops, which call it. The stop here takes the same least time under equal limits. Its words can differ in the last places, because it
  rounds every phase time down. A caller with one limit for both directions keeps `brake`.

**When a stop exists.** Write `w = v0 + a0 |a0| / (2 j_max)` for the velocity that is left when the acceleration has been
brought to 0 at full jerk. A stop within the limits exists only if

    a_min ≤ a0 ≤ a_max,    v_min ≤ v0 ≤ v_max    and    v_min ≤ w ≤ v_max,

because no motion gets rid of `a0` with less change of velocity. If they hold, the motion below is a stop.

**The fastest motion to rest keeps the velocity limits.** Here `af = 0`, so `Δv_direct = a0 |a0| / (2 j_max)` and
`Δv − Δv_direct = −w`. Take `w ≤ 0`; the other case is the mirror image. The first jerk is positive.

- While the acceleration is negative the velocity falls from `v0` to `w`, both within the limits.
- From then on the acceleration is not negative, so the velocity rises, to its end, which is 0.

So it stays between the least and the greatest of `v0`, `w` and 0. Nothing about the velocity limits is needed for the
least time: no motion to rest is faster, whether or not it keeps them.

**Rounding.** The phase times `d1 ≤ r`, `d2 ≤ h`, `d3 ≤ s` are the exact ones rounded down, and the profile
still keeps the velocity limits **exactly, with no allowance**. For a positive first jerk:

- Until `d1` the motion is the exact one. After it the area that is left under the acceleration is at most the exact one, so
  the velocity does not pass 0.
- If the acceleration after the first ramp is at least half the exact peak `p`, no later velocity is below the one after the first ramp.
- Else the rounding of the first ramp is at least half the peak. That happens only next to `w = 0`, where the peak is below some
  `2⁻⁵¹ |a0|`: there the velocity is within `8 (2⁻⁵¹ |a0|)² / j_max` of 0, up to subnormal terms. With `a0² ≤ 2 j_max (v0 − v_min)` and velocities below
  `1e9` that is far below `1e-6`, the least size of a velocity limit.

### Binary64 inputs and profile of the stop

`stop_directional(v0, a0, v_min, v_max, a_min, a_max, j_max)` takes seven binary64 words and returns a profile as above:
three durations and the sign of the first jerk.

**Errors.** `ErrorInvalidInput` if a value is not finite, if `v_max`, `a_max` or `j_max` is outside `[L_LO, 1e9)`, if
`v_min` or `a_min` is not negative or its size is outside `[L_LO, 1e9)`, or if the start does not meet the three conditions above.
They are compared exactly, over the rationals, with no allowance. `ErrorInvalidInput` is returned exactly then.
`ErrorTrajectoryDuration` if the least time is above `7e3 s`, as above.

A velocity limit of 0, for an axis that may only move one way, is refused: every stop would have to end without any rounding error of one sign.

The program reads one more kind of row and answers in the same form as for `vdir`:

    id sdir v0 a0 v_min v_max a_min a_max j_max

### What `stop_directional` guarantees

- **All guarantees with limits per direction above,** for the target `vf = af = 0`: the least time, the exact motion behind
  the three words, the acceleration limits with their allowances. The rule near a jump never applies, because `af = 0`: the answer is always the one for the
  velocity change `−v0` itself.
- **No shortened last ramp** (argued, not proved, and no clause says it): the last ramp of a stop ends at the acceleration 0,
  and the rounding of the first ramp, at most `2⁻⁵²` of the two accelerations it crosses (below `4.5·10⁻⁷`), is smaller
  than every limit, which is at least `10⁻⁶`. So the duration of a stop is within `2⁻⁵² T* + 3·2⁻¹⁰⁷⁴` of the least one;
  the contract allows the wider `2⁻⁵¹ T*` of a shortened profile.
- **The velocity limits at every instant** (clause `speed`): for every real time `s` in each of the three phases,
  `v_min ≤ v(s) ≤ v_max`, for the returned durations over the reals. No allowance.
- **A refusal is true** (clause `refused`): for finite numbers and limits in their ranges, `ErrorInvalidInput` means that no real
  motion from the start to rest keeps the limits, whatever its duration and its shape.

**What a rounding at the start costs.** The conditions have no allowance, as in brake-1dof.md. A start that was computed can be past a limit by a rounding
error, and is refused. A caller with such starts gives limits that are a little wider than the ones it plans with.
