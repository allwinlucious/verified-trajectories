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

## Accepted input range and errors (not yet built)

For a solver, all kinematic limits are positive and lie in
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

**Accuracy and range status.** A future solver uses the same rule as the
other specs: fixed absolute decimals that binary64 cannot hold are replaced by
relative, ulp-floored bounds (velocity/position errors scaling with the
limits, velocity scale and duration; see `docs/wide-limit-bounds.md` for the
achievable reference forms). No binary for this general jerk-limited problem
exists yet, so nothing accepts the new range; the Decimal reference and the
test corpora still use the old narrower scales and tolerances (`10⁻³⁶`
polynomial, `10⁻³⁰` phase in the reference) tuned to those ranges. The
current binaries apart from `velocity`, `position`, `scurve`, `brake`, `position_jerk`, `velocity_state` and
`position_state`
still have their old ranges and old bounds.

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

The [Lean proof](../lean/Trajectories/PositionJerkGeneral1D.lean) works over
all Lipschitz accelerations.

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
3. Remove the start and reversed target accelerations by the two ramps
   above. Join their zero-acceleration ends with a
   [motion of jerk-limited moving states](position-jerk-state-1dof.md) covering the remaining signed
   displacement. This supplies a finite feasible time. Closedness and the
   lower bound give attainment and optimality (`fastest_isLeast`).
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

The [envelope proof](../lean/Trajectories/PositionJerkContact1D.lean)
constructs the upper profile (`Domain.upper`) and proves that it maximizes
displacement (`Upper.greatest`). The [polynomial proof](../lean/Trajectories/PositionJerkRoots1D.lean)
shows that the equations below are equivalent to contact (`root_iff_upper`).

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
  Recover h and k from the two equations for m.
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
