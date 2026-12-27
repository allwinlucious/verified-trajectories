One joint in motion with a jerk limit, answer and check, same run: **0.19 us; Ruckig 0.37 us; today 4.4 us**. Seven joints: **1.2 us; Ruckig 4.8 us; today 202 us**.

# A different design, measured
The suspicion is right: the time goes into deciding every step exactly, not into the promises. The prototype is C++ (g++ -O3, no FMA), 600 lines, with NO proof.
Its error bounds are chosen, not derived. It is in `~/pc-sessions/speed/design/build/d` (`one.hpp`, `group.hpp`, `plain.hpp`, `dd.hpp`; `speed.sh` measures).

## Times (ns, mean / slowest; the check is always in; one run with three sides in turn, moves drawn as in tools/library_speed.cpp)
| | today | new | Ruckig | on the exact path |
|---|---|---|---|---|
| 1 joint, jerk limit: rest / to rest / through | 331 / 2959 / 4359 | **182 / 186 / 187** (slowest 300) | 113 / 129 / 365 (660) | 0 of 60000 |
| 7 joints, jerk limit: rest / to rest / through | 8309 / 101589 / 202233 | **1113 / 1184 / 1206** (1610) | 1400 / 3004 / 4796 (7180) | 0 of 6000 |
| 1 joint, no jerk limit | 141 / 780 / 2242 | **83 / 86 / 86** (100) | 60 / 59 / 67 (120) | 0 of 60000 |
| 7 joints, no jerk limit | 8316 / 13821 / 34426 | **535 / 565 / 644** (1010) | 532 / 603 / 705 (970) | 0 of 6000 |
| restart from a sample, jerk: 1 / 7 joints | 7950 / 187478 | **908 / 14676** (median 160 / 1190, slowest 215 us / 1.5 ms) | 410 / 5090 | 1.7 % / 3.2 % |
| the same without a jerk limit | 3561 / 48534 | **176 / 13902** (median 70 / 590, slowest 35 / 244 us) | 76 / 749 | 1.3 % / 9 % |
Medians, through: 1 joint 170 (Ruckig 330, today 4140), 7 joints 1110 (4480, 182464).
- Reached: both goals (0.36 and 4.8 us). Seven joints are as fast as Ruckig or faster in every kind but the restarts; at rest without a jerk limit it is a tie.
- NOT reached: one joint from rest or to rest (1.4 to 1.6 times Ruckig) and without a jerk limit (1.3 to 1.5 times). With FMA about 12 % less for one joint, 7 % for seven; Rattle has FMA (`f64::mul_add`); that I found none was my mistake
- The wall: a restart from a sample lies ON a jump of the least time. Few need the exact path, but it costs 50 to 400 us and so makes the mean.
- One joint: reading the input and its round-free sums 53 ns, the solve with the certificate of the time 108, the check of the end 11 (all: 166 in that run).

## The method
1. One joint: the "level" y (the deceleration peak, with a sign) says everything: p = sqrt(e + y^2), hold = (e + y^2)/P - P, way and time are short formulas (docs/math.md ch. 3).
   The way at 1 to 3 levels (the first motion, the crest, the gap) tells the direction and the stretch in which the target lies. Then Newton in doubles on one quartic (or a square root), and one last step in double-double.
2. The certificate of the least time is just that: the target is beyond the way at those levels by more than the rounding, and the last step is small. No search.
3. A group: guess all times in doubles; certify only the slowest joint; round its time up. For every other joint the furthest and the least motion of that time in closed form and ONE weight between them. That it arrives is the check. If it is blocked, the same solve gives the end of its gap.
4. The first motion of all, if it already ends at the target within the allowed errors, is the answer. That settles most restarts.

## Compared with today's answers: 8.0 million: single joints 3.5 with and 2.3 without a jerk limit, groups 1.2 with and 1.0 without. Every fast answer checked in 128 bits
- Groups in motion with a jerk limit, except restarts: 840,000 of 840,000 durations are the same bit for bit. Single joints: never off by more than two roundings (4.4e-16; one case 4.6e-16).
- All fast answers of the last run keep the limits and the end errors of the table in the spec. Restarts without a jerk limit were only timed, not checked in 128 bits.
  (Earlier runs found several faults of the prototype in just this way, among them 66 restarted groups with 1.2 to 1.9 times the allowed end error. So the check needs its proof.)
- Restarts of one joint: 16 % shorter, 1 % longer, nearly all by less than 1e-13 (today raises the limits by a hair, the new way uses the allowed end error).
  In about 28 of 100,000 TODAY takes a detour, up to 4.7 s for a rest of 1.5 ms whose ramp ends within 5e-17 of the target. The new way takes the ramp.
- Groups without a jerk limit: 5 % differed by one last bit. That was MY mistake, not today's: without a jerk limit the contract counts the exact difference of the positions, and the comparison took the rounded one (pull request 275).

## The theorems that the check needs
1. *Way of a level.* Among all motions of the duration S(y) the row of level y goes furthest. PROVED: `Upper.greatest`, `reach_isGreatest`, `free_unique`, `joins_iff` (Lean), `farthest` (AnTT).
2. *Nothing earlier.* If way(y0) < D for the first level y0, and way(crest) < D and way(-gap) < D where these exist, then no duration below that of the first level after them with way = D is possible, in either direction.
   PROVED: the least time is such a root (`root_iff_upper`, `closed_isLeast`), blocked stretches have no hole (`Blocked`, `Between`, `Stays`). NEW: the crest in closed form, and that between two of these levels the way crosses D at most once.
3. *Near a root.* If F is increasing on [a, b] with F' >= s > 0, x in [a, b] and |F(x)| <= d, the root in [a, b] is within d/s of x. NEW, short; and F' >= s for the four polynomials.
4. *Rounding.* For finite x, y without overflow or underflow: two_sum is exact, two_prod (by splitting) is exact, sum, product, quotient and root in double-double err by at most 2^-100 of the size of the operands. NEW, but for a first piece in `brake`.
5. *The filter.* |computed way - way| <= 2^-46 (sum of the sizes of its terms). NEW, one lemma for each formula (way, both weights, the end speeds). Bounds 64 or 1024 times wider changed nothing measurable, so rough ones will do.
6. *The words.* For p, z, h, k, c with p >= a0, z >= -af and end errors within t the motion of these words keeps the limits at every instant and ends within t. MOSTLY PROVED: `Follows`, `placed`, `accel_phased`.
7. *Two motions mixed.* PROVED: `feasible_iff`, `joins_iff`, `Drives`. NEW: only the rounding of the weight.
8. *Group.* If joint i has no duration below T(i), T is T(i) rounded up, and every joint has a motion of the duration T, then T is the common duration. NEW, a few lines; with gaps `tSync_isLeast_search`, `gaps_lt` (PROVED).
9. *The first motion.* Every motion takes at least the duration of the first level, and at least |af - a0|/J. PROVED in the main (`Steady`, S >= 0), NEW with an end error.

## Clauses of spec/motion.md in the way
- **"One binary64 number"** (group): an exact time that IS a binary64 number cannot be told from one a hair above. Costs the exact path in 0.01 to 0.02 % of round inputs, 0 of random ones. Smallest change: "larger than the binary64 number two before T".
- **"A start next to a jump"** (the smallest k, exactly): the main cost, all of the restarts above. Smallest change: "or the limits stay as given, and the first motion of all is the answer if it ends within the errors of the table". The prototype already does this; the clause as it is asks for the raise.
  To get rid of the rest: let k be any number up to 1024 that works, not the smallest.
- **Contract, not spec** (`Told`, `NoMiddle`): "the whole motion only if there is no middle". On its edge that was 12 % of the restarted groups. The prototype takes the whole motion there, within the errors of the table. Drop the clause.
- `2u T*` for one joint, the end errors and the limits are NOT in the way.

## Which crates would go (lines of .rt / .antt)
- While the exact path stays: none are lost at once. `position`, `position_jerk`, `multi_axis` (1798 / 19524) can go first, since one solver covers rest too.
- When the clauses are changed and double-double decides the rest: also `position_jerk_general`, `fixed_duration_state`, `fixed_duration_general`, `durations`, `moving_axes_general`, and `position_jerk_directional` once limits per direction are done (not prototyped). In all 12982 / 65219. An estimate: `unlimited`, `shared_motion`, `queries`, `group_motion` use them and have to be moved over.
- New: about 600 lines of program and one crate for double-double.

## Order of the work (a, b, c, e at the same time)
a. Double-double in Rattle with its bounds (4). b. Lean: 2, 3, 8, 9. c. The owner decides on the clauses. d. `one` in Rattle, answer and check, first WITHOUT proof, to measure Rattle's own speed (needs only a's program).
e. Without a jerk limit: closed forms, the smallest piece, a good first proof. f. Proof of `one` (a, b, d). g. The group (f, or e for its half). h. Limits per direction. i. Move `motion`, `group_motion`, `queries` over; remove crates.

## The largest risk
The proof of the filter (5): every formula needs an error bound over the whole range of limits (1e-6 to 1e9, seven powers of the limits in a product), and rounding proofs were the largest part of today's crates (`position_jerk`: 10860 lines of proof for 526 of program).
Second: Rattle's code may be slower than g++ -O3; piece d tells early. Third: the times leave out the C interface's own work and the 41 words of a group's motion; joints on a line, minimum durations, cycles, zero or missing limits (but the jerk limit) and starts outside the limits are not prototyped and go today's way.
