# Joints of all four kinds in one list

A joint is controlled by position or by velocity, with a jerk limit or without. Two crates find its motion for a given duration: [`moving_axes_general`](../moving_axes_general/NOTES.md) for position
control with a jerk limit, and [`fixed_duration_state`](../fixed_duration_state/NOTES.md) for the other three. This crate asks a list of both for one common duration. [`durations`](../durations/NOTES.md) searches with it.

## What is proved

The functions are total. Everything is proved: no axioms, no unproved modules. The contracts are in [`specs/Lib.antt`](specs/Lib.antt).

| Function | What is proved |
|---|---|
| `all_valid(joints)` | true exactly if every joint is in the range of its solver |
| `step(joints, T)` | `Stepped`: the first motion found of each joint for exactly `T`, or the next duration to ask for, or that there is none up to 7000 s. No common duration is skipped, and `remaining`, at most `16 n`, falls, also if the search goes on later than there |
| `needed(joints, T, found)` | from the motions that `step` gave, those with the whole contract of the two solvers (`Drives`, and `Lasts` for the clause `last` of a joint with a jerk limit): such a joint gets a limit on the acceleration that its solver can't halve again |

A joint of `moving_axes_general` can be blocked in 16 ways and one of `fixed_duration_state` in 3. That a later duration never has more of them is shown in the
`Falls` lemmas of the two crates.

It has no program of its own. The tests of [`durations`](../durations/NOTES.md#tests-and-time) run it.
