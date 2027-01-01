# Performance: how long a call takes, and how accurate the answers are

## The machine and the method

2027-01-01 · AMD Ryzen 7 9850X3D · 8 cores, 16 threads · x86-64 Linux 6.6.114.1 under WSL2. The package at
`5c4ba00ddc0ef1882922bba25e2d61bce3a71b12` used the shared proof cache. The library and the separate local build both have
SHA-256 starting with `f8397f5e9e62`. Ruckig at `4b30fdc917360740092b6a07baa263876d9ba15d` runs through its public C++ interface.
The comparison uses C++17, optimization level 3 and assertions off, compiler version 13.3.

[Every round, input counts, errors and load](data/library-speed.json) include the one-, five- and fifteen-minute load averages
and the idle share before each run. No other workload was running. The host was 97.3–100% idle at the checks.
On logical processor 4, a run is repeated if other work on the core takes more than both 2% and 0.03 s.
The clock is monotonic raw. Paired reads estimate its cost. A zero after subtraction means below clock resolution.

## The library next to Ruckig

[The comparison](../tools/library_speed.cpp) runs both interfaces in one process, alternating after a warm-up, seed 1.
Call times are **µs per call**. The ratios divide library time by Ruckig time. A ratio above 1 means the library takes longer, below 1 means Ruckig takes longer. A dash means no matching call or a zero denominator.

- **Mean** is the median of seven round means with the range in parentheses. Plans and samples use a separate pass for the means.
- **Median** is the median of the seven middle calls. **p99 and slowest** use each input's minimum over the seven rounds.
  The data also give the largest individual observation, including interruptions, as `slowest_seen_ns`.
- **Answers** use the same requests. Both answered all 180,000 ordinary plans, 90,000 directional plans, 8,000 starts beyond
  the speed limit and 40,000 stops. For the ordinary plans the largest relative duration difference was `8.59e-12`.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/calls-dark.png">
  <img src="media/calls-light.png" alt="Median and 99th percentile for plans, cycles and samples of one and seven joints with a jerk limit. The tables below give the values.">
</picture>

### `plan`

20,000 moves for one joint, 2,000 for each group. Positions are in [−3, 3], speed limits in [0.5, 3],
acceleration limits in [1, 10] and finite jerk limits in [10, 100]. Moving starts use up to 80% of the limits,
with settled speed at most 99% of its limit. A moving target has zero acceleration.
The calls are `motion_plan` or `motion_plan_joints` with common arrival, and `calculate`.

#### With a jerk limit

| Call · joints | Library mean | Median / p99 / slowest | Ruckig mean | Median / p99 / slowest | Median ratio | Mean ratio |
|---|---:|---:|---:|---:|---:|---:|
| 1 · rest → rest | 0.0337 (0.0331–0.0338) | 0.03 / 0.04 / 0.05 | 0.115 (0.113–0.116) | 0.06 / 0.25 / 0.28 | 0.5× | 0.2936× |
| 1 · moving → rest | 0.219 (0.219–0.223) | 0.21 / 0.29 / 3.56 | 0.127 (0.126–0.128) | 0.07 / 0.37 / 0.5 | 3× | 1.734× |
| 1 · moving → moving | 0.222 (0.221–0.224) | 0.21 / 0.3 / 2.18 | 0.361 (0.359–0.376) | 0.34 / 0.47 / 0.71 | 0.6176× | 0.6151× |
| 2 · rest → rest | 0.265 (0.253–0.281) | 0.23 / 0.29 / 0.33 | 0.344 (0.337–0.346) | 0.33 / 0.59 / 0.65 | 0.697× | 0.7689× |
| 2 · moving → rest | 0.791 (0.783–0.796) | 0.72 / 1.11 / 1.27 | 0.619 (0.605–0.634) | 0.58 / 1.34 / 1.69 | 1.241× | 1.278× |
| 2 · moving → moving | 0.874 (0.848–0.897) | 0.75 / 1.65 / 6.84 | 1.19 (1.16–1.23) | 1.11 / 1.94 / 2.64 | 0.6757× | 0.735× |
| 3 · rest → rest | 0.363 (0.341–0.379) | 0.33 / 0.45 / 0.52 | 0.549 (0.531–0.577) | 0.53 / 0.85 / 0.94 | 0.6226× | 0.6612× |
| 3 · moving → rest | 1.01 (0.982–1.02) | 0.93 / 1.43 / 2.24 | 1.11 (1.09–1.19) | 1.07 / 2.1 / 2.8 | 0.8692× | 0.9055× |
| 3 · moving → moving | 1.08 (1.02–1.09) | 0.94 / 1.8 / 5.3 | 1.94 (1.86–1.98) | 1.87 / 2.91 / 3.37 | 0.5027× | 0.5553× |
| 6 · rest → rest | 0.716 (0.7–0.729) | 0.67 / 0.97 / 1.09 | 1.18 (1.16–1.18) | 1.14 / 1.53 / 1.71 | 0.5877× | 0.6085× |
| 6 · moving → rest | 1.44 (1.43–1.49) | 1.34 / 2.04 / 2.87 | 2.55 (2.52–2.58) | 2.45 / 3.88 / 4.84 | 0.5469× | 0.5656× |
| 6 · moving → moving | 1.5 (1.48–1.51) | 1.35 / 2.48 / 6.69 | 3.99 (3.97–4.03) | 3.85 / 5.45 / 6.68 | 0.3506× | 0.376× |
| 7 · rest → rest | 0.825 (0.816–0.838) | 0.78 / 1.11 / 1.2 | 1.41 (1.4–1.42) | 1.39 / 1.84 / 2 | 0.5612× | 0.584× |
| 7 · moving → rest | 1.56 (1.55–1.57) | 1.48 / 2.21 / 2.92 | 3.03 (2.99–3.1) | 2.93 / 4.56 / 5.81 | 0.5051× | 0.5144× |
| 7 · moving → moving | 1.62 (1.6–1.64) | 1.49 / 2.29 / 7.7 | 4.75 (4.73–4.99) | 4.63 / 6.3 / 7.36 | 0.3218× | 0.3404× |
| 16 · rest → rest | 1.89 (1.83–1.9) | 1.78 / 2.48 / 2.78 | 3.31 (3.25–3.55) | 3.19 / 3.85 / 4.17 | 0.558× | 0.5702× |
| 16 · moving → rest | 2.88 (2.88–2.9) | 2.68 / 3.88 / 4.89 | 7.59 (7.54–7.65) | 7.29 / 9.55 / 10.7 | 0.3678× | 0.3802× |
| 16 · moving → moving | 2.91 (2.89–3.55) | 2.71 / 4.09 / 15 | 11.1 (11.1–11.2) | 10.9 / 13.6 / 14.9 | 0.2486× | 0.2609× |

#### Without a jerk limit

| Call · joints | Library mean | Median / p99 / slowest | Ruckig mean | Median / p99 / slowest | Median ratio | Mean ratio |
|---|---:|---:|---:|---:|---:|---:|
| 1 · rest → rest | 0.0318 (0.0302–0.0319) | 0.02 / 0.04 / 0.04 | 0.0589 (0.0583–0.0622) | 0.05 / 0.05 / 0.13 | 0.4× | 0.5394× |
| 1 · moving → rest | 0.0489 (0.0481–0.05) | 0.04 / 0.1 / 0.16 | 0.0594 (0.0587–0.0835) | 0.05 / 0.06 / 0.08 | 0.8× | 0.8226× |
| 1 · moving → moving | 0.0494 (0.0483–0.0508) | 0.04 / 0.1 / 0.14 | 0.0665 (0.0655–0.0699) | 0.06 / 0.09 / 0.12 | 0.6667× | 0.742× |
| 2 · rest → rest | 0.224 (0.22–0.254) | 0.21 / 0.29 / 0.35 | 0.139 (0.138–0.14) | 0.14 / 0.15 / 0.16 | 1.5× | 1.614× |
| 2 · moving → rest | 0.236 (0.23–0.243) | 0.21 / 0.34 / 0.36 | 0.151 (0.148–0.155) | 0.15 / 0.17 / 0.18 | 1.4× | 1.557× |
| 2 · moving → moving | 0.24 (0.234–0.246) | 0.21 / 0.35 / 0.41 | 0.166 (0.162–0.187) | 0.16 / 0.2 / 0.25 | 1.312× | 1.444× |
| 3 · rest → rest | 0.291 (0.287–0.306) | 0.28 / 0.33 / 0.5 | 0.217 (0.211–0.25) | 0.21 / 0.23 / 0.24 | 1.333× | 1.341× |
| 3 · moving → rest | 0.315 (0.303–0.333) | 0.3 / 0.46 / 0.49 | 0.243 (0.228–0.257) | 0.23 / 0.27 / 0.31 | 1.304× | 1.296× |
| 3 · moving → moving | 0.311 (0.302–0.329) | 0.29 / 0.49 / 0.55 | 0.279 (0.272–0.288) | 0.26 / 0.31 / 0.36 | 1.115× | 1.115× |
| 6 · rest → rest | 0.531 (0.505–0.551) | 0.49 / 0.56 / 1.05 | 0.466 (0.443–0.485) | 0.44 / 0.46 / 0.5 | 1.114× | 1.139× |
| 6 · moving → rest | 0.546 (0.51–0.58) | 0.51 / 0.92 / 1.03 | 0.511 (0.496–0.543) | 0.49 / 0.55 / 0.6 | 1.041× | 1.067× |
| 6 · moving → moving | 0.559 (0.535–0.589) | 0.51 / 0.96 / 1.1 | 0.619 (0.597–0.624) | 0.57 / 0.7 / 0.77 | 0.8947× | 0.9031× |
| 7 · rest → rest | 0.608 (0.558–0.629) | 0.55 / 0.59 / 1.13 | 0.542 (0.529–0.555) | 0.53 / 0.55 / 0.56 | 1.038× | 1.122× |
| 7 · moving → rest | 0.626 (0.608–0.657) | 0.58 / 1.08 / 1.27 | 0.624 (0.606–0.644) | 0.58 / 0.65 / 0.69 | 1× | 1.004× |
| 7 · moving → moving | 0.604 (0.594–0.641) | 0.58 / 1.08 / 1.23 | 0.689 (0.679–0.701) | 0.66 / 0.79 / 0.86 | 0.8788× | 0.8761× |
| 16 · rest → rest | 1.19 (1.18–1.2) | 1.16 / 1.22 / 2.65 | 1.25 (1.25–1.27) | 1.22 / 1.26 / 1.3 | 0.9508× | 0.9475× |
| 16 · moving → rest | 1.21 (1.19–1.22) | 1.17 / 2.13 / 2.37 | 1.43 (1.41–1.44) | 1.39 / 1.49 / 1.54 | 0.8417× | 0.8423× |
| 16 · moving → moving | 1.22 (1.21–1.23) | 1.17 / 2.2 / 2.43 | 1.65 (1.64–1.69) | 1.59 / 1.92 / 2.14 | 0.7358× | 0.7366× |

#### Limits per direction

Each negative speed and acceleration limit has a magnitude drawn independently from one to three times the positive one.
The [interface](../include/motion.h) requires a finite jerk limit for these requests.

| Call · joints | Library mean | Median / p99 / slowest | Ruckig mean | Median / p99 / slowest | Median ratio | Mean ratio |
|---|---:|---:|---:|---:|---:|---:|
| 1 · rest → rest | 0.844 (0.835–0.858) | 0.79 / 1.4 / 1.75 | 0.138 (0.137–0.142) | 0.08 / 0.24 / 0.27 | 9.875× | 6.098× |
| 1 · moving → rest | 1.03 (1.02–1.05) | 0.94 / 1.75 / 4.16 | 0.152 (0.151–0.157) | 0.09 / 0.37 / 0.48 | 10.44× | 6.779× |
| 1 · moving → moving | 1.06 (1.05–1.08) | 0.98 / 1.78 / 3.93 | 0.374 (0.373–0.38) | 0.35 / 0.49 / 0.72 | 2.8× | 2.827× |
| 2 · rest → rest | 1.72 (1.67–1.76) | 1.58 / 1.89 / 2.05 | 0.515 (0.492–0.531) | 0.45 / 0.89 / 0.96 | 3.511× | 3.333× |
| 2 · moving → rest | 1.81 (1.74–1.89) | 1.65 / 2.33 / 2.9 | 0.768 (0.744–0.785) | 0.71 / 1.45 / 2.02 | 2.324× | 2.353× |
| 2 · moving → moving | 2.41 (2.33–2.46) | 2.24 / 3.25 / 4.89 | 1.26 (1.22–1.27) | 1.17 / 1.92 / 2.46 | 1.915× | 1.918× |
| 3 · rest → rest | 2.31 (2.18–2.33) | 2.14 / 2.61 / 2.87 | 0.846 (0.822–0.87) | 0.78 / 1.37 / 1.58 | 2.744× | 2.73× |
| 3 · moving → rest | 2.48 (2.43–2.59) | 2.27 / 3.13 / 4.91 | 1.4 (1.36–1.46) | 1.31 / 2.24 / 2.76 | 1.733× | 1.775× |
| 3 · moving → moving | 3.11 (3.08–3.16) | 2.93 / 4.3 / 6.03 | 2.04 (2.01–2.1) | 1.95 / 2.92 / 3.58 | 1.503× | 1.524× |
| 6 · rest → rest | 3.75 (3.71–3.91) | 3.59 / 4.4 / 4.72 | 1.79 (1.78–1.82) | 1.73 / 2.53 / 2.81 | 2.075× | 2.096× |
| 6 · moving → rest | 3.92 (3.88–3.94) | 3.74 / 4.88 / 6 | 2.95 (2.91–2.99) | 2.88 / 4.21 / 5 | 1.299× | 1.33× |
| 6 · moving → moving | 4.97 (4.94–4.99) | 4.72 / 6.57 / 8.01 | 4.36 (4.36–4.41) | 4.24 / 5.73 / 6.66 | 1.113× | 1.138× |
| 7 · rest → rest | 4.28 (4.26–4.32) | 4.12 / 5.02 / 5.71 | 2.18 (2.16–2.19) | 2.12 / 2.97 / 3.37 | 1.943× | 1.962× |
| 7 · moving → rest | 4.46 (4.45–4.61) | 4.29 / 5.44 / 7.2 | 3.61 (3.56–3.64) | 3.49 / 4.99 / 5.51 | 1.229× | 1.235× |
| 7 · moving → moving | 5.63 (5.6–5.69) | 5.37 / 7.29 / 8.46 | 5.32 (5.26–5.49) | 5.12 / 6.71 / 7.69 | 1.049× | 1.058× |
| 16 · rest → rest | 8.29 (8.29–8.32) | 8.1 / 9.24 / 10.3 | 4.79 (4.78–4.82) | 4.68 / 6.09 / 6.67 | 1.731× | 1.732× |
| 16 · moving → rest | 9 (8.96–9.16) | 8.54 / 10.6 / 12.8 | 8.93 (8.8–9.03) | 8.5 / 10.6 / 11.8 | 1.005× | 1.008× |
| 16 · moving → moving | 10.8 (10.8–10.8) | 10.4 / 13.2 / 15.7 | 12.2 (12.2–12.4) | 12 / 14.2 / 15.3 | 0.8651× | 0.8821× |

#### Other plans

`motion_plan_axes` uses the same rest cases with a jerk limit. For a way back, every joint starts 1–50% above its positive
speed limit. The time includes the move to the target.

| Call · joints | Library mean | Median / p99 / slowest | Ruckig mean | Median / p99 / slowest | Median ratio | Mean ratio |
|---|---:|---:|---:|---:|---:|---:|
| Axes · 2 | 0.217 (0.204–0.221) | 0.2 / 0.26 / 0.29 | 0.344 (0.337–0.346) | 0.33 / 0.59 / 0.65 | 0.6061× | 0.6292× |
| Axes · 3 | 0.313 (0.304–0.332) | 0.29 / 0.41 / 0.46 | 0.549 (0.531–0.577) | 0.53 / 0.85 / 0.94 | 0.5472× | 0.57× |
| Axes · 6 | 0.639 (0.633–0.654) | 0.61 / 0.9 / 1.04 | 1.18 (1.16–1.18) | 1.14 / 1.53 / 1.71 | 0.5351× | 0.5438× |
| Axes · 7 | 0.754 (0.733–0.766) | 0.72 / 1.04 / 1.14 | 1.41 (1.4–1.42) | 1.39 / 1.84 / 2 | 0.518× | 0.5339× |
| Axes · 16 | 1.74 (1.71–1.75) | 1.64 / 2.33 / 2.7 | 3.31 (3.25–3.55) | 3.19 / 3.85 / 4.17 | 0.5141× | 0.5254× |
| Way back · jerk · 1 | 0.642 (0.626–0.65) | 0.61 / 0.7 / 1.92 | 0.141 (0.136–0.156) | 0.09 / 0.39 / 0.43 | 6.778× | 4.564× |
| Way back · jerk · 7 | 4.64 (4.44–4.79) | 4.32 / 5.16 / 6.24 | 2.63 (2.52–2.89) | 2.48 / 3.83 / 4.34 | 1.742× | 1.767× |
| Way back · nojerk · 1 | 0.168 (0.162–0.177) | 0.16 / 0.22 / 0.23 | 0.0655 (0.0654–0.0657) | 0.06 / 0.07 / 0.08 | 2.667× | 2.563× |
| Way back · nojerk · 7 | 3.12 (3.09–3.17) | 2.93 / 3.23 / 3.37 | 0.629 (0.614–0.642) | 0.6 / 0.66 / 0.68 | 4.883× | 4.96× |

### The control loop

A plan from rest, then 20 updates at 5 ms followed by a new target for every joint, five times per move.
There are 1,500 moves for one joint, 300 for each other size. Each controller receives its own output on the next cycle.
The calls include passing back the state. Waiting joints can follow different paths. In a separate check from the same
state, 29,898 of 30,000 new durations agreed to `1e-9` relative. The data list the other 102 pairs under `differing`.
No update failed or changed its expected role.

**With a jerk limit**

| Call · joints | Library mean | Median / p99 / slowest | Ruckig mean | Median / p99 / slowest | Median ratio | Mean ratio |
|---|---:|---:|---:|---:|---:|---:|
| Follow · 1 | 0.122 (0.122–0.122) | 0.11 / 0.14 / 5.41 | 0.0451 (0.0449–0.0455) | 0.04 / 0.05 / 0.08 | 2.75× | 2.703× |
| Follow · 2 | 0.266 (0.263–0.274) | 0.2 / 0.87 / 8.54 | 0.0513 (0.0501–0.0549) | 0.05 / 0.06 / 0.08 | 4× | 5.184× |
| Follow · 3 | 0.269 (0.267–0.275) | 0.22 / 0.84 / 12.4 | 0.0598 (0.0571–0.0612) | 0.06 / 0.08 / 0.11 | 3.667× | 4.502× |
| Follow · 6 | 0.46 (0.456–0.468) | 0.38 / 1.36 / 13.6 | 0.0811 (0.0805–0.0847) | 0.08 / 0.11 / 0.15 | 4.75× | 5.67× |
| Follow · 7 | 0.46 (0.457–0.467) | 0.39 / 1.13 / 14.1 | 0.0881 (0.0877–0.091) | 0.08 / 0.12 / 0.15 | 4.875× | 5.217× |
| Follow · 16 | 0.898 (0.895–0.905) | 0.8 / 1.83 / 14.2 | 0.144 (0.143–0.156) | 0.14 / 0.19 / 0.23 | 5.714× | 6.224× |
| Replan · 1 | 0.613 (0.61–0.622) | 0.51 / 1.29 / 3.34 | 0.19 (0.189–0.201) | 0.13 / 0.52 / 0.81 | 3.923× | 3.223× |
| Replan · 2 | 1.42 (1.35–1.46) | 1.18 / 2.27 / 4.77 | 0.791 (0.761–0.799) | 0.73 / 1.63 / 2.09 | 1.616× | 1.79× |
| Replan · 3 | 1.61 (1.57–1.73) | 1.42 / 2.4 / 5.61 | 1.34 (1.27–1.36) | 1.25 / 2.36 / 2.89 | 1.136× | 1.203× |
| Replan · 6 | 2.53 (2.5–2.61) | 2.26 / 3.52 / 5.53 | 2.83 (2.8–2.88) | 2.72 / 4.38 / 5.31 | 0.8309× | 0.8942× |
| Replan · 7 | 2.77 (2.72–2.82) | 2.49 / 3.63 / 5.28 | 3.42 (3.38–3.56) | 3.33 / 4.83 / 5.81 | 0.7477× | 0.808× |
| Replan · 16 | 5.26 (5.24–5.3) | 4.85 / 6.39 / 14 | 7.96 (7.8–8.3) | 7.79 / 10.3 / 11.9 | 0.6226× | 0.6613× |

**Without a jerk limit**

| Call · joints | Library mean | Median / p99 / slowest | Ruckig mean | Median / p99 / slowest | Median ratio | Mean ratio |
|---|---:|---:|---:|---:|---:|---:|
| Follow · 1 | 0.0562 (0.0559–0.0576) | 0.05 / 0.08 / 4.2 | 0.0445 (0.0444–0.0474) | 0.04 / 0.04 / 0.08 | 1.25× | 1.262× |
| Follow · 2 | 0.149 (0.148–0.151) | 0.12 / 0.14 / 6.29 | 0.0522 (0.0492–0.0534) | 0.05 / 0.05 / 0.08 | 2.4× | 2.856× |
| Follow · 3 | 0.162 (0.161–0.164) | 0.13 / 0.15 / 6.98 | 0.0551 (0.0546–0.0556) | 0.05 / 0.06 / 0.081 | 2.6× | 2.944× |
| Follow · 6 | 0.278 (0.276–0.282) | 0.23 / 0.48 / 9.26 | 0.0758 (0.0745–0.0813) | 0.07 / 0.1 / 0.12 | 3.286× | 3.661× |
| Follow · 7 | 0.307 (0.306–0.311) | 0.25 / 3.19 / 15.4 | 0.0857 (0.0838–0.0862) | 0.08 / 0.1 / 0.13 | 3.125× | 3.579× |
| Follow · 16 | 0.587 (0.586–0.59) | 0.5 / 3.48 / 15.4 | 0.137 (0.137–0.139) | 0.13 / 0.17 / 0.23 | 3.846× | 4.28× |
| Replan · 1 | 0.211 (0.21–0.217) | 0.2 / 0.27 / 0.52 | 0.104 (0.104–0.113) | 0.1 / 0.11 / 0.15 | 2× | 2.026× |
| Replan · 2 | 0.655 (0.628–0.665) | 0.63 / 0.87 / 0.99 | 0.213 (0.207–0.215) | 0.21 / 0.23 / 0.25 | 3× | 3.078× |
| Replan · 3 | 0.808 (0.796–0.818) | 0.76 / 1.11 / 1.42 | 0.304 (0.301–0.311) | 0.3 / 0.34 / 0.38 | 2.533× | 2.662× |
| Replan · 6 | 1.33 (1.3–1.37) | 1.25 / 1.8 / 1.95 | 0.613 (0.607–0.619) | 0.6 / 0.67 / 0.73 | 2.083× | 2.169× |
| Replan · 7 | 1.56 (1.53–1.57) | 1.41 / 2.12 / 2.64 | 0.74 (0.716–0.758) | 0.701 / 0.78 / 0.84 | 2.011× | 2.107× |
| Replan · 16 | 3.02 (3–3.14) | 2.88 / 4.08 / 4.55 | 1.61 (1.6–1.63) | 1.59 / 1.7 / 1.8 | 1.811× | 1.869× |

#### First cycle and the following hundred

Each row uses 300 moves. In the large groups three out of every four joints arrive together and every fourth
joint is independent. A change of cycle halves the period just after the first update. The way back uses the same
range of starting speeds as above. Short decimal limits are 1.5, 5 and 10. Throughout the tables, `jerk` means
a finite jerk limit and `nojerk` means none.

**First cycle**

| Call · joints | Library mean | Median / p99 / slowest | Ruckig mean | Median / p99 / slowest | Median ratio | Mean ratio |
|---|---:|---:|---:|---:|---:|---:|
| Cycle changed · jerk · 1 | 0.303 (0.295–0.313) | 0.28 / 0.29 / 0.29 | 0.181 (0.179–0.217) | 0.13 / 0.38 / 0.51 | 2.154× | 1.672× |
| Way back · jerk · 1 | 1.08 (1.05–1.18) | 0.94 / 1.64 / 3.52 | 0.226 (0.214–0.235) | 0.15 / 0.55 / 0.76 | 6.267× | 4.782× |
| Cycle changed · jerk · 7 | 1.76 (1.72–1.83) | 1.63 / 2.03 / 2.28 | 1.6 (1.56–1.64) | 1.55 / 1.95 / 1.99 | 1.052× | 1.101× |
| Way back · jerk · 7 | 6.39 (6.27–6.43) | 5.61 / 8.24 / 8.44 | 3.02 (2.97–3.09) | 2.9 / 4.35 / 4.66 | 1.934× | 2.111× |
| Short decimals · jerk · 7 | 1.94 (1.88–2.08) | 1.7 / 1.75 / 1.75 | 1.86 (1.77–1.93) | 1.72 / 2.02 / 2.27 | 0.9884× | 1.044× |
| Large group · jerk · 32 | 7.39 (7.31–8.22) | 6.99 / 8.28 / 8.88 | 6.72 (6.6–7.08) | 6.55 / 7.39 / 7.77 | 1.067× | 1.099× |
| Large group · jerk · 43 | 10.9 (10.7–11.1) | 10.2 / 11.8 / 12 | 9.43 (9.2–9.47) | 9.13 / 10 / 10.8 | 1.115× | 1.154× |
| Large group · jerk · 128 | 43.2 (42.8–43.6) | 42.8 / 46.2 / 46.8 | 27.9 (27.6–28.3) | 27.2 / 28.9 / 31.3 | 1.569× | 1.548× |
| Cycle changed · nojerk · 1 | 0.222 (0.191–0.27) | 0.18 / 0.19 / 0.2 | 0.114 (0.112–0.115) | 0.1 / 0.11 / 0.12 | 1.8× | 1.955× |
| Way back · nojerk · 1 | 0.462 (0.446–0.489) | 0.41 / 0.47 / 0.48 | 0.114 (0.11–0.12) | 0.11 / 0.12 / 0.12 | 3.727× | 4.034× |
| Cycle changed · nojerk · 7 | 1.43 (1.4–1.52) | 1.33 / 1.35 / 2.26 | 0.66 (0.647–0.699) | 0.64 / 0.66 / 0.7 | 2.078× | 2.167× |
| Way back · nojerk · 7 | 3.99 (3.94–4.03) | 3.71 / 3.98 / 4.02 | 0.741 (0.722–0.832) | 0.71 / 0.77 / 0.82 | 5.225× | 5.377× |
| Short decimals · nojerk · 7 | 1.38 (1.38–1.42) | 1.31 / 1.32 / 1.35 | 0.647 (0.637–0.679) | 0.63 / 0.66 / 0.7 | 2.079× | 2.139× |
| Large group · nojerk · 32 | 8.46 (8.36–8.53) | 7.81 / 7.93 / 8.48 | 3.02 (2.95–3.06) | 2.94 / 3.08 / 3.1 | 2.656× | 2.803× |
| Large group · nojerk · 43 | 11.9 (11.7–11.9) | 10.9 / 11 / 11.1 | 4.26 (4.2–4.28) | 4.17 / 4.25 / 4.29 | 2.624× | 2.786× |
| Large group · nojerk · 128 | 46.2 (45.6–47) | 47 / 46.9 / 47.2 | 12.8 (12.5–12.8) | 12.5 / 12.7 / 12.7 | 3.768× | 3.622× |

**Following cycles**

| Call · joints | Library mean | Median / p99 / slowest | Ruckig mean | Median / p99 / slowest | Median ratio | Mean ratio |
|---|---:|---:|---:|---:|---:|---:|
| Cycle changed · jerk · 1 | 0.126 (0.125–0.127) | 0.12 / 0.15 / 0.26 | 0.0457 (0.0451–0.0462) | 0.04 / 0.05 / 0.07 | 3× | 2.748× |
| Way back · jerk · 1 | 0.127 (0.126–0.128) | 0.12 / 0.15 / 0.25 | 0.045 (0.0448–0.0479) | 0.04 / 0.05 / 0.07 | 3× | 2.824× |
| Cycle changed · jerk · 7 | 0.351 (0.349–0.354) | 0.34 / 0.39 / 0.89 | 0.0851 (0.0839–0.0883) | 0.08 / 0.11 / 0.13 | 4.25× | 4.126× |
| Way back · jerk · 7 | 0.862 (0.861–0.865) | 0.85 / 0.98 / 1.8 | 0.081 (0.0803–0.0813) | 0.07 / 0.12 / 0.15 | 12.14× | 10.64× |
| Short decimals · jerk · 7 | 0.347 (0.345–0.348) | 0.33 / 0.37 / 1.13 | 0.09 (0.0888–0.0903) | 0.08 / 0.11 / 0.13 | 4.125× | 3.86× |
| Large group · jerk · 32 | 1.38 (1.37–1.41) | 1.34 / 1.57 / 2.01 | 0.265 (0.262–0.271) | 0.25 / 0.36 / 0.43 | 5.36× | 5.187× |
| Large group · jerk · 43 | 1.89 (1.88–1.91) | 1.84 / 2.1 / 14.4 | 0.389 (0.385–0.393) | 0.37 / 0.51 / 0.59 | 4.973× | 4.856× |
| Large group · jerk · 128 | 5.64 (5.6–5.65) | 5.5 / 5.88 / 14.2 | 1.08 (1.07–1.08) | 1.01 / 1.37 / 1.57 | 5.446× | 5.243× |
| Cycle changed · nojerk · 1 | 0.0593 (0.0575–0.0687) | 0.06 / 0.06 / 0.1 | 0.0462 (0.0444–0.0474) | 0.04 / 0.04 / 0.06 | 1.5× | 1.285× |
| Way back · nojerk · 1 | 0.0626 (0.0616–0.0643) | 0.06 / 0.09 / 0.13 | 0.0454 (0.0446–0.0463) | 0.04 / 0.05 / 0.06 | 1.5× | 1.381× |
| Cycle changed · nojerk · 7 | 0.26 (0.259–0.284) | 0.25 / 0.3 / 10.2 | 0.079 (0.0785–0.0797) | 0.08 / 0.1 / 0.12 | 3.125× | 3.288× |
| Way back · nojerk · 7 | 0.409 (0.407–0.41) | 0.41 / 0.44 / 10.4 | 0.0786 (0.078–0.0788) | 0.07 / 0.1 / 0.12 | 5.857× | 5.199× |
| Short decimals · nojerk · 7 | 0.244 (0.244–0.247) | 0.24 / 0.28 / 9.6 | 0.079 (0.0782–0.0795) | 0.08 / 0.1 / 0.12 | 3× | 3.092× |
| Large group · nojerk · 32 | 1.59 (1.59–1.6) | 1.56 / 1.72 / 11.6 | 0.243 (0.241–0.244) | 0.23 / 0.3 / 0.36 | 6.783× | 6.554× |
| Large group · nojerk · 43 | 2.15 (2.14–2.16) | 2.11 / 2.3 / 12.3 | 0.366 (0.361–0.367) | 0.35 / 0.43 / 0.5 | 6.029× | 5.871× |
| Large group · nojerk · 128 | 6.53 (6.49–6.54) | 6.37 / 6.81 / 16.8 | 1.01 (0.994–1.02) | 0.98 / 1.18 / 1.28 | 6.501× | 6.432× |

#### Samples

One random time per motion from a moving start. “Each” calls `motion_sample` for one joint or `motion_move_sample` for each.
“Batch” calls `motion_moves_sample` once. Ruckig uses one `at_time` in both tables. All times cover every joint.

| Call · joints | Library mean | Median / p99 / slowest | Ruckig mean | Median / p99 / slowest | Median ratio | Mean ratio |
|---|---:|---:|---:|---:|---:|---:|
| Each · jerk · 1 | 0.173 (0.172–0.176) | 0.16 / 0.22 / 0.24 | 0.0191 (0.0183–0.0204) | 0.01 / 0.02 / 0.04 | 16× | 9.06× |
| Each · jerk · 2 | 0.22 (0.213–0.234) | 0.21 / 0.411 / 1.19 | 0.0172 (0.015–0.0185) | 0.02 / 0.03 / 0.04 | 10.5× | 12.79× |
| Batch · jerk · 2 | 0.142 (0.141–0.147) | 0.13 / 0.34 / 1.05 | 0.0163 (0.0153–0.0193) | 0.02 / 0.03 / 0.03 | 6.5× | 8.743× |
| Each · jerk · 3 | 0.335 (0.324–0.338) | 0.31 / 0.52 / 6.32 | 0.0244 (0.0224–0.0266) | 0.02 / 0.03 / 0.05 | 15.5× | 13.69× |
| Batch · jerk · 3 | 0.159 (0.154–0.163) | 0.15 / 0.35 / 5.13 | 0.0205 (0.0187–0.0216) | 0.02 / 0.03 / 0.05 | 7.5× | 7.735× |
| Each · jerk · 6 | 0.648 (0.642–0.672) | 0.62 / 0.88 / 8.61 | 0.039 (0.0365–0.0444) | 0.03 / 0.06 / 0.07 | 20.67× | 16.61× |
| Batch · jerk · 6 | 0.29 (0.279–0.296) | 0.25 / 0.51 / 6.13 | 0.0418 (0.0404–0.046) | 0.03 / 0.05 / 0.06 | 8.333× | 6.925× |
| Each · jerk · 7 | 0.748 (0.743–0.774) | 0.72 / 0.99 / 7.65 | 0.0485 (0.0457–0.0545) | 0.03 / 0.06 / 0.09 | 24× | 15.45× |
| Batch · jerk · 7 | 0.29 (0.27–0.297) | 0.26 / 0.53 / 7.06 | 0.0561 (0.0511–0.0777) | 0.04 / 0.06 / 0.08 | 6.5× | 5.172× |
| Each · jerk · 16 | 1.75 (1.74–1.76) | 1.65 / 2.44 / 8.18 | 0.0863 (0.083–0.108) | 0.07 / 0.12 / 0.14 | 23.57× | 20.31× |
| Batch · jerk · 16 | 0.596 (0.591–0.622) | 0.51 / 1.2 / 6.63 | 0.0861 (0.08–0.0957) | 0.07 / 0.11 / 0.16 | 7.286× | 6.923× |
| Each · nojerk · 1 | 0.0819 (0.0792–0.085) | 0.08 / 0.09 / 0.1 | 0.0115 (0.0111–0.0126) | 0.01 / 0.01 / 0.02 | 8× | 7.139× |
| Each · nojerk · 2 | 0.0862 (0.0849–0.101) | 0.08 / 0.09 / 0.1 | 0.0165 (0.0161–0.0167) | 0.01 / 0.02 / 0.02 | 8× | 5.217× |
| Batch · nojerk · 2 | 0.0722 (0.0716–0.0821) | 0.07 / 0.08 / 0.08 | 0.0147 (0.0143–0.0168) | 0.01 / 0.02 / 0.03 | 7× | 4.916× |
| Each · nojerk · 3 | 0.132 (0.129–0.137) | 0.12 / 0.13 / 0.16 | 0.0259 (0.0249–0.0272) | 0.02 / 0.03 / 0.03 | 6× | 5.108× |
| Batch · nojerk · 3 | 0.0789 (0.0784–0.0864) | 0.07 / 0.08 / 0.08 | 0.0266 (0.026–0.0276) | 0.02 / 0.03 / 0.03 | 3.5× | 2.969× |
| Each · nojerk · 6 | 0.252 (0.251–0.261) | 0.25 / 0.28 / 0.3 | 0.0342 (0.0338–0.0419) | 0.03 / 0.05 / 0.06 | 8.333× | 7.372× |
| Batch · nojerk · 6 | 0.134 (0.132–0.154) | 0.13 / 0.14 / 0.15 | 0.0335 (0.0331–0.0409) | 0.03 / 0.05 / 0.06 | 4.333× | 4.002× |
| Each · nojerk · 7 | 0.311 (0.307–0.326) | 0.28 / 0.31 / 8.87 | 0.05 (0.0485–0.0533) | 0.03 / 0.05 / 0.07 | 9.333× | 6.216× |
| Batch · nojerk · 7 | 0.151 (0.145–0.195) | 0.13 / 0.14 / 4.49 | 0.0499 (0.0475–0.0529) | 0.03 / 0.05 / 0.06 | 4.333× | 3.03× |
| Each · nojerk · 16 | 0.67 (0.652–0.701) | 0.64 / 0.7 / 0.78 | 0.108 (0.0839–0.116) | 0.07 / 0.11 / 0.13 | 9.143× | 6.216× |
| Batch · nojerk · 16 | 0.262 (0.257–0.274) | 0.25 / 0.27 / 0.44 | 0.0817 (0.0796–0.0855) | 0.07 / 0.11 / 0.13 | 3.571× | 3.207× |

<details>
<summary>Seven joints by start, sample window and digits of the limits</summary>

“Own” gives each joint an independent motion. “Outside” includes the way back. The window is either
the first 5 ms, capped at the end of the move, or the whole motion. The seven calls in “each” include all seven states.

**jerk · random digits**

| Call · joints | Library mean | Median / p99 / slowest | Ruckig mean | Median / p99 / slowest | Median ratio | Mean ratio |
|---|---:|---:|---:|---:|---:|---:|
| Rest · first · each | 0.584 (0.579–0.596) | 0.57 / 0.59 / 0.78 | 0.0366 (0.0357–0.0498) | 0.03 / 0.04 / 0.06 | 19× | 15.96× |
| Rest · first · batch | 0.206 (0.201–0.216) | 0.19 / 0.2 / 0.22 | 0.0446 (0.0436–0.0518) | 0.04 / 0.05 / 0.07 | 4.75× | 4.632× |
| Rest · whole · each | 0.517 (0.51–0.547) | 0.49 / 0.58 / 1.15 | 0.0422 (0.042–0.0439) | 0.03 / 0.06 / 0.07 | 16.33× | 12.26× |
| Rest · whole · batch | 0.189 (0.185–0.2) | 0.17 / 0.2 / 0.65 | 0.0402 (0.0386–0.0528) | 0.03 / 0.06 / 0.09 | 5.667× | 4.696× |
| Moving · first · each | 0.796 (0.786–0.815) | 0.77 / 0.91 / 1.3 | 0.0365 (0.0353–0.0489) | 0.03 / 0.04 / 0.06 | 25.67× | 21.84× |
| Moving · first · batch | 0.291 (0.282–0.307) | 0.27 / 0.46 / 0.64 | 0.0406 (0.0379–0.0428) | 0.03 / 0.04 / 0.05 | 9× | 7.172× |
| Moving · whole · each | 0.748 (0.743–0.774) | 0.72 / 0.99 / 7.65 | 0.0485 (0.0457–0.0545) | 0.03 / 0.06 / 0.09 | 24× | 15.45× |
| Moving · whole · batch | 0.29 (0.27–0.297) | 0.26 / 0.53 / 7.06 | 0.0561 (0.0511–0.0777) | 0.04 / 0.06 / 0.08 | 6.5× | 5.172× |
| Own · first · each | 0.587 (0.577–0.607) | 0.57 / 0.67 / 0.77 | 0.0368 (0.0364–0.04) | 0.03 / 0.04 / 0.06 | 19× | 15.95× |
| Own · first · batch | 0.202 (0.2–0.207) | 0.19 / 0.28 / 0.41 | 0.0376 (0.0372–0.0427) | 0.03 / 0.04 / 0.05 | 6.333× | 5.367× |
| Own · whole · each | 0.794 (0.788–0.802) | 0.82 / 1 / 1.12 | 0.0622 (0.0608–0.0671) | 0.06 / 0.09 / 0.1 | 13.67× | 12.77× |
| Own · whole · batch | 0.623 (0.615–0.642) | 0.69 / 0.98 / 1.1 | 0.0596 (0.0591–0.0685) | 0.06 / 0.09 / 0.1 | 11.5× | 10.45× |
| Outside · first · each | 0.873 (0.867–0.881) | 0.85 / 0.88 / 0.94 | 0.0197 (0.0186–0.021) | 0.01 / 0.02 / 0.03 | 85× | 44.25× |
| Outside · first · batch | 0.865 (0.859–0.874) | 0.83 / 0.86 / 1.16 | 0.0195 (0.0182–0.0207) | 0.01 / 0.02 / 0.03 | 83× | 44.4× |
| Outside · whole · each | 1.07 (1.05–1.14) | 1.01 / 1.36 / 7.28 | 0.0499 (0.0458–0.059) | 0.04 / 0.07 / 0.08 | 25.25× | 21.33× |
| Outside · whole · batch | 1.05 (1.04–1.07) | 0.99 / 1.32 / 8.04 | 0.0499 (0.0473–0.0545) | 0.04 / 0.07 / 0.09 | 24.75× | 21.12× |

**jerk · short decimals**

| Call · joints | Library mean | Median / p99 / slowest | Ruckig mean | Median / p99 / slowest | Median ratio | Mean ratio |
|---|---:|---:|---:|---:|---:|---:|
| Rest · first · each | 0.603 (0.595–0.616) | 0.58 / 0.59 / 0.64 | 0.0318 (0.0309–0.039) | 0.03 / 0.03 / 0.03 | 19.33× | 18.96× |
| Rest · first · batch | 0.206 (0.205–0.222) | 0.2 / 0.2 / 0.23 | 0.034 (0.0326–0.0393) | 0.03 / 0.03 / 0.03 | 6.667× | 6.067× |
| Rest · whole · each | 0.597 (0.584–0.613) | 0.5 / 0.92 / 1.08 | 0.0489 (0.0467–0.0496) | 0.03 / 0.06 / 0.07 | 16.67× | 12.2× |
| Rest · whole · batch | 0.254 (0.25–0.272) | 0.18 / 0.6 / 0.73 | 0.0499 (0.0484–0.0699) | 0.04 / 0.06 / 0.07 | 4.5× | 5.092× |
| Moving · first · each | 0.803 (0.782–0.824) | 0.79 / 0.82 / 1.7 | 0.0341 (0.0334–0.0416) | 0.03 / 0.04 / 0.06 | 26.33× | 23.53× |
| Moving · first · batch | 0.291 (0.285–0.299) | 0.27 / 0.28 / 0.91 | 0.0367 (0.0357–0.0479) | 0.03 / 0.03 / 0.04 | 9× | 7.932× |
| Moving · whole · each | 0.939 (0.918–0.948) | 0.76 / 1.44 / 4.43 | 0.0434 (0.0417–0.05) | 0.04 / 0.07 / 0.07 | 19× | 21.65× |
| Moving · whole · batch | 0.441 (0.433–0.464) | 0.28 / 0.96 / 3.46 | 0.0532 (0.0509–0.0563) | 0.04 / 0.06 / 0.08 | 7× | 8.296× |
| Own · first · each | 0.602 (0.596–0.628) | 0.57 / 0.67 / 1.21 | 0.0366 (0.0362–0.039) | 0.03 / 0.04 / 0.04 | 19× | 16.46× |
| Own · first · batch | 0.211 (0.205–0.219) | 0.19 / 0.29 / 0.44 | 0.0437 (0.0421–0.0449) | 0.03 / 0.04 / 0.05 | 6.333× | 4.822× |
| Own · whole · each | 1.25 (1.24–1.27) | 1.19 / 2.12 / 2.87 | 0.0621 (0.0619–0.0799) | 0.06 / 0.08 / 0.1 | 19.83× | 20.07× |
| Own · whole · batch | 1.08 (1.07–1.11) | 1.08 / 1.82 / 2.4 | 0.0807 (0.074–0.0934) | 0.06 / 0.08 / 0.1 | 18× | 13.39× |
| Outside · first · each | 0.879 (0.878–0.884) | 0.86 / 1.02 / 1.49 | 0.0288 (0.0278–0.0293) | 0.03 / 0.03 / 0.04 | 28.67× | 30.5× |
| Outside · first · batch | 0.86 (0.853–0.863) | 0.84 / 1 / 1.43 | 0.0191 (0.0188–0.0193) | 0.01 / 0.01 / 0.02 | 84× | 45.02× |
| Outside · whole · each | 1.19 (1.18–1.2) | 1.03 / 1.84 / 8.16 | 0.0512 (0.0486–0.0534) | 0.04 / 0.07 / 0.09 | 25.75× | 23.21× |
| Outside · whole · batch | 1.2 (1.19–1.24) | 1 / 1.9 / 12.9 | 0.062 (0.0563–0.0676) | 0.04 / 0.07 / 0.09 | 25× | 19.38× |

**nojerk · random digits**

| Call · joints | Library mean | Median / p99 / slowest | Ruckig mean | Median / p99 / slowest | Median ratio | Mean ratio |
|---|---:|---:|---:|---:|---:|---:|
| Rest · first · each | 0.326 (0.322–0.334) | 0.31 / 0.31 / 0.33 | 0.0454 (0.0442–0.0568) | 0.04 / 0.06 / 0.07 | 7.75× | 7.175× |
| Rest · first · batch | 0.154 (0.148–0.183) | 0.14 / 0.14 / 0.16 | 0.0401 (0.0389–0.0461) | 0.03 / 0.04 / 0.04 | 4.667× | 3.842× |
| Rest · whole · each | 0.294 (0.287–0.318) | 0.28 / 0.31 / 0.32 | 0.044 (0.0416–0.0508) | 0.03 / 0.05 / 0.05 | 9.333× | 6.689× |
| Rest · whole · batch | 0.143 (0.139–0.144) | 0.13 / 0.14 / 0.15 | 0.0439 (0.0437–0.0577) | 0.03 / 0.05 / 0.06 | 4.333× | 3.261× |
| Moving · first · each | 0.326 (0.319–0.334) | 0.32 / 0.32 / 0.34 | 0.0342 (0.0333–0.0396) | 0.03 / 0.04 / 0.06 | 10.67× | 9.517× |
| Moving · first · batch | 0.151 (0.15–0.157) | 0.14 / 0.14 / 0.17 | 0.0398 (0.0373–0.043) | 0.03 / 0.03 / 0.04 | 4.667× | 3.811× |
| Moving · whole · each | 0.311 (0.307–0.326) | 0.28 / 0.31 / 8.87 | 0.05 (0.0485–0.0533) | 0.03 / 0.05 / 0.07 | 9.333× | 6.216× |
| Moving · whole · batch | 0.151 (0.145–0.195) | 0.13 / 0.14 / 4.49 | 0.0499 (0.0475–0.0529) | 0.03 / 0.05 / 0.06 | 4.333× | 3.03× |
| Own · first · each | 0.236 (0.234–0.24) | 0.23 / 0.25 / 0.27 | 0.0332 (0.033–0.0451) | 0.03 / 0.04 / 0.07 | 7.667× | 7.103× |
| Own · first · batch | 0.19 (0.19–0.207) | 0.19 / 0.21 / 0.23 | 0.0328 (0.0326–0.0339) | 0.03 / 0.04 / 0.06 | 6.333× | 5.786× |
| Own · whole · each | 0.273 (0.268–0.289) | 0.26 / 0.35 / 0.38 | 0.0537 (0.0521–0.0556) | 0.05 / 0.07 / 0.09 | 5.2× | 5.085× |
| Own · whole · batch | 0.216 (0.211–0.23) | 0.21 / 0.27 / 0.31 | 0.0535 (0.0522–0.0656) | 0.05 / 0.07 / 0.09 | 4.2× | 4.041× |
| Outside · first · each | 0.444 (0.436–0.446) | 0.43 / 0.45 / 0.47 | 0.0201 (0.0199–0.0214) | 0.01 / 0.02 / 0.03 | 43× | 22.11× |
| Outside · first · batch | 0.418 (0.418–0.425) | 0.41 / 0.43 / 0.46 | 0.02 (0.0194–0.0212) | 0.01 / 0.02 / 0.03 | 41× | 20.89× |
| Outside · whole · each | 0.534 (0.528–0.537) | 0.53 / 0.55 / 0.64 | 0.053 (0.052–0.0556) | 0.04 / 0.06 / 0.08 | 13.25× | 10.07× |
| Outside · whole · batch | 0.503 (0.496–0.513) | 0.49 / 0.51 / 0.71 | 0.0529 (0.0508–0.059) | 0.04 / 0.06 / 0.07 | 12.25× | 9.511× |

**nojerk · short decimals**

| Call · joints | Library mean | Median / p99 / slowest | Ruckig mean | Median / p99 / slowest | Median ratio | Mean ratio |
|---|---:|---:|---:|---:|---:|---:|
| Rest · first · each | 0.312 (0.308–0.326) | 0.3 / 0.301 / 0.32 | 0.0427 (0.039–0.0443) | 0.03 / 0.04 / 0.05 | 10× | 7.311× |
| Rest · first · batch | 0.146 (0.142–0.163) | 0.13 / 0.15 / 0.16 | 0.0399 (0.0337–0.0428) | 0.03 / 0.04 / 0.05 | 4.333× | 3.649× |
| Rest · whole · each | 0.375 (0.365–0.392) | 0.28 / 1.63 / 1.96 | 0.0437 (0.0406–0.0749) | 0.03 / 0.05 / 0.07 | 9.333× | 8.591× |
| Rest · whole · batch | 0.234 (0.226–0.244) | 0.13 / 1.5 / 1.76 | 0.0447 (0.0434–0.0539) | 0.03 / 0.05 / 0.06 | 4.333× | 5.229× |
| Moving · first · each | 0.345 (0.34–0.354) | 0.32 / 0.81 / 1.42 | 0.0341 (0.0334–0.0343) | 0.03 / 0.04 / 0.05 | 10.67× | 10.11× |
| Moving · first · batch | 0.174 (0.172–0.177) | 0.14 / 0.62 / 1.19 | 0.0393 (0.0385–0.0445) | 0.03 / 0.03 / 0.04 | 4.667× | 4.425× |
| Moving · whole · each | 0.398 (0.396–0.408) | 0.28 / 1.64 / 1.88 | 0.0421 (0.0359–0.0463) | 0.03 / 0.05 / 0.06 | 9.333× | 9.465× |
| Moving · whole · batch | 0.239 (0.231–0.254) | 0.14 / 1.51 / 1.76 | 0.0378 (0.037–0.0384) | 0.03 / 0.05 / 0.07 | 4.667× | 6.305× |
| Own · first · each | 0.248 (0.243–0.257) | 0.23 / 0.35 / 0.5 | 0.0331 (0.0327–0.0368) | 0.03 / 0.04 / 0.05 | 7.667× | 7.478× |
| Own · first · batch | 0.192 (0.192–0.217) | 0.18 / 0.27 / 0.39 | 0.0394 (0.0387–0.0446) | 0.03 / 0.04 / 0.05 | 6× | 4.884× |
| Own · whole · each | 0.333 (0.329–0.342) | 0.32 / 0.51 / 0.56 | 0.0515 (0.0509–0.0541) | 0.05 / 0.07 / 0.08 | 6.4× | 6.466× |
| Own · whole · batch | 0.295 (0.283–0.302) | 0.26 / 0.45 / 0.49 | 0.0532 (0.0508–0.0655) | 0.05 / 0.06 / 0.07 | 5.2× | 5.541× |
| Outside · first · each | 0.444 (0.44–0.456) | 0.43 / 0.45 / 0.57 | 0.0208 (0.0192–0.0261) | 0.01 / 0.02 / 0.03 | 43× | 21.42× |
| Outside · first · batch | 0.434 (0.428–0.458) | 0.43 / 0.44 / 0.62 | 0.0183 (0.0169–0.0187) | 0.01 / 0.02 / 0.03 | 43× | 23.69× |
| Outside · whole · each | 0.622 (0.61–0.639) | 0.53 / 1.49 / 2.23 | 0.051 (0.0508–0.0524) | 0.04 / 0.06 / 0.07 | 13.25× | 12.18× |
| Outside · whole · batch | 0.58 (0.569–0.602) | 0.49 / 1.45 / 2.16 | 0.0494 (0.0448–0.0525) | 0.04 / 0.06 / 0.08 | 12.25× | 11.75× |

</details>

#### Stops and questions

20,000 moving starts per row. A stop uses `motion_stop` and a velocity request for zero speed and acceleration.
The position question asks for the first visit to the midpoint between the two positions, the speed question for half
the initial speed. Both start looking at time zero. Extrema ask for the position range. The public interface used here
has no matching speed question. These timings count successful calls, including a search with no hit.

| Call · joints | Library mean | Median / p99 / slowest | Ruckig mean | Median / p99 / slowest | Median ratio | Mean ratio |
|---|---:|---:|---:|---:|---:|---:|
| Stop · jerk | 0.144 (0.142–0.146) | 0.11 / 0.7 / 0.95 | 0.0633 (0.0619–0.0645) | 0.05 / 0.06 / 0.07 | 2.2× | 2.275× |
| Extrema · jerk | 24 (23.9–24.5) | 23.6 / 26.1 / 30.5 | 0.0337 (0.0293–0.0384) | 0.03 / 0.05 / 0.07 | 788× | 712.1× |
| Position · jerk | 11.9 (11.8–12.3) | 10.7 / 16.5 / 18.7 | 0.0783 (0.0766–0.0812) | 0.06 / 0.15 / 0.2 | 177.8× | 152.5× |
| Speed · jerk | 12.1 (11.7–12.2) | 11 / 16.4 / 17.3 | — | — | — | — |
| Stop · nojerk | 0.197 (0.196–0.202) | 0.19 / 0.2 / 0.24 | 0.0284 (0.0277–0.029) | 0.02 / 0.02 / 0.03 | 9.5× | 6.93× |
| Extrema · nojerk | 20.4 (20.3–21.1) | 20.1 / 21.3 / 22.2 | 0.00647 (0.00507–0.00733) | 0 / 0 / 0.02 | — | 3154× |
| Position · nojerk | 9.43 (9.35–9.71) | 8.29 / 14.1 / 15.4 | 0.022 (0.0194–0.0238) | 0.01 / 0.03 / 0.04 | 829× | 428.1× |
| Speed · nojerk | 8.93 (8.91–9.18) | 8.59 / 9.56 / 9.85 | — | — | — | — |

#### Hard cases

[The allocator cases](determinism-and-running-time.md#the-allocator-counted), library only. Each call counts at the
minimum of five passes. The table gives the range over three runs. “Words” uses supplied trajectories.

| Call | Calls | Median | p99 | Slowest |
|---|---:|---:|---:|---:|
| after | 71,480 | 0.12 | 0.2–0.22 | 3.7–3.87 |
| duration | 1,259 | 0.1–0.11 | 1–1.22 | 1.66–1.91 |
| follow | 200,598 | 0.13–0.14 | 2–2.01 | 4.22–6.12 |
| move | 201,960 | 0.07 | 3.96–4.01 | 12.2–14.5 |
| move_words | 5,405 | 1.63–1.65 | 4.63–4.74 | 12.9–13.1 |
| sample | 75,540 | 0.15 | 1.74–1.78 | 6.3–6.33 |
| sample_words | 2,000 | 0.02 | 0.02–0.03 | 0.07–0.15 |

The protective stop itself, `motion_controller_stop`, in three additional runs of the same cases
(1,906 calls per pass), took 0.28–0.29 µs at the median, 1.33–1.35 µs at p99 and 2.92–3.16 µs at the slowest input.

### By kind of motion

[Library cases](../tests/checks/check_library.py), [range cases](../tests/random/range_test.py) and
[four inputs from earlier searches](data/general-solver-native.json), one joint. Only plans with answers enter this table.
Each call is repeated 20 times. The numbers are the median and range of seven round means, and the slowest plan
with each input at its minimum round mean.

| Motion | Cases | Plan | Slowest plan | Sample |
|---|---:|---:|---:|---:|
| Generated | 3019 | 0.316 (0.316–0.32) | 1.92 | 0.156 (0.156–0.159) |
| Edges | 13914 | 0.558 (0.557–0.573) | 27.3 | 0.329 (0.327–0.332) |
| Whole range | 1643 | 0.52 (0.517–0.521) | 9.97 | 0.273 (0.273–0.274) |
| Velocity without jerk limit | 150 | 0.0216 (0.0208–0.0216) | 0.285 | 0.0617 (0.0613–0.0621) |
| Velocity with jerk limit | 150 | 0.0413 (0.0411–0.0451) | 0.766 | 0.133 (0.132–0.135) |
| Position, any state | 137 | 0.386 (0.382–0.392) | 2.07 | 0.151 (0.151–0.152) |
| Moving with jerk limit | 150 | 0.171 (0.169–0.173) | 0.233 | 0.15 (0.149–0.151) |
| Rest to rest | 150 | 0.0286 (0.0284–0.0314) | 0.092 | 0.109 (0.109–0.11) |
| Moving without jerk limit | 150 | 0.0547 (0.0543–0.0568) | 0.088 | 0.0691 (0.0688–0.0701) |
| Start away from zero | 150 | 0.0778 (0.0775–0.081) | 0.734 | 0.109 (0.109–0.112) |
| slow input 1 | 1 | 0.0555 (0.054–0.0665) | 0.054 | 0.148 (0.148–0.149) |
| slow input 2 | 1 | 0.182 (0.178–0.187) | 0.178 | 0.155 (0.154–0.155) |
| slow input 3 | 1 | 0.133 (0.13–0.167) | 0.13 | 1.79 (1.79–2) |
| slow input 4 | 1 | 0.133 (0.132–0.134) | 0.132 | 1.35 (1.34–1.49) |
| Velocity, any state | 150 | 0.0665 (0.0662–0.0732) | 0.0975 | 0.134 (0.133–0.135) |

The Python wrapper, 20,000 calls per round on one move from rest to rest, took 3.17 (3.14–3.18) µs for a plan and 1.14 (1.14–1.15) µs for a sample.

## Requests with a known motion

[The check](../tests/checks/check_fast.py) draws a motion and replays it and the answer in fractions.
A detour exceeds the known time by more than `2⁻³⁸` of that time plus `2⁻⁴⁰` s. Restarts for which the
generator could not establish a remaining motion do not count as refusals. The [counts and inputs](data/planner-checks.json)
use blocks of 25, seed 331, with the same block names as the check. Jumps, starts and ends at the acceleration limit and round phases use one joint with a jerk limit.
The other draws use one, two, three and seven joints, except that waits use two and seven. Each wait population includes
minimum times, whole cycles and both, with jerk limits, without them and with a random choice per joint.

| Population | Draws | Known | Refused | Detours | Wrong |
|---|---:|---:|---:|---:|---:|
| After waits | 6,750 | 6,750 | 0 | 0 | 0 |
| At a tie | 22,000 | 22,000 | 0 | 0 | 0 |
| At the acceleration limit | 10,000 | 10,000 | 0 | 0 | 0 |
| At the speed limit | 22,000 | 22,000 | 1 | 0 | 0 |
| Ending at the acceleration limit | 10,000 | 10,000 | 0 | 0 | 0 |
| In round phases | 10,000 | 10,000 | 0 | 0 | 0 |
| Next to a jump | 10,000 | 10,000 | 0 | 0 | 0 |
| One joint waits | 6,750 | 6,750 | 35 | 0 | 0 |
| Restarted | 22,000 | 17,084 | 0 | 0 | 0 |
| Restarted far away | 11,000 | 8,005 | 0 | 0 | 0 |
| Tiny move | 22,000 | 22,000 | 0 | 0 | 0 |
| Waits at rest | 6,750 | 6,750 | 0 | 0 | 0 |

Of the 151,339 known requests, 36 had no answer. One was a pair at the speed limit with a jerk limit.
The other 35 had exactly one wait and a minimum duration without whole cycles. Without jerk limits there were
13 refusals for two joints and eight for seven. With limits chosen per joint there were eight and six.
The short check with seed 1 also failed on this population, with 12 refusals. The check allows none.

Replaying the same requests after the [corrections to the search](progress.md) gave 151,339 right answers.
All 151,303 previous answers arrived within the time tolerance of their earlier durations. The short check passed.

### Seven joints in the check

Times in µs include the foreign call to the planner with inputs already prepared. One warm-up, then each answered
request at its minimum of five calls. The load averages and the location of each slowest group are in the data above.

| Population | Jerk limit | Answers | Median | p99 | Slowest | Slowest observed |
|---|---:|---:|---:|---:|---:|---:|
| After waits | no | 750 | 1.59 | 1.9 | 2.56 | 51.5 |
| After waits | mixed draw | 750 | 2.54 | 4.33 | 4.97 | 41.6 |
| After waits | yes | 750 | 3.45 | 5.76 | 6.24 | 59.8 |
| At a tie | no | 2000 | 0.65 | 0.89 | 1.15 | 25.8 |
| At a tie | yes | 2000 | 4.35 | 5.43 | 5.79 | 36.1 |
| At the speed limit | no | 2000 | 0.66 | 0.78 | 1.17 | 28.3 |
| At the speed limit | yes | 2000 | 4.23 | 5.3 | 5.69 | 55.8 |
| One joint waits | no | 742 | 1.51 | 1.79 | 1.87 | 40.5 |
| One joint waits | mixed draw | 744 | 2.23 | 4.01 | 4.19 | 67.6 |
| One joint waits | yes | 750 | 3.2 | 5.64 | 6.07 | 36.4 |
| Restarted | no | 671 | 0.64 | 0.75 | 0.82 | 43.6 |
| Restarted | yes | 1566 | 3.15 | 4.42 | 4.87 | 43.3 |
| Restarted far away | yes | 1540 | 3.2 | 4.39 | 5.01 | 32.1 |
| Tiny move | no | 2000 | 0.66 | 0.76 | 0.981 | 25.1 |
| Tiny move | yes | 2000 | 4 | 5.19 | 5.72 | 29.9 |
| Waits at rest | no | 750 | 0.84 | 0.88 | 1.26 | 11.9 |
| Waits at rest | mixed draw | 750 | 2.04 | 2.74 | 3.48 | 36.0 |
| Waits at rest | yes | 750 | 2.58 | 3.04 | 3.37 | 45.4 |

### One joint with unequal limits

[The three draws](../tests/checks/measure_sided.py) allow ratios up to 100,000 in speed and acceleration.
The first draws endpoint speeds and accelerations within the smaller magnitudes and alternates the three kinds of plan.
The second uses the whole interval and cycles through the five starts and ends of [the directional check](../tests/checks/check_fast_sided.py).
The third uses the first endpoint rule with positive speed limit `v` from 10⁻⁵ to 10³, acceleration
`max(10⁻⁶, v × 10^U)` for U uniform on [−2, 2], and jerk from 10 to `10^8.99`. Speed, jerk and the
two negative-direction multipliers from 1 to 100,000 are log uniform. Negative magnitudes are capped at
9.9 × 10⁸. Displacement is uniform from −3v to 3v. The refusal rate depends on the draw.

| Draw | Requests | Refused | Examined in order | Over 7000 s by a bound | Over 7000 s by the table | Misses |
|---|---:|---:|---:|---:|---:|---:|
| Smaller magnitudes | 60,000 | 3,916 (6.53%) | 3,916 | 3,442 | 474 | 0 |
| Whole interval | 60,000 | 17,405 (29.0%) | 2,000 | 647 | 1,353 | 0 |
| Varying scale | 600,000 | 2,925 (0.488%) | 2,925 | 0 | 1,549 | 1,376 |

An exact bound compares displacement and velocity change with the directional limits times 7000 s.
For the remainder the [exact table](../tests/checks/check_moving_directional.py) tests the cutoff and searches
earlier durations using the roots of the comparison polynomials. This includes openings before gaps.
Of 8,841 examined refusals, 7,465 returned status 8 and have no exact arrival at a binary64 duration
through 7000 s. All 1,376 status 9 refusals admit an exact motion at 7000 s. They comprise 273 rest to rest,
532 moving to rest and 571 moving to moving. [The record](data/planner-checks.json) gives the inputs.
In every miss the positive acceleration limit was below 0.000402 and the jerk limit above 3.69 million.
The 15,405 unexamined refusals in the second draw returned status 8.

Repeating the three draws after tightening the bound on earlier arrivals in `64ba2af9` recovered
all 1,376 misses. The other 1,549 refusals in the varying-scale draw remained. Every previous
answer across the 720,000 requests was identical.

## Where Ruckig differs from the spec

In a run of 2026-12-24 over the whole input range, on the inputs of [`range_test.py`](https://github.com/allwinlucious/verified-trajectories/blob/3027e4a3/tests/random/range_test.py), judged by the least time of the specs:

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
- **Shorter than `T*`.** 4,712 cases. In 4,711 of them, replayed exactly, Ruckig's profile keeps the limits and ends within `1e-8` of the
  target without reaching it exactly. At such inputs `T*` jumps: a target a rounding error away is much quicker to reach, or a change
  of `5e-324` needs a long swing while Ruckig returns `0 s`. For practical use Ruckig's answer is often the more useful
  one, so since 2026-12-24 the specs allow a short motion too: the direct motion, and since 2026-12-25 for position from any state also the
  other motions that get further than all that take a little longer, where `T*` jumps between their end and
  the target by at least a thousandth of the duration, and that end is only a rounding error of the move away
  ([reason](math.md#a-rounding-error-must-not-cost-a-detour)). At other inputs the answer is still the exact one.
  The counts here are from before that.

## Known differences that the checks accept

With limits that are infinite or 0 ([`check_unlimited.py`](https://github.com/allwinlucious/verified-trajectories/blob/3027e4a3/tests/checks/check_unlimited.py)), Ruckig's result can miss the target, be an
error or take longer where the library answers, and can give a motion where the library answers `LimitRange` or `Unbounded`, or
for `InvalidInput` where a state or settled speed is past a limit. None of its motions that reached the target took less time than
the library's by more than `1e-9`.

`tests/checks/check.py PROGRAM CASES RESULTS --oracle --strict` compares Ruckig with the least time of the problem itself, on
the generated cases. It fails on a difference that is neither in this list nor within its tolerance. For durations
that is 2 units of `2⁻⁵²` for velocity, and `2⁻¹⁰⁷⁴ s` more for times near the smallest binary64 numbers, 4 for the
two problems `scurve` and `velocity_state` (velocity with a jerk limit) and for position from rest to rest without
one, a relative `1e-10` for a given duration, and 1,000 units for the other rows. That is more than the differences
seen, so a run that passes does not show the agreement of the table: that column is the largest difference of this
run. The counts are from the x86-64 run of 2027-01-01. The table counts generated inputs, including those outside 7000 s.

| Problem | Cases | Largest difference otherwise | Known differences |
|---|---:|---|---:|
| Velocity | 81,079 | within 0.92 ulp | 6 empty profiles; 13,962 requests of a duration |
| Position, rest to rest | 20,063 | 3.50e-16 relative | 6 outside the range |
| Velocity, jerk limit | 20,063 | 3.42e-16 relative | 6 outside the range |
| Position, jerk limit, rest to rest | 20,090 | 7.14e-16 relative | 21 outside the range |
| Velocity, any state | 20,310 | 1.68e-15 relative | 3, and 6 by cancellation |
| Position, any state | 20,352 | 2.96e-14 relative | 555 |
| Position, any state, given duration | 1,513 | 1.23e-15 relative | 0 |
| Position, jerk limit, moving states | 20,046 | 9.40e-15 relative | 4 |
| Position, jerk limit, any state | 20,019 | 1.39e-15 relative | 1 |
| Synchronized axes | 10,000 | 9.86e-16 relative | 3 |

Most of them have one cause: `T*` [jumps](math.md#4-where-the-least-time-jumps) where the direct motion between the two
states ends. A target within a rounding error of that end is on one side for the exact comparison and on the other for a
tolerance.

- **Velocity.** Ruckig reads a requested duration as a minimum and returns a longer profile where the request is too
  short. For a change of one smallest number, `5e-324`, it returns a profile of no time, which does not move. A
  profile between equal velocities may have any acceleration, since it takes no time. 17,484 inputs that need more than
  7000 s are not compared.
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

The [group generator](https://github.com/allwinlucious/verified-trajectories/blob/9038cbaf/tests/checks/check_moving_axes_general.py)
at `9038cbaf`, 4,000 draws for each seed from 41 to 45. The 19,975 valid groups went to `motion.plan_joints` and the
[public harness](../tests/ruckig/harness.cpp) on 2027-01-01. The comparison uses the latest arrival in the group and the
generator's test of the final state. A duration refusal alone does not establish that the request requires more than 7000 s.

| Result | Groups |
|---|---:|
| Same duration to `1e-9` relative | 12,746 |
| Library duration shorter | 2,716 |
| Ruckig duration shorter and a final state outside the check's tolerance | 356 |
| Ruckig error, library plan | 2,564 |
| Ruckig error, library duration refusal | 1,138 |
| Library duration refusal, Ruckig above 7000 s | 451 |
| Library duration refusal, exact motion by 7000 s | 4 |

The four [missed requests](data/planner-checks.json) have equal limits in both directions. The exact table gives
arrival times of 590.714, 4.1334, 1,231.182 and 3,234.293 s, rounded here. Three have one joint and one has three.
After tightening the bound on earlier arrivals in `64ba2af9`, `motion.plan_joints` answered all four within the time tolerance.

### Minimum durations and whole cycles

The [duration generator](https://github.com/allwinlucious/verified-trajectories/blob/9038cbaf/tests/checks/check_durations.py)
at the same revision, 12,000 draws with seed 1. The 9,394 comparable inputs use the generator's position form on both sides.
A jerk limit may be infinite. A minimum of zero is omitted. The cycle setting uses the requested period on both sides.
The end test uses `1e-9` of the motion's scale. An error on either side takes precedence over the time and end tests.

| Result | Minimum | Cycles |
|---|---:|---:|
| Ruckig error, library duration refusal | 392 | 500 |
| Ruckig error, library plan | 546 | 565 |
| Library duration refusal, Ruckig above 7000 s | 57 | 41 |
| Library duration refusal, Ruckig reports 7000 s but the exact cycle product exceeds it | 0 | 20 |
| Ruckig duration off the cycle grid | 0 | 32 |
| Ruckig misses an end | 451 | 396 |
| Same duration to `1e-9` relative | 3,148 | 3,025 |
| Library duration shorter | 133 | 52 |
| Ruckig duration shorter, exact cycle product below the minimum | 0 | 36 |
| Total | 4,727 | 4,667 |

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

| Problem | Cases | What the tests found |
|---|---:|---|
| Velocity control, `with_duration` | 60,782 inputs, 47,537 in range | Ruckig met the requested time within the checker's tolerance on **33,575** inputs. On **13,962** it returned a longer profile because it treats the request as a minimum. |
| Braking, proved bound and optimal stop | 24,749 states that can stop, 4,749 of them slowing down already | Every Ruckig stop finished within `v_max/a_max + 2 a_max/j`. A numerical search for the least time allowed by the proved acceleration envelopes agreed with Ruckig on all 24,749 states, with a worst relative difference of **4.21 × 10⁻⁹**. |
| Synchronized axes, arbitrary states | 10,000 cases, 2–6 axes, drawn limits from 0.3 to 20 only | The common duration agrees with the reference `T_sync`: 0 unexpected differences and 3 known ones, [explained above](#known-differences-that-the-checks-accept). |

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

The exact directional sample and the groups use the test program built by [the build script](../tests/programs/build.sh).
Run `python3 tests/checks/measure_sided.py build/fast_any_shared` and
`python3 tests/checks/check_fast.py build/fast_any_shared short`. For the larger counts, pass the recorded
kind, jerk setting and joint count to `block` for each block index starting at zero, seed 331.
The seven-joint timings use the same draws, excluding unknown restarts and refusals, with argument arrays prepared before timing.
The hard cases run three times as described [with the allocator test](determinism-and-running-time.md#the-allocator-counted).
Host load readings and these separate checks supplement the paired run.

Timings need an x86-64 Linux host; under x86-64 emulation on a Mac the binaries are slowed and Ruckig need not be, so
such times do not compare the two. Rattle is built [as described here](reproduce.md#the-rattle-binaries). Nothing else may run meanwhile.

- **The library next to Ruckig:** it times the package that `release.py` left in `build/release`, with the commit that `release.py`
  recorded, and refuses one built from a tree with changes. It fetches Ruckig, stays on one core, and writes nothing if other work
  disturbs a run five times.

  ```sh
  git=$(git rev-parse --path-format=absolute --git-common-dir)  # a worktree has it outside the checkout
  docker compose run --rm -v "$git:$git" rattle python3 packaging/release.py
  docker compose run --rm rattle python3 tools/library_speed.py --json docs/data/library-speed.json
  docker compose run --rm py python tools/benchmark.py performance
  ```

- **A pull request next to `main`:** the job `slower` of [`rattle.yml`](../.github/workflows/rattle.yml) runs the library of the pull request
  and that of `main` on the same seeded moves, without Ruckig: plans, samples and control cycles of one and seven joints. It reads seven
  joints with a call for each and with one for all, in a group and each by itself; a `main` without the function for all makes a call for each.
  The cycles take 5 ms, and those that follow also 0.05 ms, for the first millisecond after a start from rest or in motion, there also for four joints and with the
  jerk limit 7. It fails if a kind
  of call needs over 2% more instructions, counted by valgrind, or over 25% more time with every round slower than all of `main`'s, unless
  the pull request has the label `slower-on-purpose`. A plan of one joint in motion, and a change of its speed also from rest, has a fixed limit too (`MOST` in the tool), which no label
  lifts: it fails if exact numbers run beside the planner in floating point. The same library gives the same count to the last instruction; its times differed by
  up to 3.4% in four runs on GitHub. If the calls of the tool do not build with the headers of `main`, nothing is compared, and the job fails
  too without that label. All moves are in the least time and with the same limits both ways, and in position control, but for the plan of a change of the speed of one joint: velocity control of
  groups and in cycles, minimum durations, lines, limits per direction, stops and the way back into the limits are not compared. By hand, for two folders that each have `libmotion.so` and its `include/`, with valgrind installed:
  `python3 tools/library_speed.py guard MAIN HERE`.

- **The hard cases of a control cycle:** [`tools/cycle_speed.cpp`](determinism-and-running-time.md#the-allocator-counted).

## What the numbers do not show

- **No worst case.** Nothing here bounds the time of a call. The slowest inputs known come from short random searches.
  A number of steps per call [can be proved](determinism-and-running-time.md); a time cannot, since Rattle has no contract
  about time, its threat model excludes timing, and memory and stack can still run out.
- **Not the whole input range.** Most tables are of ordinary generated cases.
- **One machine each.** Numbers from different machines do not compare.
