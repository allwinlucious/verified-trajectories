# The verified code

Nineteen solver crates, one Bazel package each. Every one has the same layout: `src/` (the code and its contracts), `specs/`
(the definitions the contracts use), `proofs/` (AnTT, checked by the build) and `NOTES.md` (what is implemented,
what the proof covers, how it was tested). [The library](library.md) uses all but `recovery`, `unlimited`, `queries`,
`durations`, the three `fixed_duration` crates and the two `moving_axes` crates, which are separate programs.

| Crate | Functions | Notes |
|---|---|---|
| [`velocity`](../rattle/velocity/) | `fastest`, `with_duration` | [notes](../rattle/velocity/NOTES.md) |
| [`position`](../rattle/position/), rest to rest | `fastest`, `with_duration` | [notes](../rattle/position/NOTES.md) |
| [`scurve`](../rattle/scurve/), velocity under a jerk limit | `fastest`, `with_duration` | [notes](../rattle/scurve/NOTES.md) |
| [`position_jerk`](../rattle/position_jerk/), the 7-phase profile, rest to rest | `fastest` | [notes](../rattle/position_jerk/NOTES.md) |
| [`brake`](../rattle/brake/), the guaranteed stop | `stop` | [notes](../rattle/brake/NOTES.md) |
| [`velocity_state`](../rattle/velocity_state/), velocity from any state | `fastest` | [notes](../rattle/velocity_state/NOTES.md) |
| [`position_state`](../rattle/position_state/), position from any state | `fastest` | [notes](../rattle/position_state/NOTES.md) |
| [`position_jerk_state`](../rattle/position_jerk_state/), jerk-limited position between moving states | `fastest` | [notes](../rattle/position_jerk_state/NOTES.md) |
| [`position_jerk_general`](../rattle/position_jerk_general/), jerk-limited position from any state | `fastest` | [notes](../rattle/position_jerk_general/NOTES.md) |
| [`recovery`](../rattle/recovery/), the fastest way back inside the limits from a state outside them (not yet used by the library) | `recover` | [notes](../rattle/recovery/NOTES.md) |
| [`unlimited`](../rattle/unlimited/), one joint with a limit left out or set to zero: a layer over `position_state` and `position_jerk_general` (not yet used by the library) | `position`, `trapezoid`, `velocity` | [notes](../rattle/unlimited/NOTES.md) |
| [`queries`](../rattle/queries/), the least and greatest position of a planned motion, and when it is at a position (not yet used by the library) | `extrema`, `first_time_at` | [notes](../rattle/queries/NOTES.md) |
| [`multi_axis`](../rattle/multi_axis/), several axes from rest to rest | `together`, `straight` | [notes](../rattle/multi_axis/NOTES.md) |
| [`fixed_duration`](../rattle/fixed_duration/), one moving joint in exactly the given duration, zero end accelerations | `fixed` | [notes](../rattle/fixed_duration/NOTES.md) |
| [`fixed_duration_general`](../rattle/fixed_duration_general/), one joint in exactly the given duration, any end accelerations | `fixed` | [notes](../rattle/fixed_duration_general/NOTES.md) |
| [`fixed_duration_state`](../rattle/fixed_duration_state/), one joint in exactly the given duration, without a jerk limit or controlled by velocity | `fixed`, `step` | [notes](../rattle/fixed_duration_state/NOTES.md) |
| [`durations`](../rattle/durations/), several joints of all kinds in any state, with a minimum duration or in whole control cycles | `minimum`, `cycles` | [notes](../rattle/durations/NOTES.md) |
| [`moving_axes`](../rattle/moving_axes/), several moving joints together, zero end accelerations | `moving` | [notes](../rattle/moving_axes/NOTES.md) |
| [`moving_axes_general`](../rattle/moving_axes_general/), several moving joints together, any end accelerations | `moving` | [notes](../rattle/moving_axes_general/NOTES.md) |

AI agents wrote them in a [clean room](clean-room.md): they saw the spec and Rattle's documentation, never Ruckig or
another trajectory library. Which agent built and which reviewed each crate is in the [progress log](progress.md).

In every crate, `src/main.rt` only parses text and prints results. It is outside the contracts. A row that does not
fit the format of the crate's spec ends the program with an error; `position_jerk_general` answers it with
`ErrorInvalidInput` instead. Each is
a proved library with that program (`NAME_cli`) over it. [`motion`](../rattle/motion/) is the one-axis library over
the solvers, [`controller`](../rattle/controller/NOTES.md) the control loop and protective stop over it,
[`joint_modes`](../rattle/joint_modes/NOTES.md) several joints with a mode each,
[`joint_loop`](../rattle/joint_loop/NOTES.md) the control loop and protective stop for those,
[`any_joints`](../rattle/any_joints/NOTES.md) one list for joints of all kinds under `durations`, and
[`ffi`](../rattle/ffi/) the C interface of `motion`, `controller`, `joint_modes` and `joint_loop`. The contracts of `ffi` say that each C function gives the library's
answer; that a C caller's pointers are good is assumed.

[`velocity`](../rattle/velocity/NOTES.md) is proved against its current spec: any finite velocities, limits in
`[1e-6, 1e9)`, durations at most `7e3 s`, errors otherwise. [`position`](../rattle/position/NOTES.md) is proved
against its current spec: any finite `D ≥ 0`, limits in `[1e-6, 1e9)`, durations at most `7e3 s`, the stated errors
and relative bounds. [`scurve`](../rattle/scurve/NOTES.md) (jerk-limited velocity) is proved against its current
spec: any finite velocities, limits in `[1e-6, 1e9)`, durations at most `7e3 s`, errors otherwise.
[`position_jerk`](../rattle/position_jerk/NOTES.md) is proved against its current spec: any finite `D ≥ 0`, limits in
`[1e-6, 1e9)`, durations at most `7e3 s`, the stated errors and relative bounds.
[`brake`](../rattle/brake/NOTES.md) is proved against its current spec: every finite state from which a stop within the
limits exists, limits in `[1e-6, 1e9)`, stops of at most `7e3 s`, the stated errors and relative bounds.
[`velocity_state`](../rattle/velocity_state/NOTES.md) (velocity from any state) is proved against its current spec:
any finite velocities, limits in `[1e-6, 1e9)`, end accelerations within the limit, durations at most `7e3 s`, the
stated errors and relative bounds.
[`position_state`](../rattle/position_state/NOTES.md) is proved against its current spec: any finite `D`, limits in
`[1e-6, 1e9)`, end velocities within the velocity limit, moves of at most `7e3 s`, the stated errors and relative bounds.
[`position_jerk_state`](../rattle/position_jerk_state/NOTES.md) (jerk-limited position between moving states) is proved
against its current spec: any finite `D`, limits in `[1e-6, 1e9)`, end velocities within the velocity limit, moves of
at most `7e3 s`, the stated errors and relative bounds. Its duration error is not sharp: a move whose least time is
within `1.6·10⁻¹² s` below `7e3 s` is refused when the phases built for it, rounded, sum to more than `7e3 s`; the
contract names those phases, so nothing else is refused for its duration.
[`position_jerk_general`](../rattle/position_jerk_general/NOTES.md) (jerk-limited position from any state) is proved
against its current spec: any finite `D`, limits in `[1e-6, 1e9)`, end states within the limits from which every
displacement can be reached, least times of at most `7e3 s`, the stated errors and relative bounds.
[`fixed_duration`](../rattle/fixed_duration/NOTES.md) and [`moving_axes`](../rattle/moving_axes/NOTES.md) are proved against
[their spec](../spec/fixed-duration.md): any finite `D`, limits in `[1e-6, 1e9)`, end velocities within the velocity limit,
zero end accelerations, durations at most `7e3 s`, and truthful errors. The common duration has a proved bound on one
side only: it is at most one binary64 number later than the optimum. It can be earlier, because targets are met within a
tolerance.
[`fixed_duration_general`](../rattle/fixed_duration_general/NOTES.md) and [`moving_axes_general`](../rattle/moving_axes_general/NOTES.md) are proved against
[their spec](../spec/fixed-duration-general.md): any finite `D`, limits in `[1e-6, 1e9)`, end states within the limits
from which every displacement can be reached, durations at most `7e3 s`, and truthful errors. Every allowed error is a share of `P T²`, with
the acceleration `P` that the motion needs, and never more than a share of `V T`. The common duration is at most one binary64 number later than the optimum, and can be earlier, as above. The search for it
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

`T` is the duration of the returned profile: its `t` field (`velocity`, `position`, `scurve`), or else the exact sum
of its phase lengths, a real number that need not be a binary64 one. `T*` is the least time of any motion within the
limits. Each bound is part of the
contract of the corresponding solver function (`fastest`; `stop` for `brake`; `together` and `straight` for
`multi_axis`) for every input it answers, rounding included. For `velocity`, `position` and `scurve` it is proved of
`fastest`, not of `with_duration`, which returns a motion of the requested duration. For `position`, `run_case` (used
by the binary and by `plan`) states the same bound for `t = 0`, which asks for the fastest motion (`Least` in
[its specs](../rattle/position/specs/Lib.antt)).

| Solver | Proved bound | Relative part |
|---|---|---:|
| `velocity` | `\|T − T*\| ≤ 2·2⁻⁵² T* + 2⁻¹⁰⁷⁴` | 4.5·10⁻¹⁶ |
| `position` (`fastest`), `scurve`, `position_jerk` | `\|T − T*\| ≤ 8·2⁻⁵² T* + 2⁻¹⁰⁷⁴` | 1.8·10⁻¹⁵ |
| `brake` | `\|T − T*\| ≤ 8·2⁻⁵² T* + 4·2⁻¹⁰⁷⁴` | 1.8·10⁻¹⁵ |
| `velocity_state`, `position_state` | `\|T − T*\| ≤ 2⁻⁵² T* + 3·2⁻¹⁰⁷⁴` | 2.3·10⁻¹⁶ |
| `position_jerk_state` | `\|T − T*\| ≤ 2⁻⁵² T* + 4·2⁻¹⁰⁷⁴` | 2.3·10⁻¹⁶ |
| `position_jerk_general` | `\|T − T*\| ≤ 2⁻⁵² T* + 2⁻¹⁰⁷⁴/J` | 2.3·10⁻¹⁶ |
| `unlimited` | that of the solver it calls, `position_state` or `position_jerk_general`; next to a jump of `T*`, for the displacement that this solver answers | 2.3·10⁻¹⁶ |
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
| `position` | distance within `2⁻⁷⁴` for `D` below `2⁻⁷⁴` | distance within `12·2⁻⁵³·D` for `D` from `2⁻⁷⁴` on |
| `scurve` | none | speed within `2⁻⁴⁹·\|vf − v0\| + 2⁻⁹⁰⁰`; for a smaller change `full`, `paced` and `measured` say that it moves |
| `position_jerk` | distance within `max(1e-8, 8·2⁻⁵³·D)` | distance within `8·2⁻⁵³·D`, at the full jerk |
| `brake` | speed within `75·2⁻⁵³·v_max` and acceleration within `22·2⁻⁵³·a_max` of rest, plus underflow | speed within `75·2⁻⁵³·(\|v0\| + a0²/2j)`, plus underflow |
| `velocity_state` | speed within `4·2⁻⁵²·a_max·T`, plus underflow; acceleration within `2⁻⁵¹·a_max` | the phase times are those of a fastest motion that ends exactly on the target, each rounded down |
| `position_state` | position within `4·2⁻⁵²·v_max·T`, plus underflow; speed within `2⁻⁵¹·v_max` | the same |
| `position_jerk_state` | position within `8·2⁻⁵²·v_max·T`, speed within `8·2⁻⁵²·v_max`, both plus underflow | position and speed relative to the speeds of the move (`arrives`); each phase time is fixed (`rounded`) |
| `position_jerk_general` | position within `2⁻⁴³·v_max·T`, plus underflow; speed within `2⁻⁴³·v_max`; acceleration exact | position and speed relative to the speeds of the move (`precise`); the answer is fixed (`found`) |
| `fixed_duration`, `moving_axes` | position within `2⁻⁴⁶·v_max·T`, plus underflow; speed within `2⁻⁴⁷·v_max`; acceleration exact | position within `2⁻⁴⁴·max(\|v0\|·T, \|vf\|·T, D)`, plus underflow; never faster than four times what that asks for |
| `multi_axis` | each axis never past its target, short of it by at most `1.1e-8 + 2⁻⁴⁸·D`, `D` the longest axis's distance | short of its target by at most `17·2⁻⁵³` of its own distance, plus `2⁻¹⁰³⁵` |

So a contract still permits an answer that does not get any closer to the target for `position` with `D` below `2⁻⁷⁴`
(`5.3e-23`), and the program gives that answer. The library's `plan` asks `position_state` for such moves instead. At the
edge of underflow, up to `2⁻¹⁰⁰⁴` of the duration, the contracts of `fixed_duration` and `moving_axes` permit it too.

In the library, `plan_axes` and `stop` pass the bounds of the last column on, and so does `plan` for each solver that it
asks. Wrong programs that met the contracts without the last column are in [`tests/attacks`](../tests/attacks/README.md).
The [tests](reproduce.md) check the returned answers, which is evidence, not proof.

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

