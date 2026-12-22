# The verified code

Eight crates, one Bazel package each. Every one has the same layout: `src/` (the code and its contracts), `specs/`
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

AI agents wrote them in a [clean room](clean-room.md): they saw the spec and Rattle's documentation, never Ruckig or
another trajectory library. Which agent built and which reviewed each crate is in the [progress log](progress.md).

In every crate, `src/main.rt` only parses text and prints results. It is outside the contracts.

## One contract in words: velocity control

Each function's contract is its spec's guarantees, over IEEE 754 binary64 and exact rationals:

- `fastest`: finite results; `a_min ≤ a ≤ a_max` exactly; `0 ≤ t ≤ 1e13`; `|v0 + a·t − vf| < 1e-8` as computed in
  `f64`; and it moves the right way.
- `with_duration`: `t = t_f` exactly; the limits hold up to a relative `1e-12`; the target is reached; and it returns a
  profile whenever the exact quotient `(vf − v0)/t_f` is within the limits.

The proofs ([`rattle/velocity/proofs/`](../rattle/velocity/proofs/)) bound every rounding, underflow included.
`bazel build //...` checks them and builds the binary. The binary also carries the optimality proof, the Lean theorem carried into
AnTT: `fastest`'s duration is the least over every real velocity path within the limits (`Motion.fastest_isLeast`),
and in floats it is within `2⁻⁵¹·T* + 2⁻¹⁰⁷⁴` of that optimum; `with_duration` succeeds at any `t_f` at or above it.
On all 81,079 cases it meets every guarantee of the spec, within 0.92 ulp of the exact optimum.

