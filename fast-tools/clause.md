# The third way: one more solve under raised limits (measured in `rattle/fast`, not proved)
**I recommend it, with a raise by 1024 at once.** Without a jerk limit the detours fall to today's rate or below it. It costs 4 to 20 % of the mean for one joint; the exact path is needed no more often.

## The clause, word for word
**One joint.** "The limits stay as given. If the shortest motion of all to the target's speed and acceleration, or one single ramp at the full jerk (without a jerk limit: at the full acceleration), ends within the errors of the table, it is the answer, although an exact motion to the target may take longer. *A target next to a jump* counts among these errors. Otherwise the answer is the fastest motion under the given limits. Instead of it the answer may be the fastest motion, in the same sense, under limits that are each replaced by the `k`-th binary64 number after it (or the last one below `10⁹`), with one `k` from 1 to 1024 for all, if that is shorter by a factor of at least `1 + 2⁻¹⁰`, start and target are in motion, the start is within the raised limits, its settled speed included, no limit is zero, and `v_max` is at most `999999999` or missing."
**Groups.** "The same holds for the common duration, with one `k` for all joints, if some joint starts in motion and some joint has a target in motion. A joint whose start is outside the limits raised with `k = 1024`, or whose finite `v_max` is above `999999999`, keeps its limits."
- `k` need not be the smallest, and a detour that a raise would avoid is not a wrong answer: "may", not "must". How rarely one is left is tested with a limit in CI, as the spec already says of a target next to a jump. The bounds for callers stay (`2⁻⁴²`, and those of the table).
- The program tries again only where the target lies next to a jump, not after every motion longer than the first one: nearly every move is longer than that.

## Detours (longer than the rest of the old motion by 1 + 2^-10), target in motion
| | today | clause | **clause + raise** |
|---|---|---|---|
| restart at a random time, 1 joint: jerk limit / none | 0.30 % / 0.21 % | 0.08 % / 3.56 % | **0.07 % / 0.22 %** |
| the same, 7 joints (1500 / 7000 restarts) | 0.27 % / 1.06 % | 0.53 % / 7.17 % | **0.33 % / 1.06 %** |
| loop every 1 ms, 1 joint, for each motion | 6.4 / 120 | 12.0 / 4.3 | **10.1 / 1.7** |
| loop, 7 joints, for each motion (only 2 / 9 motions) | 3.5 / 3.4 | 4.0 / 10.0 | **4.0 / 3.1** |

## Time in ns, mean / slowest, and how often the exact path runs (four measurements side by side, so only for comparing columns)
| restart, 1 joint, jerk limit | 8473 / 328137 | 125 / 28500, 0.010 % | 130 / 28680, 0.010 % |
|---|---|---|---|
| restart, 1 joint, no jerk limit | 3466 / 82362 | 60 / 34900, 0.002 % | 70 / 35520, 0.002 % (second solve in 16 %) |
| restart, 7 joints, jerk limit / none | 189226 / 45349 (mean) | 1868 / 2289, 0.33 / 1.17 % | 2099 / 2023, 0.33 / 1.17 % |
| loop, 7 joints, jerk limit / none | 197678 / 46926 (mean) | 2626 / 485, 1.24 / 0.19 % | 3986 / 536, 1.38 / 0.14 % |
- **What stays:** a loop to a moving target with a jerk limit has more detours than today, 10 against 6 for each motion. In most of those cases today's planner takes the detour as well, and no raise up to 1024 helps. `motion_replan` keeps the motion and avoids them.
- The raise by 1 or 32 first gains nothing: in 60 loops every detour that they avoided was avoided by 1024 too. Allowing the table's row for *a target next to a jump*, which my check had left out, took the restarts with a jerk limit from 0.24 % to 0.08 %.
