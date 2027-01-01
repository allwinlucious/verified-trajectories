# Performance

**Microseconds per call, median / p99 / slowest input.** The jerk columns use a finite jerk limit. L/R divides the library median by Ruckig’s.
Above 1 the library is slower. Below 1 it is faster. ≈ marks a median or a difference no larger than the clock cost. A dash means no counterpart.
“Moving → moving” ends at a nonzero speed. A sample reads all joints in one call.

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
| Sample · 1 | 0.08 / 0.1 / 0.4 | 0.01 / 0.02 / 0.04 | ≈ | 0.04 / 0.05 / 0.07 | 0.01 / 0.01 / 0.03 | ≈ |
| Sample · 7 | 0.25 / 0.52 / 5.54 | 0.03 / 0.06 / 0.08 | 8.33× | 0.14 / 0.15 / 3.04 | 0.03 / 0.05 / 0.06 | 4.67× |
| Stop · 1 | 0.12 / 0.15 / 0.18 | 0.05 / 0.06 / 0.08 | 2.4× | 0.02 / 0.02 / 0.04 | 0.02 / 0.02 / 0.08 | ≈ |

A sample and a cycle that follows a motion take longer because the library computes the exact state and rounds it once.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/timings-dark.png">
  <img src="media/timings-light.png" alt="Medians and 99th percentiles for one and seven joints with jerk limits, as in the table.">
</picture>

## The machine and the method

1 January 2027, AMD Ryzen 7 9850X3D, x86-64 Linux under WSL2, logical processor 4. The
[record](data/library-speed.json) identifies the library at `6c6a5edaeb81eacaeb6a80ef875f58f6f45710e6`
by SHA-256 and Ruckig by revision. Both ran in the same process through their public interfaces on the same inputs.
Before the paired runs the host was 98.3–100% idle. Load averages, core activity, counts, errors, each round’s mean and median,
and the longest individual observation accompany the rows.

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
The interface requires a jerk limit. The last two rows start above the speed limit.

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
| Outside · 1 | 0.84 / 2.1 / 2.46 | 0.11 / 0.39 / 0.44 | 7.64× |
| Outside · 7 | 7.29 / 10.9 / 11.1 | 2.93 / 4.29 / 4.87 | 2.49× |

### From rest and from outside

`motion_plan_axes` takes the same rest cases with jerk limits. For outside starts every joint starts 1–50% above
its positive speed limit. These times include recovery and the move to the target.

| Call · joints | Library | Ruckig | L/R |
|---|---:|---:|---:|
| Axes · 2 | 0.2 / 0.26 / 0.3 | 0.33 / 0.59 / 0.66 | 0.606× |
| Axes · 3 | 0.29 / 0.42 / 0.48 | 0.52 / 0.85 / 0.93 | 0.558× |
| Axes · 6 | 0.62 / 0.9 / 1.07 | 1.16 / 1.54 / 1.73 | 0.534× |
| Axes · 7 | 0.73 / 1.06 / 1.16 | 1.37 / 1.81 / 2.02 | 0.533× |
| Axes · 16 | 1.64 / 2.33 / 2.68 | 3.19 / 3.85 / 4.16 | 0.514× |

| Call · joints | Library · jerk | Ruckig · jerk | L/R | Library · no jerk | Ruckig · no jerk | L/R |
|---|---:|---:|---:|---:|---:|---:|
| Outside · 1 | 0.51 / 0.74 / 2.05 | 0.09 / 0.4 / 0.45 | 5.67× | 0.16 / 0.22 / 0.23 | 0.06 / 0.07 / 0.08 | 2.67× |
| Outside · 7 | 4.38 / 5.3 / 6.2 | 2.41 / 3.73 / 4.29 | 1.82× | 2.94 / 3.3 / 3.46 | 0.59 / 0.65 / 0.68 | 4.98× |

## The control loop

After a plan from rest, 20 updates at 5 ms follow the motion, then one changes every target. This repeats five times
per move on 1,500 moves for one joint and 300 for each other size. Passing back the state is included.
All updates took the expected role. From identical states 29,898 of 30,000 new durations agreed to `1e-9` relative.
The record gives the 102 differences.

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

Each row covers all joints. “Each” makes a call per joint and “batch” one for all. Ruckig uses one call in both.
One time is drawn uniformly over the move or the first 5 ms, capped at its end. “Own” uses independent motions.

| Call · joints | Library · jerk | Ruckig · jerk | L/R | Library · no jerk | Ruckig · no jerk | L/R |
|---|---:|---:|---:|---:|---:|---:|
| Sample · 2 | 0.13 / 0.34 / 1.06 | 0.02 / 0.03 / 0.04 | ≈ | 0.07 / 0.08 / 0.08 | 0.01 / 0.02 / 0.02 | ≈ |
| Sample · 3 | 0.13 / 0.34 / 1.61 | 0.02 / 0.03 / 0.04 | ≈ | 0.08 / 0.08 / 0.09 | 0.02 / 0.03 / 0.03 | ≈ |
| Sample · 6 | 0.25 / 0.5 / 4.55 | 0.03 / 0.05 / 0.06 | 8.33× | 0.14 / 0.15 / 0.18 | 0.03 / 0.05 / 0.06 | 4.67× |
| Sample · 16 | 0.5 / 1.19 / 5.13 | 0.07 / 0.11 / 0.14 | 7.14× | 0.27 / 0.28 / 0.51 | 0.07 / 0.101 / 0.13 | 3.86× |
| Each · 2 | 0.2 / 0.43 / 1.22 | 0.02 / 0.03 / 0.03 | ≈ | 0.08 / 0.09 / 0.12 | 0.01 / 0.02 / 0.02 | ≈ |
| Each · 3 | 0.31 / 0.55 / 1.76 | 0.02 / 0.04 / 0.05 | ≈ | 0.12 / 0.14 / 0.17 | 0.02 / 0.03 / 0.04 | ≈ |
| Each · 6 | 0.61 / 0.9 / 5.51 | 0.03 / 0.05 / 0.07 | 20.3× | 0.24 / 0.27 / 0.29 | 0.03 / 0.05 / 0.06 | 8× |
| Each · 7 | 0.71 / 1 / 11.8 | 0.03 / 0.06 / 0.07 | 23.7× | 0.28 / 0.31 / 3.11 | 0.03 / 0.05 / 0.06 | 9.33× |
| Each · 16 | 1.63 / 2.43 / 7.7 | 0.07 / 0.11 / 0.13 | 23.3× | 0.63 / 0.69 / 0.96 | 0.07 / 0.1 / 0.12 | 9× |

<details>
<summary>Seven joints by start, window and limit precision</summary>

**Random digits**

| Call · joints | Library · jerk | Ruckig · jerk | L/R | Library · no jerk | Ruckig · no jerk | L/R |
|---|---:|---:|---:|---:|---:|---:|
| Rest · first · each | 0.57 / 0.57 / 0.62 | 0.02 / 0.03 / 0.04 | ≈ | 0.31 / 0.31 / 0.4 | 0.03 / 0.04 / 0.04 | 10.3× |
| Rest · first · batch | 0.19 / 0.2 / 0.23 | 0.02 / 0.03 / 0.04 | ≈ | 0.15 / 0.15 / 0.19 | 0.03 / 0.04 / 0.05 | 5× |
| Rest · whole · each | 0.49 / 0.57 / 1.14 | 0.03 / 0.06 / 0.08 | 16.3× | 0.27 / 0.3 / 0.32 | 0.03 / 0.05 / 0.06 | 9× |
| Rest · whole · batch | 0.17 / 0.2 / 0.7 | 0.03 / 0.06 / 0.07 | 5.67× | 0.14 / 0.15 / 0.19 | 0.03 / 0.05 / 0.06 | 4.67× |
| Moving · first · each | 0.77 / 0.92 / 1.22 | 0.02 / 0.04 / 0.05 | ≈ | 0.31 / 0.31 / 0.31 | 0.03 / 0.04 / 0.05 | 10.3× |
| Moving · first · batch | 0.27 / 0.45 / 0.91 | 0.02 / 0.03 / 0.04 | ≈ | 0.15 / 0.15 / 0.17 | 0.03 / 0.04 / 0.05 | 5× |
| Own · first · each | 0.56 / 0.66 / 0.87 | 0.03 / 0.04 / 0.05 | 18.7× | 0.23 / 0.25 / 0.28 | 0.03 / 0.04 / 0.06 | 7.67× |
| Own · first · batch | 0.19 / 0.31 / 0.49 | 0.02 / 0.03 / 0.04 | ≈ | 0.19 / 0.21 / 0.24 | 0.03 / 0.03 / 0.04 | 6.33× |
| Own · whole · each | 0.78 / 0.96 / 1.14 | 0.06 / 0.09 / 0.1 | 13× | 0.26 / 0.35 / 0.39 | 0.05 / 0.07 / 0.08 | 5.2× |
| Own · whole · batch | 0.69 / 0.99 / 1.12 | 0.06 / 0.08 / 0.11 | 11.5× | 0.22 / 0.29 / 0.33 | 0.05 / 0.07 / 0.09 | 4.4× |
| Outside · first · each | 0.89 / 0.92 / 0.98 | 0.01 / 0.02 / 0.03 | ≈ | 0.45 / 0.48 / 0.49 | 0.01 / 0.02 / 0.03 | ≈ |
| Outside · first · batch | 0.86 / 0.88 / 1.21 | 0.01 / 0.01 / 0.02 | ≈ | 0.44 / 0.46 / 0.48 | 0.01 / 0.02 / 0.04 | ≈ |
| Outside · whole · each | 0.99 / 1.38 / 10.7 | 0.04 / 0.07 / 0.08 | 24.8× | 0.54 / 0.57 / 0.68 | 0.04 / 0.06 / 0.07 | 13.5× |
| Outside · whole · batch | 1.01 / 1.37 / 6.71 | 0.04 / 0.07 / 0.08 | 25.2× | 0.52 / 0.55 / 1.25 | 0.04 / 0.06 / 0.07 | 13× |

**Short decimals**

| Call · joints | Library · jerk | Ruckig · jerk | L/R | Library · no jerk | Ruckig · no jerk | L/R |
|---|---:|---:|---:|---:|---:|---:|
| Rest · first · each | 0.57 / 0.57 / 0.58 | 0.02 / 0.03 / 0.04 | ≈ | 0.3 / 0.32 / 0.37 | 0.02 / 0.03 / 0.04 | ≈ |
| Rest · first · batch | 0.2 / 0.201 / 0.22 | 0.03 / 0.04 / 0.06 | 6.67× | 0.14 / 0.15 / 0.16 | 0.02 / 0.03 / 0.04 | ≈ |
| Rest · whole · each | 0.49 / 0.92 / 1.08 | 0.04 / 0.06 / 0.07 | 12.2× | 0.27 / 1.67 / 1.97 | 0.03 / 0.05 / 0.06 | 9× |
| Rest · whole · batch | 0.18 / 0.6 / 0.71 | 0.03 / 0.06 / 0.07 | 6× | 0.14 / 1.48 / 1.77 | 0.03 / 0.05 / 0.06 | 4.67× |
| Moving · first · each | 0.77 / 0.81 / 2.53 | 0.02 / 0.03 / 0.04 | ≈ | 0.31 / 0.8 / 1.42 | 0.03 / 0.03 / 0.04 | 10.3× |
| Moving · first · batch | 0.27 / 0.27 / 0.84 | 0.03 / 0.04 / 0.05 | 9× | 0.14 / 0.58 / 1.17 | 0.03 / 0.04 / 0.07 | 4.67× |
| Moving · whole · each | 0.73 / 1.47 / 4.58 | 0.04 / 0.07 / 0.08 | 18.2× | 0.28 / 1.72 / 1.99 | 0.03 / 0.05 / 0.06 | 9.33× |
| Moving · whole · batch | 0.28 / 0.98 / 3.59 | 0.04 / 0.07 / 0.08 | 7× | 0.14 / 1.47 / 1.75 | 0.03 / 0.05 / 0.06 | 4.67× |
| Own · first · each | 0.57 / 0.68 / 1.29 | 0.02 / 0.03 / 0.04 | ≈ | 0.23 / 0.35 / 0.46 | 0.03 / 0.04 / 0.05 | 7.67× |
| Own · first · batch | 0.19 / 0.31 / 0.49 | 0.02 / 0.03 / 0.04 | ≈ | 0.19 / 0.27 / 0.39 | 0.02 / 0.02 / 0.03 | ≈ |
| Own · whole · each | 1.21 / 2.16 / 2.84 | 0.06 / 0.08 / 0.1 | 20.2× | 0.32 / 0.51 / 0.59 | 0.05 / 0.07 / 0.08 | 6.4× |
| Own · whole · batch | 1.08 / 1.8 / 2.33 | 0.06 / 0.08 / 0.09 | 18× | 0.27 / 0.44 / 0.51 | 0.05 / 0.06 / 0.07 | 5.4× |
| Outside · first · each | 0.86 / 1.02 / 1.49 | 0.01 / 0.01 / 0.02 | ≈ | 0.44 / 0.46 / 0.82 | 0.01 / 0.02 / 0.03 | ≈ |
| Outside · first · batch | 0.87 / 1.03 / 1.5 | 0.01 / 0.01 / 0.02 | ≈ | 0.45 / 0.45 / 0.63 | 0.01 / 0.02 / 0.03 | ≈ |
| Outside · whole · each | 1.02 / 1.82 / 6.62 | 0.04 / 0.07 / 0.08 | 25.5× | 0.52 / 1.52 / 2.31 | 0.04 / 0.06 / 0.07 | 13× |
| Outside · whole · batch | 1.03 / 1.81 / 10.5 | 0.04 / 0.07 / 0.08 | 25.8× | 0.53 / 1.5 / 2.23 | 0.04 / 0.06 / 0.07 | 13.2× |

</details>

### Questions

20,000 moving starts per row, also for the stop above. A stop requests zero speed and acceleration.
The position question asks for the first visit to the midpoint and the speed question for half the starting speed.
Both searches begin at zero. Extrema give the position range. Ruckig has no matching speed question.

| Call · joints | Library · jerk | Ruckig · jerk | L/R | Library · no jerk | Ruckig · no jerk | L/R |
|---|---:|---:|---:|---:|---:|---:|
| Extrema | 23.8 / 26.2 / 30.3 | 0.03 / 0.05 / 0.07 | 794× | 20.2 / 21.5 / 22.6 | 0 / 0 / 0.02 | ≈ |
| Position | 10.8 / 16.8 / 19.1 | 0.07 / 0.15 / 0.2 | 154× | 8.48 / 14.4 / 15.6 | 0.02 / 0.03 / 0.05 | ≈ |
| Speed | 11 / 16.7 / 17.8 | — | — | 8.79 / 9.77 / 10.1 | — | — |

### Hard cases

[Allocator cases](determinism-and-running-time.md#the-allocator-counted), library only. Minimum of five passes per input,
range over three runs. Words are supplied trajectories.

| Call | Calls | Median | p99 | Slowest |
|---|---:|---:|---:|---:|
| after | 71,480 | 0.12 | 0.2–0.21 | 3.69–3.8 |
| duration | 1,259 | 0.06 | 0.94–1.03 | 1.6–1.66 |
| follow | 200,598 | 0.13 | 2.02–2.03 | 4.86–5.07 |
| move | 201,960 | 0.07 | 3.41–3.42 | 8.34–8.85 |
| move_words | 5,405 | 1.64–1.65 | 4.45–4.51 | 12.9–12.9 |
| sample | 75,540 | 0.1 | 1.71–1.73 | 6.13–6.25 |
| sample_words | 2,000 | 0.02 | 0.03 | 0.09 |
| stop | 1,906 | 0.16 | 0.74–0.75 | 2.65–3.63 |

## By kind of motion

[Library cases](../tests/checks/check_library.py), [range cases](../tests/random/range_test.py) and
[four inputs from earlier searches](data/general-solver-native.json), one joint. Only plans with answers enter this table.
Each call is repeated 20 times. The numbers are the median and range of seven round means, and the slowest plan
with each input at its minimum round mean.

| Motion | Cases | Plan | Slowest plan | Sample |
|---|---:|---:|---:|---:|
| Generated | 3019 | 0.313 (0.313–0.315) | 1.87 | 0.0826 (0.0824–0.083) |
| Edges | 14062 | 0.309 (0.309–0.315) | 21.9 | 0.328 (0.322–0.33) |
| Whole range | 1654 | 0.345 (0.339–0.446) | 8.77 | 0.249 (0.245–0.253) |
| Velocity without jerk limit | 150 | 0.0197 (0.0194–0.0248) | 0.051 | 0.0319 (0.0309–0.0323) |
| Velocity with jerk limit | 150 | 0.0346 (0.0344–0.0399) | 0.121 | 0.107 (0.106–0.109) |
| Position, any state | 137 | 0.394 (0.384–0.416) | 2.14 | 0.098 (0.0971–0.0984) |
| Moving with jerk limit | 150 | 0.139 (0.138–0.144) | 0.233 | 0.0867 (0.0859–0.0872) |
| Rest to rest | 150 | 0.0288 (0.0286–0.0319) | 0.0915 | 0.0642 (0.0635–0.0649) |
| Moving without jerk limit | 150 | 0.0567 (0.054–0.0611) | 0.0865 | 0.0375 (0.0368–0.0379) |
| Start away from zero | 150 | 0.0734 (0.0723–0.0835) | 0.767 | 0.0636 (0.0619–0.0649) |
| slow input 1 | 1 | 0.0675 (0.062–0.0695) | 0.062 | 0.0965 (0.0956–0.0972) |
| slow input 2 | 1 | 0.0935 (0.0855–0.096) | 0.0855 | 0.114 (0.112–0.115) |
| slow input 3 | 1 | 0.133 (0.132–0.17) | 0.132 | 1.74 (1.73–2.11) |
| slow input 4 | 1 | 0.133 (0.131–0.169) | 0.131 | 1.3 (1.3–1.44) |
| Velocity, any state | 150 | 0.0669 (0.066–0.0737) | 0.095 | 0.107 (0.107–0.116) |

The Python wrapper, 20,000 calls per round on one move from rest to rest, took 3.13 (3.11–3.38) µs for a plan and 1.19 (1.18–1.2) µs for a sample.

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

<details>
<summary>Seven-joint times by population, µs</summary>

Seed 331, separate fixed inputs, one warm-up and five calls per answered request on processor 4.
Each row gives the middle, p99 and maximum of the per-input minima, then the maximum individual observation.

| Population | Jerk | Answers | Median | p99 | Slowest input | Slowest call |
|---|---:|---:|---:|---:|---:|---:|
| After waits | no | 750 | 1.64 | 1.91 | 2.61 | 54.4 |
| After waits | mixed | 750 | 2.49 | 4.25 | 4.87 | 23.9 |
| After waits | yes | 750 | 3.53 | 6.01 | 6.47 | 79.5 |
| At a tie | no | 2000 | 0.67 | 0.95 | 1.14 | 26.3 |
| At a tie | yes | 2000 | 4.28 | 5.22 | 5.57 | 36.6 |
| At the speed limit | no | 2000 | 0.66 | 0.79 | 1.54 | 16.4 |
| At the speed limit | yes | 2000 | 4.11 | 5.05 | 5.38 | 38.5 |
| One joint waits | no | 750 | 1.55 | 1.8 | 2.35 | 27.3 |
| One joint waits | mixed | 750 | 2.23 | 3.89 | 4.14 | 45.2 |
| One joint waits | yes | 750 | 3.17 | 5.58 | 5.95 | 37.1 |
| Restarted | no | 671 | 0.63 | 0.74 | 0.81 | 37.5 |
| Restarted | yes | 1566 | 2.92 | 4.04 | 4.55 | 48.5 |
| Restarted far away | yes | 1540 | 2.96 | 4.02 | 4.7 | 28.4 |
| Tiny move | no | 2000 | 0.66 | 0.76 | 0.79 | 38.9 |
| Tiny move | yes | 2000 | 3.8 | 4.85 | 5.98 | 30.2 |
| Waits at rest | no | 750 | 0.84 | 0.91 | 1.25 | 14.5 |
| Waits at rest | mixed | 750 | 2.03 | 2.77 | 3.68 | 53.8 |
| Waits at rest | yes | 750 | 2.46 | 2.9 | 3.31 | 41.5 |

</details>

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

[Replay](../tests/checks/measure_outside.py) uses the timing inputs. The exact [width test](../spec/motion.md#a-start-outside-limits-per-direction)
requires `2 j_max (v_max − v_min) ≥ max(a_max², a_min²)` for a directional return. A group needs room on every joint.
Every refusal was `InvalidInput` on a range that failed this test. All targets are at rest, so each joint can wait at its
target. Every group duration agreed with the maximum of the individual durations within the detour tolerance.
The check also compares recovery times, samples after recovery and endpoints.

| Limits | Jerk | Joints | Answered | Too narrow |
|---|---:|---:|---:|---:|
| Equal | yes | 1 | 2000 | 0 |
| Equal | yes | 7 | 2000 | 0 |
| Equal | no | 1 | 2000 | 0 |
| Equal | no | 7 | 2000 | 0 |
| Directional | yes | 1 | 1751 | 249 |
| Directional | yes | 7 | 722 | 1278 |

The [equal-limit check](../tests/checks/check_outside.py) also passed on 6,000 outside starts, including
667 narrow speed ranges. Equal limits allow a reduced acceleration during recovery.

### Groups over a wide range

The [group draw](https://github.com/allwinlucious/verified-trajectories/blob/9038cbaf/tests/checks/check_moving_axes_general.py)
uses 4,000 requests per seed from 41 to 45. The [duration draw](https://github.com/allwinlucious/verified-trajectories/blob/9038cbaf/tests/checks/check_durations.py)
uses 12,000 requests with seed 1. The table counts comparable inputs. The [exact duration tests](../tests/checks/check_durations.py)
ruled out a common allowed time through 7000 s for all 2,599 duration refusals, including 20 exact cycle products
above 7000 s that round to 7000 s. An error takes precedence over the time and end tests.

| Result | Together | Minimum | Cycles |
|---|---:|---:|---:|
| Same duration to `1e-9` relative | 12,750 | 3,148 | 3,025 |
| Library duration shorter | 2,716 | 133 | 52 |
| Ruckig duration shorter with an end outside tolerance | 356 | — | — |
| Ruckig duration shorter with exact cycle product below minimum | — | — | 36 |
| Ruckig off the cycle grid | — | — | 32 |
| Ruckig misses an end | — | 451 | 396 |
| Ruckig error, library plan | 2,564 | 546 | 565 |
| Ruckig error, library duration refusal | 1,138 | 392 | 500 |
| Library duration refusal, Ruckig gives a duration | 451 | 57 | 61 |
| Total | 19,975 | 4,727 | 4,667 |

## Known differences that the checks accept

The [strict comparison](../tests/checks/check.py) checks Ruckig against the spec. The error column excludes
the listed differences. A requested duration can be a minimum in Ruckig. Near a [jump](math.md#4-where-the-least-time-jumps),
rounding can select a direct ramp instead of a return. A joint already at its target can take a loop.
Counts include inputs beyond the time limit.

| Problem | Cases | Maximum other error | Known differences |
|---|---:|---|---:|
| Velocity | 81,079 | within 0.92 ulp | 6 empty profiles, 13,962 requests of a duration |
| Position, rest to rest | 20,063 | 3.50e-16 relative | 6 outside the range |
| Velocity, jerk limit | 20,063 | 3.42e-16 relative | 6 outside the range |
| Position, jerk limit, rest to rest | 20,090 | 7.14e-16 relative | 21 outside the range |
| Velocity, any state | 20,310 | 1.68e-15 relative | 3, and 6 by cancellation |
| Position, any state | 20,352 | 2.96e-14 relative | 555 |
| Position, any state, given duration | 1,513 | 1.23e-15 relative | 0 |
| Position, jerk limit, moving states | 20,046 | 9.40e-15 relative | 4 |
| Position, jerk limit, any state | 20,019 | 1.39e-15 relative | 1 |
| Synchronized axes | 10,000 | 9.86e-16 relative | 3 |

### The modes of several joints

[`tests/checks/check_joint_modes.py`](../tests/checks/check_joint_modes.py) gives the library and Ruckig the same calls. The 1,461 calls of seed 23 on 2027-01-01 gave the following counts.

| Check | Count |
|---|---:|
| Durations compared | 1,058 |
| Sampled positions compared | 30,660 |
| Largest difference divided by the greater of 1 and the magnitude of the reference position | 1.1e-11 |
| Calls in which the reference leaves the line | 286 |
| Calls past the speed limit after a joint ends | 117 |
| Calls where an independent joint sets the reference group duration | 135 |
| Disabled joints with initial reference position zero instead of the current position | 142 |
| Unexplained differences | 0 |

### The way back from outside the limits

Ruckig has no call for the way back alone. [`tests/checks/check_recovery.py`](../tests/checks/check_recovery.py) gives it the state as the start of a
move and samples from when on speed, acceleration and settled speed stay within the limits. 3,814 states with limits
from `1e-2` to `1e3` and a way back of 1 ms to 100 s, each with a target far ahead and one far behind (2027-01-01):

| What is outside | Runs | Within the limits from the least time on | Outside by less than the sampling sees | Error `-110` |
|---|---:|---:|---:|---:|
| the acceleration | 5,480 | 5,092 | 90 | 298 |
| the speed, not the acceleration | 1,722 | 1,613 | 43 | 66 |
| only the settled speed | 426 | 128 | 281 | 17 |

The 7,628 runs include 381 errors and 7,247 trajectories. Sampling can miss an excursion shorter than a thousandth
of the elapsed time. Speed ranges too narrow for `recovery` were excluded.

## Other comparisons (specs against Ruckig)

Of 47,537 velocity requests in range with a given duration, 33,575 met the requested time and 13,962 took longer.
All 24,749 braking cases met the bound `v_max/a_max + 2 a_max/j`.

For a [corner blend](blends.md#what-is-computed-only), the local reference stops at the corner between two
straight legs of length `r + 4`, each from rest to rest. Each axis has limits `(1, 1, 4)/√2`.
The blend can cut through the zone and enters and exits at speed, under Euclidean limits `(1, 1, 4)`.
These are motion durations in seconds.

| Turn | Radius (m) | Zone without jerk limit | Numerical blend with jerk limit | Ruckig with stop |
|---|---:|---:|---:|---:|
| 45° | 2 | 11.71555 | 11.73284 | 18.17876 |
| 60° | 2 | 11.51130 | 11.54248 | 17.19694 |
| 90° | 3 | 12.39922 | 12.46909 | 16.50000 |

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
