# Performance: how long a call takes, and how accurate the answers are

Times first, then [accuracy](#the-eight-binaries-over-their-whole-input-range) next to Ruckig, an independent time-optimal trajectory
generator.

| Call | Library | Ruckig |
|---|---:|---:|
| [Closed-form solvers](#the-solver-alone), the solver alone | 6.7–31 ns | 29–144 ns |
| [`plan`](#plan) for one joint with a jerk limit, by kind of start and end | 0.34–7.03 µs | 0.11–0.36 µs |
| The same for seven joints that arrive together | 8.29–222 µs | 1.40–4.83 µs |
| [A control cycle](#the-control-loop) that follows a motion, one joint / seven | 0.76 / 34.4 µs | 0.045 / 0.092 µs |

**The closed-form solvers alone are faster than Ruckig. Every call of the library in the tables next to Ruckig is slower:** with a jerk
limit a `plan` takes 3 to 7 times as long from rest to rest and 19 to 55 times from a state in motion. Without one, joints that arrive
together take 237 to 539 times as long, and a sample of seven joints that share a motion about 1,000 times. These are times on ordinary
generated cases. None is a bound: [what the numbers do not show](#what-the-numbers-do-not-show).

## The machine and the method

Measured on 2026-12-27 on an AMD Ryzen 7 9850X3D (8 cores, 16 threads), Linux 6.6 under WSL2, in Docker, on one core of a machine that
was otherwise idle. Everything is x86-64 without emulation, and other machines are named where their numbers are.

- **The library and the binaries** are built and proved from `rattle/` at commit `efbc2609` with Rattle `3237c14`:
  `velocity` `3c7a857cf831`, `position` `f66d328a9694`, `position_jerk` `0c15b071215b`, `brake` `2c48d290beec`, `velocity_state` `faa2ff9a9df2`, `position_jerk_general` `fbf9f5cb8e4e`. The library is the one in the package `motion-0.1.0-linux-x86_64.tar.gz` (`17f30be9ce16`) that
  [`release.py`](../packaging/release.py) built at `e6e4481a`, where `rattle/` is the same, with every proof made anew: `libmotion.so` `84d97d1ac082`.
- **Ruckig** is commit `4b30fdc917360740092b6a07baa263876d9ba15d`, built with `-std=c++17 -O3 -DNDEBUG`: in
  [the harness](../tests/ruckig/harness.cpp) (`0ce712c91970`) by g++ 12, next to the library by g++ 13.3.
- **Rounds** alternate between the two after a warm-up. A number followed by two in parentheses is the median over the rounds, with the
  least and the greatest round; what the others are is said at their tables.
- **The clock** is the raw one of the machine. WSL ran the usual one 7 to 8% too fast that day, so times measured on this PC before may be
  too large by as much. The ratios are not affected.

## The library next to Ruckig

[`tools/library_speed.cpp`](../tools/library_speed.cpp) calls the C interface of the library and the C++ interface of Ruckig (`Ruckig<N>`,
the number of joints known to the compiler) in one process, with no text in between ([every round](data/library-speed.json)). Both get the
same seeded moves: ways of up to 6, speed limits from 0.5 to 3, acceleration limits from 1 to 10, jerk limits from 10 to 100. A joint in
motion has up to 80% of its limits.

- **Mean:** of a round over all cases, the median of 7 rounds with the least and the greatest.
- **Median:** the middle call of a round, the median of 7 rounds.
- **99% and slowest:** over the calls, each at its fastest round, so an interruption by the machine does not count. The slowest call
  observed took longer, up to 0.92 ms for a `plan` of seven joints (`slowest_seen_ns` in the data). The clock steps by 0.01 µs.
- **Answers:** neither refused a case or gave an error. The durations of the timed plans agree to `3e-15` of themselves.
- **Quiet:** a run counts only if other work took at most 2% of the core, or 0.03 s in a short run, since the system counts in steps of
  0.01 s. All did at once; [each has its share](data/library-speed.json).

### `plan`

20,000 cases for one joint (`motion_plan`) and 2,000 for several (`motion_plan_joints`, all `MOTION_TIME`), against `calculate`.

With a jerk limit:

| Joints | Start → end | Library, mean [µs] | median / 99% / slowest | Ruckig, mean [µs] | median / 99% / slowest | Library / Ruckig |
|---:|---|---:|---:|---:|---:|---:|
| 1 | rest → rest | 0.34 (0.34–0.35) | 0.10 / 2.52 / 3.03 | 0.11 (0.11–0.12) | 0.070 / 0.25 / 0.27 | 3.0× |
| 1 | moving → rest | 2.90 (2.90–2.92) | 2.85 / 3.30 / 3.80 | 0.13 (0.13–0.13) | 0.070 / 0.37 / 0.52 | 23× |
| 1 | moving → moving | 7.03 (7.00–7.20) | 6.82 / 7.78 / 9.29 | 0.36 (0.36–0.38) | 0.34 / 0.47 / 0.67 | 19× |
| 3 | rest → rest | 3.63 (3.58–3.64) | 2.83 / 7.72 / 10.5 | 0.55 (0.55–0.56) | 0.54 / 0.87 / 0.95 | 6.6× |
| 3 | moving → rest | 52.3 (49.4–52.5) | 44.7 / 107 / 130 | 1.13 (1.08–1.16) | 1.05 / 2.06 / 2.83 | 46× |
| 3 | moving → moving | 104 (103–107) | 92.3 / 226 / 277 | 1.90 (1.85–1.93) | 1.80 / 2.88 / 3.35 | 55× |
| 6 | rest → rest | 7.55 (7.53–7.57) | 5.90 / 13.0 / 16.1 | 1.22 (1.21–1.23) | 1.16 / 1.55 / 1.72 | 6.2× |
| 6 | moving → rest | 87.6 (86.9–91.9) | 81.4 / 142 / 183 | 2.54 (2.51–2.56) | 2.46 / 3.90 / 4.85 | 35× |
| 6 | moving → moving | 188 (185–195) | 178 / 298 / 461 | 4.15 (4.02–4.36) | 3.92 / 5.56 / 6.73 | 45× |
| 7 | rest → rest | 8.29 (8.21–8.33) | 8.63 / 13.8 / 16.3 | 1.40 (1.39–1.43) | 1.36 / 1.82 / 2.01 | 5.9× |
| 7 | moving → rest | 100 (99.1–103) | 94.6 / 156 / 199 | 3.00 (2.95–3.09) | 2.89 / 4.56 / 5.63 | 33× |
| 7 | moving → moving | 222 (213–224) | 212 / 328 / 472 | 4.83 (4.67–4.97) | 4.62 / 6.27 / 7.37 | 46× |

Without one:

| Joints | Start → end | Library, mean [µs] | median / 99% / slowest | Ruckig, mean [µs] | median / 99% / slowest | Library / Ruckig |
|---:|---|---:|---:|---:|---:|---:|
| 1 | rest → rest | 0.14 (0.14–0.14) | 0.080 / 0.75 / 0.81 | 0.060 (0.060–0.061) | 0.050 / 0.060 / 0.12 | 2.3× |
| 1 | moving → rest | 0.79 (0.79–0.80) | 0.77 / 0.91 / 1.21 | 0.060 (0.060–0.061) | 0.050 / 0.060 / 0.13 | 13× |
| 1 | moving → moving | 2.25 (2.23–2.26) | 2.19 / 2.44 / 2.94 | 0.066 (0.066–0.067) | 0.060 / 0.090 / 0.12 | 34× |
| 3 | rest → rest | 56.5 (56.1–57.6) | 55.5 / 84.4 / 86.3 | 0.23 (0.22–0.23) | 0.22 / 0.23 / 0.25 | 248× |
| 3 | moving → rest | 68.3 (67.8–70.1) | 66.1 / 107 / 133 | 0.24 (0.24–0.25) | 0.23 / 0.27 / 0.31 | 280× |
| 3 | moving → moving | 149 (148–150) | 146 / 237 / 294 | 0.28 (0.26–0.29) | 0.26 / 0.31 / 0.35 | 539× |
| 6 | rest → rest | 113 (111–115) | 109 / 196 / 224 | 0.47 (0.47–0.49) | 0.45 / 0.47 / 0.54 | 237× |
| 6 | moving → rest | 129 (128–131) | 125 / 223 / 264 | 0.52 (0.50–0.54) | 0.50 / 0.56 / 0.58 | 247× |
| 6 | moving → moving | 285 (284–302) | 279 / 510 / 602 | 0.59 (0.58–0.62) | 0.57 / 0.70 / 0.76 | 480× |
| 7 | rest → rest | 132 (130–135) | 129 / 238 / 312 | 0.55 (0.53–0.56) | 0.53 / 0.55 / 0.56 | 241× |
| 7 | moving → rest | 151 (150–159) | 145 / 264 / 322 | 0.63 (0.59–0.65) | 0.59 / 0.65 / 0.70 | 240× |
| 7 | moving → moving | 333 (330–340) | 321 / 583 / 862 | 0.70 (0.67–0.73) | 0.67 / 0.81 / 0.93 | 478× |

From rest to rest with a jerk limit `motion_plan_axes` is faster: 2.31 µs for 3, 4.82 µs for 6, 5.47 µs for 7 joints.

### The control loop

A motion with a jerk limit is planned from rest and followed in cycles of 5 ms. After every 20 cycles that follow, all joints get new
targets, and one cycle plans again from the state in motion. 1,500 moves for one joint and 300 for several, five new targets each.
The library runs `motion_controller_update` or `motion_joints_controller_update`, Ruckig `update` and `pass_to_input`. A sample is taken at
a random time of a motion that starts moving.

| Call | Joints | Library, mean [µs] | median / 99% / slowest | Ruckig, mean [µs] | median / 99% / slowest | Library / Ruckig |
|---|---:|---:|---:|---:|---:|---:|
| one sample | 1 | 0.51 (0.51–0.51) | 0.47 / 0.72 / 0.85 | 0.019 (0.018–0.020) | 0.010 / 0.020 / 0.040 | 27× |
| one sample | 7 | 46.9 (46.6–48.3) | 46.0 / 49.6 / 53.1 | 0.048 (0.043–0.075) | 0.040 / 0.070 / 0.080 | 976× |
| a cycle that follows | 1 | 0.76 (0.75–0.76) | 0.72 / 0.92 / 1.40 | 0.045 (0.045–0.047) | 0.040 / 0.050 / 0.070 | 17× |
| a cycle that follows | 3 | 14.4 (14.4–14.9) | 16.8 / 17.8 / 19.0 | 0.059 (0.058–0.060) | 0.060 / 0.070 / 0.090 | 245× |
| a cycle that follows | 6 | 29.6 (29.3–30.0) | 34.3 / 35.3 / 36.5 | 0.087 (0.085–0.090) | 0.080 / 0.11 / 0.15 | 340× |
| a cycle that follows | 7 | 34.4 (34.3–34.8) | 40.2 / 41.3 / 42.7 | 0.092 (0.089–0.094) | 0.090 / 0.12 / 0.15 | 375× |
| a cycle that plans again | 1 | 4.08 (4.02–4.32) | 3.82 / 4.73 / 11.0 | 0.20 (0.20–0.21) | 0.14 / 0.53 / 0.85 | 20× |
| a cycle that plans again | 3 | 73.1 (72.4–83.0) | 69.4 / 110 / 147 | 1.33 (1.32–1.35) | 1.25 / 2.44 / 3.02 | 55× |
| a cycle that plans again | 6 | 140 (138–150) | 138 / 172 / 202 | 2.94 (2.87–3.07) | 2.81 / 4.49 / 5.53 | 48× |
| a cycle that plans again | 7 | 162 (159–166) | 159 / 197 / 222 | 3.45 (3.38–3.61) | 3.36 / 4.93 / 5.79 | 47× |

**The motions of seven joints are not the same ones.** Their durations agree, but on the way the positions sampled from the two are up to
4.5 apart, since joints that wait for the slowest one can do so in many ways. The 976× thus compares two forms of a motion, not two ways to
sample one. For one joint the positions agree to `6e-15`.

Asked for the same state, both gave the same duration for all 12,000 new targets but two ([recorded](data/library-speed.json) under
`differing`). There the speed of one joint would pass its limit by less than `1e-16` while its acceleration runs out, and Ruckig's motion
takes about twice as long. After that the two loops are in different states.

A motion that joints share is sampled on [enclosures](../rattle/shared_motion/src/near.rt) too, and on exact numbers only where those cannot tell. These times are from before that.
A cycle of 7 joints that arrive together thus takes 4% of a period of 1 ms, and one that plans again 16%.
The slowest such cycle observed took 40% (401 µs). The 222 µs in the table, 22%, are the slowest cycle when each counts at its fastest round.

**On the way back into the limits, and after a change of the cycle time,** a cycle that follows took the enclosures until 2026-12-29.
Random loops of the library before and after in turns, all bits equal, 26,000 to 60,000 cycles in each row, median / 99% in µs (AMD Ryzen 7 9850X3D):

| Joints | Jerk limit | The motion | Before | After |
|---:|---|---|---:|---:|
| 1 | yes | with a way back | 1.47 / 4.69 | 0.23 / 0.59 |
| 1 | yes | cycle time changed | 1.18 / 2.37 | 0.26 / 0.51 |
| 1 | no | with a way back | 0.79 / 2.40 | 0.12 / 0.19 |
| 1 | no | cycle time changed | 1.00 / 2.09 | 0.10 / 0.25 |
| 7 | yes | with a way back | 8.46 / 17.7 | 2.01 / 4.79 |
| 7 | yes | cycle time changed | 7.34 / 15.7 | 1.66 / 4.05 |
| 7 | no | with a way back | 4.12 / 8.83 | 0.86 / 1.73 |
| 7 | no | cycle time changed | 3.75 / 7.38 | 0.82 / 1.58 |

One cycle in 1000 took 5 to 35 µs before, and 0.8 to 16 µs after. These are mostly the last few cycles before the end. There the speed is so close to 0 that its last digit is
finer than the bound.

**Four joints side by side.** Since 2026-12-30 a sample of a plan for several joints, and a cycle for several that follows, first sum over the switches of the motion, four joints at once
in a cycle ([how](math.md#decide-exactly-round-once)). Seven joints that arrive together, random moves, the library before and after in turns with equal bits, µs for all seven
(AMD Ryzen 7 9850X3D). Limits of few digits, such as 1.5, 5 and 10, take longer than those with random digits, because more numbers on the way are a float exactly. In whole cycles each joint is read by itself. The table is without them:

| Limits | Jerk limit | Samples before | Samples after | Samples in one call | Cycle before | Cycle after |
|---|---|---:|---:|---:|---:|---:|
| random digits | yes | 1.26–1.68 | 0.53–0.77 | 0.20–0.35 | 1.75–1.77 | 0.65–0.77 |
| few digits | yes | 1.34–1.71 | 0.66–0.89 | 0.31–0.41 | 1.87–1.94 | 0.71–0.93 |
| random digits | no | 0.59 | 0.27 | 0.15–0.17 | 0.74–0.75 | 0.38 |
| few digits | no | 0.67–0.68 | 0.43–0.46 | 0.20–0.32 | 0.78–0.82 | 0.43–0.45 |

These cycles read the motion of each joint twice, once only to compare its request. Without that a cycle that follows takes about 5 ns less for each joint, 2 to 9%.

In whole cycles the same joints took 206–236 ns each before and 148–149 after, and 107–132 and 79–99 without a jerk limit. A cycle of the controller for one joint
planned with a least duration, which follows a motion of a group too, took 207–234 ns before and 150–156 after, and 108–109 and 82–83 without a jerk limit.

The first 5 ms are what a loop asks for if it plans in every cycle. For these times, and for any time of a motion with a way back, one sample of one
joint takes, in ns, before and after:

| Motion | Limits | Jerk limit | First 5 ms, from rest | First 5 ms, moving | With a way back |
|---|---|---|---:|---:|---:|
| in a group | random digits | yes | 161 / 104 | 173 / 169 | 446 / 339 |
| in a group | few digits | yes | 163 / 104 | 187 / 175 | 462 / 355 |
| in a group | random digits | no | 84 / 55 | 90 / 61 | 176 / 148 |
| in a group | few digits | no | 140 / 60 | 89 / 55 | 184 / 165 |
| its own | random digits | yes | 160 / 105 | 161 / 107 | 212 / 186 |
| its own | few digits | yes | 188 / 109 | 168 / 108 | 281 / 274 |
| its own | random digits | no | 97 / 43 | 93 / 41 | 106 / 102 |
| its own | few digits | no | 112 / 59 | 95 / 42 | 115 / 114 |

The one call is `motion_moves_sample`, or `plan.sample` in C++, which makes it for up to 64 joints. In the first 5 ms it takes 0.16–0.37 µs for all seven, before 0.55–1.3. Seven joints that
each have their own motion take 0.58–0.71 µs with a jerk limit and 0.18–0.23 without one, before 1.3–1.4 and 0.64–0.72. With limits of few digits they take 0.72–1.2 and 0.23–0.32, and
seven calls 0.93–1.4 and 0.34–0.41.

**Hard cases.** [`tools/cycle_speed.cpp`](../tools/cycle_speed.cpp) times the cases of
[the allocator test](determinism-and-running-time.md#the-allocator-counted), some of which need the exact numbers. µs a call, each at
its fastest of five passes, the range of three runs:

| Call | Calls | Median | 99% | Slowest |
|---|---:|---:|---:|---:|
| `motion_controller_update` that follows | 200,598 | 0.85 | 1.45–1.46 | 6.94–7.02 |
| the same after a protective stop | 71,480 | 0.76 | 1.90–1.91 | 3.24–4.42 |
| `motion_sample` | 75,540 | 0.43 | 0.80 | 5.88–6.81 |
| `motion_move_sample` of a motion that three joints share | 201,960 | 2.99–3.04 | 6.58–6.62 | 9.88–10.6 |
| `motion_duration` | 1,259 | 0.31–0.35 | 0.83–0.87 | 1.55–1.96 |

**Many joints,** three of four in one group, the median of one `motion_joints_controller_update` in µs, measured on the same PC with an
earlier version and the usual clock:

| Joints | 32 | 43 | 128 |
|---|---:|---:|---:|
| A cycle that follows a motion from rest | 22 | 29 | 86 |
| A cycle that plans all joints from rest | 50 | 68 | 205 |

`motion_controller_stop` took 0.26 µs at the 99th percentile (2026-12-25, the same PC under other load).

Plans that take longer have their times where they are explained: [limits per direction](library.md#limits-for-each-direction), [a new target for a group](library.md#several-joints),
[a detour that is avoided](library.md#a-start-that-misses-a-limit-by-its-rounding).

### By kind of motion

The library alone, on the motions of [`check_library.py`](../tests/checks/check_library.py) and
[`range_test.py`](../tests/random/range_test.py), one joint. Each call is repeated 20 times, which is kinder to the caches than the tables
above; median of 7 runs of the mean, with the slowest input at its fastest run:

| Motion | Cases | `plan` [µs] | Slowest `plan` [µs] | `sample` [µs] |
|---|---:|---:|---:|---:|
| velocity, no jerk limit | 150 | 0.42 (0.41–0.42) | 0.47 | 0.26 (0.26–0.28) |
| velocity, jerk limit | 150 | 0.86 (0.86–0.86) | 0.92 | 0.36 (0.35–0.36) |
| velocity, jerk limit, any state | 150 | 2.12 (2.11–2.23) | 2.36 | 0.35 (0.35–0.35) |
| rest to rest | 150 | 0.067 (0.066–0.069) | 0.096 | 0.37 (0.37–0.37) |
| position, no jerk limit, moving | 150 | 1.98 (1.97–2.01) | 2.26 | 0.30 (0.30–0.31) |
| position, jerk limit, moving | 150 | 6.09 (5.91–6.12) | 6.65 | 0.41 (0.40–0.41) |
| position, jerk limit, any state | 137 | 7.24 (7.01–7.26) | 13.4 | 0.46 (0.45–0.47) |
| position, start away from 0 | 150 | 2.04 (2.03–2.06) | 6.65 | 0.39 (0.39–0.39) |
| position, jerk limit, any state, generated | 3,019 | 6.92 (6.86–7.07) | 30.6 | 0.44 (0.43–0.44) |
| the same over the whole range | 1,650 | 5.34 (5.32–5.43) | 23.1 | 0.38 (0.38–0.39) |
| the same at the edges of the range | 13,865 | 6.76 (6.73–6.88) | 61.1 | 0.41 (0.41–0.41) |

**A start outside the limits** costs the way back and then a plan from its end. The way back alone takes 0.59–0.68 µs a joint, or 0.22 µs without a jerk
limit; on exact numbers alone, as before, it took 2.7–3.1 and 1.6 µs. A whole plan from 1% to 50% past the speed limit, before and after in turns, 2,000 random
moves, median of 41 rounds (2026-12-28, AMD Ryzen 7 9850X3D):

| Joints | Jerk limit | On exact numbers [µs] | On pairs of floats first [µs] |
|---:|---|---:|---:|
| 1 | yes | 6.15 | 3.82 |
| 7, arriving together | yes | 137 | 121 |
| 1 | no | 2.31 | 0.82 |
| 7, arriving together | no | 32.6 | 22.1 |

**Slow inputs.** Four inputs known from earlier random searches, with speeds or accelerations down to `5e-324`, take 8, 185, 657 and 710 µs.
A short random search misses such inputs.

Where the target may lie just past a [jump of the least time `T*`](math.md#4-where-the-least-time-jumps), the solvers solve more than once.
On inputs chosen there `plan` took two to three times as long as on ordinary ones (up to 17 µs in the mean, 2026-12-25, under other load).

From Python, `motion.plan` takes 3.14 µs for a move from rest to rest, and `sample` 1.29 µs. Nearly all of the first is the wrapper.

## The closed-form solvers and Ruckig

These time the programs of single solvers, not the library: each solves one fixed one-axis problem and returns a few numbers, while Ruckig's
`calculate` is a general solver for arbitrary states and many axes and fills a `Trajectory<1>`. The same problems take
longer through the library: [by kind of motion](#by-kind-of-motion).

The cases are `tests/checks/cases.py PROGRAM -n 20000`, seed 1; 7 alternating rounds ([raw times](data/benchmark-native.json)). Every answer of
the binaries passes its strict checker, and Ruckig's durations agree with the least time but for
[the known differences](#known-differences-that-the-checks-accept).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/benchmark-dark.png">
  <img src="media/benchmark-light.png" alt="Three bar charts. Solver-only time and end-to-end time of five verified binaries are below Ruckig's. End-to-end time, text included, of two of the three moving-state binaries is below Ruckig's, of the one with a jerk limit above">
</picture>

### The solver alone

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/speed-dark.png">
  <img src="media/speed-light.png" width="800" alt="Bar chart of the time per call of five closed-form solvers, proved binary against Ruckig, in nanoseconds: change of speed 6.7 against 29, move from rest to rest 13 against 55, change of speed with a jerk limit 14 against 59, move from rest to rest with a jerk limit 31 against 144, emergency stop 26 against 61">
</picture>

All cases are read first; only the solver calls are timed, 50 passes over the cases. Where either program
rejects a case, only the cases both solve are timed.

| Program | Cases | Binary [ns/call] | Ruckig [ns/call] | Binary / Ruckig |
|---|---:|---:|---:|---:|
| Velocity (acc-limited) | 49,633 | 6.7 (6.6–6.9) | 28.8 (28.3–29.4) | 0.23× |
| Position (acc-limited) | 20,057 | 12.5 (12.4–13.8) | 55.4 (54.2–56.3) | 0.23× |
| Velocity (jerk-limited) | 20,057 | 14.3 (14.1–14.6) | 59.1 (58.3–60.3) | 0.24× |
| Position (7-phase) | 20,069 | 30.7 (30.6–30.9) | 144.1 (143.7–145.5) | 0.21× |
| Braking (optimal stop) | 20,000 | 25.7 (25.6–29.7) | 61.3 (59.7–66.1) | 0.42× |

The stop, over more kinds of input ([raw times](data/stop-next-to-ruckig.json)), 9 rounds, ns a call:

| Inputs | Stop | Ruckig |
|---|---:|---:|
| Ordinary limits | 28.0 (27.8–28.8) | 61.2 (59.6–63.0) |
| In the first ramp of a stop | 17.5 (17.4–17.8) | 60.5 (59.4–60.7) |
| In its hold, at full deceleration | 20.6 (20.4–28.6) | 61.9 (59.8–62.6) |
| In its last ramp | 24.6 (24.5–25.4) | 48.1 (47.4–49.0) |
| Random, whole range | 4,043 (4,020–4,066) | refuses 219 of 6,000 |

Over the whole range the inputs whose acceptance needs exact arithmetic dominate the average.

### End to end, with text input and output

For the first five binaries this mostly times parsing and printing, not the solvers. The last three have no timer of their own. Text costs
Ruckig's harness about 2.3 µs a case and the binaries about 0.8, so these rows **do not compare the solvers**: without text Ruckig is the
faster one for moving states, [as the library's calls show](#plan).

| Program | Cases | Binary [µs/case] | Ruckig [µs/case] | Binary / Ruckig |
|---|---:|---:|---:|---:|
| Velocity (acc-limited) | 49,633 | 0.79 (0.78–0.81) | 2.41 (2.39–2.57) | 0.33× |
| Position (acc-limited) | 20,057 | 0.82 (0.82–0.82) | 2.14 (2.13–2.16) | 0.38× |
| Velocity (jerk-limited) | 20,057 | 0.88 (0.84–0.88) | 2.37 (2.29–2.41) | 0.37× |
| Position (7-phase) | 20,069 | 0.89 (0.89–0.92) | 2.42 (2.41–2.52) | 0.37× |
| Braking (optimal stop) | 20,000 | 1.14 (1.14–1.19) | 2.37 (2.36–2.40) | 0.48× |
| Velocity from any state | 20,310 | 1.99 (1.98–2.05) | 2.77 (2.75–2.78) | 0.72× |
| Position from any state | 20,352 | 2.09 (2.09–2.10) | 2.46 (2.44–2.47) | 0.85× |
| Position, jerk limit, any states | 20,019 | 4.11 (4.10–4.17) | 3.53 (3.50–3.58) | 1.16× |

### Refusals and startup

| Program | Cases | Binary solved / refused | Ruckig solved / refused | Both solve | Startup [ms], binary / Ruckig |
|---|---:|---:|---:|---:|---:|
| Velocity (acc-limited) | 81,079 | 49,633 / 31,446 | 67,906 / 13,173 | 49,633 | 0.23 / 0.58 |
| Position (acc-limited) | 20,063 | 20,057 / 6 | 20,063 / 0 | 20,057 | 0.24 / 0.59 |
| Velocity (jerk-limited) | 20,063 | 20,057 / 6 | 20,063 / 0 | 20,057 | 0.24 / 0.59 |
| Position (7-phase) | 20,090 | 20,069 / 21 | 20,090 / 0 | 20,069 | 0.24 / 0.57 |
| Braking (optimal stop) | 20,000 | 20,000 / 0 | 20,000 / 0 | 20,000 | 0.24 / 0.59 |

For moving states the binaries solve every case, and Ruckig all but 19 of the 20,352 for position without a jerk limit.
The binaries refuse durations above `7e3 s`, and `velocity` also refuses a `with_duration` request that no profile
meets; Ruckig returns a longer profile for those.

## The eight binaries over their whole input range

The tests use Ruckig as a test oracle, through its public API ([harness](../tests/ruckig/)), at
[the commit named above](#the-closed-form-solvers-and-ruckig). The reference for every duration is `T*`, the optimum of the specs, not Ruckig's answer.

[`tools/ruckig_range.sh`](../tools/ruckig_range.sh) gives the same inputs to each binary and to Ruckig: the cases that
continuous integration gives Ruckig, random cases over the whole accepted range (limits in `[1e-6, 1e9)`, durations up
to `7e3 s`) and boundary cases. Only inputs that the binary answers with a profile are compared: **409,270 cases**, of
which Ruckig answers 398,807. Every binary answer passes its strict checker first. Binaries and Ruckig were both built
for x86-64. First run under emulation on an Apple Silicon Mac; a native run on 2026-12-24 gave the same numbers. The guaranteed stop was compared again later that day, under emulation, when it
began to accept every state that can stop. All its inputs now cover those states too. Raw results: [ruckig-range.json](data/ruckig-range.json),
[ruckig-replay.json](data/ruckig-replay.json).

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
- **Speed of the library:** [every call that was timed](#the-library-next-to-ruckig) takes longer than Ruckig's.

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

With limits that are infinite or 0 ([`check_unlimited.py`](../tests/checks/check_unlimited.py)), Ruckig's result can miss the target, be an
error or take longer where the library answers, and can give a motion where the library answers `LimitRange` or `Unbounded`, or
for `InvalidInput` where a state or settled speed is past a limit. None of its motions that reach the target takes less time than
the library's by more than `1e-9`, and the check fails if one does.

`tests/checks/check.py PROGRAM CASES RESULTS --oracle --strict` compares Ruckig with the least time of the problem itself, on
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
| Position, jerk limit, rest to rest | 20,069 | within 3.35 ulp; 3.22 in another run | 0 |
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
  by about `1e-13`, more than the programs here may be. It is within the `1e-12` that Ruckig documents.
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

[`tests/checks/check_joint_modes.py`](../tests/checks/check_joint_modes.py) gives the library and Ruckig the same calls. In 1,447 calls with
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

Ruckig has no call for the way back alone. [`tests/checks/check_recovery.py`](../tests/checks/check_recovery.py) gives it the state as the start of a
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
the optimum is 0. The wide range has not been compared.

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
times came from [a script that solved the discretized problem](blends.md#what-is-computed-only); the proved values use the zone formula and were
cross-checked with another one there.

What was found while writing the first specs is in [their record](https://github.com/allwinlucious/verified-trajectories/blob/81df63d/docs/ruckig-comparison.md#other-comparisons-specs-against-ruckig),
such as that the inputs of the velocity spec allowed durations of `2e12` s where its draft promised less than `1e12` s; the bound was then raised to `1e13` s.

## Measuring again

Timings need an x86-64 Linux host; under x86-64 emulation on a Mac the binaries are slowed and Ruckig need not be, so
such times do not compare the two. Rattle is built [as described here](reproduce.md#the-rattle-binaries). Nothing else may run meanwhile.

- **The binaries next to Ruckig:** [`tools/bench_job.sh`](../tools/bench_job.sh), with Docker, builds the harness and the
  binaries and writes `build/benchmark-native.json` and `build/benchmark-{light,dark}.png`. By hand:

  ```sh
  python tools/benchmark.py --native --ruckig ruckig-harness --bin-dir bins \
    -n 20000 --seed 1 --runs 7 --reps 50 --json benchmark-native.json --plot benchmark-light.png
  ```

- **The stop,** with the cases of `python tests/random/range_test.py corpus brake ci` (or `wide`) in a file:

  ```sh
  python3 tools/solver_timing.py --out times.json --cases ci=ci.txt:100 --cases wide=wide.txt:4 stop=brake-bin ruckig=ruckig-harness
  ```

- **The library next to Ruckig:** it times the package that `release.py` left in `build/release`, with the commit that `release.py`
  recorded, and refuses one built from a tree with changes. It fetches Ruckig, stays on one core, and writes nothing if other work
  disturbs a run five times.

  ```sh
  git=$(git rev-parse --path-format=absolute --git-common-dir)  # a worktree has it outside the checkout
  docker compose run --rm -v "$git:$git" rattle python3 packaging/release.py
  docker compose run --rm rattle python3 tools/library_speed.py --json build/library-speed.json
  ```

- **A pull request next to `main`:** the job `slower` of [`rattle.yml`](../.github/workflows/rattle.yml) runs the library of the pull request
  and that of `main` on the same seeded moves, without Ruckig: plans, samples and control cycles of one and seven joints. It reads seven
  joints with a call for each and with one for all, in a group and each by itself; a `main` without the function for all makes a call for each.
  The cycles take 5 ms, and those that follow also 0.05 ms, for the first millisecond after a start from rest or in motion, there also for four joints and with the
  jerk limit 7. It fails if a kind
  of call needs over 2% more instructions, counted by valgrind, or over 25% more time with every round slower than all of `main`'s, unless
  the pull request has the label `slower-on-purpose`. The same library gives the same count to the last instruction; its times differed by
  up to 3.4% in four runs on GitHub. If the calls of the tool do not build with the headers of `main`, nothing is compared, and the job fails
  too without that label. All moves are in position control, in the least time and with the same limits both ways: velocity control, minimum
  durations, lines, limits per direction, stops and the way back into the limits are not compared. By hand, for two folders that each have `libmotion.so` and its `include/`, with valgrind installed:
  `python3 tools/library_speed.py guard MAIN HERE`.

- **The hard cases of a control cycle:** [`tools/cycle_speed.cpp`](determinism-and-running-time.md#the-allocator-counted).

## What the numbers do not show

- **No worst case.** Nothing here bounds the time of a call. The slowest inputs known come from short random searches.
  A number of steps per call [can be proved](determinism-and-running-time.md); a time cannot, since Rattle has no contract
  about time, its threat model excludes timing, and memory and stack can still run out.
- **Not the whole input range.** Most tables are of ordinary generated cases.
- **One machine each.** Numbers from different machines do not compare.
- **Not equal work.** Against Ruckig, the binaries solve narrower problems, and end-to-end times are partly text.
