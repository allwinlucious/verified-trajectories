# Performance

**Microseconds per call, median / p99 / slowest input.** The jerk columns use a finite jerk limit.
L/R divides the library median by Ruckig’s. Above 1 the library took longer. ≈ means both medians exceed 0.02 µs and differ by at most 0.02 µs.
“floor” means both are at or below 0.02 µs. When only Ruckig is at the floor, >N× means the library took more than N times 0.02 µs.
This convention uses the measured cost of two clock reads. Zero means the subtraction reached zero.

| Call · joints | Library · jerk | Ruckig · jerk | L/R | Library · no jerk | Ruckig · no jerk | L/R |
|---|---:|---:|---:|---:|---:|---:|
| 1 · rest → rest | 0.03 / 0.04 / 0.08 | 0.07 / 0.25 / 0.27 | 0.429× | 0.03 / 0.04 / 0.04 | 0.05 / 0.06 / 0.07 | ≈ |
| 1 · moving → rest | 0.09 / 0.31 / 4.38 | 0.07 / 0.38 / 0.49 | ≈ | 0.05 / 0.1 / 0.16 | 0.05 / 0.06 / 0.09 | ≈ |
| 1 · moving → moving | 0.09 / 0.31 / 2.14 | 0.34 / 0.48 / 0.68 | 0.265× | 0.04 / 0.1 / 0.12 | 0.06 / 0.09 / 0.12 | ≈ |
| 2 · rest → rest | 0.22 / 0.27 / 0.31 | 0.33 / 0.58 / 0.66 | 0.667× | 0.22 / 0.29 / 0.35 | 0.14 / 0.16 / 0.17 | 1.57× |
| 2 · moving → rest | 0.71 / 1.14 / 3.23 | 0.58 / 1.36 / 1.76 | 1.22× | 0.22 / 0.35 / 0.4 | 0.15 / 0.18 / 0.18 | 1.47× |
| 2 · moving → moving | 0.72 / 1.37 / 4.59 | 1.09 / 1.92 / 2.46 | 0.661× | 0.23 / 0.36 / 0.39 | 0.16 / 0.21 / 0.24 | 1.44× |
| 3 · rest → rest | 0.35 / 0.45 / 0.52 | 0.55 / 0.86 / 0.93 | 0.636× | 0.29 / 0.34 / 0.46 | 0.21 / 0.23 / 0.24 | 1.38× |
| 3 · moving → rest | 0.9 / 1.39 / 2.08 | 1.07 / 2.07 / 2.82 | 0.841× | 0.3 / 0.45 / 0.49 | 0.23 / 0.27 / 0.3 | 1.3× |
| 3 · moving → moving | 0.89 / 1.74 / 4.76 | 1.81 / 2.89 / 3.33 | 0.492× | 0.31 / 0.48 / 0.54 | 0.26 / 0.32 / 0.37 | 1.19× |
| 7 · rest → rest | 0.79 / 1.12 / 1.23 | 1.33 / 1.78 / 1.97 | 0.594× | 0.53 / 0.57 / 0.98 | 0.52 / 0.54 / 0.56 | ≈ |
| 7 · moving → rest | 1.47 / 2.21 / 3 | 2.88 / 4.52 / 5.76 | 0.51× | 0.56 / 1 / 1.14 | 0.57 / 0.64 / 0.69 | ≈ |
| 7 · moving → moving | 1.47 / 2.28 / 7.12 | 4.55 / 6.23 / 7.3 | 0.323× | 0.55 / 1.05 / 1.16 | 0.65 / 0.8 / 0.86 | 0.846× |
| 16 · rest → rest | 1.74 / 2.42 / 2.84 | 3.13 / 3.78 / 4.11 | 0.556× | 1.11 / 1.17 / 2.36 | 1.2 / 1.23 / 1.28 | 0.925× |
| 16 · moving → rest | 2.65 / 3.82 / 4.78 | 7.12 / 9.42 / 10.6 | 0.372× | 1.14 / 2.09 / 2.31 | 1.38 / 1.48 / 1.54 | 0.826× |
| 16 · moving → moving | 2.67 / 4.04 / 14.1 | 10.8 / 13.5 / 14.7 | 0.247× | 1.13 / 2.16 / 2.38 | 1.57 / 1.9 / 2.12 | 0.72× |
| Follow · 1 | 0.11 / 0.14 / 5.52 | 0.04 / 0.05 / 0.08 | 2.75× | 0.05 / 0.08 / 4.31 | 0.04 / 0.05 / 0.08 | ≈ |
| Replan · 1 | 0.35 / 1.11 / 3.06 | 0.13 / 0.51 / 0.8 | 2.69× | 0.17 / 0.23 / 0.72 | 0.1 / 0.11 / 0.14 | 1.7× |
| Follow · 7 | 0.38 / 1.01 / 3.01 | 0.08 / 0.11 / 0.14 | 4.75× | 0.23 / 2.44 / 11.4 | 0.08 / 0.1 / 0.12 | 2.88× |
| Replan · 7 | 2.37 / 3.47 / 5.11 | 3.18 / 4.72 / 5.64 | 0.745× | 1.31 / 1.92 / 2.12 | 0.69 / 0.76 / 0.81 | 1.9× |
| Sample · 1 | 0.08 / 0.1 / 0.36 | 0.01 / 0.02 / 0.05 | >3× | 0.04 / 0.06 / 0.08 | 0.01 / 0.02 / 0.03 | >1× |
| Sample · 7 | 0.25 / 0.53 / 11.9 | 0.03 / 0.07 / 0.08 | 8.33× | 0.14 / 0.15 / 7.37 | 0.03 / 0.05 / 0.07 | 4.67× |
| Stop · 1 | 0.12 / 0.14 / 0.17 | 0.05 / 0.06 / 0.07 | 2.4× | 0.02 / 0.02 / 0.04 | 0.02 / 0.03 / 0.03 | floor |

Stop compares `motion_stop` with velocity-mode `calculate` targeting zero velocity and acceleration.
For outside starts each joint begins 1–50% above its positive speed limit. The time includes recovery and the move to the target.
Both libraries answered every [outside start](#starts-outside-the-limits), including 249 singles and 1,278 groups that need the directional cap.

Queries exclude planning.

| Call · joints | Timed inputs | Library · jerk | Ruckig · jerk | L/R | Library · no jerk | Ruckig · no jerk | L/R |
|---|---:|---:|---:|---:|---:|---:|---:|
| Outside · 1 | 2,000 | 0.48 / 0.69 / 1.63 | 0.09 / 0.39 / 0.43 | 5.33× | 0.17 / 0.22 / 0.24 | 0.06 / 0.07 / 0.07 | 2.83× |
| Outside · 7 | 2,000 | 4.35 / 5.21 / 6.27 | 2.4 / 3.74 / 4.31 | 1.81× | 2.89 / 3.24 / 3.42 | 0.59 / 0.65 / 0.68 | 4.9× |
| Outside, directional · 1 | 2,000 | 0.87 / 2.72 / 3.66 | 0.11 / 0.4 / 0.44 | 7.91× | — | — | — |
| Outside, directional · 7 | 2,000 | 9.68 / 13.8 / 18 | 2.99 / 4.31 / 5.61 | 3.24× | — | — | — |
| Extrema · 1 | 20,000 | 1.14 / 1.58 / 21 | 0.03 / 0.05 / 0.08 | 38× | 0.92 / 1.06 / 1.11 | 0 / 0 / 0.03 | >45× |
| First position · 1 | 20,000 | 0.52 / 0.79 / 1.12 | 0.06 / 0.15 / 0.2 | 8.67× | 0.33 / 0.5 / 21.5 | 0.01 / 0.03 / 0.04 | >16× |
| First speed · 1 | 20,000 library only | 0.47 / 0.97 / 1.18 | — | — | 0.38 / 0.47 / 8.29 | — | — |

## Queries on stored trajectories

Before timing, the [comparison](../tools/library_speed.cpp) plans each input with `motion_plan` or `motion_plan_joints` and Ruckig’s `calculate`.
It keeps trajectories both sides produced, reads durations and draws a sample time. Warm-up and repeated calls reuse the trajectories.
The library reads the phases on each [extrema](../rattle/queries/src/extrema.rt) or [first-position](../rattle/queries/src/first.rt) call.
The [public interface](https://docs.ruckig.com/tutorial.html) does not establish whether Ruckig prepares extrema or other query results
during planning or reuses work between calls.

| Timed call | Library | [Ruckig](../tools/trajectory_queries.cpp) |
|---|---|---|
| Extrema | `motion_extrema` returns both position bounds and their first times. The comparison reads the upper bound. | `get_position_extrema` fills a bounds array with extrema and times. The comparison reads the maximum. |
| First position | `motion_first_time_at` searches from time zero for the midpoint between start and target. | `get_first_time_at_position` searches joint 0 for the same midpoint. Both compute the midpoint inside the timed call and count a missing hit as zero in the checksum. |
| First speed | `motion_first_time_at_speed` searches from zero for half the initial speed. | No matching call. |
| Sample | `motion_sample` for one joint, `motion_moves_sample` for a batch or `motion_move_sample` once per joint for “Each”. | One `at_time` for all joints. Both sides read position, velocity and acceleration at the same time. |

**Plan plus one query.** On the same 20,000 moving-to-rest inputs per column, each timed call plans one joint
and immediately asks the question on that plan.

| Plan plus | Library · jerk | Ruckig · jerk | L/R | Library · no jerk | Ruckig · no jerk | L/R |
|---|---:|---:|---:|---:|---:|---:|
| Extrema | 1.31 / 1.78 / 20.9 | 0.1 / 0.39 / 0.53 | 13.1× | 1.01 / 1.13 / 1.23 | 0.05 / 0.06 / 0.07 | 20.2× |
| First position | 0.651 / 1.06 / 5.21 | 0.14 / 0.44 / 0.68 | 4.65× | 0.38 / 0.58 / 21.5 | 0.07 / 0.08 / 0.08 | 5.43× |
| First speed | 0.68 / 1.13 / 5.09 | — | — | 0.44 / 0.54 / 8.35 | — | — |

For a plan plus a sample, adding the two separate medians of round means gives an estimate of
0.2145 µs for the library and 0.1469 µs for Ruckig with jerk limits, 0.1011 and 0.07426 µs without.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/timings-dark.png">
  <img src="media/timings-light.png" alt="Medians and 99th percentiles for one and seven joints with jerk limits, as in the table.">
</picture>

## The machine and the method

2 January 2027, AMD Ryzen 7 9850X3D, x86-64 Linux under WSL2, logical processor 4. The
[record](data/library-speed.json) identifies the library at `2cb81f7209101b13bf8ea5b346e27fe369e8e820`
by SHA-256 and Ruckig by revision. Both ran in the same process through their public interfaces on the same inputs.

The external session script `checkload` checked running containers and host activity before each block.
`load` gives the one-, five- and fifteen-minute load averages and `idle_percent` the idle CPU share from the second
host reading, 150 ms after the first. Paired runs started at 98.8–100% idle. The paired program separately records
one-minute load before and after each attempt and the share of the core used by other work.

After warm-up the order alternates over seven rounds. The median is the middle round median. For p99 and the slowest input,
each input contributes its minimum over seven rounds. This reduces the effect of interruptions. Neither figure bounds execution time.
The median cost of paired clock reads is subtracted. Only inputs both answer enter the paired timings.

## Plan

Seed 1, 20,000 moves for one joint and 2,000 per group. Positions are in [−3, 3], speed limits in [0.5, 3],
acceleration limits in [1, 10] and finite jerk limits in [10, 100]. Moving starts use up to 80% of the limits,
with settled speed at most 99% of its limit. A moving target has zero acceleration. Both libraries answered all
180,000 equal-limit plans and 90,000 directional plans.

| Call · joints | Library · jerk | Ruckig · jerk | L/R | Library · no jerk | Ruckig · no jerk | L/R |
|---|---:|---:|---:|---:|---:|---:|
| 6 · rest → rest | 0.68 / 0.96 / 1.12 | 1.14 / 1.52 / 1.68 | 0.596× | 0.49 / 0.56 / 0.86 | 0.45 / 0.47 / 0.49 | 1.09× |
| 6 · moving → rest | 1.31 / 1.99 / 2.66 | 2.44 / 3.86 / 4.8 | 0.537× | 0.51 / 0.9 / 1 | 0.5 / 0.56 / 0.59 | ≈ |
| 6 · moving → moving | 1.33 / 2.71 / 6.45 | 3.84 / 5.43 / 6.61 | 0.346× | 0.51 / 0.92 / 1.07 | 0.57 / 0.681 / 0.76 | 0.895× |

### Limits per direction

Negative speed and acceleration limits have independent magnitudes from one to three times the positive limits.
The interface requires a jerk limit. All rows below use 20,000 common inputs for one joint and 2,000 for each group size.

| Call · joints | Library | Ruckig | L/R |
|---|---:|---:|---:|
| 1 · rest → rest | 0.14 / 0.47 / 0.54 | 0.09 / 0.25 / 0.28 | 1.56× |
| 1 · moving → rest | 0.14 / 1.34 / 1.96 | 0.09 / 0.37 / 0.52 | 1.56× |
| 1 · moving → moving | 0.14 / 1.5 / 2.44 | 0.35 / 0.49 / 0.71 | 0.4× |
| 2 · rest → rest | 0.94 / 1.91 / 2.03 | 0.45 / 0.88 / 0.95 | 2.09× |
| 2 · moving → rest | 1 / 2.41 / 2.67 | 0.71 / 1.42 / 1.99 | 1.41× |
| 2 · moving → moving | 1.01 / 2.41 / 4.29 | 1.17 / 1.9 / 2.49 | 0.863× |
| 3 · rest → rest | 1.22 / 2.66 / 2.93 | 0.78 / 1.39 / 1.59 | 1.56× |
| 3 · moving → rest | 1.3 / 3.2 / 3.66 | 1.29 / 2.26 / 2.69 | ≈ |
| 3 · moving → moving | 1.32 / 3.25 / 4.71 | 1.95 / 2.9 / 3.61 | 0.677× |
| 6 · rest → rest | 2.05 / 4.52 / 4.86 | 1.72 / 2.53 / 2.75 | 1.19× |
| 6 · moving → rest | 2.14 / 4.96 / 5.8 | 2.87 / 4.19 / 5.13 | 0.746× |
| 6 · moving → moving | 2.16 / 5.07 / 8.2 | 4.24 / 5.71 / 6.63 | 0.509× |
| 7 · rest → rest | 2.33 / 5.06 / 5.68 | 2.03 / 2.89 / 3.35 | 1.15× |
| 7 · moving → rest | 2.43 / 5.55 / 6.39 | 3.41 / 4.92 / 5.54 | 0.713× |
| 7 · moving → moving | 2.46 / 5.68 / 6.27 | 5.02 / 6.63 / 7.54 | 0.49× |
| 16 · rest → rest | 4.57 / 9.24 / 10.6 | 4.62 / 6.02 / 6.61 | 0.989× |
| 16 · moving → rest | 4.72 / 10.1 / 12.2 | 8.26 / 10.4 / 11.8 | 0.571× |
| 16 · moving → moving | 4.74 / 10.3 / 14.7 | 11.9 / 14.2 / 15.4 | 0.398× |

### From rest

`motion_plan_axes` uses the same rest cases with a jerk limit.

| Call · joints | Library | Ruckig | L/R |
|---|---:|---:|---:|
| Axes · 2 | 0.19 / 0.26 / 0.29 | 0.33 / 0.58 / 0.66 | 0.576× |
| Axes · 3 | 0.3 / 0.41 / 0.48 | 0.55 / 0.86 / 0.93 | 0.545× |
| Axes · 6 | 0.62 / 0.89 / 1.03 | 1.14 / 1.52 / 1.68 | 0.544× |
| Axes · 7 | 0.72 / 1.04 / 1.14 | 1.33 / 1.78 / 1.97 | 0.541× |
| Axes · 16 | 1.61 / 2.27 / 2.65 | 3.13 / 3.78 / 4.11 | 0.514× |

## The control loop

After a plan from rest, 20 updates at 5 ms follow the motion, then one changes every target. This repeats five times
per move on 1,500 moves for one joint and 300 for each other size. Passing back the state is included.

During warm-up both planners received the library’s state for a separate duration comparison.
Without jerk limits all 15,000 pairs agreed. With jerk limits 14,898 of 15,000 agreed. In all 102 differences
the library’s duration was shorter, by up to 49.4%. The test divides the absolute difference by the greater
of 1 ms and Ruckig’s duration and accepts up to `1e-9`. The inputs and durations are in `differing`.
A sample and a following cycle return the [state rounded once](library.md). The timings do not isolate the cost of rounding.

| Call · joints | Library · jerk | Ruckig · jerk | L/R | Library · no jerk | Ruckig · no jerk | L/R |
|---|---:|---:|---:|---:|---:|---:|
| Follow · 2 | 0.2 / 0.79 / 12.1 | 0.05 / 0.06 / 0.09 | 4× | 0.11 / 0.12 / 5.53 | 0.05 / 0.05 / 0.08 | 2.2× |
| Replan · 2 | 1.17 / 2.18 / 4.54 | 0.74 / 1.7 / 2.09 | 1.58× | 0.57 / 0.8 / 0.95 | 0.2 / 0.24 / 0.25 | 2.85× |
| Follow · 3 | 0.21 / 0.81 / 13.4 | 0.06 / 0.07 / 0.1 | 3.5× | 0.13 / 0.14 / 4.93 | 0.06 / 0.06 / 0.09 | 2.17× |
| Replan · 3 | 1.36 / 2.34 / 5.23 | 1.22 / 2.35 / 2.85 | 1.11× | 0.75 / 1.05 / 1.29 | 0.31 / 0.36 / 0.4 | 2.42× |
| Follow · 6 | 0.361 / 1 / 1.64 | 0.08 / 0.11 / 0.13 | 4.51× | 0.22 / 0.47 / 7.34 | 0.07 / 0.1 / 0.12 | 3.14× |
| Replan · 6 | 2.15 / 3.27 / 4.17 | 2.65 / 4.31 / 5.24 | 0.811× | 1.16 / 1.72 / 1.86 | 0.59 / 0.66 / 0.7 | 1.97× |
| Follow · 16 | 0.74 / 1.5 / 3 | 0.14 / 0.19 / 0.23 | 5.29× | 0.48 / 2.93 / 12.5 | 0.14 / 0.25 / 0.3 | 3.43× |
| Replan · 16 | 4.69 / 6.21 / 13.3 | 7.73 / 10.3 / 11.9 | 0.607× | 2.75 / 4.21 / 4.6 | 1.64 / 1.75 / 1.85 | 1.68× |

### First cycle and the following hundred

300 common moves per row. In large groups every fourth joint is independent. A period change halves the period after the first update.
Short decimal limits are 1.5, 5 and 10.

| Call · joints | Library · jerk | Ruckig · jerk | L/R | Library · no jerk | Ruckig · no jerk | L/R |
|---|---:|---:|---:|---:|---:|---:|
| Period change · 1 · first | 0.25 / 0.26 / 0.27 | 0.13 / 0.39 / 0.51 | 1.92× | 0.17 / 0.18 / 0.18 | 0.1 / 0.11 / 0.12 | 1.7× |
| Period change · 1 · follow | 0.12 / 0.14 / 0.24 | 0.04 / 0.05 / 0.08 | 3× | 0.05 / 0.06 / 0.13 | 0.04 / 0.05 / 0.06 | ≈ |
| Period change · 7 · first | 1.63 / 2.05 / 2.24 | 1.59 / 2 / 4.46 | 1.03× | 1.23 / 1.26 / 2.17 | 0.65 / 0.67 / 0.77 | 1.89× |
| Period change · 7 · follow | 0.33 / 0.37 / 1 | 0.08 / 0.11 / 0.32 | 4.12× | 0.24 / 0.26 / 9.04 | 0.07 / 0.1 / 0.12 | 3.43× |
| Outside · 1 · first | 0.79 / 1.51 / 3.67 | 0.15 / 0.56 / 0.76 | 5.27× | 0.39 / 0.44 / 0.44 | 0.11 / 0.12 / 0.13 | 3.55× |
| Outside · 1 · follow | 0.12 / 0.15 / 0.24 | 0.04 / 0.05 / 0.06 | 3× | 0.05 / 0.09 / 0.12 | 0.04 / 0.05 / 0.06 | ≈ |
| Outside · 7 · first | 5.57 / 8.04 / 8.3 | 2.61 / 3.86 / 4.16 | 2.13× | 3.63 / 3.93 / 4.12 | 0.71 / 0.78 / 0.83 | 5.11× |
| Outside · 7 · follow | 0.861 / 0.98 / 1.85 | 0.07 / 0.11 / 0.13 | 12.3× | 0.39 / 0.42 / 9.09 | 0.07 / 0.1 / 0.12 | 5.57× |
| Outside, directional · 1 · first | 1.35 / 3.34 / 4.04 | 0.24 / 0.54 / 0.71 | 5.62× | — | — | — |
| Outside, directional · 1 · follow | 0.12 / 0.15 / 0.23 | 0.04 / 0.05 / 0.06 | 3× | — | — | — |
| Outside, directional · 7 · first | 11.3 / 15.8 / 16.1 | 3.22 / 4.59 / 5.28 | 3.5× | — | — | — |
| Outside, directional · 7 · follow | 0.85 / 5.22 / 14.4 | 0.08 / 0.12 / 0.14 | 10.6× | — | — | — |
| Short decimals · 7 · first | 1.55 / 1.58 / 1.61 | 1.64 / 1.93 / 2.08 | 0.945× | 1.21 / 1.24 / 1.42 | 0.63 / 0.66 / 0.72 | 1.92× |
| Short decimals · 7 · follow | 0.31 / 0.33 / 1.05 | 0.07 / 0.11 / 0.13 | 4.43× | 0.22 / 0.24 / 7.8 | 0.07 / 0.1 / 0.11 | 3.14× |
| Large group · 32 · first | 6.86 / 8.13 / 8.39 | 6.57 / 7.34 / 7.69 | 1.04× | 7.69 / 7.81 / 8.39 | 3.01 / 3.13 / 3.41 | 2.56× |
| Large group · 32 · follow | 1.26 / 1.48 / 1.82 | 0.24 / 0.34 / 0.4 | 5.25× | 1.51 / 1.66 / 10.4 | 0.23 / 0.29 / 0.41 | 6.57× |
| Large group · 43 · first | 9.91 / 11.6 / 11.8 | 9.02 / 9.88 / 10.9 | 1.1× | 10.9 / 11 / 11.6 | 4.13 / 4.21 / 4.37 | 2.64× |
| Large group · 43 · follow | 1.77 / 2.03 / 11 | 0.36 / 0.48 / 0.58 | 4.92× | 2.01 / 2.2 / 11.1 | 0.33 / 0.41 / 0.49 | 6.09× |
| Large group · 128 · first | 43.3 / 46.1 / 46.3 | 27.5 / 28.8 / 29.7 | 1.57× | 47.3 / 47.5 / 47.7 | 12.5 / 12.6 / 14.1 | 3.79× |
| Large group · 128 · follow | 5.37 / 5.77 / 14 | 0.93 / 1.26 / 1.49 | 5.77× | 6.3 / 6.8 / 15.9 | 0.92 / 1.12 / 1.49 | 6.85× |

### Samples

One random time per motion, over the whole move. “Sample” batches all joints. Before timing, for durations
within `1e-9` s, `largest_position_difference` records the maximum absolute position difference between
individual library samples and Ruckig’s synchronized sample. Synchronized plans can follow different paths.
This field does not compare the batch call against individual reads.

| Call · joints | Library · jerk | Ruckig · jerk | L/R | Library · no jerk | Ruckig · no jerk | L/R |
|---|---:|---:|---:|---:|---:|---:|
| Sample · 2 | 0.13 / 0.35 / 1.04 | 0.02 / 0.03 / 0.04 | >6× | 0.07 / 0.08 / 0.09 | 0.01 / 0.02 / 0.03 | >3× |
| Sample · 3 | 0.13 / 0.34 / 1.43 | 0.02 / 0.04 / 0.05 | >6× | 0.08 / 0.08 / 0.1 | 0.02 / 0.03 / 0.03 | >3× |
| Sample · 6 | 0.25 / 0.51 / 4.77 | 0.03 / 0.05 / 0.07 | 8.33× | 0.14 / 0.15 / 0.16 | 0.03 / 0.05 / 0.06 | 4.67× |
| Sample · 16 | 0.51 / 1.13 / 5.19 | 0.07 / 0.11 / 0.13 | 7.29× | 0.28 / 0.3 / 0.5 | 0.07 / 0.11 / 0.15 | 4× |
| Each · 2 | 0.21 / 0.44 / 1.22 | 0.02 / 0.03 / 0.04 | >10× | 0.08 / 0.1 / 0.11 | 0.02 / 0.02 / 0.03 | >3× |
| Each · 3 | 0.31 / 0.53 / 1.66 | 0.02 / 0.03 / 0.04 | >15× | 0.12 / 0.14 / 0.14 | 0.02 / 0.03 / 0.03 | >5× |
| Each · 6 | 0.61 / 0.92 / 10.2 | 0.03 / 0.05 / 0.07 | 20.3× | 0.24 / 0.27 / 0.32 | 0.03 / 0.05 / 0.05 | 8× |
| Each · 7 | 0.71 / 1.02 / 11.9 | 0.03 / 0.07 / 0.08 | 23.7× | 0.28 / 0.3 / 2.49 | 0.03 / 0.05 / 0.07 | 9.33× |
| Each · 16 | 1.63 / 2.32 / 11.2 | 0.07 / 0.12 / 0.14 | 23.3× | 0.62 / 0.68 / 0.72 | 0.07 / 0.1 / 0.11 | 8.86× |

## By kind of motion

The [record](data/library-speed.json) also includes first-window samples, hard inputs, wrapper costs and
library-only round means grouped by the [case generator](../tools/library_speed.py).

## Requests with a known motion

[The check](../tests/checks/check_fast.py) replays answers in fractions. A detour exceeds the known time by more than
`2⁻³⁸` of that time plus `2⁻⁴⁰` s. Restarts without a known remaining motion are excluded.
The [record](data/planner-checks.json) splits rows by joint count, jerk setting and timing constraint.
Minimum durations, whole cycles and both are included. Mixed groups choose a jerk setting per joint.

| Population | Draws | Known | Refused | Detours | Wrong |
|---|---:|---:|---:|---:|---:|
| After waits | 5,250 | 5,250 | 0 | 0 | 0 |
| At a tie | 53,000 | 53,000 | 0 | 0 | 0 |
| At the acceleration limit | 4,000 | 4,000 | 0 | 0 | 0 |
| At the speed limit | 53,000 | 53,000 | 0 | 0 | 0 |
| Ending at the acceleration limit | 4,000 | 4,000 | 0 | 0 | 0 |
| In round phases | 4,000 | 4,000 | 0 | 0 | 0 |
| Next to a jump | 4,000 | 4,000 | 0 | 0 | 0 |
| One joint waits | 5,250 | 5,250 | 0 | 0 | 0 |
| Restarted | 32,000 | 23,507 | 0 | 0 | 0 |
| Restarted far away | 16,000 | 11,767 | 0 | 0 | 0 |
| Tiny move | 39,000 | 39,000 | 0 | 0 | 0 |
| Waits at rest | 21,000 | 21,000 | 0 | 0 | 0 |
| Total | 240,500 | 227,774 | 0 | 0 | 0 |

At the 7000 s boundary the check classified 38,236 rows within the limit and 41,770 beyond, with no error.
For 400 seven-joint plans per draw the minimum of five calls took up to 7 µs on ordinary inputs, 8 µs at ties and
10 µs on restarts, including the foreign call.

### Limits up to 100,000 to one

[Three draws](../tests/checks/measure_sided.py) use one joint with a jerk limit. Endpoint states are drawn
within the smaller magnitudes, or over the whole interval. Varying scale uses the smaller magnitudes with
speed limits from `1e-5` to `1e3` in the positive direction and jerk from 10 to `10^8.99`.
For every refusal, exact speed and acceleration bounds apply first. Over the whole interval the
bound also integrates the speed envelope from both endpoints, allowing instantaneous changes of acceleration.
The [exact table](../tests/checks/check_moving_directional.py)
then tests 7000 s and searches earlier binary64 durations, including openings before a gap.
All 697,130 returned plans passed the checks of their phases, limits and endpoints in exact fractions.

| Draw | Requests | Refused | Beyond by bound | Beyond by table | Misses |
|---|---:|---:|---:|---:|---:|
| Smaller magnitudes | 60,000 | 3,916 | 3,442 | 474 | 0 |
| Varying scale | 600,000 | 1,549 | 0 | 1,549 | 0 |
| Whole interval | 60,000 | 17,405 | 16,730 | 675 | 0 |

### Starts outside the limits

[Replay](../tests/checks/measure_outside.py) uses the timing inputs and requires an answer for every draw.
The [record](data/planner-checks.json) identifies this run separately under `outside_sha256`.
To reproduce the seeded inputs, the generator consumes a sample-time draw for each equal-limit request and for
each directional request whose joints all have a wide speed range. It compares both acceleration squares with the
available range in exact integer units. With `--rounds`, both libraries must answer every draw and the timing
run must have the same counts as the replay.
The [directional return](../spec/motion.md#a-start-outside-limits-per-direction) caps each acceleration limit in magnitude at
`√(2 j_max (v_max − v_min))`, rounded down to binary64, when the speed range calls for it. The cap applies on each joint
only during recovery. All targets are at rest, so each joint can wait at its target. The check compares group durations
with the maximum of the individual durations within the detour tolerance and checks recovery times, samples after recovery
and endpoints.

| Limits | Jerk | Joints | Answered | Inputs needing the directional cap |
|---|---:|---:|---:|---:|
| Equal | yes | 1 | 2000 | 0 |
| Equal | yes | 7 | 2000 | 0 |
| Equal | no | 1 | 2000 | 0 |
| Equal | no | 7 | 2000 | 0 |
| Directional | yes | 1 | 2000 | 249 |
| Directional | yes | 7 | 2000 | 1278 |

## Known differences that the checks accept

The [strict comparison](../tests/checks/check.py) accounts for direct ramps near [duration jumps](math.md#4-where-the-least-time-jumps),
loops at identical states and requests treated as minimum durations.

## Other comparisons (specs against Ruckig)

The separate wide-range checks on 1 January 2027 recorded 1,589 synchronized, 449 minimum-duration and 561 whole-cycle
refusals in `wide_groups`. The [duration tests](../tests/checks/check_durations.py) ruled out an allowed arrival
through 7000 s for each.

## Measuring again

Use the [paired program](../tools/library_speed.py) with the release archive and the [public comparison interface](../tests/ruckig/).
Check running containers and host activity before each timed block. Repeat a round set if other work on the core
exceeds both 2% and 0.03 s. The [speed guard](../.github/workflows/rattle.yml) separately compares a change
with its base on identical moves.

```sh
python3 tools/library_speed.py --json docs/data/library-speed.json
python3 tools/benchmark.py performance
python3 tests/checks/check_fast.py build/fast_any_shared 4000 331 --json build/check.json
python3 tests/checks/measure_sided.py build/fast_any_shared
```

[Build the check programs](../tests/programs/build.sh) before the last two commands. The separate
[hard cases](../tools/cycle_speed.cpp) and recovery replay supplement the paired run.
