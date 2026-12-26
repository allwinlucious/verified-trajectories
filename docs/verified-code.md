# The verified code

Seventeen solver crates, one Bazel package each. Every one has the same layout: `src/` (the code and its contracts), `specs/`
(the definitions the contracts use), `proofs/` (AnTT, checked by the build) and `NOTES.md` (what is implemented,
what the proof covers, how it was tested). [The library](library.md) uses all of them but
`position_jerk_directional`.

| Crate | Functions | Notes |
|---|---|---|
| [`velocity`](../rattle/velocity/) | `fastest`, `with_duration` | [notes](../rattle/velocity/NOTES.md) |
| [`position`](../rattle/position/), rest to rest, and velocity under a jerk limit without accelerations at the ends | `fastest`, `between`, `with_duration` | [notes](../rattle/position/NOTES.md) |
| [`position_jerk`](../rattle/position_jerk/), the 7-phase profile, rest to rest | `fastest` | [notes](../rattle/position_jerk/NOTES.md) |
| [`brake`](../rattle/brake/), the guaranteed stop | `stop` | [notes](../rattle/brake/NOTES.md) |
| [`velocity_state`](../rattle/velocity_state/), velocity from any state, and position from any state without a jerk limit | `fastest`, `between`, `fastest_directional`, `stop_directional` | [notes](../rattle/velocity_state/NOTES.md) |
| [`position_jerk_state`](../rattle/position_jerk_state/), jerk-limited position between moving states | `fastest` | [notes](../rattle/position_jerk_state/NOTES.md) |
| [`position_jerk_general`](../rattle/position_jerk_general/), jerk-limited position from any state | `fastest` | [notes](../rattle/position_jerk_general/NOTES.md) |
| [`position_jerk_directional`](../rattle/position_jerk_directional/), the same with separate limits in each direction (`v_min`, `v_max`, `a_min`, `a_max`; not yet used by the library) | `fastest` | [notes](../rattle/position_jerk_directional/NOTES.md) |
| [`recovery`](../rattle/recovery/), the fastest way back inside the limits from a state outside them | `recover` | [notes](../rattle/recovery/NOTES.md) |
| [`unlimited`](../rattle/unlimited/), one joint with a limit left out or set to zero: a layer over `velocity_state` and `position_jerk_general` | `position`, `trapezoid`, `velocity` | [notes](../rattle/unlimited/NOTES.md) |
| [`queries`](../rattle/queries/), the least and greatest position of a planned motion, also of a joint in a group, when it is at a position or has a speed, and its phases | `motion_extrema`, `motion_first_time_at`, `motion_first_time_at_speed`, `motion_phases` | [notes](../rattle/queries/NOTES.md) |
| [`multi_axis`](../rattle/multi_axis/), several axes from rest to rest | `together`, `straight` | [notes](../rattle/multi_axis/NOTES.md) |
| [`fixed_duration_general`](../rattle/fixed_duration_general/), one joint in exactly the given duration, any end accelerations | `fixed` | [notes](../rattle/fixed_duration_general/NOTES.md) |
| [`fixed_duration_state`](../rattle/fixed_duration_state/), one joint in exactly the given duration, without a jerk limit or controlled by velocity | `fixed`, `step` | [notes](../rattle/fixed_duration_state/NOTES.md) |
| [`durations`](../rattle/durations/), several joints of all kinds in any state, with a minimum duration or in whole control cycles | `minimum`, `cycles` | [notes](../rattle/durations/NOTES.md) |
| [`moving_axes_general`](../rattle/moving_axes_general/), several moving joints together, any end accelerations | `moving` | [notes](../rattle/moving_axes_general/NOTES.md) |

AI agents wrote them in a [clean room](clean-room.md): they saw the spec and Rattle's documentation, never Ruckig or
another trajectory library. Which agent built and which reviewed each crate is in the [progress log](progress.md).

In every crate, `src/main.rt` only parses text and prints results. It is outside the contracts. A row that does not
fit the format of the crate's spec ends the program with an error; `position_jerk_general` and
`position_jerk_directional` answer it with
`ErrorInvalidInput` instead. Each is
a proved library with that program (`NAME_cli`) over it. [`motion`](../rattle/motion/) is the one-axis library over
the solvers, [`controller`](../rattle/controller/NOTES.md) the control loop and protective stop over it,
[`joint_modes`](../rattle/joint_modes/NOTES.md) several joints with a mode each,
[`joint_loop`](../rattle/joint_loop/NOTES.md) the control loop and protective stop for those,
[`any_joints`](../rattle/any_joints/NOTES.md) one list for joints of all kinds under `durations`,
[`shared_motion`](../rattle/shared_motion/NOTES.md) the state of a joint of a group at a time,
[`group_motion`](../rattle/group_motion/NOTES.md) all joints of a group together,
[`outside`](../rattle/outside/) a start outside the limits for one joint, over `motion` and `recovery`,
[`outside_joints`](../rattle/outside_joints/) the same for several joints, over `joint_modes`,
[`late_durations`](../rattle/late_durations/) `durations` for joints that begin at different times (these three are described in
[start-outside.md](../spec/start-outside.md)), and
[`ffi`](../rattle/ffi/) the C interface of `motion`, `controller`, `joint_modes` and `joint_loop`. The contracts of `ffi` say that each C function gives the library's
answer; that a C caller's pointers are good is assumed.

[`velocity`](../rattle/velocity/NOTES.md) is proved against its current spec: any finite velocities, limits in
`[1e-6, 1e9)`, durations at most `7e3 s`, errors otherwise. [`position`](../rattle/position/NOTES.md) is proved
against its current spec: any finite `D ≥ 0`, or any two finite ends, which are two velocities under a jerk limit, limits in
`[1e-6, 1e9)`, durations at most `7e3 s`, the stated errors and relative bounds.
[`position_jerk`](../rattle/position_jerk/NOTES.md) is proved against its current spec: any finite `D ≥ 0`, limits in
`[1e-6, 1e9)`, durations at most `7e3 s`, the stated errors and relative bounds.
[`brake`](../rattle/brake/NOTES.md) is proved against its current spec: every finite state from which a stop within the
limits exists, limits in `[1e-6, 1e9)`, stops of at most `7e3 s`, the stated errors and relative bounds.
[`velocity_state`](../rattle/velocity_state/NOTES.md) (velocity from any state) is proved against its current spec:
any finite velocities, limits in `[1e-6, 1e9)`, end accelerations within the limit, durations at most `7e3 s`, the
stated errors and relative bounds. It also takes an acceleration limit for each direction (`fastest_directional`, not
yet used by the library), each kept with [its own allowance](#two-acceleration-limits-of-very-different-size). Its
[`stop_directional`](../spec/velocity-state-1dof.md#the-protective-stop-under-limits-per-direction) is the protective stop
with a velocity and an acceleration limit for each direction (not yet used by the library either): the velocity stays
within its limits at every instant, with no allowance. `brake` takes one limit for both directions.
Its `between` is position control without a jerk limit, proved against
[that spec](../spec/position-state-1dof.md) for an exact displacement, moves of at most `7e3 s`, the stated errors and relative bounds. It requires inputs that
are already checked: limits in `[1e-6, 1e9)`, finite end velocities within the velocity limit. `fastest(0, v0, D, vf, v_max, a_max)` is the same for a
binary64 `D`, takes any six words and refuses the invalid ones.
[`position_jerk_state`](../rattle/position_jerk_state/NOTES.md) (jerk-limited position between moving states) is proved
against its current spec: any finite `D`, limits in `[1e-6, 1e9)`, end velocities within the velocity limit, moves of
at most `7e3 s`, the stated errors and relative bounds. Its duration error is not sharp: a move whose least time is
within `1.6·10⁻¹² s` below `7e3 s` is refused when the phases built for it, rounded, sum to more than `7e3 s`; the
contract names those phases, so nothing else is refused for its duration.
[`position_jerk_general`](../rattle/position_jerk_general/NOTES.md) (jerk-limited position from any state) is proved
against its current spec: any finite `D`, limits in `[1e-6, 1e9)`, end states within the limits from which every
displacement can be reached, least times of at most `7e3 s`, the stated errors and relative bounds.
[`fixed_duration_general`](../rattle/fixed_duration_general/NOTES.md) and [`moving_axes_general`](../rattle/moving_axes_general/NOTES.md) are proved against
[their spec](../spec/fixed-duration-general.md): any finite `D`, limits in `[1e-6, 1e9)`, end states within the limits
from which every displacement can be reached, durations at most `7e3 s`, and truthful errors. Every allowed error is a share of `P T²`, with
the acceleration `P` that the motion needs, and never more than a share of `V T`. The common duration is at most one binary64 number later than the optimum, and can be earlier, because targets are met within a tolerance. The search for it
makes at most 16 moves for each joint.

[`recovery`](../rattle/recovery/NOTES.md) is proved against [its spec](../spec/recovery-1dof.md): any finite state,
limits per direction with sizes in `[1e-6, 1e9)`, a velocity range that holds a ramp from either acceleration limit to
zero (`ErrorVelocityRange` otherwise), recoveries of at most `7e3 s`, the stated errors and allowances.

[`unlimited`](../rattle/unlimited/NOTES.md) is proved against [its spec](../spec/unlimited-and-zero-limits.md): speed and acceleration
limits may also be infinite, from 1e9 on or zero, and the jerk limit infinite or zero. An answer is the fastest under the real limits. `ErrorLimitRange` is the answer for a jerk limit from 1e9
on, such an acceleration limit without a jerk limit, a positive limit below 1e-6, a constant speed or acceleration outside `[1e-6, 1e9)`, and a limit that is
not there where a motion that fast might reach 1e9. With a zero limit it decides exactly whether the joint is there, keeps its speed or acceleration until it
is, or cannot get there. Every input has one kind, from an ordered table, and the contract allows only the answers of that kind.

[`multi_axis`](../rattle/multi_axis/NOTES.md) (several axes from rest to rest) is proved against
[its spec](../spec/multi-axis-rest.md): any finite distances, limits in `[1e-6, 1e9)`, the stated errors, limits,
target error and least time. Its durations agree within a factor `1 + 2⁻⁵²` plus `2⁻¹⁰⁷⁰ s`, not exactly.

## How close to the least time

`T` is the duration of the returned profile: its `t` field (`velocity`, `position`), or else the exact sum
of its phase lengths, a real number that need not be a binary64 one. `T*` is the least time of any motion within the
limits. Each bound is part of the
contract of the corresponding solver function (`fastest`; `stop` for `brake`; `together` and `straight` for
`multi_axis`) for every input it answers, rounding included. For `velocity` and `position` it is proved of
`fastest`, not of `with_duration`, which returns a motion of the requested duration. For `position`, `between` (used
by `plan`) states the same bound, and so does `run_case` (used by the binary) for `t = 0`, which asks for the fastest motion (`Found` and
`Least` in [its specs](../rattle/position/specs/Lib.antt)).

| Solver | Proved bound | Relative part |
|---|---|---:|
| `velocity` | `\|T − T*\| ≤ 2·2⁻⁵² T* + 2⁻¹⁰⁷⁴` | 4.5·10⁻¹⁶ |
| `position` (`fastest`, `between`), `position_jerk` | `\|T − T*\| ≤ 8·2⁻⁵² T* + 2⁻¹⁰⁷⁴` | 1.8·10⁻¹⁵ |
| `brake` | `\|T − T*\| ≤ 8·2⁻⁵² T* + 4·2⁻¹⁰⁷⁴` | 1.8·10⁻¹⁵ |
| `velocity_state`, for a velocity or a position | `\|T − T*\| ≤ 2⁻⁵² T* + 3·2⁻¹⁰⁷⁴` | 2.3·10⁻¹⁶ |
| `velocity_state` with a limit for each direction (`fastest_directional`, `stop_directional`) | the same; `2⁻⁵¹ T*` in place of `2⁻⁵² T*` for a profile whose [last ramp is shortened](#two-acceleration-limits-of-very-different-size) | 2.3·10⁻¹⁶; there 4.5·10⁻¹⁶ |
| `position_jerk_state` | `\|T − T*\| ≤ 2⁻⁵² T* + 4·2⁻¹⁰⁷⁴` | 2.3·10⁻¹⁶ |
| `position_jerk_general`, `position_jerk_directional` | `\|T − T*\| ≤ 2⁻⁵² T* + 2⁻¹⁰⁷⁴/J` | 2.3·10⁻¹⁶ |
| `unlimited` | that of the solver it calls, `velocity_state` or `position_jerk_general`; next to a jump of `T*`, for the displacement that this solver answers | 2.3·10⁻¹⁶ |
| `recovery` (`T_r`, the least time back inside the limits) | `\|T − T_r\| ≤ 2⁻⁵² T_r + 2·2⁻¹⁰⁷⁴` | 2.3·10⁻¹⁶ |
| `multi_axis` | `T ≤ (1 + 20·2⁻⁵³) T' + 2⁻¹⁰⁷⁰` | 2.3·10⁻¹⁵ |

For `multi_axis`, `T'` is the duration of any motion of all the axes (`together`), or of any motion on the straight line
(`straight`). The second term of each bound matters only for durations near the smallest binary64 numbers. The relative
parts are rounded up.

## How close to the target

The duration bounds above are relative to the least time. This is what the contracts say about where the motion ends. `T` is
the duration, `v_max` and `a_max` the limits. Where "plus underflow" stands, a term near the smallest binary64 numbers is left
out. Most contracts bound the end twice: relative to the limits, and relative to the move itself. The second one matters for
a small move, because the first alone would also permit an answer that does not move.

| Solver | The end, relative to the limits or a fixed length | The end, relative to the move itself |
|---|---|---|
| `velocity` | `\|v0 + a·t − vf\|`, computed in binary64, below `max(1e-8, 8·2⁻⁵³·max(\|v0\|, \|vf\|))` | speed within `3·2⁻⁵³·\|vf − v0\| + 2⁻¹⁰⁰` |
| `position` | for a requested duration: distance within `2⁻⁷⁴` for `D` below `2⁻⁷⁴` | the fastest motion: distance, or change of speed, within `10·2⁻⁵³·D` at the full acceleration or jerk; for a requested duration: distance within `12·2⁻⁵³·D` for `D` from `2⁻⁷⁴` on |
| `position_jerk` | distance within `max(1e-8, 8·2⁻⁵³·D)` | distance within `8·2⁻⁵³·D`, at the full jerk |
| `brake` | speed within `75·2⁻⁵³·v_max` and acceleration within `22·2⁻⁵³·a_max` of rest, plus underflow | speed within `75·2⁻⁵³·(\|v0\| + a0²/2j)`, plus underflow |
| `velocity_state` | speed within `4·2⁻⁵²·a_max·T`, plus underflow; acceleration within `2⁻⁵¹·a_max` | the phase times are those of a fastest motion that ends exactly on the target, each rounded down |
| `velocity_state` with a limit for each direction | speed within `4·2⁻⁵²·W·T`, plus underflow, and acceleration within `2⁻⁵¹·W`, with `W` the larger of the two limits | the same, with the last ramp shortened where it would end past its limit; the acceleration never passes the limit of the direction of the first ramp, nor the other limit by more than `2⁻⁵¹` of that limit ([below](#two-acceleration-limits-of-very-different-size)) |
| `velocity_state`, for a position | position within `4·2⁻⁵²·v_max·T`, plus underflow; speed within `2⁻⁵¹·v_max` | the same as for a velocity |
| `position_jerk_state` | position within `8·2⁻⁵²·v_max·T`, speed within `8·2⁻⁵²·v_max`, both plus underflow | position and speed relative to the speeds of the move (`arrives`); each phase time is fixed (`rounded`) |
| `position_jerk_general` | position within `2⁻⁴³·v_max·T`, plus underflow; speed within `2⁻⁴³·v_max`; acceleration exact | position and speed relative to the speeds of the move (`precise`); the answer is fixed (`found`) |
| `position_jerk_directional` | none relative to a limit | position within `2⁻⁴¹·S·T`, plus underflow, and speed within `2⁻⁴¹·S`, with `S` the two end speeds of the row and every change of its speed added up without sign (`Safe`); acceleration exact; the answer is fixed (`found`) |
| `multi_axis` | each axis never past its target, short of it by at most `1.1e-8 + 2⁻⁴⁸·D`, `D` the longest axis's distance | short of its target by at most `17·2⁻⁵³` of its own distance, plus `2⁻¹⁰³⁵` |

So a contract still permits an answer that does not get any closer to the target for `position` with `D` below `2⁻⁷⁴`
(`5.3e-23`) and a requested duration, though the program moves there too unless the acceleration that it needs rounds to 0, and its clause `exact` names that answer. The library asks `position` for no
duration, and its `plan` asks `velocity_state` for such moves. For
motions that need an acceleration of at most `2⁻³⁹⁹`, the contract of `fixed_duration_general` permits it too.

In the library, `plan_axes` and `stop` pass the bounds of the last column on, and so does `plan` for each solver that it
asks. Wrong programs that met the contracts without the last column are in [`tests/attacks`](../tests/attacks/README.md).
The [tests](reproduce.md) check the returned answers, which is evidence, not proof.

### Two acceleration limits of very different size

`velocity_state` can take one acceleration limit for each direction, `a_min < 0 < a_max` (`fastest_directional`;
[spec](../spec/velocity-state-1dof.md#limits-per-direction)). **Each limit keeps its own allowance.** The acceleration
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

## One contract in words: velocity control

The contract of [`spec/velocity-1dof.md`](../spec/velocity-1dof.md), over IEEE 754 binary64 and exact rationals:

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

