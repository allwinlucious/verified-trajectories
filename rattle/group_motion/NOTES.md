# All joints of a group, in any state of motion

`together(inputs, pace)` turns the inputs of the library into questions for [`durations`](../durations/NOTES.md), and its answers into motions with [`shared_motion`](../shared_motion/NOTES.md).
[spec/group-motion.md](../../spec/group-motion.md#all-joints-of-a-group) says in words what [`specs/Lib.antt`](specs/Lib.antt) says in AnTT.

## What is proved

The functions are total. Everything is proved: no axioms, no unproved modules.

| Function | What is proved |
|---|---|
| `ask(input)` | `Question`: the question of the joint, in the range of its solver, or that it has none there |
| `write(input, T, question, answer)` | `Written`: the motion with the numbers of the answer, and what the solver promises, for that motion at every time |
| `wide::stood(input)`, `wide::narrow(inputs, questions, t)` | the input with a number for each missing limit; the first joint of which some motion within `t` might pass it, or that none does |
| `steady::dates(inputs)` | `All-dated`: when the joints that go on as they are (`inert`: with a zero limit, or in velocity control at the target speed without any limit) arrive, each at any time or in one step of binary64 numbers |
| `together(inputs, pace)` | `Together`: the shortest common duration that the pace allows with a motion for each joint, or a true reason why not |
| `arrange(members, pace)` | `Arranged`: `together` for at most one joint on the line. Several move as one, the reference, under limits that hold for all, in the least time, or there is a true reason why not |

## How it is proved

[`Asking`](proofs/Asking.antt) shows that a joint has one question only, up to the way its speed limit is written. So if that one is out of range, there is no other.
[`Lists`](proofs/Lists.antt) goes from one joint to all. [`Straight`](proofs/Straight.antt) has the loops for the line, and [`lemmas/Follow`](lemmas/Follow.antt) shows that a joint on it can be sampled and keeps to its speed limit. [`Quick`](proofs/Quick.antt) shows that with missing limits the answer is still the shortest: a motion that would be faster takes at most the time that was found, so by the test it keeps to the numbers that
the solvers had, and they allow no faster one. The bounds behind the test are lemmas of [`unlimited`](../unlimited/NOTES.md). The rest is what the crates below promise.

[`Dates`](proofs/Dates.antt) finds the time that a zero limit leaves a joint, and [`Timed`](proofs/Timed.antt) gives the group that time: the other joints are asked for exactly it, so an answer or a refusal needs no search. [`Raise`](lemmas/Raise.antt) has the bound of `2·10⁻¹²` for all of them under raised limits too, and [`Hair`](lemmas/Hair.antt) the closer `10⁻¹²` for all but these.
[`Follow`](lemmas/Follow.antt) also shows that only a joint with neither an acceleration nor a jerk limit gets a motion with jumps (`Smooth`).

## Steps

`together` has at most three loops over the joints, the third only to test missing limits, and `arrange` two more. With several joints on the line there are at most 14 passes over the joints besides: two to ask each joint, one to find a joint that can lead, five for the reference, one to test, three for the limits, one to list the joints and one to write. The search is that of [`durations`](../durations/NOTES.md).

## Not done

The bounds on the acceleration and the jerk of a joint on the line are not a clause of their own: they follow from those of the reference, and are tested. The checks, the comparison with Ruckig and the times are those of [`joint_modes`](../joint_modes/NOTES.md#tests), which calls this.
