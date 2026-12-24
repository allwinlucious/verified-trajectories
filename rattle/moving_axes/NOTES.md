# Several joints that already move, arriving together

`solve::moving` takes any number of joints, each with a distance, two end speeds and its limits, and brings them all to
their targets in one duration `t`, with zero acceleration at both ends.
[spec/fixed-duration.md](../../spec/fixed-duration.md) ("Several joints") says in words what `specs/Lib.antt` says in
AnTT. Everything is proved: no axioms, no unproved modules.

**The promise,** `Moving`:

- Every joint gets a row of [`fixed_duration`](../fixed_duration/NOTES.md) for the same `t`: within its limits at every
  instant, on target within `2⁻⁴⁶ V (t + 2⁻¹⁰²²)`, and by a share of a
  lower speed where the joint cannot reach `V` and can meet its target exactly in `t` (`Sharp`). The duration is the same number for all, not up to rounding, and it
  is never too short for the speed change of a joint.
- No real number that is a common duration of exact motions is at most the binary64 number just below `t`
  (`Passed qs t`). This bounds `t` on one side only. It can be earlier than every exact common duration, when each joint
  ends within its tolerance without one ([examples](../../spec/fixed-duration.md#several-joints)).
- `ErrorTrajectoryDuration` means that every common duration is more than `7000 s`, `ErrorInvalidInput` that there is no
  joint or a number is outside the range.

**How it is found** (`src/solve.rt`). `common` asks each joint for its row at `t`. If one refuses, for a reason `why`,
`release` bisects for the last binary64 number at which that joint is still refused for the same reason, and the search
goes on right after it. `settle` repeats this until the joint can make the duration. `guess.rt` says in floating point
where to look first; nothing is claimed about it.

**Why nothing is skipped.** The durations at which one joint is blocked for one reason have no gaps between them
(`later` and `between` in [`fixed_duration/lemmas/Reach.antt`](../fixed_duration/lemmas/Reach.antt), carried to binary64
words by `far_words` and `near_words` in `Gaps.antt`). So everything between two of them is impossible for that joint, and for all together.
`proofs/Lib.antt` puts these steps together. The search ends because `t` only grows and stops at the word of `7000 s`.

## Tests

[`tests/check_fixed_duration.py`](../../tests/check_fixed_duration.py) decides every answer exactly: the row of each joint,
and that no common duration is earlier. For that it needs a chain of fractions from 0 up to the answer, each blocked
together with the next one, for one joint and one reason. 1500 cases with 1 to 12 joints pass: 1318 motions, 178 refused
as too long, 4 invalid. [Its tests](../../tests/test_fixed_duration_checker.py) show that it refuses wrong answers, also
those that are wrong by one binary64 number.

On the 1496 valid cases [Ruckig](../../oracle/ruckig/), through its public API, gives the same duration to `1e-9` in 1311.
It gives an error in 169, of which 167 are refused here too. In 11 it takes more than `7000 s`, which is refused here.
In 4 the duration here is shorter (in two of them every joint is already at its target, and the answer is `0`). In 1 Ruckig's is shorter, and its
end misses a target by more than the tolerance above.

## Time

In-process (`moving_axes_cli --time-solver`), the fastest of three runs **under x86-64 emulation on a Mac**. No native
timing has been taken.

| Input | ms a call |
|---|---:|
| 1, 3, 7, 30 joints with random robot-like limits and speeds | 1.9, 2.3, 2.9, 5.9 |
| the 24 moves of the [gantry demo](../../examples/gantry/README.md) | 12.8 |
| every tenth checker case, extreme limits included | 10.7 |

No bound on the running time is proved.
