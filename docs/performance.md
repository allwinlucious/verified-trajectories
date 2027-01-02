# Performance

**Microseconds per call, median / p99 / slowest input.** The jerk columns use a finite jerk limit.
L/R divides the library median by Ruckig’s. Above 1 the library took longer. ≈ means both medians exceed 0.02 µs and differ by at most 0.02 µs.
“floor” means both are at or below 0.02 µs. When only Ruckig is at the floor, >N× means the library took more than N times 0.02 µs.
This convention uses the measured cost of two clock reads. Zero means the subtraction reached zero.

| Call · joints | Library · jerk | Ruckig · jerk | L/R | Library · no jerk | Ruckig · no jerk | L/R |
|---|---:|---:|---:|---:|---:|---:|
| 1 · rest → rest | 0.03 / 0.04 / 0.07 | 0.07 / 0.26 / 0.28 | 0.429× | 0.03 / 0.04 / 0.04 | 0.05 / 0.06 / 0.11 | ≈ |
| 1 · moving → rest | 0.09 / 0.31 / 4.17 | 0.07 / 0.38 / 0.521 | ≈ | 0.05 / 0.1 / 0.11 | 0.05 / 0.06 / 0.11 | ≈ |
| 1 · moving → moving | 0.09 / 0.3 / 2.25 | 0.35 / 0.48 / 0.7 | 0.257× | 0.05 / 0.1 / 0.12 | 0.06 / 0.09 / 0.13 | ≈ |
| 2 · rest → rest | 0.22 / 0.28 / 0.32 | 0.33 / 0.59 / 0.66 | 0.667× | 0.22 / 0.34 / 0.41 | 0.14 / 0.15 / 0.16 | 1.57× |
| 2 · moving → rest | 0.72 / 1.12 / 1.3 | 0.57 / 1.34 / 1.73 | 1.26× | 0.22 / 0.38 / 0.42 | 0.14 / 0.17 / 0.18 | 1.57× |
| 2 · moving → moving | 0.74 / 1.62 / 5.11 | 1.1 / 1.92 / 2.52 | 0.673× | 0.22 / 0.39 / 0.43 | 0.16 / 0.2 / 0.24 | 1.38× |
| 3 · rest → rest | 0.34 / 0.45 / 0.52 | 0.52 / 0.85 / 0.93 | 0.654× | 0.29 / 0.34 / 0.58 | 0.21 / 0.23 / 0.24 | 1.38× |
| 3 · moving → rest | 0.89 / 1.44 / 2.23 | 1.05 / 2.08 / 2.71 | 0.848× | 0.29 / 0.5 / 0.54 | 0.23 / 0.28 / 0.3 | 1.26× |
| 3 · moving → moving | 0.9 / 1.78 / 4.75 | 1.8 / 2.88 / 3.36 | 0.5× | 0.29 / 0.5 / 0.59 | 0.26 / 0.31 / 0.35 | 1.12× |
| 7 · rest → rest | 0.8 / 1.12 / 1.21 | 1.37 / 1.81 / 2.02 | 0.584× | 0.55 / 0.59 / 1.31 | 0.52 / 0.54 / 0.57 | 1.06× |
| 7 · moving → rest | 1.49 / 2.24 / 2.94 | 2.94 / 4.63 / 5.66 | 0.507× | 0.57 / 1.07 / 1.19 | 0.59 / 0.65 / 0.7 | ≈ |
| 7 · moving → moving | 1.5 / 2.3 / 7.19 | 4.6 / 6.3 / 7.41 | 0.326× | 0.56 / 1.12 / 1.32 | 0.641 / 0.78 / 0.88 | 0.874× |
| 16 · rest → rest | 1.78 / 2.46 / 2.82 | 3.19 / 3.85 / 4.16 | 0.558× | 1.12 / 1.18 / 2.68 | 1.23 / 1.27 / 1.3 | 0.911× |
| 16 · moving → rest | 2.69 / 3.88 / 4.84 | 7.13 / 9.41 / 10.4 | 0.377× | 1.16 / 2.19 / 2.45 | 1.39 / 1.49 / 1.57 | 0.835× |
| 16 · moving → moving | 2.71 / 4.06 / 14.4 | 10.9 / 13.6 / 14.9 | 0.248× | 1.14 / 2.24 / 2.49 | 1.58 / 1.91 / 2.15 | 0.722× |
| Follow · 1 | 0.11 / 0.14 / 5.34 | 0.05 / 0.05 / 0.07 | 2.2× | 0.05 / 0.08 / 4.2 | 0.05 / 0.05 / 0.07 | ≈ |
| Replan · 1 | 0.37 / 1.12 / 2.81 | 0.13 / 0.53 / 0.8 | 2.85× | 0.17 / 0.23 / 0.73 | 0.1 / 0.11 / 0.16 | 1.7× |
| Follow · 7 | 0.38 / 1.1 / 3.45 | 0.081 / 0.12 / 0.15 | 4.69× | 0.23 / 2.55 / 12 | 0.08 / 0.11 / 0.12 | 2.88× |
| Replan · 7 | 2.4 / 3.57 / 5.14 | 3.25 / 4.74 / 5.67 | 0.738× | 1.34 / 1.98 / 2.63 | 0.69 / 0.76 / 0.82 | 1.94× |
| Sample · 1 | 0.08 / 0.1 / 0.4 | 0.01 / 0.02 / 0.04 | >3× | 0.04 / 0.05 / 0.07 | 0.01 / 0.01 / 0.03 | >1× |
| Sample · 7 | 0.25 / 0.52 / 5.54 | 0.03 / 0.06 / 0.08 | 8.33× | 0.14 / 0.15 / 3.04 | 0.03 / 0.05 / 0.06 | 4.67× |
| Stop · 1 | 0.12 / 0.15 / 0.18 | 0.05 / 0.06 / 0.08 | 2.4× | 0.02 / 0.02 / 0.04 | 0.02 / 0.02 / 0.08 | floor |

Stop compares `motion_stop` with velocity-mode `calculate` targeting zero velocity and acceleration.
For outside starts each joint begins 1–50% above its positive speed limit. The time includes recovery and the move to the target.
The recorded directional timings cover wide speed ranges only. The [current replay](#starts-outside-the-limits)
answers all 2,000 inputs per row, including 249 singles and 1,278 groups that need the directional cap.
Queries exclude planning.

| Call · joints | Timed inputs | Library · jerk | Ruckig · jerk | L/R | Library · no jerk | Ruckig · no jerk | L/R |
|---|---:|---:|---:|---:|---:|---:|---:|
| Outside · 1 | 2,000 | 0.51 / 0.74 / 2.05 | 0.09 / 0.4 / 0.45 | 5.67× | 0.16 / 0.22 / 0.23 | 0.06 / 0.07 / 0.08 | 2.67× |
| Outside · 7 | 2,000 | 4.38 / 5.3 / 6.2 | 2.41 / 3.73 / 4.29 | 1.82× | 2.94 / 3.3 / 3.46 | 0.59 / 0.65 / 0.68 | 4.98× |
| Outside, directional · 1 (wide only) | 1,751 | 0.84 / 2.1 / 2.46 | 0.11 / 0.39 / 0.44 | 7.64× | — | — | — |
| Outside, directional · 7 (wide only) | 722 | 7.29 / 10.9 / 11.1 | 2.93 / 4.29 / 4.87 | 2.49× | — | — | — |
| Extrema · 1 | 20,000 | 23.83 / 26.2 / 30.3 | 0.03 / 0.05 / 0.07 | 794× | 20.22 / 21.5 / 22.6 | 0 / 0 / 0.02 | >1010× |
| First position · 1 | 20,000 | 10.77 / 16.8 / 19.1 | 0.07 / 0.15 / 0.2 | 154× | 8.48 / 14.4 / 15.6 | 0.02 / 0.03 / 0.05 | >423× |
| First speed · 1 | Library only | 11 / 16.7 / 17.8 | — | — | 8.79 / 9.77 / 10.1 | — | — |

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

**Estimated plan plus one query, µs.** For the same 20,000 one-joint moving-to-rest inputs, add the median of seven
round means for `plan` to the corresponding statistic for each query. The [record](data/library-speed.json) has separate
passes only. These estimates cannot measure a first query immediately after planning.

| Plan plus | Library · jerk | Ruckig · jerk | Library · no jerk | Ruckig · no jerk |
|---|---:|---:|---:|---:|
| Extrema | 24.48 | 0.1616 | 20.64 | 0.06679 |
| Position | 12.08 | 0.2068 | 9.889 | 0.08346 |
| Sample | 0.2154 | 0.1435 | 0.09723 | 0.07524 |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/timings-dark.png">
  <img src="media/timings-light.png" alt="Medians and 99th percentiles for one and seven joints with jerk limits, as in the table.">
</picture>

## The machine and the method

1 January 2027, AMD Ryzen 7 9850X3D, x86-64 Linux under WSL2, logical processor 4. The
[record](data/library-speed.json) identifies the library at `6c6a5edaeb81eacaeb6a80ef875f58f6f45710e6`
by SHA-256 and Ruckig by revision. Both ran in the same process through their public interfaces on the same inputs.

The external session script `quiet` checked running containers and host activity before each block.
`load` gives the one-, five- and fifteen-minute load averages and `idle_percent` the idle CPU share from the second
host reading, 150 ms after the first. Paired runs started at 98.3–100% idle. The paired program separately records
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
| 6 · rest → rest | 0.69 / 0.97 / 1.14 | 1.16 / 1.54 / 1.73 | 0.595× | 0.51 / 0.55 / 0.94 | 0.46 / 0.48 / 0.49 | 1.11× |
| 6 · moving → rest | 1.34 / 2.05 / 2.89 | 2.47 / 3.93 / 4.82 | 0.543× | 0.52 / 0.99 / 1.13 | 0.5 / 0.56 / 0.6 | ≈ |
| 6 · moving → moving | 1.35 / 2.43 / 6.61 | 3.87 / 5.46 / 6.68 | 0.349× | 0.51 / 1.01 / 1.16 | 0.57 / 0.68 / 0.79 | 0.895× |

### Limits per direction

Negative speed and acceleration limits have independent magnitudes from one to three times the positive limits.
The interface requires a jerk limit. All rows below use 20,000 common inputs for one joint and 2,000 for each group size.

| Call · joints | Library | Ruckig | L/R |
|---|---:|---:|---:|
| 1 · rest → rest | 0.13 / 0.48 / 0.54 | 0.09 / 0.25 / 0.29 | 1.44× |
| 1 · moving → rest | 0.14 / 1.36 / 2.08 | 0.09 / 0.37 / 0.53 | 1.56× |
| 1 · moving → moving | 0.14 / 1.51 / 2.98 | 0.36 / 0.49 / 0.7 | 0.389× |
| 2 · rest → rest | 0.94 / 1.89 / 2.06 | 0.45 / 0.89 / 0.95 | 2.09× |
| 2 · moving → rest | 1.03 / 2.39 / 2.7 | 0.73 / 1.47 / 2.07 | 1.41× |
| 2 · moving → moving | 0.99 / 2.35 / 4.26 | 1.18 / 1.91 / 2.59 | 0.839× |
| 3 · rest → rest | 1.23 / 2.63 / 2.9 | 0.78 / 1.37 / 1.58 | 1.58× |
| 3 · moving → rest | 1.28 / 3.15 / 3.52 | 1.29 / 2.24 / 2.65 | ≈ |
| 3 · moving → moving | 1.29 / 3.24 / 4.65 | 1.95 / 2.95 / 3.57 | 0.662× |
| 6 · rest → rest | 2.06 / 4.54 / 4.87 | 1.75 / 2.53 / 2.74 | 1.18× |
| 6 · moving → rest | 2.11 / 4.99 / 5.89 | 2.89 / 4.25 / 5.01 | 0.73× |
| 6 · moving → moving | 2.16 / 5.06 / 7.97 | 4.27 / 5.75 / 6.57 | 0.506× |
| 7 · rest → rest | 2.33 / 5.08 / 5.72 | 2.06 / 2.92 / 3.36 | 1.13× |
| 7 · moving → rest | 2.44 / 5.56 / 7.43 | 3.49 / 4.99 / 5.63 | 0.699× |
| 7 · moving → moving | 2.46 / 5.61 / 6.33 | 5.12 / 6.67 / 7.67 | 0.48× |
| 16 · rest → rest | 4.64 / 9.36 / 10.8 | 4.67 / 6.09 / 6.69 | 0.993× |
| 16 · moving → rest | 4.74 / 10.2 / 12.1 | 8.35 / 10.4 / 11.8 | 0.568× |
| 16 · moving → moving | 4.77 / 10.5 / 15 | 12.1 / 14.2 / 15.4 | 0.396× |

### From rest

`motion_plan_axes` uses the same rest cases with a jerk limit.

| Call · joints | Library | Ruckig | L/R |
|---|---:|---:|---:|
| Axes · 2 | 0.2 / 0.26 / 0.3 | 0.33 / 0.59 / 0.66 | 0.606× |
| Axes · 3 | 0.29 / 0.42 / 0.48 | 0.52 / 0.85 / 0.93 | 0.558× |
| Axes · 6 | 0.62 / 0.9 / 1.07 | 1.16 / 1.54 / 1.73 | 0.534× |
| Axes · 7 | 0.73 / 1.06 / 1.16 | 1.37 / 1.81 / 2.02 | 0.533× |
| Axes · 16 | 1.64 / 2.33 / 2.68 | 3.19 / 3.85 / 4.16 | 0.514× |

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
| Follow · 2 | 0.19 / 0.84 / 11.6 | 0.05 / 0.06 / 0.08 | 3.8× | 0.11 / 0.12 / 5.6 | 0.05 / 0.06 / 0.08 | 2.2× |
| Replan · 2 | 1.14 / 2.38 / 5.51 | 0.72 / 1.66 / 2.12 | 1.58× | 0.59 / 0.86 / 1.12 | 0.2 / 0.23 / 0.25 | 2.95× |
| Follow · 3 | 0.21 / 0.87 / 13.5 | 0.06 / 0.08 / 0.12 | 3.5× | 0.13 / 0.14 / 5.09 | 0.06 / 0.06 / 0.1 | 2.17× |
| Replan · 3 | 1.41 / 2.65 / 5.62 | 1.27 / 2.4 / 3.04 | 1.11× | 0.76 / 1.1 / 1.47 | 0.3 / 0.35 / 0.39 | 2.53× |
| Follow · 6 | 0.37 / 1.08 / 1.83 | 0.08 / 0.11 / 0.15 | 4.62× | 0.23 / 0.45 / 7.94 | 0.07 / 0.09 / 0.13 | 3.29× |
| Replan · 6 | 2.17 / 3.38 / 4.43 | 2.7 / 4.39 / 5.38 | 0.804× | 1.2 / 1.81 / 2.4 | 0.57 / 0.65 / 0.71 | 2.11× |
| Follow · 16 | 0.76 / 1.66 / 3.31 | 0.15 / 0.2 / 0.25 | 5.07× | 0.49 / 2.86 / 12.2 | 0.14 / 0.18 / 0.23 | 3.5× |
| Replan · 16 | 4.73 / 6.55 / 13.6 | 7.95 / 10.4 / 11.9 | 0.595× | 2.71 / 3.97 / 4.6 | 1.58 / 1.68 / 1.76 | 1.72× |

### First cycle and the following hundred

300 moves per row. In large groups every fourth joint is independent. A period change halves the period after the first update.
Short decimal limits are 1.5, 5 and 10.

| Call · joints | Library · jerk | Ruckig · jerk | L/R | Library · no jerk | Ruckig · no jerk | L/R |
|---|---:|---:|---:|---:|---:|---:|
| Period change · 1 · first | 0.25 / 0.28 / 0.28 | 0.13 / 0.42 / 0.56 | 1.92× | 0.15 / 0.16 / 0.17 | 0.11 / 0.12 / 0.18 | 1.36× |
| Period change · 1 · follow | 0.12 / 0.15 / 0.25 | 0.05 / 0.05 / 0.08 | 2.4× | 0.05 / 0.06 / 0.22 | 0.05 / 0.05 / 0.07 | ≈ |
| Period change · 7 · first | 1.59 / 2.02 / 2.4 | 1.58 / 1.98 / 2.13 | ≈ | 1.26 / 1.29 / 2.52 | 0.66 / 0.68 / 0.76 | 1.91× |
| Period change · 7 · follow | 0.34 / 0.38 / 0.98 | 0.08 / 0.12 / 0.14 | 4.25× | 0.25 / 0.28 / 9.12 | 0.08 / 0.1 / 0.12 | 3.12× |
| Outside · 1 · first | 0.84 / 1.83 / 3.86 | 0.16 / 0.58 / 0.8 | 5.25× | 0.42 / 0.49 / 0.5 | 0.11 / 0.13 / 0.23 | 3.82× |
| Outside · 1 · follow | 0.12 / 0.15 / 0.26 | 0.05 / 0.05 / 0.06 | 2.4× | 0.05 / 0.09 / 0.13 | 0.05 / 0.05 / 0.08 | ≈ |
| Outside · 7 · first | 5.97 / 8.67 / 9.15 | 2.71 / 4.19 / 6.26 | 2.2× | 3.69 / 4 / 4.25 | 0.72 / 0.79 / 0.83 | 5.12× |
| Outside · 7 · follow | 0.89 / 1.02 / 2.45 | 0.07 / 0.11 / 0.3 | 12.7× | 0.4 / 0.43 / 9.49 | 0.07 / 0.1 / 0.13 | 5.71× |
| Short decimals · 7 · first | 1.56 / 1.6 / 1.62 | 1.64 / 1.96 / 2.24 | 0.951× | 1.24 / 1.26 / 1.6 | 0.64 / 0.67 / 0.8 | 1.94× |
| Short decimals · 7 · follow | 0.32 / 0.34 / 1.09 | 0.08 / 0.11 / 0.14 | 4× | 0.23 / 0.25 / 8.3 | 0.08 / 0.1 / 0.12 | 2.88× |
| Large group · 32 · first | 6.95 / 8.24 / 8.58 | 6.61 / 7.44 / 7.82 | 1.05× | 7.77 / 7.89 / 7.97 | 2.95 / 3.02 / 3.12 | 2.63× |
| Large group · 32 · follow | 1.31 / 1.52 / 1.9 | 0.25 / 0.36 / 0.42 | 5.24× | 1.55 / 1.68 / 10.2 | 0.22 / 0.3 / 0.37 | 7.05× |
| Large group · 43 · first | 10.1 / 11.8 / 12.1 | 9.13 / 10.1 / 10.9 | 1.11× | 11 / 11.2 / 11.5 | 4.08 / 4.15 / 4.3 | 2.7× |
| Large group · 43 · follow | 1.78 / 2.03 / 11.3 | 0.36 / 0.5 / 0.58 | 4.94× | 2.01 / 2.19 / 10.9 | 0.34 / 0.42 / 0.5 | 5.91× |
| Large group · 128 · first | 43.4 / 46.8 / 48.9 | 27.3 / 28.8 / 29 | 1.59× | 47.6 / 47.5 / 48.2 | 12.6 / 12.7 / 12.9 | 3.79× |
| Large group · 128 · follow | 5.45 / 5.86 / 14.7 | 0.98 / 1.35 / 1.53 | 5.56× | 6.29 / 6.74 / 15.4 | 0.96 / 1.16 / 1.26 | 6.55× |

### Samples

One random time per motion, over the whole move. “Sample” batches all joints. Before timing, for durations
within `1e-9` s, `largest_position_difference` records the maximum absolute position difference between
individual library samples and Ruckig’s synchronized sample. Synchronized plans can follow different paths.
This field does not compare the batch call against individual reads.

| Call · joints | Library · jerk | Ruckig · jerk | L/R | Library · no jerk | Ruckig · no jerk | L/R |
|---|---:|---:|---:|---:|---:|---:|
| Sample · 2 | 0.13 / 0.34 / 1.06 | 0.02 / 0.03 / 0.04 | >6× | 0.07 / 0.08 / 0.08 | 0.01 / 0.02 / 0.02 | >3× |
| Sample · 3 | 0.13 / 0.34 / 1.61 | 0.02 / 0.03 / 0.04 | >6× | 0.08 / 0.08 / 0.09 | 0.02 / 0.03 / 0.03 | >3× |
| Sample · 6 | 0.25 / 0.5 / 4.55 | 0.03 / 0.05 / 0.06 | 8.33× | 0.14 / 0.15 / 0.18 | 0.03 / 0.05 / 0.06 | 4.67× |
| Sample · 16 | 0.5 / 1.19 / 5.13 | 0.07 / 0.11 / 0.14 | 7.14× | 0.27 / 0.28 / 0.51 | 0.07 / 0.101 / 0.13 | 3.86× |
| Each · 2 | 0.2 / 0.43 / 1.22 | 0.02 / 0.03 / 0.03 | >9× | 0.08 / 0.09 / 0.12 | 0.01 / 0.02 / 0.02 | >3× |
| Each · 3 | 0.31 / 0.55 / 1.76 | 0.02 / 0.04 / 0.05 | >15× | 0.12 / 0.14 / 0.17 | 0.02 / 0.03 / 0.04 | >5× |
| Each · 6 | 0.61 / 0.9 / 5.51 | 0.03 / 0.05 / 0.07 | 20.3× | 0.24 / 0.27 / 0.29 | 0.03 / 0.05 / 0.06 | 8× |
| Each · 7 | 0.71 / 1 / 11.8 | 0.03 / 0.06 / 0.07 | 23.7× | 0.28 / 0.31 / 3.11 | 0.03 / 0.05 / 0.06 | 9.33× |
| Each · 16 | 1.63 / 2.43 / 7.7 | 0.07 / 0.11 / 0.13 | 23.3× | 0.63 / 0.69 / 0.96 | 0.07 / 0.1 / 0.12 | 9× |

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
For 400 seven-joint plans per draw the minimum of five calls took up to 7 µs on ordinary inputs, 9 µs at ties and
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
