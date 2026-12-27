# Spec: limits per direction, states outside the limits, minimum and discrete durations

ROADMAP: limits per direction, states outside the limits, and duration settings. It extends
[library-and-online-loop.md](library-and-online-loop.md) and [many-axes-modes.md](many-axes-modes.md): their types,
errors and guarantees apply except where changed here.

**Status:** proved over the reals: acceleration-limited velocity control with different acceleration limits
([velocity-1dof.md](velocity-1dof.md), `Velocity1D`); position control without a jerk limit, and velocity control
with one, from any state within limits per direction (`Trajectories.Ramp`, section 1); and, for position control with a jerk limit and limits per
direction (`Trajectories.Recovery`), that a recovery exists, that the fastest one and the least total duration after
it are attained, that after it every long enough duration is feasible for a valid target, and that the least
duration at least `t_min` and the least cycle count exist. Also proved there (`Directional.lean`,
`RecoveryCases.lean`): both symmetries of section 1, that the least duration from a state within the limits is
attained, the braking bound `T_stop`, and the fastest recovery written out when the
velocity or the settled speed is above `v_max` and the acceleration is not below `a_min`, when the acceleration is
below `a_min` and the velocity still above `v_max` once it has risen to `a_min`, when only the acceleration is
outside, and in the mirrors of these; together they give `T_r` for every state when the velocity range is wide
enough (`recoveryTime_isLeast`). `Trajectories.DurationSearch` states the search for a least common duration among finitely many candidates, with
a minimum duration and in whole cycles, and where the durations without a motion lie.
`Trajectories.DirectionalSync` searches for a common duration of several joints with limits per direction.
`Trajectories.SyncSearch` specializes this search to symmetric limits without recovery. `Trajectories.DirectionalLine`
gives the straight line of several joints under limits per direction (section 1). Section 1's envelopes, the table of its closed form and its
optimality are proved for every state within the limits and every valid target, with an explicit test and an
explicit motion at any given duration (`DirectionalContact`, `DirectionalRoots`, `DirectionalFixed`,
`DirectionalClosed`); the table had one row too few and is corrected there. The explicit recovery for a narrow
velocity range, the error bounds, kept rests, velocity control after a recovery and every float-level guarantee
are to be proved. Of the rest of this spec, binaries implement one joint with a jerk limit under limits per
direction: position control ([position-jerk-directional-1dof.md](position-jerk-directional-1dof.md)) and velocity
control ([velocity-state-1dof.md](velocity-state-1dof.md#limits-per-direction)), and the protective stop
([the same spec](velocity-state-1dof.md#the-protective-stop-under-limits-per-direction)). One joint in exactly a
given duration has two rows in binary64 that a program can sample, with allowances for the speed limits and the end,
or the answer that no motion of the duration ends near the target, decided by the test below
([fixed-duration-general.md](fixed-duration-general.md#one-joint-with-different-limits-in-each-direction)). Several
such joints arrive together at the first binary64 duration that no joint rules out
([the same spec](fixed-duration-general.md#several-joints-some-with-different-limits)), also with a minimum duration and in
whole control cycles ([duration-settings.md](duration-settings.md)) and on a line
([group-motion.md](group-motion.md#a-group-with-joints-on-a-line)). Motions without a jerk limit have no binary under limits
per direction. The motion library has position control, velocity control and the stop of these for one joint and for joints that arrive together
([library-and-online-loop.md](library-and-online-loop.md#limits-for-each-direction)). Starts outside limits that are
the same in both directions are implemented for one and several joints ([start-outside.md](start-outside.md)). The existing
binaries used by its one-axis pieces accept the input range below, each under its own spec.

Sections 3 and 4 for joints within symmetric limits, from an accepted state and with no kept rest, are
implemented and proved in binary64: [duration-settings.md](duration-settings.md).

**Accepted input range (not yet implemented).** Every positive kinematic limit and the magnitude of every
directional limit lies in `[L_LO, 1e9)` with `L_LO = 1e-6` kept because the proofs need a strictly positive
lower bound to bound reciprocals and rounding terms; the trajectory duration is at most `7e3 s`. States are
finite binary64 values obeying the problem's conditions; inputs outside the ranges or conditions are
`ErrorInvalidInput`, and a valid call whose required trajectory duration exceeds `7e3 s` is
`ErrorTrajectoryDuration`. Accuracy bounds are relative to the values and ulp-floored, as in the solver
specs; fixed absolute decimals that binary64 cannot hold at `1e9` are replaced (see
`docs/wide-limit-bounds.md`). The current one-axis binaries accept this range with these errors, but none has the features of this file.

## 1. Different limits in each direction

Two optional inputs, `v_min` and `a_min`, both negative. If absent,
`v_min = −v_max` and `a_min = −a_max`. The limits become

    v_min ≤ v(t) ≤ v_max,    a_min ≤ a(t) ≤ a_max,    |a(t) − a(s)| ≤ j_max |t − s|.

The jerk limit stays symmetric.

**Errors:** `ErrorInvalidInput` if `v_min ≥ 0` or `a_min ≥ 0`, if either is not finite or outside
`(−1e9, −1e-6]` (magnitude in `[1e-6, 1e9)`, keeping the lower bound for the proofs), or if the target is
outside its new limits: `af ∉ [a_min, a_max]`, and in position control `vf ∉ [v_min, v_max]` (in velocity control
`vf`, `v_max` and `v_min` are ignored and not validated). A current state outside them is section 2. The tolerance
`τ` and the effective limits of the library spec apply to each bound separately, with the per-side formulas there. A
valid input whose required trajectory duration exceeds `7e3 s` is `ErrorTrajectoryDuration`.

### Symmetries

- **Mirror:** negating `(D, v0, a0, vf, af)` and replacing the limit tuple `(v_min, v_max, a_min, a_max)` by
  `(−v_max, −v_min, −a_max, −a_min)` leaves `T*` unchanged.
- **Time reversal:** `(D, v0, a0, vf, af) → (D, vf, −af, v0, −a0)`, with velocity limits unchanged and acceleration
  limits replaced by `(a_min', a_max') = (−a_max, −a_min)` in that (lower, upper) order, leaves `T*` unchanged.

Both are proved with a jerk limit, for the set of feasible durations and so for its least element
(`Recovery.durations_mirror`, `durations_reverse`, `tStar_mirror`, `tStar_reverse`).

Every formula that used a symmetry under symmetric limits must now swap the limits with it.

### What carries over

The constraints remain closed and convex in `a`, so closedness, attainment, and "the feasible displacements are
`[L(T), U(T)]`" keep their proofs' shape. The envelopes become

    H(t) = max(a_min, a0 − j t, af − j (T − t)),    G(t) = min(a_max, a0 + j t, af + j (T − t)).

Velocity ramps use `a_max` when speeding up in the positive direction and `|a_min|` in the negative one. A cruise is
at `v_max` or `v_min`. The directional conditions become

    v_min ≤ v0 + a0|a0|/(2j) ≤ v_max,    v_min ≤ vf − af|af|/(2j) ≤ v_max.

For the closed form of [position-jerk-general-1dof.md](position-jerk-general-1dof.md), **upper envelope**, in its
units (`j = 1`) define `D = pf − p0`, `P = a_max`, `N = |a_min|`, `l = v0 − a0²/2`, `r = vf − af²/2`,
`W = D + l a0 − r af + (a0³ − af³)/6`, `c = r − l`. In its contact notation `p` and `−z` are the accelerations at
the top and bottom of the falling line (`p ≤ P`, `z ≤ N`), `h` and `k` are hold durations at `P` and `−N`, and
`m = l + p² + p h = r + z² + z k` is the velocity at acceleration zero. All phase durations are nonnegative and a
hold is positive only at its full limit.

| Branch | Equation |
|---|---|
| no holds | `x = p+z ∈ (0, P+N]`, `p = (x+c/x)/2`, `z = (x−c/x)/2`: `x⁴ + 4(l+r)x² − 4Wx − c² = 0`; `p ≤ P`, `z ≤ N`. Or `x = 0` (so `a0 ≤ af`) with `c = 0` and `W = 0`: the falling line has no length, the motion is one rising line and `T = af − a0` |
| top hold | `p = P`, `y = z ≤ N`, `k = 0`: `(l+r+y²)(P²+c+y²) + 2Py(2r+y²) − 2PW = 0`, `h = (c+y²−P²)/P` |
| bottom hold | `z = N`, `y = p ≤ P`, `h = 0`: `(l+r+y²)(N²−c+y²) + 2Ny(2l+y²) − 2NW = 0`, `k = (y²−c−N²)/N` |
| both holds | `p = P`, `z = N`, `m` solves `(P+N)m² + PN(P+N)m + PN(Pl+Nr) − N l² − P r² − 2PNW = 0`, `h = (m−l−P²)/P`, `k = (m−r−N²)/N` |
| cruise at `v_max` | `m = v_max`; the first extended ramp uses `P` and the last uses `N` (the `R` function of that spec, with that limit in place of `A`); fit the remaining time at `v_max` |

The **lower envelope** is the mirror of the upper one: apply the mirror map of *Symmetries* to the input and limits,
compute the upper envelope, and negate its displacement.

In every row the duration is `T = 2(p+z) + h + k + c' + af − a0`, with `c'` the cruise time, and the phases must
also fit: `a0 ≤ p`, `−af ≤ z`, `0 ≤ p+z`, and a peak speed `m ≤ v_max` whenever `p > 0` and `z > 0`.

**Proved** over the reals (`lean/Trajectories/Directional*.lean`), for any jerk limit `j` by the change of units
`(D, v, a, limits)/j`, for every start state within the limits that passes its directional condition and every
target that passes its own:

- A row is a motion within all the limits (`Fits.motion`, with the acceleration `profile` written out and its at
  most six switch times, `Fits.phased`), and no motion of the same duration goes further (`Upper.greatest`). At
  every duration that joins the end states there is such a contact (`Domain.upper`). The rows of the table are
  exactly these contacts (`root_iff_upper`), and they give finitely many durations (`root_finite`).
- `T*` is the least duration that a row gives, for the axis or for its mirror: `closed_isLeast` and
  `tStar_least_root`, with `tClosed_eq_min'` for the minimum of the finite set. Every end of an interval of
  feasible durations is such a duration too (`frontier_subset_roots`).

**Correction of the table.** *No holds* first asked for `x ∈ (0, P+N]`. A contact can have `x = 0`: one rising
line from `a0` to `af`. With `x = 0` the quartic is `−c² = 0` and says nothing about `W`, so the row needs the
two equations written above. The case that had no row at all is a move of no duration: an axis at rest at its
target has `T* = 0`, its only contact has every phase zero, and none of the five rows as first written holds for
it (`rest_missing`). Nothing else was missing: a `T* > 0` is always a row as first written, of the axis or of its
mirror, because a rising line of positive length is the falling line of the mirrored axis, where
`x = af − a0 > 0` (`tStar_written`). A program that reads the envelope of one direction only needs the `x = 0`
case for every single rising line.

### The test and the motion at a given duration

`T*` is a root of a quartic. Whether a given `T` is feasible needs comparisons and square roots only. In the
units `j = 1`, with `l`, `r`, `P`, `N` as above, let `S = T + a0 − af` and `e = r − l`. The contact with no speed
limit is `free`:

| Case, the first that holds | `p` | `z` | `h` | `k` |
|---|---|---|---|---|
| `S = 0` | `a0` | `−a0` | `0` | `0` |
| `S²/4 − N S ≤ e ≤ P S − S²/4` | `S/4 + e/S` | `S/4 − e/S` | `0` | `0` |
| `(P+N)² − N S ≤ e ≤ P S − (P+N)²` | `P` | `N` | `(e + N S − (P+N)²)/(P+N)` | `(P S − e − (P+N)²)/(P+N)` |
| `(P−N) S/2 ≤ e` | `P` | `√(P S − e) − P` | `S − 2√(P S − e)` | `0` |
| otherwise | `√(N S + e) − N` | `N` | `0` | `S − 2√(N S + e)` |

**The end states can be joined in the time `T`** (`Joins`) exactly when

    0 ≤ S,    e = 0 if S = 0,    −N S ≤ e ≤ P S,    a0 ≤ p,    −af ≤ z

with `p`, `z` of `free`. This is exact: some acceleration within `[a_min, a_max]` and the jerk limit joins
`(v0, a0)` to `(vf, af)` in the time `T` if and only if it holds (`joins_iff`), and `free` is the only contact
without a cruise (`free_unique`).

**The contact** at `T` is `free`, unless `p > 0`, `z > 0` and its peak speed `l + p² + p h` is above `v_max`. Then
it is two ramps to `v_max` with a cruise between them: with `ramp(A, g) = (min(A, √g), max(0, g/A − A))`,

    (p, h) = ramp(P, v_max − l),    (z, k) = ramp(N, v_max − r),    c' = S − (2(p+z) + h + k).

**The reach** `reach(T)` is the displacement of the contact,

    ((m + l)(2p + h) + (m + r)(2z + k))/2 + m c' − (l a0 + a0³/6) + (r af + af³/6),    m = l + p² + p h,

and it is the greatest displacement of any motion of duration `T` (`reach_isGreatest`). `reachBack(T)` is the
reach of the mirrored axis: negate `(v0, a0, vf, af)`, exchange `P` and `N`, and use `−v_min` for `v_max`.

**A motion of duration `T` over `D` exists if and only if** the end states can be joined in the time `T` and

    −reachBack(T) ≤ D ≤ reach(T)

(`motion_iff`; `feasible_iff` for any jerk limit). The motion is then written out (`accel_motion`): with
`x = (D + reachBack)/(reach + reachBack)`, or `0` if that denominator is `0`, its acceleration is `x` times that of
the contact plus `1 − x` times that of the mirrored axis's contact, negated. It has at most twelve switch times and
constant jerk within the limit between them (`accel_phased`, `betweenBreaks_card`).

`T*` is the least `T` that passes this test (`tStar_isLeast_feasible`), and also the least `T` that joins the end
states with `D = reach(T)` or `D = −reachBack(T)` (`tStar_isLeast_touch`): a duration is a row of the table exactly
when it does (`mem_roots_iff`), so a candidate root can be checked without the quartic.

### Several joints

Joint `i` has its own limits `(v_minᵢ, v_maxᵢ, a_minᵢ, a_maxᵢ, jᵢ)`, a state within them that passes its
directional condition and a target that passes its own. `Feasibleᵢ` is the set of durations of its motions and
the common durations are `⋂ᵢ Feasibleᵢ`. Proved over the reals for any finite, nonempty set of joints
(`lean/Trajectories/DirectionalSync.lean`).

**What a program can use directly:**

- **Finitely many candidates** (`candidates`, `candidates_finite`): the durations that the rows of the table
  give, for every joint and for its mirror. A number can be checked to be one without a quartic: it joins the end
  states of that joint with `D = reach` or `D = −reachBack` (`mem_roots_iff`).
- **A test of one duration** (`Passes`): every joint passes the test of *The test and the motion at a given
  duration*, which needs comparisons and square roots only. It holds at the common durations and nowhere else
  (`passes_iff`). At a duration that passes, the motion of every joint is the one written there, with at most
  twelve switch times (`common_motion`, `common_phased`).

**The least common duration** exists and is attained (`tSync_isLeast`), and

    T_S = min { T ∈ candidates | T ≥ Tᵢ* for every i, and T passes }

(`tSync_isLeast_search`). It is a row of a joint that has no motion at durations just below it
(`tSync_mem_roots`). When the largest `Tᵢ*` passes, it is `T_S` and nothing is searched (`tSync_eq_of_passes`).
Permuting the joints changes neither the common durations nor `T_S` (`common_perm`, `tSync_perm`).

**The durations without a common motion, exactly** (`notMem_iff`; `axis_notMem_iff` for one joint and its own
rows): `T` is not common if and only if `T < T_S`, or `T` lies strictly inside a **blocked interval** `(a, b)`:
`a < b` are both common and no duration between them is. Both ends of a blocked interval are candidates. So:

- On an interval that holds no candidate, every duration passes or none does (`passes_or_not_between`). With the
  candidates sorted, one test at each candidate and one between each two neighbours give the whole set of
  common durations.
- Every duration above all the candidates passes (`passes_of_candidates_lt`), and none below `T_S` does.
- There are finitely many blocked intervals, and fewer than candidates (`gaps_lt`, `axis_gaps_lt`). The bound
  of two blocked intervals for one joint (`Blocked.blocked_two`) is proved for symmetric limits at jerk limit `1`
  only.

With a minimum duration and with a control cycle the search is that of sections 3 and 4.

**The same limits in both directions** are the case `v_min = −v_max`, `a_min = −a_max` (`Limits.symmetric`):
the motions, the validity conditions, the common durations and `T_S` are those of
[many-axes-modes.md](many-axes-modes.md) (`motion_symmetric_iff`, `valid_symmetric`, `common_symmetric`,
`tSync_symmetric`). The search itself is stated once, for any closed sets of durations that contain every long
enough duration, with candidates that cover their boundary points and a test
(`lean/Trajectories/DurationSearch.lean`: `search_common`, `search_ge`, `search_cycles`, `notMem_iff_gap`,
`subset_or_disjoint_of_candidates`, `ncard_gaps_lt`). `DirectionalSync` applies this result to limits per direction.
`SyncSearch` specializes that search to symmetric limits.

### Without a jerk limit

Position control without a jerk limit and velocity control with one are the same problem, one derivative apart: a
quantity `x` goes from `b` to `c` in the time `T`, stays in `[lo, hi]` with `lo < 0 < hi`, rises at most at the rate
`up` and falls at most at the rate `down`, and its integral is `D`. In position control `x` is the velocity, with
`up = a_max` and `down = |a_min|`, and `D` is the distance. In velocity control `x` is the acceleration, both rates are
`j`, and `D = vf − v0`.

    T_min = max((c − b)/up, (b − c)/down)                            the direct ramp, which covers D₀ = (b + c)/2 · T_min
    q     = (2 up down D + down b² + up c²) / (up + down)            the square of the peak without a hold
    reach = (D + (p − b)²/(2 up) + (p − c)²/(2 down)) / p            with p = min(hi, √q)
    leave = −√q (1/up + 1/down) − b/up − c/down

- **The least time** is `T_min` if `D = D₀`, `reach` if `D > D₀`, and `reach` of the mirrored input if `D < D₀`
  (`fastest_isLeast`).
- **The possible durations** are all `T ≥ T_min` except `leave < T < reach` where `q > 0`, and the same for the
  mirrored input (`exists_moves_iff_gaps`). Above the least time the first interval occurs only if `b < 0`, `c < 0` and
  `D ≤ D₀` (`gap_signs`). With limits per direction the way back can reach the limit `hi` first and hold there, so
  the right end is not always the formula of [position-state-1dof.md](position-state-1dof.md).
- **The possible integrals** in a time `T ≥ T_min` are `[least T, most T]`, with `most T` the largest value of
  `p T − (p − b)²/(2 up) − (p − c)²/(2 down)` for `p ≤ hi`, and `least T` from the mirrored input (`exists_moves_iff`).
- **Both symmetries** hold for the possible durations and so for the least one: the mirror (`durations_mirror`,
  `tStar_mirror`), and time reversal, which exchanges `b` with `c` and `up` with `down` (`durations_reverse`,
  `tStar_reverse`).

All of it is proved over the reals in [`Ramp.lean`](../lean/Trajectories/Ramp.lean), for `b` and `c` within
`[lo, hi]`. `Ramp.model` and `Ramp.model_possible` say the least time and the possible integrals in any complete
ordered field, for the translation to AnTT.

Velocity control with a jerk limit is this problem with `lo = a_min`, `hi = a_max` and `up = down = j_max`, and
`fastest_directional` of `rattle/velocity_state` implements it in binary64
([velocity-state-1dof.md](velocity-state-1dof.md#limits-per-direction)). Its least time is proved in AnTT for the
motions themselves and not through `Ramp.model`; the checker compares its answers with the possible integrals
above. Position control without a jerk limit is answered by the same crate, with `lo = −v_max`, `hi = v_max` and `up = down = a_max`
([position-state-1dof.md](position-state-1dof.md#who-answers-it)). It has no binary under limits per direction: velocity limits
per direction alone are `fastest_directional` over the displacement, but two acceleration limits are two rates.

### A straight line of several joints

Phase synchronization ([many-axes-modes.md](many-axes-modes.md)): along `pᵢ = p0ᵢ + uᵢ s`, with
`(Dᵢ, v0ᵢ, a0ᵢ, vfᵢ, afᵢ) = uᵢ · (d, σ0, α0, σf, αf)` and some `uᵢ ≠ 0`, a joint with `uᵢ < 0` bounds `ṡ` from
above by `v_minᵢ/uᵢ` and from below by `v_maxᵢ/uᵢ`; likewise for the acceleration. The limits of the scalar
motion `s` are, over the joints with `uᵢ ≠ 0`,

    V⁻ = max min(v_minᵢ/uᵢ, v_maxᵢ/uᵢ),    V⁺ = min max(v_minᵢ/uᵢ, v_maxᵢ/uᵢ),
    A⁻ = max min(a_minᵢ/uᵢ, a_maxᵢ/uᵢ),    A⁺ = min max(a_minᵢ/uᵢ, a_maxᵢ/uᵢ),    J = min jᵢ/|uᵢ|.

Proved over the reals (`lean/Trajectories/DirectionalLine.lean`, `lineLimits`):

- **A straight line of several joints is one joint with limits per direction.** Every joint keeps its limits
  following `uᵢ` times a scalar acceleration exactly when the scalar motion keeps `(V⁻, V⁺, A⁻, A⁺, J)`
  (`line_motion_iff`). Example (`example_direction`): `u = (1, −2)` with speeds in `[−1, 2]` and `[−2, 6]` gives
  `V⁻ = −1` and `V⁺ = 1`; dividing the upper limits only would give `2`.
- **When the states allow it.** The scalar state must be within the limits of the line: every joint within its
  acceleration and speed limits now, and `uᵢ (σ0 + α0|α0|/(2J))` within the speed limits of joint `i`
  (`within_line_iff`); and the scalar target must pass `αf ∈ [A⁻, A⁺]`, `σf ∈ [V⁻, V⁺]` and
  `σf − αf|αf|/(2J) ∈ [V⁻, V⁺]`. This asks more than the conditions of every joint alone, because `J` is the
  tightest jerk limit: it implies them (`valid_of_line`) and they do not imply it
  (`PhaseSync.scalar_infeasible`). If the scalar settled speed is past a limit of the line, every straight line
  is shorter than `|α0|/J` (`line_short`, `line_short_neg`), so a longer duration needs the fallback.
- **Then** the least duration `T_L` of a straight line is attained and is the closed form of the scalar joint
  (`line_isLeast`); a straight line of duration `T` exists exactly when `T` passes the test of the scalar joint
  (`line_feasible_iff`); and joint `i` follows `uᵢ` times the motion written for the scalar joint
  (`line_motion`).
- **When it is as fast as the synchronized motion.** Never faster: `T_S ≤ T_L` (`tSync_le_line`). `T_L = T_S`
  if and only if `T_S` passes the test of the scalar joint (`line_fast_iff`), and if and only if no candidate of
  the joints below `T_L` passes the test of every joint (`line_fast_iff_candidates`): finitely many tests, with
  no need for `T_S`. It always holds when one joint `k` sets all five limits of the line, each being the limit of
  joint `k` divided by `u_k` (lower and upper exchanged if `u_k < 0`): then the common durations are the
  durations of straight lines and of joint `k` alone (`common_eq_line_of_joint`, `line_fast_of_joint`).

### Braking

From a state within the new limits, a stop exists within

    T_stop = max(v_max/|a_min| + |a_min|/j,  |v_min|/a_max + a_max/j) + max(a_max, |a_min|)/j.

Proved (`Recovery.exists_stop`): take the acceleration off at full jerk, then stop with the full deceleration of the
direction. The program for the fastest stop is that of
[velocity-state-1dof.md](velocity-state-1dof.md#the-protective-stop-under-limits-per-direction).

## 2. A current state outside the limits

What the library does of this section, and what it does not claim, is in [start-outside.md](start-outside.md).

A measured state, or a limit lowered while moving, can leave the axis outside its limits. The motion then has two
parts: a **recovery** back into the limits, then the time-optimal motion to the target.

**When it happens.** All of this starts from the planning state. A state accepted within the library spec's
per-side `τ` tolerance uses its effective limits; an out-of-tolerance current state is itself outside the limits
and recovers under the given limits. A limit is exceeded only when no motion within the limits exists at all. **The
decision whether a motion within the limits exists from the planning state to the target at any duration is exact,
with no tolerance**: if one exists the axis never recovers; if none exists it recovers unless a kept rest is chosen
by the library rest rule. An axis uses a fresh recovery in exactly one case, and otherwise has `T_r = 0` and the
ordinary motion (a kept rest begun during its old recovery retains the old remaining recovery, library spec):

1. **No motion within limits:** there is no motion from its state to the target satisfying the limits at any duration,
   and no rest of an old trajectory is kept. A current `v` or `a` outside its limits beyond the `τ` acceptance of
   the library spec is included, since no motion within limits can start there.

If at least one motion within the limits exists, the axis does not recover. When a timing setting (`t_min`,
`Discrete`, or a common duration in a synchronized group) admits no duration of such a motion, the result is
`ErrorInvalidInput` (no common duration for a group), never a recovery past a limit. Such an axis can have a nonempty
but bounded within-limit feasible set: with settled speed `w` past a limit, removing `a` forces the velocity to `w`,
so each within-limit motion is shorter than `|a|/j`, and a timing setting can rule out all of them. The rest of an
old trajectory is eligible only if the timing settings have not become stricter: `t_min` was not raised and the
discretization setting is unchanged (same mode, and same `δ` when `Discrete`). Then the library rest rule compares it
with a fresh plan made **without `t_min`** (for an unchanged target, `t_min` is never applied again when not raised)
and chooses the one back within limits sooner, then the shorter total (ties within the duration tolerance keep the
rest). A kept rest is returned under the library spec's rest exception (old effective limits and unchanged-or-looser
given limits); in `Discrete` its duration is `(K − k_cycle) δ` by cycle count (old cycle count minus the current
cycle index; the group's own count for a synchronized group). If the rest is not kept and `t_min` was not raised, the
fresh plan chosen in its place also ignores `t_min`; if `t_min` is raised or discretization changes, the rest does
not qualify and the call is planned under the new settings (still ignoring `t_min` if it was not raised; applying a
raised `t_min`) and returns a motion meeting them, or `ErrorInvalidInput` when no within-limit motion meets them.

What is proved for this path (`Recovery.total_eventuallyAll`, `Recovery.recovery_then_motion`): after recovery every long enough duration is feasible for that axis, so
provided the target passes `v_min ≤ vf − af|af|/(2j) ≤ v_max`, `t_min` and a multiple of `δ` exist for that axis. A
guaranteed common duration exists only if every other axis of the group also has all long durations; otherwise the
intersection with the other axes' feasible sets may still be nonempty, but if it is empty the result is
`ErrorInvalidInput`. The limits hold on `[T_r, T]`, the recovery bounds on `[0, T_r]`, and `T` is least **given** the
fastest recovery, not over all motions. If the target fails that condition and no duration qualifies, the result is
`ErrorInvalidInput`.

A recovery ends in a state from which the limits can be kept for any valid target. A state `(v, a)` is
**within limits** in this sense when `a ∈ [a_min, a_max]`, `v ∈ [v_min, v_max]` and
`v + a|a|/(2j) ∈ [v_min, v_max]`. In velocity control only the condition on `a` applies (finite `j_max`; with
`j_max = ∞` the acceleration is not part of the state and every state is within limits in this sense).

Only the **current** state may be outside. A target outside the limits stays an error.

### What a recovery must satisfy

With `w0 = v0 + a0|a0|/(2j)`, a recovery of duration `T_r` from `(p0, v0, a0)`:

1. **Jerk:** `|a(t) − a(s)| ≤ j |t − s|`, always. Nothing outside the limits excuses the jerk limit.
2. **Acceleration gets no worse:** `min(a_min, a0 + j t) ≤ a(t) ≤ max(a_max, a0 − j t)`. An excess is removed at
   least as fast as jerk `j` allows, and no new one is made.
3. **Velocity goes no further out than it must** (position control only):

       min(v_min, v0 − max(−a0, 0)²/(2j)) ≤ v(t) ≤ max(v_max, v0 + max(a0, 0)²/(2j)).

   The bracketed terms are the unavoidable excursion while removing `a0`. They use the full `a0²/(2j)` even
   when `a0` lies outside `[a_min, a_max]`: removing only the excess to the limit is not enough, because a
   recovery may have to carry the acceleration through zero to bring the settled speed inside, so the full
   formula is the valid envelope for every recovery.
4. **Ends within limits**, at `T_r`.
5. **Fastest:** `T_r` is the least duration of any motion satisfying 1–4.

The position during recovery is unconstrained.

**A recovery satisfying 1–4 always exists:** remove `a0` at full jerk, then stop with the velocity S-curve. The
velocity moves monotonically in each part and `0` is within `[v_min, v_max]`. That the least such `T_r` is attained
follows from compactness, as for the other problems. Both are in Lean (`Recovery.exists_recovery`,
`Recovery.recovery_isLeast`).

The fastest recovery is written out in three cases and their mirrors. If the velocity or the settled speed is above `v_max` and
`a0 ≥ a_min`, it lets the acceleration fall at full jerk to `a_min` and holds it until the velocity is `v_max`, and
`T_r = a0/j + τ`, where `τ` sheds the excess `Δ = v0 + a0²/(2j) − v_max`: `τ = √(2Δ/j)` if `2jΔ ≤ a_min²`, else
`τ = Δ/|a_min| + |a_min|/(2j)` (`Recovery.recovery_above`, provided the state at its end keeps `v_min`; the mirror is
`recovery_below`). If `a0 ≤ a_min` and the velocity `v₁ = v0 + (a_min² − a0²)/(2j)` reached when the acceleration
has risen to `a_min` is still at least `v_max`, it lets the acceleration rise at full jerk and holds `a_min`:
`T_r = (a_min − a0)/j + (v₁ − v_max)/|a_min|` (`Recovery.recovery_steep`, provided
`v_min ≤ v_max − a_min²/(2j)`; the mirror is `recovery_steep_neg`). If only the acceleration is outside (`a0 > a_max`,
settled speed at most `v_max`, velocity at its end at least `v_min`), `T_r = (a0 − a_max)/j`
(`Recovery.recovery_accel`; the mirror is `recovery_accel_neg`). When the velocity range is at least the speed
change of a ramp from the larger acceleration limit to zero, `v_max − v_min ≥ max(a_max, |a_min|)²/(2j)`, these
cases cover every state outside the limits: `Recovery.recoveryTime_isLeast` gives `T_r` for every state by cases
(`RecoveryCases.lean`). For a narrower velocity range no explicit profile is proved.

The program for one axis, its binary64 guarantees and the constants `ε_r = 2⁻⁵²`, `η_r = 2·2⁻¹⁰⁷⁴` for a fresh
recovery are in [recovery-1dof.md](recovery-1dof.md). That program covers less than this section asks: for a
narrower velocity range it returns no recovery but an error of its own, `ErrorVelocityRange`, which this spec does
not have. Here a narrow range recovers like any other (the case "very narrow `[v_min, v_max]` with large `a_max`"
below), so for those ranges the program does not meet this section, and proof obligation 2 stays open.

### The whole motion

Let `T_r` be the least duration satisfying conditions 1–4 (one scalar for all fastest recoveries). For each end state
`x_r` of a fastest recovery, let `T*(x_r)` be the optimum from `x_r` to the target under the limits (undefined if no
motion exists from `x_r`). The duration is `T = min (T_r + T*(x_r))` over those `x_r` for which `T*(x_r)` exists; if
there is none, the result is `ErrorInvalidInput`. The calculation returns a fastest recovery of duration `T_r` on
`[0, T_r]` followed by a time-optimal motion from a minimizing `x_r` on `[T_r, T]`. It reports `T_r` and `T`, so the
caller knows until when the limits may be exceeded; it does not report `x_r`, and `T_r` need not be a phase boundary
of the returned phase list. If several `x_r` attain the minimum, any of them may be returned (determinism guarantee 8
fixes the choice of one binary); `T_r` and `T` are the same. Uniqueness of `x_r` is not needed by the definition; an
explicit profile attaining `T_r` is proof obligation 2. After `T_r` every limit holds.

This is **not** claimed to be the fastest way from `x0` to the target: a slower recovery could give a shorter total.
The order of priorities is: get inside the limits as soon as possible, then be time-optimal.

In position control with `j_max = ∞` only the velocity state can be outside: decelerate at the limit toward the
range until it is reached, so `T_r = (v0 − v_max)/|a_min|` when `v0 > v_max`, or `(v_min − v0)/a_max` when
`v0 < v_min`. In velocity control with finite `j_max` only the acceleration state can be outside: `T_r =
(a0 − a_max)/j` when `a0 > a_max`, or `(a_min − a0)/j` when `a0 < a_min`; velocity is unrestricted in velocity
control. In velocity control with `j_max = ∞` nothing can be outside (`a0` is ignored and `af = 0` lies in the
limits), so `T_r = 0`. In position control with finite `j_max` the general conditions above apply (both velocity
and acceleration can be outside).

**Range:** the current state is any finite binary64 state (no separate `1e6` cap on `|a0|` or `|v0|` in either
control); limits are in `[1e-6, 1e9)` and the total trajectory duration must be at most `7e3 s`. Non-finite values,
limits outside the range, or a target outside the limits are `ErrorInvalidInput`; a recovery-plus-motion whose least
total duration exceeds `7e3 s` is `ErrorTrajectoryDuration`. If no motion to the target exists from any recovery end
state, `ErrorInvalidInput`. What an infinite or zero limit means for one joint is in
[unlimited-and-zero-limits.md](unlimited-and-zero-limits.md). The old `1e4` displacement cap is removed, so a longer main part is limited by the
`7e3 s` duration cap instead of the displacement range.

With many axes each axis recovers on its own; axis `i` in a synchronized group has the feasible set
`T_r,i + Feasibleᵢ(x_r,i)` over its fastest-recovery end states (or the union over them), and the group duration is
the least common element. In phase synchronization the fallback of many-axes-modes.md applies when any axis of the
group needs a recovery. `independent_min_durations` includes the axis's own recovery,
`min_x_r (T_r,i + T*(x_r,i))` over its fastest-recovery end states; for a kept rest the library spec's rule applies.

## 3. Minimum duration

Optional input `t_min ≥ 0`, in seconds. The answer is exact:

    T = min { t ∈ Feasible | t ≥ t_min },

the least feasible duration that is at least `t_min`, with `Feasible` the set for the axis or the synchronized group
(except for a controller recalculating from its stored state with `control` and target unchanged and `t_min` not
raised: then `t_min` is not applied again, whether a rest is kept or a fresh plan replaces it; section 2).
So `T = t_min` whenever `t_min` itself is feasible, and `T > t_min` only when `t_min` is blocked or below `T*`.

- It exists if a recovery applies (section 2, case 1) and the target passes its directional condition, or if the
  state and target both pass theirs without recovery: every long enough duration is then feasible, and feasible sets
  are closed. If the state's directional condition fails while a motion within the limits exists and `t_min` rules
  out all of them, the result is `ErrorInvalidInput` (section 2).
- It is `t_min` or a boundary point of a feasible set above `t_min`, so it is among `t_min` and the same finite
  candidates as the synchronized duration.
  Proved for several joints with limits per direction, from states within the limits to valid targets
  (`DirectionalSync.search_isLeast`): `T` exists and
  `T = min { x ∈ {t_min} ∪ candidates | x ≥ t_min and x passes }`, with the candidates and the test of section 1,
  *Several joints*. When `t_min` passes, `T = t_min` (`minDuration_of_passes`).
- With `None`, it applies to each axis on its own: `Tᵢ ≥ t_min`. It does not apply to disabled axes. With no enabled
  axis, `T = t_min`.
- With a recovery, it bounds the total: the main part is at least `max(0, t_min − T_r)`.
- For an unchanged target, it is not applied again when the controller recalculates from the stored state and `t_min`
  was not raised: both a kept rest and a fresh plan chosen in its place ignore `t_min`, so an unchanged target always
  arrives; a raised `t_min` applies as a new setting (section 2).

`t_min = 0` changes nothing. **Errors:** `t_min` negative, NaN or infinite: `ErrorInvalidInput`; `t_min > 7e3`:
`ErrorTrajectoryDuration` (the same duration cap also rejects a valid call whose least feasible duration exceeds
`7e3 s`). `t_min > 7e3` is a valid input for `validate_input`: it passes rule 1 (which does not check the cap)
and returns success unless another rule fails.

Over the reals a slower motion still obeys every limit and reaches the exact target at `T`. A returned binary64
trajectory meets the library spec's endpoint bounds `E_p, E_v` at its returned duration, which is within
`ε T + η` of the real `T` (guarantees 3 and 4); "at `T`" here is the real optimum, not a promise below those bounds.
Which of the motions of duration `T` is returned is free, except that an axis at rest at its target (defined in
many-axes-modes.md) stays there.

## 4. Durations as multiples of the control cycle

With `duration_discretization = Discrete`, the duration must be the real `T = k δ` for a whole number `k`, so that
the real target time is a control cycle. It needs the cycle time `δ`; in the online loop that is the controller's
constructed `δ`, and for standalone planning/validation it is the global input field (ignored in `Continuous`).

    k = min { k ∈ ℕ | k δ ∈ Feasible, k δ ≥ t_min }.

Here `δ` is the exact value of the binary64 input (`0.001` is not exactly one thousandth), and `k δ` is the exact
product. The output gives `k`. In the online loop the result is `Working` while the loop's cycle count is below `k`
and `Finished` from cycle `k` on; in this mode the count decides, not the sum of the rounded phases, which can differ
from `k δ` by up to `ε T + η`. `sample` is **not** overridden by the count: it follows the library spec's ordinary
rule using the returned trajectory's own phase sum `T = Σ d` (summed over the reals). Thus at a loop cycle with
count `m`, `sample(trajectory, m δ)` is the motion at `m δ` when `m δ < T`, and the held exact-target continuation
with `s = m δ − T` when `m δ ≥ T` (and at `t = 0` the library spec's `sample(0)` rule still returns the current
state as given). For a given returned trajectory that outcome is fixed; it is within `E_p, E_v` of the exact target
at `m δ` plus the motion's change over `|m δ − T| ≤ ε T + η`, and guarantee 6 of the library spec holds as usual.
In particular at the target cycle `m = k` (when `k > 0`), `sample` is the held target if the rounded phase sum ends
at or before `k δ`, and the motion if it ends after `k δ`; the result code is `Finished` either way by the count rule.

- **Existence:** as for `t_min`: when all long enough durations are feasible some multiple is; if a bounded
  within-limit set has no multiple meeting the requirement, `ErrorInvalidInput` (section 2).
- **Finite search:** `k` is `⌈x/δ⌉` for `x` equal to `t_min`, some `Tᵢ*`, or a right end of a blocked interval: if `k δ`
  is the least feasible multiple and `(k−1) δ` is at or above the lower bound, then `(k−1) δ` is infeasible for some
  axis, and that axis has a boundary point in `((k−1) δ, k δ]`.
  Proved for several joints with limits per direction, for `t_min ≥ 0` and `δ > 0`
  (`DirectionalSync.discrete_search`): `k` exists and is the least of the counts `⌈x/δ⌉`, for `x` equal to `t_min`
  or a candidate of section 1, with `k δ ≥ t_min` and `k δ` passing the test. So a program tests one duration per
  candidate at most.
- With `None`, each axis gets its own `kᵢ`. With a recovery, `T_r + T_main = k δ`.
- **Errors:** `k > 2⁵³` or `k δ > 7e3`: `ErrorTrajectoryDuration` (with `δ ≥ 1e-6` the old `k > 2⁵³` case is no
  longer reachable inside the `7e3 s` cap). Discretization without a `δ`: `ErrorInvalidInput`.
- **Kept rest:** with `t_min` not raised and `Discrete` and `δ` unchanged, a kept rest of an old trajectory lasts
  `(K − k_cycle) δ` by its old cycle count (old count `K` minus old cycle index `k_cycle`), and the returned `k` is
  `K − k_cycle`; if the library rest rule returns the fresh plan instead, that plan's `k` is the fresh plan's count
  (made without `t_min` if the target is unchanged and `t_min` was not raised). If `t_min` is raised or `Discrete` or
  `δ` changes, the rest does not qualify and the new setting applies (section 2).

## Guarantees

For every successful calculation:

1. **Limits:** within `[v_min, v_max]` and `[a_min, a_max]` at every instant of `[T_r, T]`, up to the solver's
   tight relative allowance from its spec (around `10^-15 · limit`, not the old `10^-12`), extended only per side by
   an effective limit raised within the state-acceptance tolerance `τ` (library spec), and at most relative `τ` plus
   that allowance beyond the given bounds; the jerk limit on all of `[0, T]`; bounds 2 and 3 of the recovery on
   `[0, T_r]`. A kept rest follows the library spec's rest exception.
2. **Recovery** is as fast as possible, within `ε_r T_r + η_r` for a fresh recovery; a kept rest begun during an old
   recovery retains its old remaining `T_r` as chosen by the library back-in-limits rule.
3. **Target** reached at `T`, within the library spec's `E_p, E_v`.
4. **Duration:** the returned `T` is within `ε T + η` of the real value defined above (for a kept rest, the library
   spec's rest bound when its back-in-limits time ties the fresh plan), and `T ≥ t_min` (except for an unchanged
   target recalculation from the stored state with `t_min` not raised, which ignores `t_min`, section 2).
5. **Discrete:** for a newly planned motion (including a fresh plan chosen in place of a rest) the returned `k` is
   exactly the `k` above; for a kept rest under unchanged `Discrete` settings it is the rest's count `K − k_cycle` (old
   cycle count minus old cycle index). There is no tolerance on `k`.
6. **Compatibility:** with `v_min = −v_max`, `a_min = −a_max`, a state within limits, `t_min = 0` and continuous
   durations, the result is that of the earlier specs.

`ε, η` are the library spec's proof-target constants (*Error-bound targets* there). `ε_r, η_r` in guarantee 2 are also
proof targets fixed by the recovery proof, finite explicit scale-aware functions of the input, relative and
ulp/underflow-floored, never a fixed absolute decimal below one ulp; until fixed, both bounds are proof obligations
rather than numeric promises. **The decision whether a within-limit motion exists is exact, never a tolerance**: a
recovery is never returned (fresh or compared against a kept rest) when a within-limit motion exists. Once the
recovery branch is fixed, its duration is only required to meet the `ε_r T_r + η_r` bound; until those constants are
fixed, a reference checker may use a numerically converged recovery optimum with explicitly stated tolerances.

## Proof obligations

1. The one-axis theorems again with `(v_min, v_max, a_min, a_max)`: existence under the new directional conditions,
   optimality, the envelope test, the closed form in the table, both symmetries, asymmetric braking. All proved
   with a jerk limit (section 1), and so are the least common duration of several joints and the straight line
   (*Several joints*, *A straight line of several joints*). Without a jerk limit the one-axis theorems are proved
   too (`Velocity1D`, `Ramp`), those for several joints for symmetric limits only. Open: a bound on the number of
   blocked intervals of one joint that does not depend on the number of rows (proved for symmetric limits at jerk
   limit `1` only, `Blocked.blocked_two`).
2. Recovery: the construction satisfies 1–4 with the full-`a0` bound; the least `T_r` is attained; an explicit
   profile of that duration for every case; the minimizing end state and explicit `ε_r, η_r` bounds. After `T_r`
   the limits can be kept.
3. Minimum and discrete durations: existence, and the finite candidate sets (which needs *every boundary point is a
   candidate root*, many-axes-modes.md). Proved for symmetric limits (`SyncSearch`) and for limits per direction
   (`DirectionalSync`), from states within the limits; after a recovery only existence is proved.
4. The binaries: all of the above down to floating point, with exact decisions of whether a within-limit motion
   exists, of `k` and of `t_min` feasibility.

## Cases to test

| Case | Expected |
|---|---|
| `j = ∞`, rest to rest, `D = 10`, `v_max = 1`, `a_max = 1`, `a_min = −2` | `T = 10.75` |
| the same with `D = −10`, `v_min = −0.5` | `T = 20.375` |
| mirrored and time-reversed inputs, random asymmetric limits | equal `T` |
| `v_min = −v_max`, `a_min = −a_max` | the symmetric answer |
| `v_min = 0`, `a_min` positive, NaN | `ErrorInvalidInput` |
| `v0 = 2`, `a0 = 0`, `v_max = a_max = j = 1`, symmetric | `T_r = 1.5`, ending at `v = 1`, `a = −1` |
| `v0 = 0`, `a0 = 2`, same limits | `T_r = 3.5`, ending at `v = 1`, `a = −1`, peak velocity `2` |
| very narrow `[v_min, v_max]` with large `a_max` | recovery does not overshoot the other side |
| current state outside both velocity and acceleration limits, opposite signs | passes guarantee 1 |
| settled speed inside the limits: `v = v_max` or `a = a_max`; 1 ulp outside; `1e-9` relative outside | `T_r = 0`; `T_r = 0`; tiny positive `T_r` |
| `v0 = 0.9`, `a0 = 1`, `v_max = a_max = j = 1`, target `0.05 s` ahead on the jerk `−1` ramp, `t_min = 2` | `ErrorInvalidInput`: a motion within limits exists (`0.05 s`), so no recovery past the limit for a timing setting |
| an axis late in its motion with settled speed past a limit, in a `Time` group whose other axis gets a longer target and no common duration within limits | `ErrorInvalidInput`; no recovery past the limit for the group requirement |
| late in a trajectory that arrives at `v_max` with `af > 0`, `a_max` doubled, same target | `T_r = 0`, no longer than the rest of the old motion |
| late in a trajectory, same target, `t_min` unchanged and rest shorter than `t_min` | rest returned; `t_min` not applied again |
| late in a trajectory, same target, `t_min` raised above the rest | rest not kept; new plan meets the new `t_min` or `ErrorInvalidInput` |
| late in a trajectory, same target, Continuous switched to `Discrete` mid-motion | rest not kept; new plan gives a multiple of `δ` or `ErrorInvalidInput` |
| old trajectory in `Discrete`, cycle `k < K`, same target, `Discrete` and `t_min` unchanged | rest lasts `(K − k) δ` by cycle count, no recovery |
| `j_max = ∞`, `v_max = a_max = 1`, `v0 = 1000`, `D = 1` | `ErrorTrajectoryDuration`: the recovery plus main motion exceeds `7e3 s` (the old `|pf − p_r| ≤ 1e4` cap is removed) |
| axis at rest at its target, slower duration required (`t_min` or group) | stays at target |
| target outside the limits | `ErrorInvalidInput` |
| `j = ∞`, `D = 0`, `v0 = vf = 1`, `v_max = a_max = 1`, `t_min = 1` | `T = 4` |
| the same, `t_min = 0`, `Discrete`, `δ = 0.75` | `T = 0`, `k = 0` |
| the same, `t_min = 1`, `Discrete`, `δ = 0.75` | `k = 6`, `T = 4.5` |
| `t_min` in a feasible stretch; at each end of a blocked interval; 1 ulp inside it | `t_min`; `t_min`; the right end |
| `T*` exactly a multiple of `δ`, and 1 ulp above one | `k = T*/δ`; the next `k` |
| `t_min` negative or non-finite; `Discrete` without `δ`; huge `k` | the listed error |

## Open questions

- **Recovery comparison.** For one axis the comparison of the recovery itself is in
  [recovery-1dof.md](recovery-1dof.md#comparison-with-ruckig): where Ruckig returns a trajectory it is within the
  limits from `T_r` and keeps bounds 2 and 3, and for 4.9 % of the runs it returns an error. The total time, the
  end state of the recovery and several axes have not been compared.
- **Joint optimality.** Whether the two-part motion can be beaten by a motion satisfying 1–3 throughout with a later
  entry is expected in some cases and not characterized.
- **Uniqueness** of the state at the end of a fastest recovery is not proved and is not required: the definition of
  `T` takes a minimum over them, so `T_r` and `T` do not depend on it; an implementation must find a minimizing end
  state (determinism fixes its choice).
- **Noise at a limit.** Past `τ`, a small excess is recovered. `T_r` itself can jump: once the settled speed is past a
  limit and no motion exists, it is at least `|a0|/j`. Near a jump of `T*` the following motion can also differ a lot
  from the one computed from inside. With `t_min`, a changed target or a raised `t_min` restarts `t_min`; an unchanged
  target with `t_min` not raised ignores it (library rest rule), while a measured state that keeps changing with a
  target/`t_min` that keeps requiring it can hold the axis back forever and never arrive.
- **Exact decisions** of whether a within-limit motion exists, of `k` and of feasibility at `t_min` need comparisons
  with algebraic numbers; see many-axes-modes.md.
- **Discrete with `None`:** each axis on a multiple of `δ` is a choice of this spec.
