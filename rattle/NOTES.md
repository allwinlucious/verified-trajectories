# Velocity crate

`fastest` selects the acceleration limit by direction and divides the rounded
velocity change by that limit. `with_duration` divides by the requested time
and compares the candidate acceleration with binary64 limits scaled by
`1.0000000000005`. This padding covers rounding near the exact feasibility
boundary. The allowed input bounds are the binary64 encodings of the spec's
decimal literals.

Both functions are `#[total]`. The `fastest` contract proves finite outputs,
exact acceleration limits, a duration in `[0, T_HI]`, the stipulated
binary64 endpoint error bound, and the directional and zero-change
guarantees. The `with_duration` contract proves finite outputs, exact
duration, the relative acceleration limits, and the same endpoint error
bound on success. It also proves success whenever the rational quotient of
the exact input values is inside the acceleration limits. The real
acceleration tolerance is exactly `1 / 1000000000000`.

`Arithmetic.antt` bounds IEEE 754 rounding, including underflow.
`Kinematics.antt` uses those bounds for the profile contracts, and
`Obligations.antt` connects the lemmas to Rattle's generated goals.
`velocity` reads and writes the specified text protocol.

## Verification

`bazel build //...` passed on Modal in job `rattle-prove-20261220-053050`,
including the `velocity` theorem and verdict. The built sources match the
local crate. The build declares no axioms or modules exempt from proof.
Four prove jobs were used in total, one earlier RWTH attempt and three Modal
jobs. The successful log is in `build/out-4/out/prove.log`.

A fresh Docker generation matched all 81,079 staged cases. A separate
arithmetic check of the formulas on those cases passed the Phase 1 bounds
with a maximum endpoint error of `3.4924596548080444e-10`.

The strict checker is pending. The successful job logged
`bazel-bin/velocity`, but its collector filters for `rattle_binary`.
The pinned Rattle macro creates the Bazel rule `_binary`. The job exported
only its log and did not run the cases. Work stopped at the job artifact
collection failure as required by the clean-room brief.

The staging directory was removed. The compute service retains the job
records and uploaded inputs. No files were left outside the local workspace.
