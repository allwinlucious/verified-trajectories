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

The current binaries are proved against the earlier specs, not the updated target specs: positive limits in
`[1e-6, 1e6]`, durations at most `1e13`, velocity caps `±1e6` (velocity control) or `±2000` (jerk-limited velocity and
the two state crates), displacements at most `2000` (`position_jerk`, `position_jerk_state`) or `10000`
(`position_state`, `position_jerk_general`), and each crate's old fixed bounds recorded exactly in its spec's status paragraph and its
`NOTES.md` (for example velocity `V_TOL = 1e-8`, `A_TOL = 1e-12`; the fixed `1e-8` and `1e-12` bounds of the other
crates, plus brake's `T_stop < 1e13`). The updated specs accept our own range of positive limits in `[1e-6, 1e9)`
and durations at most `7e3 s`, reject anything else with an error, and use relative/ulp-floored accuracy bounds as
classified in [wide-limit-bounds.md](wide-limit-bounds.md); the binaries must be reproved and recoded to match.

## One contract in words: velocity control

The current binary's contract is the old spec's guarantee; the updated spec in
[`spec/velocity-1dof.md`](../spec/velocity-1dof.md) widens the range and tightens the bounds as noted below. Over
IEEE 754 binary64 and exact rationals:

- Current binary `fastest`: finite results; `a_min ≤ a ≤ a_max` exactly; `0 ≤ t ≤ 1e13`;
  `|v0 + a·t − vf| < 1e-8` as computed in `f64`; and it moves the right way. Updated spec: `0 ≤ t ≤ 7e3` or
  `ErrorTrajectoryDuration`, and `|v0 + a·t − vf| < max(1e-8, 8·2⁻⁵³·max(|v0|, |vf|))`.
- Current binary `with_duration`: `t = t_f` exactly; the limits hold up to a relative `1e-12`; the target is reached;
  and it returns a profile whenever the exact quotient `(vf − v0)/t_f` is within the limits. Updated spec:
  `t_f ∈ [1e-9, 7e3]`, relative allowance `A_TOL = 2⁻⁵⁰`, and the same relative/ulp endpoint bound.

The proofs ([`rattle/velocity/proofs/`](../rattle/velocity/proofs/)) bound every rounding, underflow included.
`bazel build //...` checks them and builds the binary. The binary also carries the optimality proof, the Lean theorem carried into
AnTT: `fastest`'s duration is the least over every real velocity path within the limits (`Motion.fastest_isLeast`),
and in floats it is within `2⁻⁵¹·T* + 2⁻¹⁰⁷⁴` of that optimum; `with_duration` succeeds at any `t_f` at or above it.
On all 81,079 cases it meets every guarantee of the old spec, within 0.92 ulp of the exact optimum.

