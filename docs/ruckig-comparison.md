# Comparison with Ruckig

Ruckig is an independent time-optimal trajectory generator. The tests use it as a test oracle, through its public API,
at commit `4b30fdc917360740092b6a07baa263876d9ba15d` ([harness](../oracle/ruckig/)). The reference for every duration
is `T*`, the optimum of the specs, not Ruckig's answer.

## The eight binaries over their whole input range

[`tools/ruckig_range.sh`](../tools/ruckig_range.sh) gives the same inputs to each binary and to Ruckig: the cases that
continuous integration gives Ruckig, random cases over the whole accepted range (limits in `[1e-6, 1e9)`, durations up
to `7e3 s`) and boundary cases. Only inputs that the binary answers with a profile are compared: **409,270 cases**, of
which Ruckig answers 398,807. Every binary answer passes its strict checker first. Binaries and Ruckig were both built
for x86-64. First run under emulation on an Apple Silicon Mac; a native run on 2026-12-24 gave the same numbers (for
speed see [speed.md](speed.md)). The guaranteed stop was compared again later that day, under emulation, when it
began to accept every state that can stop. All its inputs now cover those states too. Raw results: [ruckig-range.json](ruckig-range.json),
[ruckig-replay.json](ruckig-replay.json).

### Durations

Errors are in units of `2^-52 · T*`. "Longer" and "shorter" count Ruckig durations that differ from `T*` by more than
`1e-8 · max(1 s, T*)`; no binary duration does.

| Problem | Cases | Ruckig gives no answer | Binary, worst error | Median error, binary / Ruckig (random cases) | Ruckig longer | Ruckig shorter |
|---|---:|---:|---:|---:|---:|---:|
| Velocity | 92,544 | 673 | 0.93 | 0.18 / 0.18 | 0 | 0 |
| Position, rest to rest | 33,457 | 357 | 0.94 | 0.19 / 0.23 | 0 | 0 |
| Velocity, jerk limit | 42,602 | 558 | 1.19 | 0.19 / 0.17 | 0 | 0 |
| Position, jerk limit, rest to rest | 44,068 | 671 | 1.26 | 0.17 / 0.44 | 0 | 829 |
| Guaranteed stop | 46,224 | 353 | **4.78** | 0.10 / 0.26 | 0 | 35 |
| Velocity, any state | 53,579 | 3,859 | 1.00 | 0.35 / 0.30 | 12 | 1,086 |
| Position, any state | 45,212 | 2,010 | 0.99 | 0.35 / 0.31 | 19 | 1,396 |
| Position, jerk limit, moving states | 51,584 | 1,982 | 0.98 | 0.30 / 0.34 | 993 | 1,366 |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/ruckig-range-dark.png">
  <img src="media/ruckig-range-light.png" alt="Median and 99th percentile duration error of the verified binaries and of Ruckig on random inputs, on a log scale: binaries stay within a few units, Ruckig reaches 100 percent of the optimum at the 99th percentile on four problems">
</picture>

Redraw with `docker compose run --rm py python tools/benchmark.py ruckig`.

### End states and limits

The comparison above judges Ruckig's end state by the floating-point values Ruckig reports. To compare like with like,
[`tools/ruckig_replay.py`](../tools/ruckig_replay.py) replays Ruckig's returned phases in exact arithmetic, as the
checkers do for the binaries. It uses the public Python package (0.19.4), which is not the pinned commit, and keeps only
the cases where both give the same duration bit for bit, up to 7,000 s: **398,322 cases**. On native x86-64
the two agree on every such case; the earlier run on an ARM Mac had to leave out 10,592, and the later one of the
stops 14. An end state "misses" if it
is more than `1e-8 · max(1, |target|)` from the target.

| Problem | End misses, binary | End misses, Ruckig | Worst miss, binary | Worst miss, Ruckig | Ruckig past a limit by more than 1e-9 of it |
|---|---:|---:|---:|---:|---:|
| Velocity | 20 | 20 | 5.3e-8 | 4.2e-8 | 0 |
| Position, rest to rest | 0 | 0 | — | — | 0 |
| Velocity, jerk limit | 0 | 0 | — | — | 2 |
| Position, jerk limit, rest to rest | 0 | 0 | — | — | 0 |
| Guaranteed stop | 26 | 48 | 3.4e-8 | 1.8e-7 | 0 |
| Velocity, any state | **138** | 78 | 2.1e-4 | 2.0e-4 | 56 |
| Position, any state | **143** | 48 | **6.7e-5** | 9.3e-6 | 7 |
| Position, jerk limit, moving states | **33** | 21 | 1.9e-4 | 1.4e-4 | 60 |

The binaries' limit excesses are bounded by their proofs (at most `10·2^-53` of the limit). Ruckig's largest here is
`1e-6` of the limit.

## Where the binaries are worse

- **Braking durations, the slowest percent.** The stop binary is typically nearer to `T*` than Ruckig (median 0.10 units
  against 0.26 on random cases, 0.24 against 0.28 on the CI cases), but its 99th percentile is higher (1.31 against
  1.02, and 1.64 against 1.11): the stop must also keep the limits and the bound on its duration exactly, which can cost
  a unit or two. All of this is tiny (under `1.1e-15` relative); the binary's worst, 4.78, is within its proved 8.
  Ruckig's worst on the CI cases is 5.4. In the last ramp of a stop, about half the states make the binary round its
  times downward, which costs about 4 units.
- **End states at large limits.** Where Ruckig answers too, the three binaries for moving states end away from the target
  more often, and for position from any state much farther (table above). Over every case the binaries answer, including
  those Ruckig cannot, the worst misses are `7.1e-8` (stop, which misses in 81 of 46,224 cases), `7.4e-4` (velocity), `1.4e-3` (position, any state),
  `1.6e-3` (velocity, any state) and `2.1e-3` (position, moving states). All are within the proved tolerances, which
  are relative to the limits: at limits near `1e9` and moves near `7e3 s`, rounding the phase times to binary64 costs
  that much. On the CI cases neither side misses at all.
- **Long moves.** The binaries refuse motions longer than `7e3 s`. Ruckig documents the same range but often returns a
  profile beyond it; those inputs are not compared.
- **Position, jerk limit, moving states.** These rows are of a binary that is gone since 2026-12-26: `position_jerk_general`
  answers the same inputs, with a proved end error of `2⁻⁴³` of the speed limit times the duration instead of `2⁻⁴⁹`.
- **Speed for moving states: no current comparison.** In the [full benchmark](speed.md#the-moving-state-binaries) the
  versions of that time took 11 times (`position_jerk_state`) and 7 times (`position_jerk_general`) as long as Ruckig end to
  end, text included, and `velocity_state` and `position_state` about as long. All four have
  become faster since ([general solver](speed.md#enclosures-first),
  [the other three](speed.md#shared-faster-numbers)) and were not timed next to Ruckig again.

## Where Ruckig differs from the spec

- **No answer.** 10,325 inputs get `ErrorExecutionTimeCalculation` and 125 `ErrorSynchronizationCalculation`. Most have
  magnitudes far from ordinary robotics, but not all: 61 have every nonzero number between `0.001` and `10,000`. Some
  depend on the platform; `position` with `D = 1.9999999999999996`, `V = A = J = 1` fails in the x86-64 build and works
  in the arm64 build.
- **Crashes.** 13 boundary inputs of the moving-state position problem crash the x86-64 build with a segmentation fault;
  12 of them also crash the arm64 build. All cruise at or near the velocity limit for a tiny displacement, for example
  `D = 1.3333333333331109e-06`, `v0 = vf = V = 1`, `A = 1e-06`, `J = 3`. The Python package 0.19.4 aborts the process
  on that input.
- **Longer than `T*`.** 1,024 cases. In the jerk-limited moving-state problem, 674 of its 993 need essentially no time
  (`T* <= 1e-8 s`) and Ruckig returns a loop that leaves and comes back, up to about `4e10 s`; 154 sit within rounding of a
  jump of `T*`. The others are genuine extra time, mostly at large magnitudes: for example velocity from any state,
  `94.8 s` against `112.0 s`, and position from any state, `5,523 s` against `6,686 s`. One at ordinary values:
  `D = -0.3483986019214131`, `v0 = -0.9128849666323201`, `vf = -0.33874036823985954`, `V = 0.926743814363771`,
  `A = 1.0380834777363195`, `J = 1536.9999199969097` takes `0.55578 s`, and Ruckig returns `0.55924 s`.
- **Shorter than `T*`.** 4,712 cases. These are not faster answers to the same problem, which the Lean proofs rule
  out: in 4,711 of them, replayed exactly, Ruckig's profile keeps the limits and ends within `1e-8` of the
  target without reaching it exactly. At such inputs `T*` jumps: a target a rounding error away is much quicker to reach, or a change
  of `5e-324` needs a long swing while Ruckig returns `0 s`. For practical use Ruckig's answer is often the more useful
  one, so since 2026-12-24 the specs allow a short motion too: the direct motion, and since 2026-12-25 for position from any state also the
  other motions that get further than all that take a little longer, where `T*` jumps between their end and
  the target by at least a thousandth of the duration, and that end is only a rounding error of the move away
  ([reason](math.md#a-rounding-error-must-not-cost-a-detour)). At other inputs the answer is still the exact one.
  The counts here are from before that.

## Known differences that the checks accept

With limits that are infinite or 0 ([`check_unlimited.py`](../tests/check_unlimited.py)), Ruckig's result can miss the target, be an
error or take longer where the library answers, and can give a motion where the library answers `LimitRange` or `Unbounded`, or
for `InvalidInput` where a state or settled speed is past a limit. None of its motions that reach the target takes less time than
the library's by more than `1e-9`, and the check fails if one does.

`tests/check.py PROGRAM CASES RESULTS --oracle --strict` compares Ruckig with the least time of the problem itself, on
the generated cases. It fails on a difference that is neither in this list nor within its tolerance. For durations
that is 2 units of `2⁻⁵²` for velocity, and `2⁻¹⁰⁷⁴ s` more for times near the smallest binary64 numbers, 4 for the
two problems `scurve` and `velocity_state` (velocity with a jerk limit) and for position from rest to rest without
one, a relative `1e-10` for a given duration, and 1,000 units for the other rows. That is more than the differences
seen, so a run that passes does not show the agreement of the table: that column is the largest difference of this
run. The counts are from a run on x86-64 on 2026-12-27.

| Problem | Cases | Largest difference otherwise | Known differences |
|---|---:|---|---:|
| Velocity | 81,079 | within 0.92 ulp | 6 empty profiles; 13,962 requests of a duration |
| Velocity, jerk limit | 20,063 | within 1.54 ulp | 2 |
| Position, jerk limit, rest to rest | 20,069 | within 3.35 ulp | 0 |
| Velocity, any state | 20,310 | within 1.82 ulp of `T* + (abs a0 + abs af)/j` | 3, and 6 by cancellation |
| Position, any state | 20,352 | within 133 ulp | 555 |
| Position, any state, given duration | 1,513 | within a relative `1.22e-15` | 0 |
| Position, jerk limit, moving states | 20,046 | within a relative `9.4e-15` | 4 |
| Position, jerk limit, any state | 20,019 | within a relative `1.4e-15` | 1 |
| Synchronized axes | 10,000 | within a relative `9.9e-16` | 3 |

Most of them have one cause: `T*` [jumps](math.md#4-where-the-least-time-jumps) where the direct motion between the two
states ends. A target within a rounding error of that end is on one side for the exact comparison and on the other for a
tolerance.

- **Velocity.** Ruckig reads a requested duration as a minimum and returns a longer profile where the request is too
  short. For a change of one smallest number, `5e-324`, it returns a profile of no time, which does not move. A
  profile between equal velocities may have any acceleration, since it takes no time. 17,484 inputs that need more than
  7000 s are not compared.
- **Velocity, jerk limit.** Where the change of velocity is just `a_max²/j_max`, Ruckig's peak acceleration is above `a_max`
  by about `1e-13`, more than the programs here may be.
- **Velocity, any state.**
  - *At the jump* (2 cases): from `(0, 0.5)` to `(float(1/3), 1.5)` with the limits `a = 2`, `j = 3` the least time is 1 s and
    Ruckig takes 1/3 s. From `(2⁻²⁰⁰, 2)` to `(1.5, 1)` with `a = 10`, `j = 1` it is 5 s against 1 s.
  - *At the target already* (1 case): from `(0, 1)` to `(1e-16, 1)` the least time is about `1e-16 s`, and Ruckig returns 0 s
    and leaves the velocity where it was.
  - *Cancellation* (6 cases): where `T*` is far below `(abs a0 + abs af)/j`, the difference of two nearly equal numbers loses
    digits. The error is up to `1.9e6` ulp of `T*`, and below 1 ulp of those numbers.
- **Position, any state,** all within `1e-12 · max(1, abs D₀)` of the end `D₀` of the direct ramp:
  - *At the jump, end speeds of one sign* (524 cases): Ruckig returns the direct ramp, where the least time is that of
    stopping and coming back.
  - *A distance of one smallest number* (6 cases): `v0 = vf = ±3`, `D = ±5e-324`. `T*` is about `1.7e-324 s`, and Ruckig
    returns 0 s.
  - *An end speed of 0* (5 cases): `T*` rises like a square root beyond `D₀`, by about `1e-8 s` for the next binary64
    number. Ruckig returns the direct ramp.
  - *End speeds of opposite signs* (19 cases): Ruckig returns its error `-110`, though there is a motion of about the time of
    the direct ramp.
  - *The long way round on the side where nothing jumps* (1 case, `p08836`): a rounding in Ruckig puts the target on the
    other side. A build for arm64 did not do so.
- **Position, jerk limit, moving states.** For `D = 0`, `V = 1`, `A = 2`, `J = 1` and `v0 = vf` equal to 1, −1 or 1/2 the joint
  is at its target, and Ruckig takes a loop of `4√2`, `4√2` and 4 s. For `v0 = 1/2`, `vf = 3/2`, `V = A = 3`, `J = 9` and
  `D = 0.6666666666666666`, just below 2/3, the least time is 1.461 s, and Ruckig returns the direct ramp of 2/3 s.
- **Position, jerk limit, any state.** For `D = v0 = vf = 0` and `a0 = af = V = A = J = 1` the joint is at its target. Ruckig returns
  4 s, the first duration above 0 in which there is a motion.
- **Synchronized axes.** The three cases are made of that last joint alone, beside a joint at rest, and twice. The common
  duration is 0 s and Ruckig returns 4 s, with every axis on target. In 600 of the 10,000 cases the common duration
  is longer than the slowest axis needs alone, by up to 28.3 s, and Ruckig agrees on all of them.

### Joints in one given duration

Ruckig, asked through its public interface for the same moves. Of the 19,975 valid ones of the seeds 41 to 45:

| Cases | |
|---:|---|
| 14,577 | the same duration to `10⁻⁹` of it |
| 571 | the duration here is shorter |
| 667 | Ruckig's is shorter, and its trajectory misses a target, an end speed or an end acceleration by more than an answer here may |
| 2 | Ruckig's is shorter by about `10⁻⁹` and `10⁻⁸` of it. Its trajectory misses the target by less than that, and it is shown on fractions that no motion that ends exactly on target is so short |
| 2,564 | Ruckig has an error, and there is an answer here |
| 1,138 | Ruckig has an error, and here the duration is refused as more than 7000 s |
| 456 | refused here, and Ruckig takes more than 7000 s |

No case is left that these don't explain. The cases are chosen to be hard, so the shares say nothing of ordinary moves.

### Minimum durations and whole cycles

Ruckig's `minimum_duration` and `DurationDiscretization::Discrete`, through its public interface, on the same cases. A joint without a jerk limit is given to it with an infinite one, and a
velocity-controlled joint with a jerk limit as the position problem of the same shape. A velocity-controlled joint without a jerk limit has no such form, so cases with one are left out, and 9,384
remain. The cases lean to hard inputs (gaps, small moves, limits from `1e-6` to `9.9e8`), so the shares say nothing about everyday moves. An end counts as missed if it is off by more
than `1e-9` of what the motion itself covers.

| Ruckig next to the answer here | minimum | cycles |
|---|---:|---:|
| gives an error, and here too: more than 7000 s | 372 | 443 |
| gives an error, and here there is a checked motion | 555 | 556 |
| its duration is not a whole number of cycles | 0 | 17 |
| misses an end | 407 | 425 |
| gives a duration, refused here because it is above 7000 s | 72 | 62 |
| the same duration to `1e-9` | 3,266 | 3,079 |
| longer than the answer here | 40 | 45 |
| shorter, by rounding: `k δ` is just below `t_min` | 0 | 27 |
| shorter, by rounding: its duration is not possible, but one within `1e-12` of it is | 0 | 6 |
| shorter, by rounding: its duration is only possible to the ends that it reaches, with limits larger by `1e-12` of themselves | 11 | 1 |
| shorter, and its duration is possible | 0 | 0 |

At the edge of a gap the shortest duration is very sensitive: raising the limits by `1e-12` of themselves can shorten it by a percent. So those 12 cases are compared through the limits and not through the duration.

### The modes of several joints

[`tests/check_joint_modes.py`](../tests/check_joint_modes.py) gives the library and Ruckig the same calls. In 1,447 calls with
1 to 32 joints 1,027 durations and 30,024 positions agree, the positions to `6.2e-13` (2026-12-25). Three things differ
and are counted:

- **The line.** In 301 of 387 calls with several joints on a line, Ruckig's joints are at different shares of their ways
  at the same time, by more than `1e-6` of the way. In 191 of these they arrive earlier than any motion on the line.
- **The speed limit after a joint's end.** In 119 calls Ruckig returns a motion in which a joint that has ended passes its
  speed limit before the last one ends. The library answers `SpeedLimit`.
- **Who sets the duration.** In 128 calls an independent joint takes longer than the group. Ruckig stretches the group to
  the end of that joint. The library gives the group its own least time.

For 143 of the 2,290 joints that are switched off Ruckig gave position 0 at the start and not the current one. A joint
without a jerk limit whose acceleration is not a number is refused by Ruckig and not read here.

### The way back from outside the limits

Ruckig has no call for the way back alone. [`tests/check_recovery.py`](../tests/check_recovery.py) gives it the state as the start of a
move and samples from when on speed, acceleration and settled speed stay within the limits. 3,814 states with limits
from `1e-2` to `1e3` and a way back of 1 ms to 100 s, each with a target far ahead and one far behind (2026-12-24):

| What is outside | Runs | Within the limits from the least time on | Outside by less than the sampling sees | Error `-110` |
|---|---:|---:|---:|---:|
| the acceleration | 5,480 | 5,100 | 88 | 292 |
| the speed, not the acceleration | 1,722 | 1,613 | 44 | 65 |
| only the settled speed | 426 | 128 | 280 | 18 |

Wherever Ruckig returned a trajectory, it begins with a fastest way back, as far as the samples show: none is back
earlier, and none later. For 375 runs (4.9 %) it returned an error where `recovery` has an answer; why was not examined.
A stretch outside the limits that is shorter than a thousandth of the time passed can be missed. Speed ranges too narrow for
`recovery` were not compared.

## Other comparisons (specs against Ruckig)

| Problem | Cases | What the tests found |
|---|---:|---|
| Velocity control, `with_duration` | 60,782 inputs, 47,537 in range | Ruckig met the requested time within the checker's tolerance on **33,575** inputs. On **13,962** it returned a longer profile because it treats the request as a minimum. |
| Braking, proved bound and optimal stop | 24,749 states that can stop, 4,749 of them slowing down already | Every Ruckig stop finished within `v_max/a_max + 2 a_max/j`. The largest ratio to the bound was **100.0000%**. A numerical search for the least time allowed by the proved acceleration envelopes agreed with Ruckig on all 24,749 states, with a worst relative difference of **4.2 × 10⁻⁹**. |
| Synchronized axes, arbitrary states | 10,000 cases, 2–6 axes, drawn limits from 0.3 to 20 only | The common duration agrees with the reference `T_sync`: 0 unexpected differences and 3 known ones, [explained above](#known-differences-that-the-checks-accept). |

The modes of several joints are compared [above](#the-modes-of-several-joints).

The comparisons from any state, each with its known differences, are [above](#known-differences-that-the-checks-accept). The verified binary for the general case
(`position_jerk_general`) is newer than the tables above and not in them. On CI's 20,019 generated cases its durations are
within 1.88 ulp of the optimum and Ruckig's within 10.4, except for one case of identical states, where Ruckig takes 4 s and
the optimum is 0. An earlier version was slower than Ruckig, end to end, text included: 25 µs against 3.8 µs a case on a
Ryzen 7 9850X3D ([benchmark](speed.md#the-moving-state-binaries)). The current one is
[faster](speed.md#enclosures-first) and has not been timed next to Ruckig. The wide range has not been
compared.

**Blends through a corner.** The local Community build solves state-to-state motions and has no corner
blend or local intermediate-waypoint support. Community waypoint requests require the optional cloud API,
which the harness omits. A waypoint specifies a position to reach, while the
[blend page](blends.md) defines a zone around `B` that permits cutting the corner and bounds the
Euclidean magnitudes of speed, acceleration and jerk. [Ruckig tutorial](https://docs.ruckig.com/tutorial.html#intermediate-waypoints)

The closest local Ruckig baseline is two straight rest-to-rest moves, `A → B` and `B → C`. For the three
symmetric corners below, both legs have length `L = r + 4 m`, with `V = 1 m/s`, `A = 1 m/s²` and
`J = 4 m/s³`. The Cartesian box limits are `V/√2`, `A/√2` and `J/√2` per axis, so the planar limits
hold. In the bisector frame, the harness solves each leg on its larger-displacement axis
(`L cos(θ/2)`), and the other coordinate follows by scaling to stay on the line. The baseline starts
and ends at rest on each leg. The blend starts and ends at full speed, can leave the line inside the zone,
and uses the Euclidean limits directly. Those differences in the task and limits contribute to the time gap.

| Turn `θ` | Zone radius `r` [m] | Proved zone time without jerk limit [s] | Jerk-limited blend, numerical [s] | Ruckig, stop at `B` [s] |
|---:|---:|---:|---:|---:|
| 45° | 2 | 11.71555 | 11.73284 | 18.17876 |
| 60° | 2 | 11.51130 | 11.54248 | 17.19694 |
| 90° | 3 | 12.39922 | 12.46909 | 16.50000 |

The proved time without a jerk limit is a lower bound for the jerk-limited blend. The numerical blend
times came from the removed discretized-problem script; the proved values use the zone formula and were
cross-checked with the removed blend script (both in git history at `c1d8366f72b7392b9a30ed93074f2595d282c488`).

**Discrepancies found while writing and testing the specs**

| Finding | Where it came from |
|---|---|
| A naive implementation divides by zero for `a_min = 0` or `t_f = 0`. The spec rules both out in its preconditions. | Writing the spec |
| The first draft promised durations below `1e12` s, but its inputs allow `2e12` s. The limit was raised to `1e13` s. | Writing the test generator |
| `with_duration` left ambiguous whether to round the exact quotient or round the binary64 subtraction first. Its absolute `A_TOL` was smaller than one rounding step at large limits. The spec now uses the exact quotient and a relative tolerance. | The clean-room implementer, before writing code |
| A relative bound alone on `fastest` fails under underflow. For a change of one smallest subnormal step (`5e-324`), `T*` can be below the smallest positive binary64 value. Guarantee 7 now uses `ε·T* + 2⁻¹⁰⁷⁴`. | The first verified binary, on six cases |
| Ruckig documents a 7,000 s duration limit. The velocity comparison excluded 17,484 inputs beyond it. | Running Ruckig |
| A `t_f` that is too short produces a longer Ruckig profile. The spec requires rejection when an exact-duration profile is infeasible. | Running Ruckig |
| Ruckig returned six empty profiles for one-ulp velocity changes. The spec requires a profile that moves in the requested direction. | Running Ruckig |
| The rest-to-rest 7-phase solver stayed within 3.22 ulp of the closed-form optimum on the in-range CI cases. | Running Ruckig |
| At the jerk-limited velocity triangle/trapezoid boundary, peak acceleration exceeded `a_max` by about `1e-13` on two cases, within Ruckig's documented `1e-12` tolerance. | Running Ruckig |
