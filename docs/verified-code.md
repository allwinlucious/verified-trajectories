# The verified code

Nine crates, one Bazel package each. Every one has the same layout: `src/` (the code and its contracts), `specs/`
(the definitions the contracts use), `proofs/` (AnTT, checked by the build) and `NOTES.md` (what is implemented,
what the proof covers, how it was tested).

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
| [`position_jerk_general`](../rattle/position_jerk_general/), jerk-limited position from any state; **optimality proved only for a few inputs** | `run_case`, `closed_form` | [notes](../rattle/position_jerk_general/NOTES.md) |

AI agents wrote them in a [clean room](clean-room.md): they saw the spec and Rattle's documentation, never Ruckig or
another trajectory library. Which agent built and which reviewed each crate is in the [progress log](progress.md).

In every crate, `src/main.rt` only parses text and prints results. It is outside the contracts.

[`velocity`](../rattle/velocity/NOTES.md) is proved against its current spec: any finite velocities, limits in
`[1e-6, 1e9)`, durations at most `7e3 s`, errors otherwise. [`position`](../rattle/position/NOTES.md) is proved
against its current spec: any finite `D ≥ 0`, limits in `[1e-6, 1e9)`, durations at most `7e3 s`, the stated errors
and relative bounds. [`scurve`](../rattle/scurve/NOTES.md) (jerk-limited velocity) is proved against its current
spec: any finite velocities, limits in `[1e-6, 1e9)`, durations at most `7e3 s`, errors otherwise.
[`position_jerk`](../rattle/position_jerk/NOTES.md) is proved against its current spec: any finite `D ≥ 0`, limits in
`[1e-6, 1e9)`, durations at most `7e3 s`, the stated errors and relative bounds.
[`brake`](../rattle/brake/NOTES.md) is proved against its current spec: any finite state within the limits,
limits in `[1e-6, 1e9)`, stops of at most `7e3 s`, the stated errors and relative bounds.
[`velocity_state`](../rattle/velocity_state/NOTES.md) (velocity from any state) is proved against its current spec:
any finite velocities, limits in `[1e-6, 1e9)`, end accelerations within the limit, durations at most `7e3 s`, the
stated errors and relative bounds.
[`position_state`](../rattle/position_state/NOTES.md) is proved against its current spec: any finite `D`, limits in
`[1e-6, 1e9)`, moves of at most `7e3 s`, the stated errors and relative bounds. The other two binaries
(`position_jerk_state` and `position_jerk_general`) are proved against the earlier spec, not the updated target spec: positive limits in
`[1e-6, 1e6]`, durations at most `1e13`, displacements at most `2000` (`position_jerk_general`: `10000`), and their old fixed
bounds recorded exactly in each spec's status paragraph and `NOTES.md`. The updated spec accepts our own range of positive limits in
`[1e-6, 1e9)` and durations at most `7e3 s`, rejects anything else with an error, and uses relative/ulp-floored
accuracy bounds as classified in [wide-limit-bounds.md](wide-limit-bounds.md); they must be reproved and recoded to
match.

## One contract in words: velocity control

The contract of [`spec/velocity-1dof.md`](../spec/velocity-1dof.md), over IEEE 754 binary64 and exact rationals:

- `fastest`: finite results; `a_min ≤ a ≤ a_max` exactly; `0 ≤ t ≤ 7e3`; `|v0 + a·t − vf| < max(1e-8,
  8·2⁻⁵³·max(|v0|, |vf|))` as computed in `f64`; and it moves the right way. A move that takes more than `7e3 s`
  is refused with `ErrorTrajectoryDuration`.
- `with_duration`: `t = t_f` exactly; the limits hold up to a relative `2⁻⁵⁰`; the target is reached within the
  same bound; and it returns a profile whenever the exact quotient `(vf − v0)/t_f` is within the limits.

The proofs ([`rattle/velocity/proofs/`](../rattle/velocity/proofs/)) bound every rounding, underflow included.
`bazel build //...` checks them and builds the binary. The binary also carries the optimality proof, the Lean theorem carried into
AnTT: `fastest`'s duration is the least over every real velocity path within the limits (`Motion.fastest_isLeast`),
and in floats it is within `2⁻⁵¹·T* + 2⁻¹⁰⁷⁴` of that optimum; `with_duration` succeeds at any `t_f` at or above it.
On 93,002 cases across the range and 81,079 older cases it meets every guarantee, within 0.92 ulp of the exact
optimum.

