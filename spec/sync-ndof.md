# Time-synchronized motion of many axes, from arbitrary states

Any number of axes move at the same time, each with its own limits and its own
start and target states, and all of them finish at the same time. This is the
problem Ruckig solves for many degrees of freedom through its public API. Here
it is specified over the reals and its core is proved in Lean. No program and
no Ruckig comparison are built in this run (see the end).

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
`|v0ᵢ + a0ᵢ|a0ᵢ|/(2Jᵢ)| ≤ Vᵢ`, `|vfᵢ − afᵢ|afᵢ|/(2Jᵢ)| ≤ Vᵢ`) give each axis
*some* feasible duration (`PositionJerkGeneral1D.fastest_isLeast`), but no
single duration that works for all axes at once; with blocked intervals,
whether the feasible sets meet is a genuine question about the data. This
run does not decide it (see "What is proved and what is not").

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
arbitrary states it is not.

This case actually occurs (worked out by hand here; it is not proved in
Lean). Let axis 1 have `D = 0`, `v0 = vf = 0`, `a0 = af = 1` and
`V = A = J = 1`: it is feasible at `T = 0` (so `T*₁ = 0`) and at `T = 4`,
but at no duration in `(0, 4)`, by the velocity-endpoint gap above. Let
axis 2 be rest to rest with `D = V = A = J = 1`: its fastest time is
`T*₂ = 4·(1/2)^{1/3} ≈ 3.17`, and being rest to rest it is feasible at every
later duration (waiting at rest, as in the next section). So `4` is a common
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

Not proved, and not part of this run:

- **When the intersection is nonempty.** No sufficient condition on the
  per-axis data for a common duration to exist is proved here; the results
  above except the rest-to-rest ones take nonemptiness as a hypothesis.
  (Rest to rest is a case where a common duration — the maximum of the
  fastest times — is constructed.)
- **That the inequality `maxᵢ T*ᵢ ≤ T_sync` can be strict.** Strictness is
  shown by example, not proved in Lean: the two-axis example above (an axis
  feasible at `0` and `4` but not in between, against a rest-to-rest axis
  with fastest time `≈ 3.17`) gives `T_sync = 4 > maxᵢ T*ᵢ`, worked out by
  hand only.
- **A closed form for `T_sync`.** There is no formula, root enumeration or
  algorithm for the least common duration in general, and no claim that it
  is a root of any particular per-axis equation. The one-axis closed form
  (`tClosed`, the least envelope root) does not by itself give a common
  closed form, precisely because of blocked intervals.
- **Anything numerical.** No Rattle crate, no float bounds, no reference
  implementation, and no Ruckig comparison (next section) are built here.

## Ruckig comparison (future, not built in this run)

Ruckig's public API solves exactly this problem for many degrees of freedom:
one `Ruckig<DoFs>` with a position-control `InputParameter<DoFs>` whose
current and target positions, velocities and accelerations and whose
`max_velocity`, `max_acceleration` and `max_jerk` are vectors with one entry
per axis. It time-synchronizes the axes and `Trajectory::get_duration()`
returns the synchronized duration — a single number for the whole input, not
the per-axis optima. (The existing harness in `oracle/ruckig/` uses only
`Ruckig<1>`; nothing multi-axis is added in this run.)

When the comparison is built, it will work like the one-axis comparisons:

1. Generate seeded many-axis cases: a number of axes, each with its own
   `(D, v0, a0, vf, af, V, A, J)` drawn in the ranges of the one-axis
   `pjgeneral` cases, plus edge cases built to put one axis's fastest
   candidate inside another axis's blocked interval.
2. Feed each case to Ruckig **once, as one multi-DoF input** — never as `n`
   separate one-DoF calls, whose maximum duration would only reproduce
   `maxᵢ T*ᵢ` and miss synchronization — and record the result value and
   `get_duration()`.
3. Compare against an independent reference for `T_sync` implementing this
   spec (the least element of the intersection of the per-axis feasible
   sets), and check that at the returned duration every axis's final
   position, velocity and acceleration match its target (sampled through
   `at_time`, as the one-axis harness does), with the strict checker and
   tolerances of the one-axis runs, and with any disagreement recorded here
   as a known difference rather than silently accepted.

That comparison, the harness extension it needs and any reference solver are
future work; this run only fixes the statement they will be checked against.
