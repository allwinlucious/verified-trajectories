# The verified code

Fifteen solver crates, one Bazel package each. Every one has the same layout: `src/` (the code and its contracts), `specs/`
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
| [`position_jerk_general`](../rattle/position_jerk_general/), jerk-limited position from any state | `fastest` | [notes](../rattle/position_jerk_general/NOTES.md) |
| [`position_jerk_directional`](../rattle/position_jerk_directional/), the same with separate limits in each direction (`v_min`, `v_max`, `a_min`, `a_max`), which the library uses for a joint that waits for no other | `fastest` | [notes](../rattle/position_jerk_directional/NOTES.md) |
| [`recovery`](../rattle/recovery/), the fastest way back inside the limits from a state outside them | `recover` | [notes](../rattle/recovery/NOTES.md) |
| [`unlimited`](../rattle/unlimited/), one joint with a limit left out or set to zero: a layer over `velocity_state` and `position_jerk_general` | `position`, `trapezoid`, `velocity` | [notes](../rattle/unlimited/NOTES.md) |
| [`queries`](../rattle/queries/), the least and greatest position of a planned motion, also of a joint in a group, when it is at a position or has a speed, and its phases | `motion_extrema`, `motion_first_time_at`, `motion_first_time_at_speed`, `motion_phases` | [notes](../rattle/queries/NOTES.md) |
| [`multi_axis`](../rattle/multi_axis/), several axes from rest to rest | `together`, `straight` | [notes](../rattle/multi_axis/NOTES.md) |
| [`fixed_duration_general`](../rattle/fixed_duration_general/), one joint in exactly the given duration, any end accelerations; with separate limits in each direction two rows in binary64 under the cap on the acceleration limits that the move needs, which pass an exact test of the duration, the limits and the end, or that no motion of exactly the duration ends near the target; the library asks it for the joints of a group | `fixed`, `directional` | [notes](../rattle/fixed_duration_general/NOTES.md) |
| [`fixed_duration_state`](../rattle/fixed_duration_state/), one joint in exactly the given duration, without a jerk limit or controlled by velocity, then also with a limit for each direction | `fixed`, `step`, `step_both` | [notes](../rattle/fixed_duration_state/NOTES.md) |
| [`durations`](../rattle/durations/), several joints of all kinds in any state, with a minimum duration or in whole control cycles | `minimum`, `cycles` | [notes](../rattle/durations/NOTES.md) |
| [`moving_axes_general`](../rattle/moving_axes_general/), several moving joints together, any end accelerations; with separate limits in each direction for some joints the first binary64 duration that no joint rules out, with the answer of `directional` for each joint ([spec](../spec/motion.md#promise-the-program-for-several-joints-with-limits-per-direction); in the library `durations` asks each such joint by itself) | `moving`, `together` | [notes](../rattle/moving_axes_general/NOTES.md) |

In every crate, `src/main.rt` only parses text and prints results. It is outside the contracts. A row that does not
fit the format of its program ends the program with an error; `position_jerk_general` and
`position_jerk_directional` answer it with
`ErrorInvalidInput` instead. Each is
a proved library with that program (`NAME_cli`) over it. [`motion`](../rattle/motion/) is the one-axis library over
the solvers, [`controller`](../rattle/controller/NOTES.md) the control loop and protective stop over it,
[`joint_modes`](../rattle/joint_modes/NOTES.md) several joints with a mode each,
[`joint_loop`](../rattle/joint_loop/NOTES.md) the control loop and protective stop for those,
[`durations`](../rattle/durations/NOTES.md) the common duration of joints of all kinds, also of joints that begin at different times,
[`shared_motion`](../rattle/shared_motion/NOTES.md) the state of a joint of a group at a time,
[`group_motion`](../rattle/group_motion/NOTES.md) all joints of a group together,
[`outside`](../rattle/outside/) a start outside the limits for one joint, over `motion` and `recovery`,
[`outside_joints`](../rattle/outside_joints/) the same for several joints, over `joint_modes`
(these two are described in
[starting outside the limits](../spec/motion.md#4-starting-outside-the-limits)), and
[`ffi`](../rattle/ffi/) the C interface of `motion`, `controller`, `joint_modes` and `joint_loop`. The contracts of `ffi` say that each C function gives the library's
answer; that a C caller's pointers are good is assumed.

Each program reads one case per line, skips empty lines and lines that start with `#`, and prints one row per case, which
starts with the name `id` of the case. These are the columns of four of them:

| Program | Reads | Prints |
|---|---|---|
| `velocity_cli` | `id fastest v0 vf a_max a_min 0`, or `id with_duration v0 vf a_max a_min t_f` | `id ok t a v_end`, with `v_end = v0 + a·t` in binary64; `id none 0 0 0` if the duration is not possible |
| `position_cli` | `id position D v_max a_max 0 t_f`, with 0 for `t_f` for the fastest motion, or `id jerk v0 vf a_max j_max 0` for a change of speed under a jerk limit | `id ok t r k end 0`: the duration, the length of each of the two ramps, their rate with the sign of a change of speed, and the end `k·r·(t − r)`, plus `v0` in a row `jerk`; `id none 0 0 0 0 0` if the duration is not possible |
| `position_jerk_cli` | `id position D v_max a_max j_max 0` | `id ok r h c k x_end 0 0`: the length of a jerk phase, of a hold and of the cruise, the jerk, and the end in binary64 |
| `multi_axis_cli` | `id together n` or `id straight n`, then `D v_max a_max j_max` for each of the `n` joints | `id ok n`, then `r h c k` for each joint |

For a refusal the name of the error stands in place of `ok`, and zeros in place of the numbers (a single one in `multi_axis_cli`).

[`velocity`](../rattle/velocity/NOTES.md) is proved against its contract: any finite velocities, limits in
`[1e-6, 1e9)`, durations at most `7e3 s`, errors otherwise. [`position`](../rattle/position/NOTES.md) is proved
against its contract: any finite `D ≥ 0`, or any two finite ends, which are two velocities under a jerk limit, limits in
`[1e-6, 1e9)`, durations at most `7e3 s`, the stated errors and relative bounds.
[`position_jerk`](../rattle/position_jerk/NOTES.md) is proved against its contract: any finite `D ≥ 0`, limits in
`[1e-6, 1e9)`, durations at most `7e3 s`, the stated errors and relative bounds.
[`brake`](../rattle/brake/NOTES.md) is proved against its contract: every finite state from which a stop within the
limits exists, limits in `[1e-6, 1e9)`, stops of at most `7e3 s`, the stated errors and relative bounds.
[`velocity_state`](../rattle/velocity_state/NOTES.md) (velocity from any state) is proved against its contract:
any finite velocities, limits in `[1e-6, 1e9)`, end accelerations within the limit, durations at most `7e3 s`, the
stated errors and relative bounds. It also takes an acceleration limit for each direction (`fastest_directional`, which
the library uses for one joint), each kept with [its own allowance](#two-acceleration-limits-of-very-different-size). Its
[`stop_directional`](../spec/motion.md#promise-a-stop-keeps-the-speed-limits-exactly) is the protective stop
with a velocity and an acceleration limit for each direction (the library uses it too): the velocity stays
within its limits at every instant, with no allowance. `brake` takes one limit for both directions.
Its `between` is position control without a jerk limit, proved against
[position without a jerk limit](math.md#the-ramp-problem) for an exact displacement, moves of at most `7e3 s`, the stated errors and relative bounds. It requires inputs that
are already checked: limits in `[1e-6, 1e9)`, finite end velocities within the velocity limit. `fastest(0, v0, D, vf, v_max, a_max)` is the same for a
binary64 `D`, takes any six words and refuses the invalid ones.
[`position_jerk_general`](../rattle/position_jerk_general/NOTES.md) (jerk-limited position from any state) is proved
against its contract: any finite `D`, limits in `[1e-6, 1e9)`, end states within the limits from which every
displacement can be reached, least times of at most `7e3 s`, the stated errors and relative bounds. It also answers
the moves without an acceleration at either end, which had a solver of their own with a
tighter end error: `2⁻⁴⁹` of the speed limit times the duration, now `2⁻⁴³`.
[`fixed_duration_general`](../rattle/fixed_duration_general/NOTES.md) and [`moving_axes_general`](../rattle/moving_axes_general/NOTES.md) are proved against
[what they promise](../spec/motion.md#one-joint-in-a-given-duration): any finite `D`, limits in `[1e-6, 1e9)`, end states within the limits
from which every displacement can be reached, durations at most `7e3 s`, and truthful errors. Every allowed error is a share of `P T²`, with
the acceleration `P` that the motion needs, and never more than a share of `V T`. The common duration is at most one binary64 number later than the optimum, and can be earlier, because targets are met within a tolerance. The search for it
makes at most 16 moves for each joint.

[`recovery`](../rattle/recovery/NOTES.md) is proved against [its contract](../rattle/recovery/specs/Lib.antt): any finite state,
limits per direction with sizes in `[1e-6, 1e9)`, a velocity range that holds a ramp from either acceleration limit to
zero (`ErrorVelocityRange` otherwise), recoveries of at most `7e3 s`, the stated errors and allowances.

[`unlimited`](../rattle/unlimited/NOTES.md) is proved against [its contract](../rattle/unlimited/specs/Lib.antt): speed and acceleration
limits may also be infinite, from 1e9 on or zero, and the jerk limit infinite or zero. An answer is the fastest under the real limits. `ErrorLimitRange` is the answer for a jerk limit from 1e9
on, such an acceleration limit without a jerk limit, a positive limit below 1e-6, a constant speed or acceleration outside `[1e-6, 1e9)`, and a limit that is
not there where a motion that fast might reach 1e9. With a zero limit it decides exactly whether the joint is there, keeps its speed or acceleration until it
is, or cannot get there. Every input has one kind, from an ordered table, and the contract allows only the answers of that kind.

[`multi_axis`](../rattle/multi_axis/NOTES.md) (several axes from rest to rest) is proved against
[its contract](../rattle/multi_axis/specs/Lib.antt): any finite distances, limits in `[1e-6, 1e9)`, the stated errors, limits,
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
| `position_jerk_general` | position within `2⁻⁴³·v_max·T`, plus underflow; speed within `2⁻⁴³·v_max`; acceleration exact | position and speed relative to the speeds of the move (`precise`); the answer is fixed (`found`) |
| `position_jerk_directional` | none relative to a limit | position within `2⁻⁴¹·S·T`, plus underflow, and speed within `2⁻⁴¹·S`, with `S` the two end speeds of the row and every change of its speed added up without sign (`Safe`); acceleration exact; the answer is fixed (`found`) |
| `fixed_duration_general` with a limit for each direction (`directional`) | none relative to a given limit | position within `2R` and speed within `2⁻⁴³·min(A·T, V)`, plus underflow, where `R = min(2⁻⁴³·A·T² + 2⁻⁵¹·(\|v0\| + \|vf\|)·T, 2⁻⁴³·V·T)`, `V` is the larger speed limit and `A` is at most **the cap on the acceleration limits that the move needs**: the larger given limit halved as often as a motion within `[max(a_min, −P), min(a_max, P)]` still ends within half its own allowance of the target (`Lowered`); acceleration exact. A share of the move is no clause of the contract. It follows from `Lowered` by [an argument](math.md#a-limit-for-each-direction) that no proof checker has read and that the checker holds every answer to: from rest to rest `2R` is at most `2⁻³⁴·\|D\|`, as for one limit, where the cap is at most four times the smaller acceleration limit and the move is not held up by a speed limit far below the other one. For a target within about `1e-6` of the furthest motion with limits far apart `2R` is up to `2.5e-6·\|D\|` in the tests, and the answer can end `3.4e-7·\|D\|` before a target that the given limits reach. The cap is not halved below an end acceleration ([why](math.md#a-limit-for-each-direction)) |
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
[`position_jerk_directional`](../rattle/position_jerk_directional/NOTES.md) gives, or it asks for the next duration
that the joint can do, `5/3 s` here. In a group that has to arrive together this is the duration that all joints can
do, which the solver for several joints finds: `together` of `moving_axes_general` passes over a duration that
stands alone and is no binary64 number, and never lets a joint arrive before the others
([spec](../spec/motion.md#promise-the-program-for-several-joints-with-limits-per-direction)).

## One contract in words: velocity control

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

