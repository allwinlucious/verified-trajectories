# Several joints, each with its own mode

[Specification](../../spec/many-axes-modes.md#the-first-version)

`plan_joints` takes a list of joints. Each has an input as for `plan` and one mode: `Time`, `IfNecessary`, `Line`,
`Independent` or `Off`. It returns one motion for each joint, or one of four errors. `plan_joints_at` has a least duration or a control cycle for the group too. It finds no motion of its own: each
answer is `plan`'s, `plan_axes`'s, that of [`group_motion`](../group_motion/NOTES.md), or for a joint that is off the motion that goes on at its acceleration.

## How it works

1. Every joint is planned alone, so an invalid joint is reported whatever its mode is. A joint that is off gets the words of a
   motion without phases, which `sample` continues with the state it is in.
2. The group is every joint that has to share a duration. With one joint or none, the first step has the answer.
3. A larger group goes to `plan_axes` if all its joints move from rest to rest by position with a jerk limit, and all or none
   of them are on the line. Its trajectories replace those of the first step. Any other group, and one with a setting, goes to `arrange` of `group_motion`. It plans several joints on the line as one, if their states are on it, and otherwise answers `Line`.
4. A joint that has ended with an acceleration must keep its speed limit until the last joint ends. That is compared exactly.

A [`Motion`](src/motion.rt) is a trajectory of `motion` or a motion of `shared_motion`, with one function each for the state at a time, the state after a cycle, the duration and the jerk ([`src/jerk.rt`](src/jerk.rt)).

## What is proved

`plan_joints` is total: for every list it ends without a panic. Its contract has three clauses
([`specs`](specs/Lib.antt)).

- `Planned`: which answer is allowed. A joint outside the group has the motion that `plan` promises for it alone. The group has
  the promise of `plan_axes` or of `arrange` for its joints, dealt back in order. A joint that is off has at every `t ≥ 0` exactly the state
  that goes on from its current one. Each error is allowed only for its reason, and `Line` and `SpeedLimit` only if
  every joint has a motion of its own.
- `span` is in the crate `outside_joints` over this one ([`src/span.rt`](../outside_joints/src/span.rt)), since a motion can begin with a way back. It says when the first and the last of several
  motions end, and which these are (`Spans` in [`specs/Span.antt`](../outside_joints/specs/Span.antt)). The comparison is of the exact durations. That the contract admits one answer is proved in
  [an attack package](../../tests/attacks/outside_joints/proofs/Span.antt).
- An error names the joint that caused it, and is without a joint only where no single one did: an empty list, or a
  group that is refused although every joint has a motion of its own.
- `Bounded`: without an error, every joint that is not off and is controlled by position keeps `|v| ≤ v_max (1 + 2·10⁻¹²)`
  for every `t > 0` until the last joint has ended.
- `Kept`: every joint that is not off has a motion with what `plan` promises for any answer (`Always`), and in position control it ends exactly
  at the target acceleration, with a target speed within the limit unless that acceleration is 0. This follows from `Planned`. It is stated because [`joint_loop`](../joint_loop/NOTES.md) keeps
  motions of a group for many cycles and needs it for each joint alone.

What `plan`, `plan_axes` and `arrange` promise is in their own contracts, so the least time and the limits are as good as there. The C
function's contract, [`JointsCall`](../ffi/specs/Joints.antt), says that it gives this answer for the first `count` joints and
zeros after them. The proofs have no axiom and no unproved module.

[`tests/attacks/joint_modes`](../../tests/attacks/joint_modes/proofs/Refused.antt) proves for every list of joints that wrong
answers of fifteen kinds do not meet the contract. For several joints on the line, [`Lines.antt`](../../tests/attacks/joint_modes/proofs/Lines.antt) proves that all are at one share of their way at every instant. While groups that move were added, it found two wrong programs that the new contract admitted: the error `Line` for a group that `plan_axes` can plan, and a refusal of joints that have nobody to arrive with. Both are refused now.

## Not there

- another path if there is none on the line: that is the error `Line`
- the jerk of a motion in a moving group
- a proved bound on the size of the exact numbers in a sample of such a motion
- the field that an error is about (for a joint that `plan` refuses, motion's `check` gives it), and the common duration as a value of its own

## Tests

[`tests/check_joint_modes.py`](../../tests/check_joint_modes.py) works through the C library and Python. It decides from the
spec who answers for each joint and compares the words, and it computes the motion of a joint that is off and the speeds itself.

- 3,049 calls with 1 to 32 joints, 0 failures: 2,689 plans, 109 `Line`, 220 `SpeedLimit`, 11 `InvalidInput`,
  4 `TrajectoryDuration`, and 16 errors that only infinite and zero limits have. The joints in another order get the same answers in that order.
- 1,257 groups that move or have a setting are checked by themselves, 629 of them with a joint without a speed or acceleration limit, and 674 with joints on a line, which have to be at the same share of their ways at every time: one duration, both ends, the limits, that position, speed and acceleration belong together, and on
  fractions that nothing shorter is possible, or no smaller number of cycles.
- Against Ruckig, through its public interface with a setting for each joint: the figures are
  [in the spec](../../spec/many-axes-modes.md#compared-with-ruckig).

Times of a call from C, the best of 60 runs on a shared PC, for seven joints from rest to rest with one set of limits: 5.3 µs with `Time`, 4.3 µs with `Line` and 0.7 µs with `Independent`. Before moving groups were planned it
was 5.2, 4.1 and 0.5 µs. The difference is mostly the larger output. From Python, before [moving groups were planned faster](../joint_loop/NOTES.md#time-per-call), seven joints that moved took 370 µs, seven on a line 180 µs and the same ones off it 470 µs. The state of one of them at a time takes 3.1 µs, against 1.2 µs for a joint from rest to rest.
