# Several joints, each with its own mode

[Specification](../../spec/many-axes-modes.md#the-first-version)

`plan_joints` takes a list of joints. Each has an input as for `plan` and one mode: `Time`, `IfNecessary`, `Line`,
`Independent` or `Off`. It returns one trajectory for each joint, or one of four errors. It finds no motion of its own: each
answer is `plan`'s, `plan_axes`'s, or for a joint that is off the motion that goes on at its acceleration.

## How it works

1. Every joint is planned alone, so an invalid joint is reported whatever its mode is. A joint that is off gets the words of a
   motion without phases, which `sample` continues with the state it is in.
2. The group is every joint that has to share a duration. With one joint or none, the first step has the answer.
3. A larger group goes to `plan_axes` if all its joints move from rest to rest by position with a jerk limit, and all or none
   of them are on the line. Its trajectories replace those of the first step. Any other group is the error `CommonDuration`.
4. A joint that has ended with an acceleration must keep its speed limit until the last joint ends. That is compared exactly.

The general common duration of moving joints belongs in step 3. The spec says which two functions it needs.

## What is proved

`plan_joints` is total: for every list it ends without a panic. Its contract has three clauses
([`specs`](specs/Lib.antt)).

- `Planned`: which answer is allowed. A joint outside the group has the motion that `plan` promises for it alone. The group has
  the promise of `plan_axes` for its joints, dealt back in order. A joint that is off has at every `t ≥ 0` exactly the state
  that goes on from its current one. Each error is allowed only for its reason, and `CommonDuration` and `SpeedLimit` only if
  every joint has a motion of its own.
- An error names the joint that caused it, and is without a joint only where no single one did: an empty list, or a
  group that `plan_axes` refuses although every joint has a motion of its own.
- `Bounded`: without an error, every joint that is not off and is controlled by position keeps `|v| ≤ v_max (1 + 2·10⁻¹²)`
  for every `t > 0` until the last joint has ended.
- `Kept`: every joint that is not off has a motion with what `plan` promises for any answer (`Always`), and in position control it ends exactly
  at the target acceleration, with a target speed within the limit unless that acceleration is 0. This follows from `Planned`. It is stated because [`joint_loop`](../joint_loop/NOTES.md) keeps
  motions of a group for many cycles and needs it for each joint alone.

What `plan` and `plan_axes` promise is in their own contracts, so the least time and the limits are as good as there. The C
function's contract, [`JointsCall`](../ffi/specs/Joints.antt), says that it gives this answer for the first `count` joints and
zeros after them. The proofs have no axiom and no unproved module.

[`tests/attacks/joint_modes`](../../tests/attacks/joint_modes/proofs/Refused.antt) proves for every list of joints that wrong
answers of eight kinds do not meet the contract. No wrong program that meets the contract was found.

## Not there

- a group with a joint that starts or arrives moving, is controlled by velocity or has no jerk limit, and `Line` together with
  `Time`: the error `CommonDuration`
- a line for moving joints whose states are collinear: also `CommonDuration`, never another path
- the field that an error is about (for a joint that `plan` refuses, motion's `check` gives it), and the common duration as a value of its own

## Tests

[`tests/check_joint_modes.py`](../../tests/check_joint_modes.py) works through the C library and Python. It decides from the
spec who answers for each joint and compares the words, and it computes the motion of a joint that is off and the speeds itself.

- 3,027 calls with 1 to 32 joints, 0 failures: 2,499 motions, 281 `CommonDuration`, 238 `SpeedLimit`, 5 `InvalidInput`,
  4 `TrajectoryDuration`. The joints in another order get the same answers in that order.
- Against Ruckig, through its public interface with a setting for each joint: the figures are
  [in the spec](../../spec/many-axes-modes.md#compared-with-ruckig).

Seven joints take 26 µs a call with `Time`, 22 µs with `Line` and 14 µs with `Independent`, against 11 µs for
`plan_axes` alone (the best of 20 runs from Python on a shared PC; one set of limits). The difference is the first step, which plans
each joint of a group alone too.
