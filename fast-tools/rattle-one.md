# The prototype in Rattle, without proofs (branch `pc/fast`, crate `rattle/fast`)
One run, five sides in turn, 5 rounds. ns: mean / slowest, and instructions. C++ is g++ -O3, once plain and once with FMA (x86-64-v3, which Rattle has too: design.md was wrong there).
| | today | C++ | C++ with FMA | **Rattle** | Ruckig |
|---|---|---|---|---|---|
| 1 joint, jerk limit: rest | 344 | 166 / 300, 2438 | 146 / 280, 1610 | **108 / 240, 1534** | 118 / 280, 1809 |
| to rest | 3121 | 170 / 290 | 151 / 240 | **138 / 240, 1797** | 130 / 510, 1796 |
| through | 4496 | 171 / 290 | 151 / 240 | **141 / 240, 1795** | 368 / 660, 5146 |
| 1 joint, no jerk limit: rest / to rest / through | 139 / 775 / 2230 | 68 / 71 / 70 | 54 / 57 / 57 | **45 / 45 / 45** (slowest 70), 626 | 57 / 59 / 64 (170), 919 |
| 7 joints, jerk limit: rest / to rest / through | 8249 / 102866 / 199886 | 1090 / 1212 / 1225 | 1088 / 1162 / 1174, 12261 | **849 / 1106 / 1151** (1410), 15997 | 1384 / 3039 / 4754 (7180), 58931 |
| 7 joints, no jerk limit | 8623 / 14339 / 33225 | 423 / 447 / 500 | 358 / 389 / 439, 3782 | **359 / 366 / 353** (850), 4211 | 549 / 617 / 690 (940), 8870 |
| restart from a sample, jerk limit: 1 / 7 joints | 8550 / 192642 | old clause | old clause | **125 / 1455** (median 100 / 1050, slowest 54 / 175 us) | 421 / 5305 |
| the same without a jerk limit | 3474 / 46677 | old clause | old clause | **51 / 3112** (40 / 390, 33 / 196 us) | 74 / 762 |
- Rattle is as fast as C++ with FMA or faster. For 7 joints it needs 11 to 30 % more instructions than that: some large functions stay calls, and the table of 16 joints is filled first. I did not measure the two apart.
- Run-time checks: one joint has none. Groups keep a few for indices and overflow, because the crate is in the Rust dialect. In plain Rattle each becomes a goal to prove, and none runs.
- Left out: the test of the float settings and the 41-word group motion of the C interface.

## Agreement: 2.1 million cases (900,000 and 700,000 single joints with and without a jerk limit, 196,000 and 300,000 groups)
Every fast answer was judged in 128 bits: 0 wrong. Without restarts: single joints within 2 roundings of the C++ prototype (without a jerk limit the same bits); groups the same bits, and today's too except from rest to rest (1 rounding) and 4 groups of eighths. Restarts differ by the new clause.

## Your three questions
1. **Yes, except to rest.** From rest 108 ns against 118, without a jerk limit 45 against 57 to 64. To rest with a jerk limit it is 138 against 130: a tie, slightly behind. Before the stricter clauses of your five rules it was 122.
2. **Restarts:** table above. Exact path: one joint 0.03 % with and 0.005 % without a jerk limit; groups 0.13 to 0.15 % with, **1.4 to 3.5 % without** (not solved; it makes the mean of 3112).
3. **Still today's way:** where doubles cannot tell on which side of a jump the target lies, a miss just below the allowed error, numbers other than 0 below 1e-60, limits outside 1e-6 to 1e9, limits by direction, velocity control. A loop that plans afresh every millisecond meets it in 0.07 % of its plans to rest and 0.26 % to a moving target (jerk limit), 0 and 0.01 % without. In fresh requests: 0 to 0.06 %.

## The new clause, word for word
**One joint.** "The limits stay as given. If the shortest motion of all to the target's speed and acceleration, or one single ramp at the full jerk (without a jerk limit: at the full acceleration), ends within the errors of the table, it is the answer, although an exact motion to the target may take longer."
**Groups.** "The same holds for each joint, with the errors of the group's row. The joint then counts with the time of that motion, and in that time it may follow it."
**Otherwise** the answer is the fastest motion under the given limits, which can be a detour. Raising is never needed for a correct answer, only to avoid detours. **How often, please read before you decide:**
- Restarts at a random time, moving target: 0.09 % with a jerk limit, but **3.7 % without one** (one joint; about 9 % of the groups). A raise by at most 2.2e-13, today's largest, would avoid all of the latter.
- A loop that plans afresh every millisecond to a moving target (200 motions each), detours for each motion: jerk limit 10.5, **today 5.5**; no jerk limit 6.5, **today 99**. They cost up to 3.6 s, today as well. To a target at rest: none on either side.
- So today's rule does not protect such a loop either; `motion_replan` and the controllers do, as they keep the motion. My proposal: the clause as above, and say in the spec that such a loop to a moving target can take detours.

## The five rules
- **1:** changed for it: tiny numbers are refused (underflow), an uncertain turning point now means "exact way", NaN is refused in every clause. **2:** the measured rates above can be CI limits: 0.1 % for fresh requests, 0.1 % one joint restarted, 5 % groups restarted.
- **3:** always the old answer, a time of 0, the way ignored, NaN, a slower motion, a huge claimed acceleration: all refused. The last one had been a hole: the allowed error of a group rested on a number that the answer itself states. "Always no" is caught only by rule 2.
- **4:** `~/pc-sessions/speed/wrong-answers.txt`: 190 wrong answers of 12 kinds with the right ones, 100 of them restarted groups (the 66 found again, not the same draws). Today's check: 190 refused, each by the clause that is meant, 0 missed; all right ones accepted or sent the exact way. `build/d/cases.sh FILE` repeats it.
- Open: `cover` rounds a time up, but if the second double is 0 it cannot tell an exact value from one 2^-100 above. The contract has to allow that.

## The check: functions, contracts, theorems (numbers of design.md; 4 = rounding, which is being built)
**A. At once and side by side, need only 4**
- `accept`: yes only if all numbers are 0 or in range and start and target are within the limits that count (a start up to 1e-12 past one raises it); then u, w, squares and way are the request's, exact to 2^-100. `plain accept`: the same.
- `faults` (6): 0 only if the words last the certified time to 2 roundings, their halves join at one speed, they land on the target within the table's errors, and they keep the limits with no negative phase. `lasts`, `keeps`, `allowed`: one of these each.
- `plain faults` (6): the same for a ramp, a hold and a ramp. `plain least` (3): the least time and its speed to 2^-100, or one ramp that ends within the errors, or no.
- `follow`, `strays`, `strays_closely`, `strays_alone`, `plain strays` (6, 7): 0 only if the mix of the two rows, or the one row, is a motion of the span within the limits that lands within the group's errors; the acceleration they count from is the rows' own (`largest`).
- `cover`, `seconds`: the first number at or above the time, or no.
**B. Side by side, need 1, 4 and 5**
- `view`, `exact`, `peak`, `way`: the request in one direction; the furthest motion of a level and twice its way, with the stated error.
- `past`, `past_exact` (5): the sign of target less way of a level, and "certain" only if it is right.
- `gap`, `crest`, `waiting`, `onward` (1): the levels without a motion, and the only level at which the way turns while the joint waits, or "not certain".
- `at_free`, `at_held`, `at_both`, `near` (3): the polynomial's value within `off`, its slope and bend; `near` says yes only if the root is within 2^-57 of the motion's length.
- `ramp`, `ramp_exact`, `ends` (9): yes only if one ramp, or the first motion, ends within the errors; its time to 2^-100.
**C. After B**
- `stretch` (2, 9): no motion to the target is shorter than the first level it names, and the least time lies between its two levels, in its direction. `least` (2, 3): the least time to 2^-100, or no, whatever the hint.
- `waits`, `waits_past`, `waits_in_gap`, `blocked` (1, 2): the joint has no motion of any time from this one up to the one named.
**D. Last**
- `check`: yes only if the words are the fastest motion of the request under the clause above. The group (8): the common time is a joint's least time or the end of a wait, rounded up, and every joint arrives in it.
A and B can go to six sessions; only C and D have to wait.
