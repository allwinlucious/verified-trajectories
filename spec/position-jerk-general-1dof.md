# Jerk-limited position between arbitrary states (1 DoF)

Let `D = pf − p0` and let the positive symmetric speed, acceleration and
jerk limits be `V, A, J`. On `[0,T]`, with `T ≥ 0`, require

    a(0) = a0,   a(T) = af,    |a(t)| ≤ A,   |a(t) − a(s)| ≤ J |t − s|,
    v(t) = v0 + ∫₀ᵗ a,         v(T) = vf,    |v(t)| ≤ V,
    p(t) = p0 + ∫₀ᵗ v,         p(T) = pf.

Allow zero duration for identical states. Assume both endpoint speeds and
accelerations are in bounds. For reachability for **every** D, also require

    |v0 + a0 |a0|/(2J)| ≤ V,      |vf − af |af|/(2J)| ≤ V.

These are directional conditions. The fastest way to remove `a0` applies
opposing jerk for `|a0|/J`. When `a0 > 0`, every acceleration is at least
`a0 − Jt` until that time, forcing a speed increase of at least `a0²/(2J)`.
Reflection gives the negative case. Run the same argument backward at the
target, where acceleration changes sign. Failure rules out any motion long
enough to include the corresponding interval, even if a shorter transfer
could end before the violation. This spec assumes both conditions. For
example, starting at `V` with inward acceleration is permitted if removing
it does not take velocity below `−V`.

## Accepted input range and errors

All kinematic limits are positive and lie in
`[L_LO, 1e9)` with `L_LO = 1e-6` (upper endpoint exclusive). `L_LO` is kept
for the same reason as in [position-jerk-state-1dof.md](position-jerk-state-1dof.md):
the finite arithmetic and root estimates need limits bounded away from zero,
whereas the real-number theorems above need only positivity. Positions,
velocities and accelerations are finite binary64 values; `|a0|, |af| ≤ A` and
`|v0|, |vf| ≤ V` are required, together with the two directional conditions
above for reachability of every displacement. Inputs outside these bounds,
non-finite values, a target outside the limits, or a target for which no
motion exists are `ErrorInvalidInput`. A valid input whose least duration
exceeds `7e3 s` is `ErrorTrajectoryDuration`.

**Range and bound status.** The [binary64 solver](#binary64-solver) implements this
range, these errors and the bounds below, and the proof covers them for every
input ([notes](../rattle/position_jerk_general/NOTES.md), 2026-12-23). The bounds follow the
same rule as the other specs: relative to the limits and the duration, with an
allowance for underflow (`docs/wide-limit-bounds.md`). The Decimal reference and
the Ruckig comparison corpus still use the old narrower scales and tolerances
(`10⁻³⁶` polynomial, `10⁻³⁰` phase in the reference).

## The least envelope root

For a fixed T keep the velocity and acceleration endpoints and all three
bounds, leaving displacement free. Where such profiles exist, call their
least and greatest displacements L(T) and U(T). Use the **least** root

    max(L(T) − D, D − U(T), 0) = 0.

A time with no profiles is excluded. The [velocity problem](velocity-state-1dof.md)
gives a lower bound on T. Feasibility can have gaps even for the velocity
endpoints alone. For instance, with `a0 = af = A = J = 1` and `v0 = vf = 0`,
any `0 < T < 4` forces positive velocity change by integrating
`max(1 − t, 1 − (T − t))`.

The Lean proof works over all Lipschitz accelerations. Step 1 is proved in
[`Recovery.lean`](../lean/Trajectories/Recovery.lean), step 2 in
[`PositionJerkGeneral1D.lean`](../lean/Trajectories/PositionJerkGeneral1D.lean), and step 3 in `Recovery.lean` and
[`Directional.lean`](../lean/Trajectories/Directional.lean).

1. Extend each acceleration constantly beyond both ends. The space of
   globally bounded, J-Lipschitz controls is closed in the compact product
   of copies of `[−A,A]`. Evaluation is jointly continuous because changing
   the evaluation time by h costs at most `J |h|`. Hence the two successive
   integrals are continuous even with varying duration. Test the speed
   bound at every real t clamped to `[0,T]`. This gives closed constraints
   throughout. Projecting away the compact control space leaves a closed
   set of times for fixed D, or displacements for fixed T.
2. The displacement set lies in `[−VT,VT]`, so both extremes are attained
   when nonempty. Interpolate the extremal accelerations with weight
   `(D − L)/(U − L)` on the upper one if `L < U`. Integration is affine and
   the three bounds are convex. This proves the envelope test in both
   directions (`exists_motion_iff`).
3. Take the start acceleration off and stop, wait, cover the remaining signed
   displacement from rest to rest, reach the velocity from which a ramp of the
   acceleration to `af` ends at `vf`, and take that ramp. So every long enough
   time is feasible (`Recovery.eventually_motion`). Closedness and the lower
   bound give attainment and optimality (`Recovery.fastest_isLeast`, which
   `fastest_isLeast` applies).
   When `a0 = af = 0`, the admissible set is exactly that of jerk-limited moving states, so the two
   least times agree (`tStar_zero_accel`).

Without the directional conditions a motion may exist only for some D.
`fastest_isLeast_of_nonempty` covers that case: it takes `∃ T a, Motion …`
in their place and gives the same `IsLeast`, since steps 1 and 2 never use
them.

### What Lean proves and what it does not yet

Lean proves the closed form below under the directional conditions.
`tStar_least_root` puts the attained optimum in the set of admissible
polynomial contacts in either direction and bounds it by every such time.
Thus the set is nonempty and its infimum `tClosed` is its minimum.
`tStar_eq_tClosed` identifies this minimum with the variational time,
`closed_isLeast` proves attainment and optimality over all admissible
motions, and `tClosed_zero_accel` recovers the jerk-limited moving states result. Lean also proves that the
candidate set is finite (`root_finite` for one direction, `roots_finite`
for both together): the no-hold and one-hold branches are roots of an
explicit nonzero quartic, the two-hold branch of a nonzero quadratic, the
cruise duration is a single explicit value with only finitely many
saturated switch/hold pairs, and the time is a function of those finitely
many branch variables. Hence `tClosed_mem_roots` and `tClosed_eq_min'`
exhibit `tClosed` as the minimum (`Finset.min'`) of that finite explicit
set, not merely its infimum. These results concern exact
real roots. They do not certify rounding or root isolation in the Decimal
reference.

## Evaluating the envelopes

The [envelope proof](../lean/Trajectories/PositionJerkGeneral1D.lean)
constructs the upper profile (`Domain.upper`) and proves that it maximizes
displacement (`Upper.greatest`). The [polynomial proof](../lean/Trajectories/PositionJerkGeneral1D.lean)
shows that the equations below are equivalent to contact (`root_iff_upper`).
Both are the case of equal limits of the proofs for limits per direction,
[`DirectionalContact`](../lean/Trajectories/DirectionalContact.lean) and
[`DirectionalRoots`](../lean/Trajectories/DirectionalRoots.lean); so are the two steps from the fastest motion to a
contact and from a duration without one to its neighbours.

The reference multiplies time, velocities and V by J, and distances by J²,
keeping acceleration unchanged. Divide the resulting time by J to recover
seconds. Lean instead divides displacement, velocities, accelerations and
their limits by J, keeping seconds. Both conventions give jerk bound 1.
To convert a Lean contact to the reference units, multiply durations and
accelerations by J, velocities by J² and distances by J³.
First ignore the speed cap. Test
`T ≥ |af − a0|` and that `vf − v0` lies between the integrals of

    H(t) = max(−A, a0 − t, af − (T − t)),
    G(t) = min( A, a0 + t, af + (T − t)).

These are the velocity-from-any-state bounds. Clamp `b − t` to `[H(t),G(t)]` and choose b so
the integral is `vf − v0`. The integral varies continuously and monotonically
from the lower to the upper bound. The resulting acceleration is 1-Lipschitz.
It follows the rising start line, possibly holds A, falls with slope −1,
possibly holds −A, then follows the rising target line. Any phase can vanish.
To see the order, add t to both bounds. Both become nondecreasing and the
clamped line becomes the constant b between them.

This gives the pointwise largest velocity. A competitor's acceleration
minus this one is nonpositive on the initial G part, nondecreasing on the
falling line and nonnegative on the final H part. Its integral starts and
ends at zero, so it never becomes positive. The only possible interior
velocity minima are on the rising lines and are safe by the directional
conditions. An interior maximum occurs at acceleration zero on the falling
line. If this exceeds V, replace the middle by a cruise at V as below.
Reflect `(v0,a0,vf,af)` and negate the resulting upper displacement to get L.

### Integrating a contact

Write p and −z for the accelerations at the top and bottom of the falling
line. Let h and k be the hold durations at A and −A. With no cruise, the
five durations are

    p − a0,   h,   p + z,   k,   z + af.

Require all five nonnegative, `p,z ≤ A`, h positive only at `p = A`, and
k positive only at `z = A`. Either p or z may be negative. Define

    l = v0 − a0²/2,       r = vf − af²/2,
    W = D + l a0 − r af + (a0³ − af³)/6,
    m = l + p² + p h = r + z² + z k.

Extend the rising lines algebraically to acceleration zero. An extension
from zero to a has signed duration a, starting velocity u and displacement
`u a + a³/6`. Thus l and r are the extended endpoint velocities and W
is the corrected distance. Split the falling line at acceleration zero
(velocity m), also using signed durations if the split lies outside it.
Each extended ramp has symmetric acceleration. Its distance is its mean
endpoint velocity times duration. Hence the no-cruise contact equation is

    2W = (m+l)(2p+h) + (m+r)(2z+k).

Only when `p,z ≥ 0` does the falling line physically pass through m. In
that case require `m ≤ V`. The two endpoint conditions already protect the
rising lines at any velocity minimum.

For a physical peak at M, each extended ramp takes
`R(g) = 2√g` for `0 ≤ g ≤ A²` and `R(g) = A + g/A` otherwise, with
g equal to M minus the corresponding extended endpoint velocity. Thus
`R(M−l) + R(M−r) + af − a0` increases with M. If the unconstrained
peak exceeds V, the ramps to V fit with time left over. The directional
conditions guarantee their first and last phases are nonnegative.
Insert the remaining time at V. This still dominates every admissible
velocity. On the first ramp a competitor starts below or equal by the
initial jerk and acceleration bounds. On its falling-acceleration part
the competitor's velocity minus the ramp velocity is convex by the
jerk bound, and nonpositive at both ends by the preceding comparison
and the speed cap. Reverse time for the last ramp.

### Finding the first root without assuming monotonicity

At a boundary of the velocity-from-any-state time domain, one integrated acceleration
inequality is tight or `T = |af − a0|`. The acceleration is then unique,
so both displacements agree. If `L(T) < D < U(T)`, the velocity-from-any-state inequalities
are therefore strict and remain so for nearby durations. At all such
durations below T+1, the switches lie in [−A,A] and the holds and cruise
in [0,T+1]. The phase constraints are closed. For the peak test one can
use `p ≤ 0 or z ≤ 0 or m ≤ V`, since at a zero switch m is already bounded
by the corresponding endpoint speed. Intersect these constraints with
upper displacement at most D, then project away the compact parameter
box. The resulting closed set excludes T, so nearby upper displacements
still exceed D. Reflection gives the other strict inequality. Interpolation
would now allow an earlier time. Hence the least feasible time must touch
at least one envelope, even when it is isolated.

Enumerate **all** real roots on the indicated intervals and check the phase
and speed restrictions above. With `c = r − l` the equations reduce to

- **No holds.** For `x = p+z ∈ (0,2A]`, take `p = (x+c/x)/2` and
  `z = (x−c/x)/2`. Solve
  `x⁴ + 4(l+r)x² − 4Wx − c² = 0`. At x zero, a single rising line works
  when `c = W = 0` and `af ≥ a0`.
- **Left hold.** Set `p = A`, `y = z ∈ [−A,A]`, `k = 0`,
  `h = (c+y²−A²)/A`. Solve
  `(l+r+y²)(A²+c+y²) + 2Ay(2r+y²) − 2AW = 0`.
  For a right hold exchange l and r, p and z, and h and k.
- **Both holds.** Set `p = z = A`. Solve
  `2m² + 2A²m + A²(l+r) − l² − r² − 2AW = 0` on `[−V,V]`.
  Recover h and k from the two equations for m. (The row in Lean, `Directional.TwoHolds`, states only `m ≤ V`: with
  `p = A` a valid start already gives `m ≥ −V`.)
- **Cruise.** Use `m = V` and extended ramp times `R(V−l), R(V−r)`.
  Subtract the extended ramp distances from W and divide by V.
  Accept a nonnegative cruise duration.

Take the shortest candidate over both the original and reflected inputs.
For zero endpoint accelerations l and r are the actual velocities, W is D,
and both switches have nonnegative p and z. These are precisely the
ramps, cruise and reflected trough of jerk-limited moving states.

## Ruckig comparison

[The reference](../tests/check.py) (`position_jerk_general`) uses 50-digit Decimal arithmetic.
It bisects on intervals split at derivative roots, testing the split points
to catch repeated roots. Its absolute polynomial and root tolerance is
`10⁻³⁶` and its phase tolerance is `10⁻³⁰` in scaled units. These numerical
thresholds are for the tested scales. Near a discontinuity the reference
is not an exact decision procedure for arbitrarily close inputs. Zero
endpoint accelerations use the exact direct-side comparison of jerk-limited moving states.

CI generates 20,000 seeded general states and 19 edge cases, calls the
[public API harness](../oracle/ruckig/harness.cpp) in position mode, then
runs `check --strict`. It checks success, midpoint speed, final position
and duration with the relative tolerance of jerk-limited moving states `1000 · 2⁻⁵²` (exact zero at
zero time).

The known difference is `D = v0 = vf = 0`, `a0 = af = V = A = J = 1`.
The states coincide, so the optimum is zero. Ruckig returned 4 seconds,
the first positive duration allowed by the acceleration integral above.
Jerk −1 then +1 for two seconds each gives that loop with zero midpoint
velocity and zero net displacement. The checker accepts only this specific
exception with those outputs.

## Binary64 solver

The [solver](../rattle/position_jerk_general/) reads `id pjgeneral D v0 a0 vf af V A J`, with the origin moved
to p0. See [position_jerk_general](../docs/lean-to-antt.md#position_jerk_general) for how the Lean theorem
appears in its contracts.

### Answers

Every eight binary64 words get exactly one of three answers.

- `ErrorInvalidInput` exactly when the input is outside the [accepted range](#accepted-input-range-and-errors).
  All comparisons are exact, those of the directional conditions included. A row that cannot be read is
  invalid too, but reading is outside the proof.
- `ErrorTrajectoryDuration` only for a valid input whose least duration T* exceeds 7000 s.
- A profile only for a valid input with T* ≤ 7000 s, or with [a nearby answer](#near-a-jump-of-t).

Apart from the nearby answers the refusal is exact in both directions. It is decided on T*, not on the returned duration T, which can
exceed 7000 s by the rounding allowed below (at most about 1.6e-12 s).

### Profiles

A row is `id ok sign p z h k c`; the errors are followed by six zeros. The words p, z are accelerations, and
h, k, c are J times a duration. With `sign` = ±1, `b = sign·a0` and `f = sign·af`, the phases have the jerk
and duration

    sign·J for (p − b)/J,   0 for h/J,   −sign·J for (p + z)/J,   0 for k/J,   sign·J for (z + f)/J.

When c > 0, the third phase is split at acceleration zero into p/J and z/J with a cruise of c/J between
them. Differences are exact. Splitting there keeps the acceleration of a long cruise exactly zero. The
duration T is the exact sum.

### Guarantees

For every profile, driven phase by phase from the exact start state in real arithmetic:

- Every phase duration is nonnegative and c ≥ 0. The jerk is ±J or 0.
- At **every instant** |a(t)| ≤ A and |v(t)| ≤ (1 + 2⁻⁴³) V.
- At the end the acceleration is exactly af, the velocity is within 2⁻⁴³ V of vf, and the position within
  2⁻⁴³ V (T + 2⁻¹⁰²²/J) of the target.
- T* is attained and no motion within the limits takes less time (`PositionJerkGeneral1D.closed_isLeast`,
  for the supplied states). With δ = 2⁻¹⁰⁷⁴,

      |T − T*| ≤ 2⁻⁵² T* + δ/J,

  and T = 0 when T* = 0, so for identical states. The absolute term allows underflow in scaled time. Neither
  term can be halved: [`tests/range_test.py`](../tests/range_test.py) has a witness for each. Near a jump this holds
  for a displacement a rounding error away, as follows.

### Near a jump of `T*`

The least time jumps where a motion gets further than every motion that takes a little longer. A target beyond the end of that motion
has to wait for a much slower one. There are five such places, in each of the two directions:

| | Motion | Why a little more time does not help |
|---|---|---|
| 1 | The **direct motion**: the quickest one between the two end states, wherever it leads | Waiting loses ground: a car that rolls backwards all the way ends further back. |
| 2 | The last one **before a pause**, a stretch of durations at which nothing joins the end states | There is no motion that takes a little longer. |
| 3 | The first one **after a pause** | As in 1: it is the only motion of its duration. |
| 4 | The **furthest motion of its duration**, with the acceleration held at its limit | The greatest displacement of a duration rises up to here and falls after it. |
| 5 | The same without a hold | As in 4. |

The motions 1 to 3 have one ramp of the acceleration each way, or a single ramp. Two end states can be joined by up to three such motions: the direct one, and one on each side of
a pause. 4 and 5 keep all their ramps. They can fall together with others: the furthest motion can be the direct one, or the one after which the acceleration is no longer held.

A target computed in binary64 often lies a rounding error on the far side of such a jump. The least motion for exactly that
target is then a long detour, although a short motion ends a rounding error away: up to 1,806 times the time was found. A rounding error in the target must not cost
a detour. So at these places, and only there, a rounding error of the target is allowed. No other bound changes (owner's decisions, 2026-12-24 for
the direct motion and 2026-12-25 for the others).

**How the list was found, and that it is complete as far as tests go.** The first versions knew place 1, then 1 and 3, and called each list complete. So the places were searched
without any formula of them: [`tests/jumps/scan.c`](../tests/jumps/scan.c) asks only `plan` for the least time over a grid of displacements, and narrows every
interval whose ends differ by more than 1 % down to neighbouring numbers. In 30,000 random pairs of states it found 16,177 jumps, of all sign cases. Each lies at one of the
five: 9,460 at the end of the direct motion, 4,420 after a pause, 1,566 and 315 at the furthest motion without and with a hold, 416 before a pause. That there is no sixth place is this search, not a proof.
Another place was suggested for motions with three ramps: the furthest motion of its duration whose acceleration also changes its sign between the peak and the low. So every extreme of the displacement along the motions with
three ramps was computed for random states, with and without holds, to 60 digits. At none of the 274 with such a change of sign does the least time jump: a quicker motion gets there. All 1,701 jumps found lie at the ends of motions with one ramp each way or at places 4 and 5.
For 8,505 targets at most two binary64 numbers from them the library's `plan` gives the short motion each time, and the solver alone does so for all but 3,745 at a lone ramp (below). This too is a test, not a proof.
In 20,000 other pairs it found 10,963 jumps, and at each of them the program now gives the short motion for the target two binary64 numbers past the exact end. The search compares neighbouring numbers, so it cannot
see a short motion that ends strictly between two of them and has nothing near it: that is the lone ramp below. It also missed that two places can fall together, which random states rarely do and round numbers often.

Write `T*(D)` for the least time at `D`. A returned profile of duration `T` satisfies one of:

1. **Exact:** `T*(D) ≤ 7e3` and `T` is accurate as above to `T*(D)`.
2. **Nearby:** `T*(e) ≤ 7e3` and `T` is accurate as above to `T*(e)` for the one `e` below, where all of these hold:
   - **Jump.** `D` lies strictly beyond the end of a motion of the table, and no motion that takes a little longer gets further than that one.
     `jumps` in [Jump.antt](../rattle/position_jerk_general/specs/Jump.antt) is the exact form. In one of the two directions
     (`D`, velocities and accelerations with their signs, or all negated) it says for the direct motion: with the peak `p = min(A, √(J (vf − v0) + (a0² + af²)/2))` of the direct motion,
     `2 J vf + af² < p af`, or for `af = a0 = 0` simply `vf < 0`. This is for a direct motion that ends without a last ramp up from below 0 and
     whose peak is not below `a0`; one that slows down is read backwards in time, which swaps the states and negates their accelerations.
     A single ramp with `a0 ≤ 0 ≤ af` takes `vf < af²/(2J)` instead: the speed at which the acceleration passes 0 is negative.
     For the motion after a pause, which ramps down from `a0 > 0` to `-q` and then up to `af`: `q² = (a0² + af²)/2 − J (vf − v0) > 0` with `q ≥ 0`, `−q ≤ af`,
     and `2 J vf − af² + 2 q² + a0 q < 0`. The motion before the pause ramps down to `+q` instead, for `q ≤ af`. It needs no further condition, because the pause itself is the reason.
     For the furthest motion, with `m = J vf − af²/2`, `g = J (vf − v0) + (a0² − af²)/2` and the ramp down to `x > 0`, `x ≤ af`: with a hold `x = A/4 + √(A²/16 − m)`
     and `g + x² ≥ A²`. Without one `x = (g/s − s)/2` for `s² = g² / (√(4 (2m − g)² − 3 g²) − 2 (2m − g))`, with `2m < g` and `g + x² ≤ A²`. Both need a stretch after them in which the displacement falls.
   - **Only these motions.** `e` is the displacement of that motion itself: where that is no binary64 number, the next one on the side away
     from `D`. No other number is ever allowed.
   - **Height.** The least time really jumps there: for the next binary64 number on the side of `D`, every motion takes at least `(1 + 2⁻¹⁰) T`.
   - **Rounding.** `|e − D| ≤ 2⁻⁴⁹ (|p0| + |pf|)` and `|e − D| ≤ 2⁻¹⁰ |D|`. For a displacement alone, not a difference of two positions, `|p0| + |pf|` is `|D|`.
     Neither a limit nor a duration is in this bound.
   - **End.** `|e − D|` is at most the end tolerance above, and the profile ends within that tolerance of `D`, not only of `e`.
   - **Gain.** Every motion for `D` itself takes at least `(1 + 2⁻¹⁰) T`.

Everywhere else `e = D`. In particular no other target is ever allowed between ends at rest. When the two end states have the same
speed and acceleration, the exact answer always stays at the end of the direct motion, also for a target a rounding error
behind: the direct motion is no motion at all, so `e` would be 0.

**What is proved of `jumps`**, for every valid input (`jump_right` in [Input.antt](../rattle/position_jerk_general/lemmas/Input.antt)): there are an end `c`
between `e` and `D` with `D` strictly beyond it, a motion to `c` of some duration `T` and a `δ > 0`, so that no motion to any place beyond `c` has a duration from `T` up to `T + δ`.
So after that motion no motion gets further than it for a while. This alone does not say that `T*` jumps there: an **earlier** motion can already get beyond `c`. For example with `v0 = −1.4296875`,
`a0 = 1.5625`, `vf = 6.326171875`, `af = 3.625`, `V = 32`, `A = 4`, `J = 1` the motion after the pause ends at `6.0068359375` after 5.5625 s, and `T*` is 2.938 s on both sides of it.
That `T*` really jumps, by at least `2⁻¹⁰` of the time, is what **Height** and **Gain** ask, and both are proved for every nearby answer. (Until 2026-12-25 this section said that `T*` jumps wherever `jumps` holds.)

So a nearby answer can take **less** time than the least time of the exact target `D`, at all five places. It is the least time for `e`. The theorems in Lean (`closed_isLeast`)
hold for every real displacement, so they cover `T*(e)` as they cover `T*(D)`. They say nothing about which of the two is answered:
the tolerance is in this section and in the contract, and is proved in AnTT.

`T` is never above the least time for `D` by more than the accuracy in 1. `ErrorTrajectoryDuration` still implies
`T*(D) > 7e3`, but such an input can also get a nearby answer of at most `7e3 s`.

**How often.** Random pairs of valid states, half of them in round numbers, with a target at the end of every such motion between them that keeps the limits, moved by up to two units in the last place. Counted with
[`tests/stress_direct.py`](../tests/stress_direct.py), with `--states 8000` and seeds 1 to 3. A detour is an answer longer than that motion. The last rows are states made so that two places fall together or a single ramp joins them, and targets next to the start.

| Targets at the end of | Targets | Detours before | longest, times the time | of these short with Ruckig | Detours now |
|---|---:|---:|---:|---:|---:|
| the direct motion | 21,064 | 28 | 11.4 | 22 | 2 |
| the last before a pause | 317 | 117 | 1,456.5 | 97 | 0 |
| the first after a pause | 439 | 6 | 3.1 | 4 | 0 |
| the furthest of its duration, with a hold | 237 | 119 | 27.3 | 29 | 0 |
| the same without a hold | 614 | 298 | 30.6 | 56 | 0 |
| places that fall together, and single ramps | 30,420 | 8,382 | 97.0 | 4,002 | 176 |
| a lone ramp that ends at no binary64 number | 2,164 | 2,164 | 281.3 | 617 | 2,164 |
| any of these, at or near displacement 0 | 274 | 24 | 14.1 | 7 | 24 |

Before means with the rule at places 1 and 3 only. The 178 detours that are left outside the last two rows are at most 0.13 % longer than the short motion.

No answer got longer than before in any row. A refusal of such a target counts as a failure, and there is none.

**Where the detour stays, 1: a lone ramp.** A single ramp whose acceleration keeps its sign, from `a0` to `af ≠ a0` with `a0 af > 0`, is the only motion of its duration, and there is none for a while before it and after it.
So `T*` is short at its displacement `c` alone. If `c` is a binary64 number, `e = c` and the rule applies. If it is none, every number near it needs the detour, also the `e` that the rule allows, and the exact answer stays:
all 2,164 such targets, up to 281 times the time. For example `v0 = 1/8`, `a0 = 3/4`, `vf = 3/8`, `af = 1/4`, `V = A = J = 1` with the target `13/96` rounded takes 4.1 s and not 0.5 s. It needs `2 J (vf − v0) = ±(af² − a0²)` exactly in the numbers given, or so nearly that no number lies among the few short displacements.
The rule cannot cover it as it is: it would have to allow a duration that is right for `c` and for no binary64 number, which changes what `e` is in every clause of the contract. In velocity control there is no such jump.

**Where the detour stays, 2: at and near displacement 0.** **Rounding** allows `e` only within `2⁻¹⁰ |D|` of the target, so for `D = 0` only `e = 0`, and for a `D` below about `2¹⁰` rounding errors of the move not the end of every short motion.
That bound keeps a motion the wrong way and no motion at all out of the contract (below), so it stays. For example `v0 = 0.24`, `a0 = −0.8`, `vf = 0`, `af = 0.4`, `V = 3`, `A = J = 1` with the target 0: in decimals the direct motion ends
at 0 after 1.2 s, in binary64 at `−4.3·10⁻¹⁷`, and the answer takes 2.8 s. Of 10,428 targets at or near 0, made so that a motion of each kind ends there, 246 take a detour, up to 95 times the time: 184 of 345 at a turn without a hold, 12 of 24 with one, 19 of 138
before a pause, 2 of 132 after one and 29 of 9,789 at the direct motion.

Both cases have a start and a target in motion. There `plan` of the library [raises the limits by a hair](library-and-online-loop.md#a-start-that-misses-a-limit-by-its-rounding) where that saves a detour, and none of these targets took one through it.

Elsewhere the exact answer stays only where it costs less than 0.13 %: where the gain is below the `2⁻¹⁰` that **Height** and **Gain** ask for, or below the `5·2⁻¹²` that the program asks for.

**The contract allows the short motion and does not demand it.** The least motion to the exact `D` is a right answer too, so no clause
refuses a program that gives the detour. `tests/stress_direct.py` does: it fails on any detour that is more than 0.13 % longer, except in the two cases above.

**Why each condition is there.** The first version of this section, of the same day, asked only for **End** and **Gain**. The end tolerance
grows with the limit, so for a small move under a large limit it is larger than the whole move, and a motion the wrong way, one that
stops half-way and no motion at all met that contract. The second version asked for **Jump** and for `e` anywhere on the near side, within
`2⁻⁵⁰` of the move's size with `|p0| + |pf|` in it. A second review showed that this still admits wrong answers, for two reasons:

- With end speeds of `1e-100` the least time jumps by some `1e-94 s`. That is a jump, but the gain of `2⁻¹⁰` came from the
  ordinary slope of `T*`. **Height** now asks the jump itself to be that high, and with **Only these motions** nothing but the jump can give the gain.
- Between two positions near `2³¹` that differ by one step, `2⁻²²`, a rounding error of the positions is larger than the move. The second part of **Rounding** now
  keeps `e` within a thousandth of `D`.

**What a move of a few steps can still do.** By the second part of **Rounding** `e` has the sign of `D` and nearly its length, so a nearby answer never goes the
wrong way, stops half-way or goes twice as far. It never takes no time either: that needs `e = 0`, which **Rounding** allows only for `D = 0`, and then `D` is not past `e`. A move of fewer than `2¹⁰` steps of the larger end can only be answered for an `e` that is less than one step away.

**Why `|p0| + |pf|` is needed.** A difference of two large positions is itself rounded. Example ([velocity control](velocity-state-1dof.md)): `v0 = 1`, `vf = 1.015`, `a0 = 0.1`, `af = 0.2`, `a_max = 100`,
`j_max = 1`. The direct ramp changes the velocity by 0.015, but `1 + 0.015` is rounded down by `9.8e-17`. That is 29 times `2⁻⁵² · 0.015`, so no bound
relative to the change alone covers it, and the exact answer is a detour. The same change from `v0 = 0` gets that detour.

[`tests/attacks/`](../tests/attacks/) keeps the wrong programs of both reviews. For any input, not only the examples, a proof there says that an answer which
saves `2⁻¹⁰` of the time is refused when `jumps` holds for no displacement within `2⁻¹⁰ |D|` of `D`, or for none within `2⁻⁴⁹ (|p0| + |pf|)`.

The solver tries `e` where a floating-point estimate places the input next to a jump, and decides
everything else by exact comparisons. That it finds every nearby answer is tested, not proved.

**The answer word by word, near a jump.** The errors against the motion's own speeds and the function `solve`, both described below, hold for one number `e`: `D` itself, or a nearby `e` as in 2.
So a nearby answer is fixed word by word too: as the answer for its `e`. Claimed for `D` alone they would be false
here. They are therefore one clause, so that the same `e` serves both, and with `e = D` it says what they said before
the tolerance. A refusal is always one for `D` itself.

There is no other status and no premise: the solver never answers that it found nothing.

**Errors against the motion's own speeds.** The bounds above are relative to the limit V. When a move is small next to V,
they alone would admit a wrong row. For `D = 2⁻²⁰` (9.5e-7), `v0 = a0 = vf = af = 0`, `V = A = 2²⁹` (5.4e8) and `J = 1`
the least duration is 2⁻⁵ s, and the position may be off by `2⁻⁴³ V T`, which is 2⁻¹⁹. So a row that stands still for
2⁻⁵ s meets them all. The solver therefore also promises the following (`Precise`, in the clause `found`). Let the **pace** of a row be

    S = |v0| + |vf| + (a0² + af² + p(p + h) + z(z + k) + 2·2⁻²⁰⁴⁴) / J.

`p(p + h)/J` is the speed gained when the acceleration goes from 0 to p, holds for h/J and returns to 0, and `z(z + k)/J`
the speed lost after it. Then the same row, driven the same way, ends with the velocity within 2⁻⁴³ S of vf and the position within
2⁻⁴³ S (T + 2⁻¹⁰²²/J) of the target, with |v(t)| ≤ (1 + 2⁻⁴³) S on the way. S does not depend on V. From rest to rest S is
about twice the top speed, so the position error is about 2⁻⁴¹ |D| at most (worked out by hand, not a clause). A row that stands still has S = 2⁻²⁰⁴³/J.

**The answer is one function of the input.** The answer is exactly what the function
[`solve`](../rattle/position_jerk_general/specs/Solve.antt) gives for the exact input, or [near a jump](#near-a-jump-of-t) for the displacement `e`: the same sign, the same five words,
or nothing where the least duration exceeds 7000 s (the clause `found`). This leaves no freedom at all, but `solve` is as
long as the program. The other clauses say what its answer means.

**How tight.** The factor 2⁻⁴³ is what the rounding proof gives, 512 units of 2⁻⁵². It is 64 to 256 times
wider than the bounds of the solver that [moves without end accelerations](position-jerk-state-1dof.md#who-answers-it) had before (2⁻⁵¹ on the speed limit,
2⁻⁴⁹ at the end). The largest errors measured are about a fiftieth of it. A sharper constant is open.

**Changes from the first version of this section.** The first binary searched for polynomial roots. Its spec
allowed |D| ≤ 10000 and limits in [1e-6, 1e6], errors of 2⁻⁴⁰ V in speed and 2⁻⁴⁰ (1 + V T) in position, a
`fallback` answer of about 1.4 million years, and optimality proved only under a premise about the search.
The present solver replaces all of these by the stronger statements above; no error bound was relaxed. One
promise is narrower: the first version also answered moves whose least duration is above 7000 s, and these are
now `ErrorTrajectoryDuration`, by the range rule all the specs share.

### Method

Scale to jerk 1 and remove the end accelerations as in [the integration](#integrating-a-contact). For each
duration one profile goes furthest. It is given by its **level** y = z + k, and the duration is increasing in
the level. Levels at which the profile would start above p or end below −z are excluded, which causes the
gaps in the feasible durations. The least duration belongs to the first allowed level that reaches the target
(or passes V, where a cruise takes over), in one of the two directions.

A few exact comparisons choose the direction and the side of the excluded levels. A second test decides
whether the least duration is at most t, for any rational t. Both compare integers after squaring away at
most two square roots, so no polynomial root is isolated. A search over binary64 words then finds the least
word that is long enough. It is specified by what it finds: that word passes the test and the word before it does not.
Every longer time passes too, so there is only one such word and the answer does not depend on which words are
probed. The solver probes a floating-point guess first, and nothing is assumed about the guess. The row is read off at that duration: switches and holds are rounded down, and one
hold or the cruise takes the time that is left.

### Tests

The proof does not rest on these. The strict checker ([`tests/check.py`](../tests/check.py)) replays each
constant-jerk phase as a rational polynomial, tests interior velocity extrema, and applies the bounds above.
It gets T* independently of the solver, from the contacts of the [least envelope root](#the-least-envelope-root)
(`pjgeneral_bounds` in [`tests/common.py`](../tests/common.py)): integer signs of the polynomials on a dyadic
grid enclose their roots. Between derivative boxes a sign change brackets a root. Inside a derivative box, a
bound on the derivative keeps possible tangencies in the lower bound. Only roots with proved existence and
feasibility contribute to the upper bound. A contact whose first or last ramp has length zero lies on the edge
of its interval, so it is decided by an exact comparison. An interval still unresolved after the final
refinement fails the check.

### Regressions

For `D v0 a0 vf af V A J` equal to
`-0.0019933333333333335 -0.1 0 -0.099 0.1 0.1 1 5`, an early search
clipped a negative cruise and returned 0.02 s. The least duration is
about 0.82 s. For `-1/128 -31/128 7/8 25/128 7/8 1 1.5 1` the
no-hold quartic touches zero at p+z = 1/4. The optimum is 0.5 s.
Increasing D by one binary64 step removes this root and raises the
minimum above 3 s. Both jumps are among the edge cases of
[`tests/range_test.py`](../tests/range_test.py), run on the compiled binary.
See the [notes](../rattle/position_jerk_general/NOTES.md#tests) for all measured cases.
