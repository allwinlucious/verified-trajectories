# Time-synchronized motion of many axes, from arbitrary states

Any number of axes move at the same time, each with its own limits and its own
start and target states, and all of them finish at the same time. Here the
problem is specified over the reals and its core is proved in Lean. A numerical
reference and a Ruckig comparison are built (see the end). The program
[`moving_axes`](../rattle/moving_axes/) constructs the synchronized motions when every
end acceleration is zero, proved against [fixed-duration.md](fixed-duration.md), and
[`moving_axes_general`](../rattle/moving_axes_general/) for any end accelerations, proved against
[fixed-duration-general.md](fixed-duration-general.md).

## Accepted input range and errors (implemented)

The real-number theorems in this file hold for any positive limits. A finite solver and the reference
must accept each axis's limits in `[L_LO, 1e9)` with `L_LO = 1e-6` (retained because the one-axis
arithmetic and root proofs need limits bounded away from zero), finite states satisfying the
problem's state conditions and directional conditions, and a common trajectory duration `T_sync` at
most `7e3 s`. Non-finite values, limits outside the range, endpoint states outside the limits, or
inputs for which the common feasible set is empty are `ErrorInvalidInput`; a valid group whose least
common duration exceeds `7e3 s` is `ErrorTrajectoryDuration`.

**Range and accuracy status.** Accuracy bounds inherit the relative/ulp-floored rule of the one-axis
specs: fixed absolute decimals that binary64 cannot hold at `1e9` are replaced by bounds relative to
the values and duration, as classified in `docs/wide-limit-bounds.md`. The current one-axis binaries
`moving_axes` and `moving_axes_general` accept this range. The numerical reference and its generated cases still use
the old narrower scales (for example limits up to `1e6` from the one-axis general reference);
extending them is part of the work in `docs/input-range-work.md`.

## The problem

Fix a finite number of axes, indexed by `i` (in Lean, `i : Fin n` with
`n ≥ 1`). Axis `i` must move from `(p0ᵢ, v0ᵢ, a0ᵢ)` to `(pfᵢ, vfᵢ, afᵢ)`
under its own positive symmetric limits: velocity `Vᵢ`, acceleration `Aᵢ` and
jerk `Jᵢ`. Write `Dᵢ = pfᵢ − p0ᵢ`. A motion of axis `i` of duration `T` is
exactly a `Motion` of the
[one-axis general problem](position-jerk-general-1dof.md): an acceleration
`a` on `[0, T]` with

    a(0) = a0ᵢ,   a(T) = afᵢ,    |a(t)| ≤ Aᵢ,   |a(t) − a(s)| ≤ Jᵢ |t − s|,
    v(t) = v0ᵢ + ∫₀ᵗ a,         v(T) = vfᵢ,    |v(t)| ≤ Vᵢ,
    p(t) = p0ᵢ + ∫₀ᵗ v,         p(T) = pfᵢ.

The axes share only the duration. A **synchronized motion** at duration `T`
is a choice of such a motion for every axis, all with the same `T`, and the
**synchronized optimum** `T_sync` is the least duration at which one exists,
when such a duration exists at all.

## Feasible durations of one axis

For axis `i`, the **feasible-duration set** is

    Feasibleᵢ = { T | ∃ a, Motionᵢ(T, a) },

with `Motionᵢ` as above (`Trajectories.SyncGeneral.Feasible`). Every element
is `≥ 0`, since a motion requires `T ≥ 0`. Let `T*ᵢ` be the least element of
`Feasibleᵢ` when it has one (`Trajectories.PositionJerkGeneral1D.tStar`).
By `PositionJerkGeneral1D.fastest_isLeast_of_nonempty`, if `Aᵢ, Jᵢ > 0`, the
endpoint accelerations are in bounds and some motion of axis `i` exists at
all, then `T*ᵢ` is attained and is the least feasible duration of that axis.

Two facts about `Feasibleᵢ` drive everything below, and they pull in opposite
directions:

- **`Feasibleᵢ` is closed.** If durations `Tₖ ∈ Feasibleᵢ` converge to `T`,
  then `T ∈ Feasibleᵢ`: a motion exists at the limit duration, not only
  arbitrarily close to it. This is
  `Trajectories.PositionJerkGeneral1D.closed_feasible` with the duration as
  the variable and the displacement fixed (the proof is recalled in the
  one-axis spec: extend accelerations constantly outside `[0, T]`, use
  compactness of the bounded Lipschitz controls, and project). In Lean this
  is `Trajectories.SyncGeneral.feasible_closed`, needing only `Jᵢ > 0`.

- **`Feasibleᵢ` need not be an interval.** In general it is *not* true that
  every `T ≥ T*ᵢ` is feasible. Durations above the fastest time can be
  **blocked**: at such a `T` the velocity and acceleration endpoints may
  admit no profile at all, or every admissible profile may cover a
  displacement different from `Dᵢ` — in the language of the one-axis spec,
  `T` fails the `Allowed` test (`VelocityState1D`'s lower bound, or
  `Dᵢ ∈ [L(T), U(T)]` for the attained displacement envelopes). The one-axis
  spec's example already shows gaps for the velocity endpoints alone: with
  `a0 = af = A = J = 1` and `v0 = vf = 0`, no duration in `(0, 4)` admits any
  profile, whatever the displacement. Blocked intervals are the reason
  synchronization from arbitrary states is not just "take the slowest axis".

## The synchronized optimum

Define

    T_sync = min ⋂ᵢ Feasibleᵢ,

the least common feasible duration (`Trajectories.SyncGeneral.tSync` is the
infimum of the intersection; the theorem below says it is a minimum).
`tSync` is meaningful only when the intersection is nonempty; otherwise it
is `0` by Mathlib's convention (`sInf ∅ = 0` for the reals).

**Why the minimum exists.** Each `Feasibleᵢ` is closed, and an intersection
of closed sets is closed, so `⋂ᵢ Feasibleᵢ` is closed
(`Trajectories.SyncGeneral.common_closed`). If the intersection is nonempty
and there is at least one axis, it is bounded below by `0` — any element of
it is a feasible duration of the first axis, hence nonnegative. A nonempty
closed set of reals that is bounded below attains its infimum
(`IsClosed.isLeast_csInf` in Mathlib). Therefore the intersection has a
least element, and that element lies in every `Feasibleᵢ`: at `T_sync` every
axis has a motion of exactly duration `T_sync`. In Lean:
`Trajectories.SyncGeneral.sync_isLeast` and
`Trajectories.SyncGeneral.sync_attained`, under the hypotheses `Jᵢ > 0` for
all axes and `(⋂ᵢ Feasibleᵢ).Nonempty`.

Nonemptiness of the intersection is a hypothesis, not a conclusion. The
directional conditions of the one-axis problem (endpoint speeds and
accelerations in bounds, and the settled-speed conditions
`|v0ᵢ + a0ᵢ|a0ᵢ|/(2Jᵢ)| ≤ Vᵢ`, `|vfᵢ − afᵢ|afᵢ|/(2Jᵢ)| ≤ Vᵢ`) give each axis *some*
feasible duration (`PositionJerkGeneral1D.fastest_isLeast`), but no single
duration that works for all axes at once; with blocked intervals, that the
feasible sets meet does not follow from that alone. It does follow, under
the same conditions on every axis, because each axis has every long enough
duration (`Trajectories.ManyAxes.sync_exists_isLeast`).

**Why `T_sync` can exceed `maxᵢ T*ᵢ`.** Since `T_sync` is feasible for axis
`i`, and `T*ᵢ` is the least duration feasible for that axis,
`T*ᵢ ≤ T_sync` for every `i`, hence

    maxᵢ T*ᵢ ≤ T_sync

(`Trajectories.SyncGeneral.max_tStar_le_tSync`; the per-axis existence it
needs comes for free, because a common duration is in particular a duration
of each axis). The inequality can be strict. `M = maxᵢ T*ᵢ` is the fastest
time of the slowest axis, but every *other* axis must also have a motion of
duration exactly `M`. If `M` falls in a blocked interval of some faster
axis — the axis is feasible at its own `T*ᵢ` and again at some later times,
but not at `M` — then `M` is not a common duration, and the least common
duration is the first time at or after `M` that lies in *every* feasible
set, which is later than `M`. Taking the maximum of the individual optima
would be correct only if every feasible set were upward closed, and from
arbitrary states it is not. The reference below finds such cases in
practice: 600 of the 10,000 generated cases have `T_sync > maxᵢ T*ᵢ`
(largest excess ≈ 28.29 s), and Ruckig agrees on all of them.

This case actually occurs (`Trajectories.ManyAxes.blocked_jerk_common`
proves that `4` is the least common duration of the two axes below, although
the first can finish at `0` and the second in `16/5`; the other figures are
worked out by hand). Let axis 1 have `D = 0`, `v0 = vf = 0`, `a0 = af = 1`
and `V = A = J = 1`: it is feasible at `T = 0` (so `T*₁ = 0`) and at
`T = 4`, but at no duration in `(0, 4)`, by the velocity-endpoint gap above. Let
axis 2 be rest to rest with `D = V = A = J = 1`: its fastest time is
`T*₂ = 4·(1/2)^{1/3} ≈ 3.17`, and being rest to rest it is feasible at every later
duration (waiting at rest, as in the next section). So `4` is a common
duration, no duration in `[T*₂, 4)` is — axis 1 blocks all of it — and
`T_sync = 4 > maxᵢ T*ᵢ ≈ 3.17`.

## The rest-to-rest special case

The earlier result [`lean/Trajectories/Sync.lean`](../lean/Trajectories/Sync.lean)
is this problem with two simplifications at once: every axis is rest to rest
(`v0 = vf = 0`, and there is no acceleration state), and there is no jerk
limit — a motion there is a velocity profile under velocity and acceleration
limits (`Position1D.Moves`). In that world each feasible set is exactly
`[T*ᵢ, ∞)` (`Position1D.exists_moves_iff`: a motion of duration `T` exists
iff `T ≥ T*ᵢ`), so the intersection is `[maxᵢ T*ᵢ, ∞)` and its least element
is `maxᵢ T*ᵢ` (`Sync.allMove_isLeast`). Read through the definitions above,
that is the statement "`Feasibleᵢ = [T*ᵢ, ∞)` for all `i`" makes the blocked
phenomenon disappear and collapses `T_sync` to the maximum.

For the jerk-limited problem with all endpoint velocities and accelerations
zero, the same conclusion holds, but `Sync.lean`'s statements do not apply:
its motions are a different type (no jerk bound, acceleration given by a
velocity profile). `Trajectories.SyncGeneral.sync_isLeast_of_rest` proves it
directly. An axis meets any longer duration by waiting at rest
(acceleration `0`, which rest endpoints allow) for the difference and then
running its fastest motion, joined by `BoundaryMotion.join`; hence every
duration `≥ T*ᵢ` is feasible, the maximum of the `T*ᵢ` is a common duration,
and no smaller one is. Consequently
`Trajectories.SyncGeneral.tSync_eq_max_of_rest`: rest to rest,
`T_sync = maxᵢ T*ᵢ`, with the jerk-limited `tStar` of
`PositionJerkGeneral1D` (which for zero endpoint accelerations agrees with
`PositionJerkState1D.tStar`, by `tStar_zero_accel`).

## What is proved and what is not

Proved in Lean (`lean/Trajectories/SyncGeneral.lean`), with no `sorry` and
only the standard axioms (`scripts/CheckAxioms.lean`):

- `feasible_closed`: every `Feasibleᵢ` is closed (given `Jᵢ > 0`).
- `common_closed`: the common feasible set is closed.
- `sync_isLeast`: if the common feasible set is nonempty (and `n ≥ 1`), it
  has a least element, namely `T_sync = sInf ⋂ᵢ Feasibleᵢ`.
- `sync_attained`: at `T_sync`, every axis has a motion of exactly that
  duration.
- `max_tStar_le_tSync`: `maxᵢ T*ᵢ ≤ T_sync` (given `n ≥ 1`, a nonempty
  common feasible set, positive acceleration and jerk limits and in-bounds
  endpoint accelerations).
- `sync_isLeast_of_rest` and `tSync_eq_max_of_rest`: rest to rest,
  `T_sync = maxᵢ T*ᵢ`.

Proved in `lean/Trajectories/ManyAxes.lean`:

- `sync_exists_isLeast`: the directional conditions on every axis make the
  intersection nonempty, so `T_sync` exists and is its least element.
- `blocked_jerk_common`: `maxᵢ T*ᵢ ≤ T_sync` can be strict (the two-axis
  example above).

Not proved:

- **A closed form for `T_sync`.** There is no formula for the least common
  duration in general. The one-axis closed form (`tClosed`, the least
  envelope root) does not by itself give a common closed form, precisely
  because of blocked intervals. **Since proved** in
  `lean/Trajectories/SyncSearch.lean`: under the directional conditions
  `T_sync` is the least of the finitely many candidate roots that is at least
  every `T*ᵢ` and passes an explicit test on every axis
  (`tSync_isLeast_search`). The test is `FixedDuration.feasible_iff`: explicit
  comparisons of numbers given in closed form with square roots, and
  `common_motion` writes down each axis's motion at that duration. At jerk
  limit `1`, from the first duration that is steady in both directions (for
  the furthest motion and for its mirror), an axis's durations without a
  motion are two intervals at most (`Blocked.blocked_two`); before that their
  number is not bounded by a theorem. This is
  a search over explicit candidates over the reals. The reference in the
  next section is still a numerical candidate scan, not a closed form and not
  a proved program.
- **A program for nonzero end accelerations, with float bounds.** For zero
  end accelerations [`moving_axes`](../rattle/moving_axes/) is built, proved
  against [fixed-duration.md](fixed-duration.md). No Rattle crate or float
  bounds are built for nonzero end accelerations. A numerical reference
  implementation and a Ruckig comparison cover the general case
  (next section).

## Ruckig comparison

Ruckig's public API solves exactly this problem for many degrees of freedom.
The harness in `oracle/ruckig/` has a `sync` kind that feeds each case to
Ruckig **once, as one multi-DoF input** (`Ruckig<DynamicDOFs>` with a
position-control `InputParameter<DynamicDOFs>`, one entry per axis in the
current and target positions, velocities and accelerations and in
`max_velocity`, `max_acceleration` and `max_jerk`) — never as `n` separate
one-DoF calls, whose maximum duration would only reproduce `maxᵢ T*ᵢ` and
miss synchronization. It uses Ruckig's default (time) synchronization and
records the result value, `Trajectory::get_duration()` — a single number
for the whole input, not the per-axis optima — and every axis's final
position, velocity and acceleration sampled through `at_time`.

The reference [`tests/check.py`](../tests/check.py) mirrors the Lean
statement. Per axis it evaluates exactly the feasibility test of
`PositionJerkGeneral1D.exists_motion_iff` (its `Allowed`): the
velocity-endpoint lower bound (`VelocityState1D.tStar ≤ T`, checked through
the envelope construction) and `D ∈ [L(T), U(T)]` for the attained
displacement envelopes, with `U` built as in
`PositionJerkContact1D.Domain.upper` (the falling line's intercept is
chosen so the extended peak velocities from both ends agree; a physical
peak above the speed cap is shortened to a cruise at the cap) and `L` by
reflection. This is `SyncGeneral.Feasible i` at duration `T`. Each axis's
`T*ᵢ` is the one-axis reference (`pjgeneral.t_star`, the Decimal envelope
roots). `T_sync` is then the least `T ≥ maxᵢ T*ᵢ` feasible for every axis —
the least element of `⋂ᵢ Feasibleᵢ`, i.e. `SyncGeneral.tSync` as shown to
be a minimum by `sync_isLeast`. The scan is finite: the least such `T` is
either `maxᵢ T*ᵢ` itself or the end of a blocked interval of some axis, and
a blocked interval ends where an envelope meets `D`, so the reference
verifies, in increasing order, `maxᵢ T*ᵢ` and every axis's envelope-contact
times (`pjgeneral.upper_times`, both envelopes) at or above it, and takes
the first time feasible for all axes. Rest to rest this reduces to
`maxᵢ T*ᵢ`, as `tSync_eq_max_of_rest` proves; the reference's self-test
also asserts that special case directly. The envelope test itself is evaluated in binary64
(bisection on the falling line's intercept), so near an envelope contact
it is a numerical test at the tested scales, not an exact decision
procedure; the contact times and per-axis optima it is anchored to are
the 50-digit Decimal ones of the one-axis reference.

CI generates 10,000 seeded cases (`random.Random(7)`): 2 to 6 axes each,
3,000 rest-to-rest, 4,000 with arbitrary states drawn in the ranges of the
one-axis `pjgeneral` cases (endpoint states sampled so the settled-speed
conditions hold), 2,000 mixed rest/arbitrary with mixed limits, 994 built
to put a rest axis's fastest time inside the worked example's blocked
interval `(0, 4)`, and the worked example itself, its swapped and
three-axis forms, and identical-state cases. It then runs the harness and
`tests/check.py sync --oracle --strict`. The checker requires success, every axis's
final position, velocity and acceleration within `10⁻⁸` of its target, and
the duration within the relative tolerance of jerk-limited moving states `1000 · 2⁻⁵²` of `T_sync`
(exact zero at zero time). On the 10,000 cases: 3 known differences, 0
unexpected differences, worst relative error `8.50222 × 10⁻¹⁶` for
`T_sync > 0`. 600 cases have `T_sync > maxᵢ T*ᵢ` (largest excess
≈ 28.29 s) and Ruckig agrees on all of them; the worked example gives
`T_sync = 4 > maxᵢ T*ᵢ ≈ 3.17` in both the reference and Ruckig.

The one known difference is carried over from the one-axis general phase.
An axis with `D = v0 = vf = 0`, `a0 = af = V = A = J = 1` is already at its
target state, so its optimum is zero; Ruckig instead returns 4 s, the
first positive duration allowed by the acceleration integral (jerk −1
then +1 for two seconds each, with zero final position and velocity and
final acceleration 1). The three generated cases built only from such
identical-state axes (alone, with a rest axis at zero displacement, and
duplicated) have `T_sync = 0` in the reference and 4 s in Ruckig, with
every axis ending on target. The checker accepts only this exact form —
zero synchronized optimum, Ruckig duration exactly 4, every axis an
identical state (`D = 0`, `v0 = vf`, `a0 = af`) including the axis above,
and all endpoints on target — and counts anything else as unexpected.
