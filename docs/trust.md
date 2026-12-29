# What is proved, and what you have to trust

The proofs are checked by machine. This page lists what is proved, crate by crate, what the proofs rest on and what they leave
out. The promises to a caller, with all tolerances, are in [the specification](../spec/motion.md). A longer list, kept
outside the repository, is on the
[wiki](https://github.com/allwinlucious/verified-trajectories/wiki/Limitations-and-Threats-to-Validity).

## What is proved, crate by crate

Fifteen solver crates, one Bazel package each. [The library](library.md) uses all of them.

| Crate | Functions |
|---|---|
| [`velocity`](../rattle/velocity/) | `fastest`, `with_duration` |
| [`position`](../rattle/position/), rest to rest, and velocity under a jerk limit without accelerations at the ends | `fastest`, `between`, `with_duration` |
| [`position_jerk`](../rattle/position_jerk/), the 7-phase profile, rest to rest | `fastest` |
| [`brake`](../rattle/brake/), the guaranteed stop | `stop` |
| [`velocity_state`](../rattle/velocity_state/), velocity from any state, and position from any state without a jerk limit | `fastest`, `between`, `fastest_directional`, `stop_directional` |
| [`position_jerk_general`](../rattle/position_jerk_general/), jerk-limited position from any state | `fastest` |
| [`position_jerk_directional`](../rattle/position_jerk_directional/), the same with separate limits in each direction (`v_min`, `v_max`, `a_min`, `a_max`), which the library uses for a joint that waits for no other | `fastest` |
| [`recovery`](../rattle/recovery/), the [fastest way back](../spec/motion.md#promise-the-way-back-is-the-shortest-of-its-kind) inside the limits from a state outside them | `recover` |
| [`unlimited`](../rattle/unlimited/), one joint with a limit left out or set to zero: a layer over `velocity_state` and `position_jerk_general` | `position`, `trapezoid`, `velocity` |
| [`queries`](../rattle/queries/), the least and greatest position of a planned motion, also of a joint in a group, when it is at a position or has a speed, and its phases | `motion_extrema`, `motion_first_time_at`, `motion_first_time_at_speed`, `motion_phases` |
| [`multi_axis`](../rattle/multi_axis/), several axes from rest to rest | `together`, `straight` |
| [`fixed_duration_general`](../rattle/fixed_duration_general/), one joint in exactly the given duration, any end accelerations; with separate limits in each direction two rows in binary64 under the cap on the acceleration limits that the move needs, which pass an exact test of the duration, the limits and the end, or that no motion of exactly the duration ends near the target; the library asks it for the joints of a group | `fixed`, `directional` |
| [`fixed_duration_state`](../rattle/fixed_duration_state/), one joint in exactly the given duration, without a jerk limit or controlled by velocity, then also with a limit for each direction | `fixed`, `step`, `step_both` |
| [`durations`](../rattle/durations/), several joints of all kinds in any state, with a minimum duration or in whole control cycles | `minimum`, `cycles` |
| [`moving_axes_general`](../rattle/moving_axes_general/), several moving joints together, any end accelerations; with separate limits in each direction for some joints the first binary64 duration that no joint rules out, with the answer of `directional` for each joint ([spec](../spec/motion.md#promise-the-program-for-several-joints-with-limits-per-direction); in the library `durations` asks each such joint by itself) | `moving`, `together` |

The library is in the crates over them: [`motion`](../rattle/motion/) is the one-axis library over
the solvers, [`controller`](../rattle/controller/) the control loop and protective stop over it,
[`joint_modes`](../rattle/joint_modes/) several joints with a mode each,
[`joint_loop`](../rattle/joint_loop/) the control loop and protective stop for those,
[`durations`](../rattle/durations/) also the common duration of joints that begin at different times,
[`shared_motion`](../rattle/shared_motion/) the state of a joint of a group at a time,
[`group_motion`](../rattle/group_motion/) all joints of a group together,
[`outside`](../rattle/outside/) a start outside the limits for one joint, over `motion` and `recovery`,
[`outside_joints`](../rattle/outside_joints/) the same for several joints, over `joint_modes`
(these two are described in
[starting outside the limits](../spec/motion.md#4-starting-outside-the-limits)), and
[`ffi`](../rattle/ffi/) the C interface of `motion`, `controller`, `joint_modes` and `joint_loop`. The contracts of `ffi` say that each C function gives the library's
answer.

The solvers in this list are each proved against the contract in `specs/Lib.antt` of their crate: limits in `[1e-6, 1e9)`, durations at most `7e3 s`, the stated
errors, and bounds that are a share of the motion or of the limits. What each takes besides:

- [`velocity`](../rattle/velocity/): any finite velocities.
- [`position`](../rattle/position/): any finite `D ≥ 0`, or any two finite ends, which are two velocities under a jerk limit.
- [`position_jerk`](../rattle/position_jerk/): any finite `D ≥ 0`.
- [`brake`](../rattle/brake/): every finite state from which a stop within the
  limits exists. It takes one limit for both directions.
- [`velocity_state`](../rattle/velocity_state/): any finite velocities, end accelerations within the limit. It also takes an acceleration limit for each direction (`fastest_directional`, which
  the library uses for one joint), each kept with [its own allowance](#two-acceleration-limits-of-very-different-size). Its
  [`stop_directional`](../spec/motion.md#promise-a-stop-keeps-the-speed-limits-exactly) is the protective stop
  with a velocity and an acceleration limit for each direction (the library uses it too): the velocity stays
  within its limits at every instant, with no allowance.
  Its `between` is position control without a jerk limit, proved against
  [position without a jerk limit](math.md#the-ramp-problem) for an exact displacement. It requires inputs that
  are already checked: limits in `[1e-6, 1e9)`, finite end velocities within the velocity limit. `fastest(0, v0, D, vf, v_max, a_max)` is the same for a
  binary64 `D`, takes any six words and refuses the invalid ones.
- [`position_jerk_general`](../rattle/position_jerk_general/): any finite `D`, end states within the limits from which every
  displacement can be reached. It also answers
  the moves without an acceleration at either end.
- [`fixed_duration_general`](../rattle/fixed_duration_general/) and [`moving_axes_general`](../rattle/moving_axes_general/)
  ([what they promise](../spec/motion.md#one-joint-in-a-given-duration)): any finite `D`, end states within the limits
  from which every displacement can be reached, and truthful errors. Every allowed error is a share of `P T²`, with
  the acceleration `P` that the motion needs, and never more than a share of `V T`. The common duration is at most one binary64 number later than the optimum, and can be earlier, because targets are met within a tolerance. The search for it
  makes at most 16 moves for each joint.
- [`recovery`](../rattle/recovery/): any finite state,
  limits per direction, a velocity range that holds a ramp from either acceleration limit to
  zero (`ErrorVelocityRange` otherwise).
- [`unlimited`](../rattle/unlimited/): speed and acceleration
  limits may also be infinite, from 1e9 on or zero, and the jerk limit infinite or zero. An answer is the fastest under the real limits. `ErrorLimitRange` is the answer for a jerk limit from 1e9
  on, such an acceleration limit without a jerk limit, a positive limit below 1e-6, a constant speed or acceleration outside `[1e-6, 1e9)`, and a limit that is
  not there where a motion that fast might reach 1e9. With a zero limit it decides exactly whether the joint is there, keeps its speed or acceleration until it
  is, or cannot get there. Every input has one kind, from an ordered table, and the contract allows only the answers of that kind.
- [`multi_axis`](../rattle/multi_axis/): any finite distances. Its durations agree within a factor `1 + 2⁻⁵²` plus `2⁻¹⁰⁷⁰ s`, not exactly.
  The proof of the least time is about the distances `target − start` rounded to binary64, not the exact ones.

### One contract in words: velocity control

The contract of [`velocity`](../rattle/velocity/specs/Lib.antt), over IEEE 754 binary64 and exact rationals:

- `fastest`: finite results; `a_min ≤ a ≤ a_max` exactly; `0 ≤ t ≤ 7e3`; `|v0 + a·t − vf| < max(1e-8,
  8·2⁻⁵³·max(|v0|, |vf|))` as computed in `f64`; and it moves the right way. A move that takes more than `7e3 s`
  is refused with `ErrorTrajectoryDuration`.
- `with_duration`: `t = t_f` exactly; the limits hold up to a relative `2⁻⁵⁰`; the target is reached within the
  same bound; and it returns a profile whenever the exact quotient `(vf − v0)/t_f` is within the limits.

The proofs ([`rattle/velocity/proofs/`](../rattle/velocity/proofs/)) bound every rounding, underflow included.
`bazel build //...` checks them and builds the binary. The binary also carries the optimality proof, the Lean theorem proved again in
AnTT (by hand: no AnTT file imports a Lean proof): `fastest`'s duration is the least over every real velocity path within the limits (`Motion.fastest_isLeast`),
and in floats it is within `2⁻⁵¹·T* + 2⁻¹⁰⁷⁴` of that optimum; `with_duration` succeeds at any `t_f` at or above it.
On 93,002 cases across the range and 81,079 older cases it meets every guarantee, within 0.92 ulp of the exact
optimum.

## How close to the least time

The bounds on the duration are in the column *duration* of [the table of tolerances](../spec/motion.md#11-all-tolerances). Each is part of the
contract of the corresponding solver function (`fastest`; `stop` for `brake`; `together` and `straight` for
`multi_axis`) for every input it answers, rounding included. This is the row of each solver:

| Solver | Row of the table |
|---|---|
| `velocity` | by velocity, no jerk limit |
| `position` (`fastest`, `between`) | by velocity, jerk limit, `a0 = af = 0`; by position, no jerk limit, from rest to rest |
| `position_jerk` | by position, jerk limit, from rest to rest |
| `brake` | a stop from within the limits |
| `velocity_state`, for a velocity or a position | by velocity, jerk limit, all; by position, no jerk limit, all |
| `velocity_state` with a limit for each direction | `fastest_directional`, `stop_directional`; twice the share for a profile whose [last ramp is shortened](#two-acceleration-limits-of-very-different-size) |
| `position_jerk_general` | by position, jerk limit, all |
| `position_jerk_directional` | the row of that name |
| `unlimited` | that of the solver it calls, `velocity_state` or `position_jerk_general`; next to a jump of `T*`, for the displacement that this solver answers |
| `recovery` | the way back, with the [least time of its kind](../spec/motion.md#promise-the-way-back-is-the-shortest-of-its-kind) `T_r` |
| `multi_axis` | a group from rest to rest. The bound is next to the duration of any motion of all the axes (`together`), or of any motion on the straight line (`straight`) |

- The duration is that of the returned profile: its `t` field (`velocity`, `position`), or else the exact sum
  of its phase lengths, a real number that need not be a binary64 one.
- For `velocity` and `position` the bound is proved of
  `fastest`, not of `with_duration`, which returns a motion of the requested duration. For `position`, `between` (used
  by `plan`) states the same bound, and so does `run_case` (used by the binary) for `t = 0`, which asks for the fastest motion (`Found` and
  `Least` in [its specs](../rattle/position/specs/Lib.antt)).
- The relative part of a bound is at most `2.3·10⁻¹⁵`, that of `multi_axis`. The second term matters only for durations near the smallest binary64 numbers. A
  relative bound alone would fail there: for a change of one smallest step (`5e-324`) `T*` can be below the smallest positive binary64 number.

## How close to the target

Where a motion ends is bounded in the columns *end* of [the same table](../spec/motion.md#11-all-tolerances), in the rows named above. Most contracts
bound the end twice: relative to the limits, and relative to the move itself. The second one matters for
a small move, because the first alone would also permit an answer that does not move. This is what the contracts of the solvers say
besides.

| Solver | The end |
|---|---|
| `velocity` | `\|v0 + a·t − vf\|`, computed in binary64, below `max(1e-8, 8·2⁻⁵³·max(\|v0\|, \|vf\|))`; and speed within `3·2⁻⁵³·\|vf − v0\| + 2⁻¹⁰⁰` |
| `position` | the fastest motion: distance, or change of speed, within `10·2⁻⁵³·D` at the full acceleration or jerk; for a requested duration: distance within `12·2⁻⁵³·D` for `D` from `2⁻⁷⁴` on, and within `2⁻⁷⁴` below |
| `position_jerk` | distance within `max(1e-8, 8·2⁻⁵³·D)` too, at the full jerk |
| `velocity_state` | the phase times are those of a fastest motion that ends exactly on the target, each rounded down |
| `velocity_state` with a limit for each direction | the same, with the last ramp shortened where it would end past its limit; the acceleration never passes the limit of the direction of the first ramp, nor the other limit by more than its own allowance ([below](#two-acceleration-limits-of-very-different-size)) |
| `position_jerk_general` | position and speed relative to the speeds of the move (`precise`); the answer is fixed (`found`) |
| `position_jerk_directional` | nothing relative to a limit, only relative to the speeds of the row (`Safe`); the answer is fixed (`found`) |
| `multi_axis` | each axis never past its target, short of it by at most `1.1e-8 + 2⁻⁴⁸·D`, `D` the longest axis's distance, and by at most `17·2⁻⁵³` of its own distance, plus `2⁻¹⁰³⁵`. For `plan_axes` of the library ([`specs.Axes.Planned`](../rattle/motion/specs/Axes.antt)) the first of the two is `1.2e-8 + 2⁻⁴⁷·D` |

**`fixed_duration_general` with a limit for each direction (`directional`)** has nothing relative to a given limit. Its allowance `2R` comes from
an acceleration that is at most **the cap on the acceleration limits that the move
needs**: the larger given limit halved as often as a motion within `[max(a_min, −P), min(a_max, P)]` still ends within half its own allowance of the
target (`Lowered`). A share of the move is no clause of the contract. It follows from `Lowered` by [an argument](math.md#a-limit-for-each-direction) that
no proof checker has read and that the checker holds every answer to: from rest to rest `2R` is at most `2⁻³⁴·|D|`, as for one limit, where the cap is at
most four times the smaller acceleration limit and the move is not held up by a speed limit far below the other one. For a target within about `1e-6` of
the furthest motion with limits far apart `2R` is up to `2.5e-6·|D|` in the tests, and the answer can end `3.4e-7·|D|` before a target that the given limits
reach. The cap is not halved below an end acceleration ([why](math.md#a-limit-for-each-direction)).

So a contract still permits an answer that does not get any closer to the target for `position` with `D` below `2⁻⁷⁴`
(`5.3e-23`) and a requested duration, though the program moves there too unless the acceleration that it needs rounds to 0, and its clause `exact` names that answer. The library asks `position` for no
duration, and its `plan` asks `velocity_state` for such moves. For
motions that need an acceleration of at most `2⁻³⁹⁹`, the contract of `fixed_duration_general` permits it too.

In the library, `plan_axes` and `stop` pass the bounds relative to the move on, and so does `plan` for each solver that it
asks. Wrong programs that met the contracts without those are in [`tests/attacks`](../tests/attacks/README.md).
The [tests](reproduce.md) check the returned answers, which is evidence, not proof.

**Joints of a group without a jerk limit, in the planner in doubles.** Each may miss the position of its target by `8·2⁻⁵³·s·T`, where `s` is the
greatest speed on its way and `T` the common time ([contract](../rattle/fast/specs/PlainGroup.antt), [why this much](math.md#next-to-a-tie-without-a-jerk-limit)).
Until 2026-12-29 it was `2⁻⁵³·T` times the sum of the speeds at both ends and twice the change of speed after the start, which is between an eighth
and three quarters of the new bound. The reason for the change: sometimes the only short common time lies between two binary64 numbers, and then no
answer was within the old bound. The speed at the end is that of the target exactly, and one joint alone may still miss up to twice as much. An example: a joint goes from rest to rest in 2 s and at most at 1 m/s. It may miss its target by `1.8·10⁻¹⁵ m`, before by
`4.4·10⁻¹⁶ m`. A position of 1 m is itself only stored in steps of `2.2·10⁻¹⁶ m`. The library plans such groups by it where they arrive as soon as they can.

### Two acceleration limits of very different size

`velocity_state` can take one acceleration limit for each direction, `a_min < 0 < a_max` (`fastest_directional`;
[spec](../spec/motion.md#promise-each-limit-keeps-its-own-tolerance)). **Each limit keeps its own allowance.** The acceleration
of the returned profile never passes `a_max` by more than `2⁻⁵¹` (4.4·10⁻¹⁶) of `a_max`, and never passes `a_min` by
more than `2⁻⁵¹` of `a_min`. The allowance of a small limit is not measured by the large one.

For that, one phase time is sometimes not the exact time rounded down. The profile is a ramp, a hold and a ramp back.
The time of each ramp is rounded down to a binary64 number, which moves the end of that ramp by up to `2⁻⁵²` of the
acceleration that the ramp crosses. When the first ramp rises to a large limit and the last one comes back to a small
one, that is far more than the allowance of the small limit.

An example, with limits 15 orders apart:

    v0 = 0   a0 = 1e-10   vf = 2e9   af = -1e-6   a_min = -1e-6   a_max = 999999999   j_max = 999999998

The acceleration rises to about `1e9` in 1 s, holds for 1 s and falls back to `−1e-6` in 1 s. Near 1 s, neighbouring
binary64 numbers are `2.2·10⁻¹⁶ s` apart, and at this jerk that is a step of `2.2·10⁻⁷` in acceleration: a fifth of
`a_min`.

| The last ramp takes | and ends at | |
|---|---|---|
| `1.0000000010000010 s`, the exact time rounded down | `−1.11·10⁻⁶` | 11 % past `a_min` |
| `1.0000000010000007 s`, one binary64 number less: **the answer** | `−0.89·10⁻⁶` | within `a_min` |

Where the rounded time would end the last ramp past its limit by more than the allowance, the solver returns the
longest last ramp that does not: the greatest binary64 number for which the acceleration stays within
`a_min (1 + 2⁻⁵¹)`. That is one fixed number, pinned by the contract like every other phase time (`Shortened` in
[the specs](../rattle/velocity_state/specs/Lib.antt)): a program that shortens less, or more, does not meet it.

- **What it costs.** Such a profile is shorter than the least time by a little more than rounding alone, so its duration
  is proved accurate to `2⁻⁵¹` of the least time in place of `2⁻⁵²`. In the example it is `3.0000000030000005 s` in
  place of `3.0000000030000007 s`.
- **What does not change.** The final acceleration still misses `af` by a rounding of the time, `1.1·10⁻⁷` here: the
  time of a ramp across `1e9` cannot be given more finely in binary64. It now misses on the side that is within the
  limit.
- **What a row of the text program shows.** Its last field is the final acceleration added up in binary64, with the
  rounding of numbers near `1e9` (steps of `1.2·10⁻⁷`). It can read past `a_min` where the profile, with its
  durations taken exactly, is not: the guarantees are about the durations.
- **Where it happens.** Only where the last ramp ends towards the smaller of the two limits (proved). The effect is
  large where the limits are orders apart; between limits a factor of 50 apart the tests also see a last ramp
  shortened by one number now and then.
- **With the same limit in both directions it never happens** (proved). `fastest`, and `fastest_directional` with
  `a_min = −a_max`, return the same bits as before the rule: tested against the program before it.

### A duration that no binary64 number is

For a joint with a limit for each direction, `fixed_duration_general` says `ErrorImpossible` of **exactly the
duration that was asked**: no motion takes that long and ends near the target. It does not say that the move is
impossible, and not that a duration close by is.

That matters where a possible duration stands alone. Take a joint that starts at the speed 0 with the acceleration 1
and has to reach the speed 0.5 with the acceleration 2 after `2/27` of a metre, with a jerk limit of 3 and an
acceleration between −1 and 2. Raising the acceleration at the full jerk all the way does exactly that, in `1/3` of
a second. Nothing else does it in less than `5/3` of a second: a motion that takes longer gains too much speed,
unless the acceleration first goes below zero for long enough, and down to −1 and up again to 2 takes `5/3 s`. So
`1/3` is a possible duration with none next to it.

`1/3` is not a binary64 number. The two nearest are `0.3333333333333333` and `0.33333333333333337`, and a request
can only ask for one of them. Both are refused, and both refusals are true: no motion takes either time. The joint
can make this move in `1/3 s`, and no request can ask for it.

The answer for one limit in both directions is different by design: it speaks of every duration above the binary64
number before the one asked and up to it, so where a duration stands alone like this it answers the request for
the binary64 number after it, with the motion of the single duration. With a limit for each direction this was
decided against: the answer keeps to the exact duration.

What a caller does with such a joint: it lets the joint take its own fastest motion, which
[`position_jerk_directional`](../rattle/position_jerk_directional/) gives, or it asks for the next duration
that the joint can do, `5/3 s` here. In a group that has to arrive together this is the duration that all joints can
do, which the solver for several joints finds: `together` of `moving_axes_general` passes over a duration that
stands alone and is no binary64 number, and never lets a joint arrive before the others
([spec](../spec/motion.md#promise-the-program-for-several-joints-with-limits-per-direction)).

## The statements

A proof shows that the code meets a statement, not that the statement is the right one.

- **What CI checks about them.** CI fails if a Rattle crate's contracts or spec definitions differ from their record in
  [`statements/`](../statements/), or if a Lean theorem statement or a definition it rests on differs from
  [`lean/statements.txt`](../lean/statements.txt) ([what that covers](reproduce.md#what-ci-checks-about-the-lean-proofs)). A change that rewrites a record
  with them passes: reading that diff is a person's job.
- **Definitions from outside the repository.** The contracts speak of real numbers, integrals, continuity and binary64
  values as defined in Rattle's libraries at the commit pinned in
  [`rattle.yml`](../.github/workflows/rattle.yml). The Lean theorems use Mathlib's.
- **A given duration with limits per direction: a refusal rests on a table in two languages.** Where the limits of
  the two directions differ, `ErrorImpossible` of `fixed_duration_general` is proved in AnTT to be what
  [a table written in AnTT](../rattle/fixed_duration_general/specs/DirectionalTable.antt) says of the target moved by
  half the allowance. The same holds where an answer says that the move needs the cap on its acceleration limits:
  that half the cap is not enough is what the table says of the pair under half of it, in which a limit below that
  stays as given. That the table then has no motion of the duration to a
  target that near, and that it has one where it does not refuse (`side_within`), is proved in
  [Lean](../lean/Trajectories/DirectionalExact.lean) (`side_far`, `side_near`) about the table of one direction,
  [`side`](../lean/Trajectories/DirectionalTable.lean), and [a script](../tools/directional_table.py) translates the
  one text to the other. No proof checker compares the two texts. A test regenerates the translation, and CI runs
  Lean's own table and the program on the same requests through an exact checker. A person can also read the two
  tables side by side: about a hundred lines each.
- **A given duration with limits per direction: an answer is proved to pass an exact test, not to keep the limits at
  every instant.** The rows that `fixed_duration_general` gives for different limits are proved to pass
  [a test written in the contract](../rattle/fixed_duration_general/specs/Directional.antt): the lengths, the
  duration, the accelerations and speeds at every switch and turning point, the end. That a motion which passes it
  keeps the limits between those points is no part of the contract of this program. For the motions that the library makes of these rows it is
  proved ([`shared_motion`](../rattle/shared_motion/proofs/Track.antt), `KeepsUneven`), and for one limit too.
- **Several joints with limits per direction: "no earlier duration" is said of the same table.** For a group in
  which the limits of some joint differ, `together` of `moving_axes_general` is proved in AnTT to answer with a
  duration before which, at every binary64 number, the table above has no number for one direction of some joint
  (or, for a joint with equal limits, no motion exists). That between two durations at which a direction is blocked
  in the same way it is blocked is proved in AnTT too
  ([`stays`](../rattle/moving_axes_general/lemmas/Stays.antt)), about the table that the program computes. That "no
  number" means "no motion of exactly this duration ends on the target" is again Lean's theorem about Lean's table
  and the translation between them. Not proved: a bound on the number of steps of this search, that every blocked
  duration has a way that the search knows (if one had none, the search would go on by one binary64 number at a
  time and be right), and that the answer `ErrorUndecided` of a group, which hands on that of one joint, never
  comes. For `durations`, `group_motion`, `outside_joints` and `joint_modes` a duration counts as possible for such a joint
  (`Serves`) if two things hold: the table has a number for both directions at the target itself, with no allowance, and the solver for
  one joint has a motion. The solver has none only if the solver for one limit returns an error for the narrowed limits (no motion, or
  a request that is not valid under them) and, besides, the rule refuses the target
  (the table at the target moved by half the allowance) or the search for rows finds none. That this never happens at a duration for
  which the table has both numbers at the target itself is tested, not proved
  ([what the answer promises](../spec/motion.md#promise-the-program-for-several-joints-with-limits-per-direction)).
- **A given duration with limits per direction: a useless answer that the contract admits.** It is kept as a
  [wrong program](../tests/attacks/fixed_duration_general/src/directional.rt), proved to meet it at one request.
  *Standing still after a large acceleration* (`stand_moving`): the allowance at the end grows with the end accelerations and
  the square of the duration, or with the speed limit and the duration, whichever is less. From the speed −16 and the acceleration 2¹⁷ over 0.85 in 7000 s, with the speed and the acceleration in [−2²⁹, 2²⁸] and the jerk limit 2²⁹, it is 0.854, so a motion
  that removes the acceleration and then stands still passes; the program ends 7.1e-5 from the target there. For one limit in both directions
  the contract refuses this.
- **Two functions for one duration.** `moving_axes_general` gives the earliest common duration by two functions, `moving` and
  `least_common_duration`, each bounded by its own contract. That the two give the same number is not stated.
- **Widened limits and a given duration.** That widening one speed or acceleration limit never turns an answer of
  `directional` into "impossible" is tested, not proved, for a request whose limits are already different or become different.
- **One stop from outside the limits.** For a stop from a start that is outside the limits given for it, or with limits that differ
  by direction, that the contract of `outside` has only one result is not proved (`Straight` of
  [`joint_loop`](../statements/joint_loop.txt)).
- **A given duration with limits per direction: when there is no answer.** `ErrorUndecided` is allowed only where the rule does not refuse,
  the search for rows finds none, and the solver for one limit returns an error for the narrowed limits. The contract has that search as a function of the input numbers
  ([`search`](../rattle/fixed_duration_general/specs/Search.antt)). The program searches only where the rule does not refuse, and there
  it is proved to find what the function gives. Where the rule refuses, the function may give rows that the program never looks for, and
  the contract says nothing of them. That `ErrorUndecided` never comes is tested, not proved.
- **What the statements leave open.** A motion "ends on the target" only [within a stated
  allowance](#how-close-to-the-target), which can exceed a very small move of a joint that is moving at the
  start or the end. The limits are
  stated at every instant in the contracts of `position_jerk_general`, `position_jerk_directional`, `multi_axis`,
  `fixed_duration_general` and `moving_axes_general`, in `unlimited`'s for the positions under a jerk limit that it takes
  from `position_jerk_general`, and the velocity limit also in that of `velocity_state`'s `stop_directional`.
  The library's `plan`, from a start within the limits, states them at every rational time, not every real one: the speed
  limit in position control only, and only until the motion ends if the target acceleration is not zero, and the jerk limit
  only before the end. From a start outside the limits they do not hold on the way back; `Keeps` and `Rides` of
  [`outside`](../statements/outside.txt) say what does. The
  other solvers' contracts, `brake`'s among them, bound the peaks or the phase ends of a profile of fixed shape, and
  that this bounds the whole motion is not part of their public contract. For a joint of a group that `plan_joints` gives a
  shared motion (`Keeps-shared` of [`joint_modes`](../statements/joint_modes.txt)), the acceleration and speed limits are
  stated at every rational time after 0, not at 0, and the jerk limit between any two of them before the end. The library can also take less
  than the least time for the exact inputs. `plan`, when both ends move, and `plan_joints`, when some joint starts in motion
  and some target is in motion, may raise a limit by at most 1024 steps of binary64 (`Raised` of
  [`motion`](../statements/motion.txt) and of [`group_motion`](../statements/group_motion.txt)). Next to a jump of the least
  time `plan` may answer a displacement a rounding away (`Aside` of
  [`position_jerk_general`](../statements/position_jerk_general.txt)). No running time is proved.
- **What `plan` promises rests on contracts that are not proved yet.** [`rattle/fast`](../rattle/fast/src/lib.rt) answers in floating point and checks each answer once. It plans one
  joint by position, and by velocity under a jerk limit, and up to 16 joints that arrive together as soon as they can, all by position and all with a jerk limit or all without. No other planner
  runs behind it: where it finds no answer, the call is refused. For one joint it is proved what such a refusal says (`Unfound` of
  [`motion`](../statements/motion.txt)): `InvalidInput` if and only if the request breaks a rule. `TrajectoryDuration` and `LimitRange` do not say there that no motion exists; how rarely one is missed is
  tested ([`check_late_replans.py`](../tests/checks/check_late_replans.py)). For groups the contract still says that none exists. The functions that call it have the contracts of the calls themselves, whose goals are open: `jerk`, `plain` and `velocity` of
  [`checked.rt`](../rattle/motion/src/checked.rt), and `plan` of [`quick.rt`](../rattle/group_motion/src/quick.rt) with `smooth` and `turned`, which write its answers. All
  other goals of `motion`, `group_motion` and the crates above them are proved from these. `bazel run //fast:fast.dev`, `//motion:motion.dev` and
  `//group_motion:group_motion.dev` name the open goals, and [`.github/rattle_proofs.sh`](../.github/rattle_proofs.sh) refuses the crates.
  For one joint with finite limits the contract says what the planner promises: its end is within the table, and no motion that ends within three quarters of those errors is
  shorter by more than the tolerance on the time (`Right` and `Plain-Right`). It does not cover numbers below 1e-60, which the planner takes for 0, a limit that stands in for a missing or a far higher
  one, and tiny motions that are planned in finer units. With a missing limit and for groups the contract still describes the answers of the exact solvers, which this planner does not
  give to the last digit. These goals cannot be closed before the contracts are restated, and nothing is proved there.
  [The exact model](../tests/random/stress_library.py) tests the answers. Joints from rest to rest under a jerk limit, on a line, with limits per direction, of mixed kinds, more than 16, and with a minimum duration or whole
  cycles are still planned by the exact solvers, and so are a way back and a stop.
- **That a loop which plans in every cycle arrives is a theorem beside the contracts.** No contract of `replan` says it. `arrives` proves it from
  the contract alone: in [`motion`](../rattle/motion/proofs/Arrives.antt) for motions without a way back, and in
  [`outside`](../rattle/outside/proofs/Arrives.antt), whose `replan` the library calls, for all, with the way back counted in the time left.
  Both assume the loop that `Cycling` describes: it passes the state commanded last back, with the same request and cycle time,
  and `sample` answers in every cycle. That it does is not proved: a state can be too large for binary64.

## The record of the statements

- **Reading it.** Each text is in one file of [`statements/`](../statements/). A crate's file has its own text and names
  the crates it depends on, so what a crate promises is its file and theirs, and theirs in turn; `rattle.txt` has the
  pinned Rattle commit. A folder of lemmas that no spec or contract imports from is proof and is left out. A failing
  check names the crate whose record changed and the crates that depend on it.
- **Merge conflicts in it.** Merge the sources, then run
  `docker compose run --rm py python tools/statements.py update` and `git add statements`. Never edit these files by
  hand or pick a side.

## The step from Lean to Rattle

No solver's proof uses a Lean proof. The eight one-axis solvers that answer a fastest motion each prove that optimum
again in AnTT, over a definition of a motion in their own specs, and `unlimited`, a layer over two of them, does so
under infinite and zero limits. `multi_axis` rests on `position_jerk`'s definition and theorem, and
`moving_axes_general` on `position_jerk_general`'s definition with a bound on one side only; neither states Lean's
many-axis theorems again. `fixed_duration_general` claims no fastest motion and has no Lean theorem for its rows.
`durations` (a common duration for several joints), `fixed_duration_state` (a given duration) and `queries` (questions
about a planned motion) state their answers over their own specs. That Lean and AnTT say the same thing is argued in
prose, for six of the solvers ([From Lean to AnTT](lean-to-antt.md)), and checked by no program. A binary's guarantee
is AnTT's theorem; Lean is a second formalization of the same mathematics.

**One exception:** `directional` of `fixed_duration_general` with different limits in each direction. There AnTT
proves that a refusal is what a table says and that an answer passes an exact test. That the table has no motion
near the target is a Lean theorem, and the table is carried from Lean to AnTT by a script
([above](#the-statements)). So a refusal is as strong as the two proofs and the comparison of the two tables
together, and the comparison is a test.

## The tools

- **Lean:** its kernel, Mathlib, and Mathlib's prebuilt cache, which CI downloads and compares with a recorded digest.
  CI gives the compiled `Trajectories` modules to the same kernel a second time. A second kernel, written separately, checks
  the main theorems with all that they use from Mathlib, and that they say what [one file](../lean/Promises.lean) says. The rest of
  Mathlib's compiled proofs is replayed only on request ([details](reproduce.md#what-ci-checks-about-the-lean-proofs)).
- **Rattle and AnTT:** a research preview. Its authors write that both [have known
  holes](https://github.com/anthropics/rattle#security-considerations) and ask not to use them in production. [Rattle's threat
  model](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md)
  says what a verdict covers: among other things, proofs are about Rattle's intermediate code, so its front end is
  trusted, and that front end is known to compile some programs differently from how they read. A proved program may
  still stop for lack of stack or memory.
- **The compiler binary.** CI uses a prebuilt one, pinned by SHA-256
  ([`rattle.yml`](../.github/workflows/rattle.yml)). Building it yourself
  ([how](reproduce.md#the-rattle-binaries)) removes the need to trust that download.
- **The cache of proofs, on a pull request only.** After each merge, CI proves every crate and every attack from nothing on
  `main` and leaves Bazel's outputs in a cache. A pull request reads it: a proof is made again if one of its inputs
  changed, and is taken from there if none did. The inputs are the crate's sources and options, the interfaces and
  contracts below it, the checked logic, Rattle's rules and the compiler's binary; Bazel compares their SHA-256. A pull
  request's check so rests, beyond the tools above, on the run on `main` that made the proof, on Bazel's list of a step's
  inputs, and on GitHub's store. A run of a pull request cannot write what others read: GitHub keeps its caches apart. It
  could write one that its own later runs read before `main`'s, so nothing is read while GitHub lists a cache of proofs from
  anywhere but `main` ([`only_main_left_proofs.sh`](../.github/only_main_left_proofs.sh)). The workflow itself is the pull
  request's: whoever reviews it has to read changes in `.github/`.
  What is taken is checked as if it were new: each program needs its verdict, each library its theorem, and no crate may
  have an unproved module or an axiom ([`rattle_proofs.sh`](../.github/rattle_proofs.sh)). A test of an attack whose
  program did not change is not run again either.
- **Without that cache:** each push to `main` and each run of the workflow that is started by hand.
  [`packaging/release.py`](../packaging/release.py), which makes the packages, has Bazel start from an empty folder and proves
  everything there, the standard library too. Only its option `--disk-cache`, with which CI tries the packages, takes
  earlier proofs; a release is made without it.

## What no contract covers

- Each program's `main.rt`, which has no contract: reading the arguments, choosing what to call, the end state that it
  computes for printing, and the printing. The same holds for `timing.rt` of `position_jerk_directional`, which times it.
- The shared library. The solver crates each have a program with a proof verdict. `motion`, the library over them,
  the crates above it, such as `outside` and `controller`, and `ffi`, its C interface, are libraries whose theorems are
  checked but which no program's verdict covers. The step
  that joins the crates into `libmotion.so` (`rattle_join`) checks no proof: it compiles the proved crates again, as one and optimized, and the
  compiler says of that machine code that no theorem covers it. The proofs are about the source and its contracts.
- The hand-written C headers ([`motion.h`](../include/motion.h), [`motion_controller.h`](../include/motion_controller.h),
  [`motion_joints_controller.h`](../include/motion_joints_controller.h), [`motion_queries.h`](../include/motion_queries.h)), the C++ header [`motion.hpp`](../include/motion.hpp) (a hand-written layer that calls the C functions;
  [tests](../tests/interfaces/motion_hpp.cpp) compare the two bit for bit), the [Python wrapper](../python/motion/), the package files for CMake
  and pkg-config, the Rust declarations a caller writes, the packaging script, and the pointers and structs a caller passes in: the contracts of the [C functions](../rattle/ffi/src/) say that
  each gives the library's answer, but take it as given that the pointers keep to the rules at the top of the header.
  [`AxesCall`](../rattle/ffi/specs/Axes.antt) says that `motion_plan_axes` gives this answer for the first `count` joints, and zeros after them.
- The arrays of the C functions for several joints, each a pointer and a length. That the two belong together is taken from
  the caller: so many elements are there, and together they are no larger than `isize` holds. **A null array with a length
  other than 0 cannot be checked by the function**, and neither Python nor C++ passes one. The step of Rattle's
  adapter from the two to a slice is trusted too.
- **Three crates are built without their proofs** (`proved = False`). One is the [planner in floating point](../rattle/fast/BUILD.bazel), on which the library
  rests as said above: not all of its contracts are proved. The other two are outside the library and in no release: [its measurements](../rattle/fast/any/BUILD.bazel),
  and the test program [`tests/programs/cycle_cost`](../tests/programs/cycle_cost/BUILD.bazel), which counts the
  requests for memory of a control cycle. Its allocator wraps the heap of Rattle's library, and the proof that the wrapper is
  an allocator is not written. The crates that it links (`motion`, `controller`, `joint_loop`, `joint_modes`,
  `outside_joints`, `shared_motion`) are proved by their own builds. What it prints is a test result, not a theorem.
- **No axiom.** The crates in `rattle/` use none, which CI [checks](../.github/rattle_proofs.sh).
- Which joint the error `Line` names if several joints are not on the line with its reference, from a start within the limits (`group_motion`) or outside.
- Two choices after a start outside the limits: which joint leads a line if no joint that can lead starts outside its own limits, and the sign of
  a speed of 0 in the state between the way back and the main part.
- For an `update` of the loop for several joints: which joint is named if several would pass their speed limit after their ends.

- **That the shorter motion next to a jump of the least time is found.** There `velocity_state`, `position_jerk_general` and `position_jerk_directional`
  may answer with a motion that ends a rounding error away from the target and is much shorter ([when](../spec/motion.md#promise-a-target-next-to-a-jump)). Their contracts allow it and
  do not ask for it: [a program that always takes the detour to the exact target](../tests/attacks/velocity_state/src/counts.rt) is proved to meet every clause of `between`.
  Tests fail on such a program for the two position solvers ([`stress_direct.py`](../tests/random/stress_direct.py),
  [`stress_directional_near.py`](../tests/random/stress_directional_near.py)). For `velocity_state` that is one example, in the tests of the attack.
  `plan` promises more for one joint in position control ([`short`](../spec/motion.md#promise-a-start-next-to-a-jump)).

- **The last bits of a time in `unlimited`.** The time of a steady motion or of a jump of the position is proved to be within a share `2⁻⁵²` of the exact one, plus `3·2⁻¹⁰⁷⁴` s, and no clause
  says which of the numbers there it is, as `exact` does in the other solvers for one joint: for a change of 1 at the rate 1 a program that answers the number after 1.0 s
  meets the contract. The motion is right to rounding, but two such programs could give different bits.

## The machine that runs it

- An x86-64-v3 processor (the proved code uses fused multiply-add) and a Linux kernel as Rattle's model assumes.
  Nothing checks this at run time.
- The default floating-point settings of the thread: round to nearest, subnormals kept, exceptions masked. A program can change them, for example by
  loading code built with `-ffast-math`, and no bound holds then.
  - **What is checked, and when:** every function of the C interface, and so every call from C++, Python and Rust, first checks the
    rounding, flush-to-zero and denormals-are-zero. Under wrong settings it changes nothing and returns a reason of its own ([what is promised](../spec/motion.md#promise-changed-floating-point-settings-are-refused)).
    The settings are in the control word `MXCSR`, which belongs to one thread, and a new thread takes over those of the one that starts it. So every call checks them: they can change between two calls, and a motion
    planned in one thread is sampled in another. Rattle cannot read `MXCSR`, and a C function that does would need an axiom for a contract. So the check [computes three sums](../rattle/ffi/src/settings.rt) whose results depend on the settings.
    That the compiler leaves them in the library is tested.
  - **Proved** is only that there is no false alarm. Rattle's logic knows no other settings, so that wrong ones are noticed, and that the refused call changes nothing,
    is [tested](../tests/interfaces/float_settings.c) on the library: every function under each of the 15 other combinations. No clause could say more: in that logic there is no refused call, so "a refused call changes nothing" would be true of every program.
  - **Still assumed:** the settings stay as they are during a call, which only a signal handler of the same thread could change. An unmasked exception is not refused: it ends the program with `SIGFPE` where it is raised.
    The check itself raises "inexact" and "denormal operand".
    A Rattle program that uses the crates without the C interface is not checked.
- That a call gives the same bits again is proved for every function that `velocity`, `position_jerk`, `multi_axis` and `recovery` offer to other crates, for the answers of `stop` and `stop_counted` of `brake`, and for those of the functions in `position/src/motion.rt` (their clauses `exact` name one
  answer per input; of the counter of steps that some of them take, a contract gives no one value), and for `sample`, `duration`, `sample_cycle`, an `update` of the controller that follows its motion, and `stop` and `protective_stop` (of one joint and of several) under limits that are equal in both directions, [from every state that is not outside the limits given](determinism-and-running-time.md#stops) (`only`; private helpers without one are listed in [the table](determinism-and-running-time.md#one-result-crate-by-crate)), follows from the contracts of some others, which give their result
  outright, and is otherwise tested. For a motion with a way back, the one answer of `sample` and of
  `duration` follows from lemmas and from no `only` clause: [`one-sampled`](../rattle/outside/proofs/LoopGoals.antt) in the
  proofs of `outside`, and [`own-one`](../tests/attacks/outside_joints/proofs/Span.antt) in an attack package that CI builds. **Two functions, for one joint, return a number of steps with a proved upper limit:** `stop_counted`, for a stop without the work of a way back, under limits that are equal in both directions, without an infinite or a zero acceleration limit or a zero jerk limit, and `follow_counted`, for a control cycle that follows its motion. The calls themselves, `stop` and `update`, return no number, and that the number has every step is not proved ([the limits](../spec/motion.md#promise-the-work-is-bounded), [what a step is](determinism-and-running-time.md#the-work-of-the-exact-numbers-in-a-stop)). For the rest the number of probes in each search of `recovery`, `multi_axis` and `ramps` is proved; planning and the recursions of the exact numbers of `position_jerk` have no proved bound.
  **The number proved is one that the program reports.** Rattle's logic has no steps in it, so no clause can say that a program did no more than it reports. A program that reports nothing is refused where the clauses can tell cheaply: a cycle that answers reports 15 steps or more and one for each word tried, and a stop that needed a search reports 2 words or more and a step for each. [A program that loses a part of its count](../tests/attacks/stop/src/other.rt) still meets the clauses, and so does one that reports 0 for a stop without a search. The same holds for the comparison of `position` (`fits`, `fastest`, `between`) and for the exact numbers of `brake` (`stop_counted`), where a program that always reports 0 passes ([position](../tests/attacks/position/src/wrong.rt), [brake](../tests/attacks/brake/src/wrong.rt)); for `velocity_state` and `unlimited`, where one that reports 2 words, and in `velocity_state` 2 steps, for every answer and none for "more than 7000 s" does; and for the rounds of `durations`, where one that always reports 1 does. That the loops and operations on exact numbers add their steps is read from the bodies. [Tests](../tests/attacks/stop/src/other.rt) ask for the exact number of steps of 14 stops, two cycles and two questions for the end, and [the check of the costs](../tests/checks/check_cycle_cost.py) for that of eight cycles, with the jerk and with a timing, so a count lost on their way fails. Comparing the numbers with the limits cannot show that. [Some work is no step](determinism-and-running-time.md#the-work-of-the-exact-numbers-in-a-stop) by definition: float code without a loop, the copies of a buffer (at most 50 of 2,760 bytes in a cycle on exact numbers, about 100 with a timing), and what the allocator does when a vector grows. That such a cycle asks for no memory is tested, not proved
  ([what is proved and tested](determinism-and-running-time.md)).

## Evidence that is not proof

CI runs every solver's program on generated cases and judges the answers in exact arithmetic. The larger figures that the docs
quote, such as 714,391 cases, come from [runs made by hand](reproduce.md#the-measured-figures), on binaries identified
by their SHA-256. For the library the tests check the limits and the end state at about a hundred times
of each motion they plan.
