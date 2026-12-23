# Speed: the verified binaries and Ruckig

Measured on 2026-12-23 with the binaries of the wider input range. Raw timings and binary SHA-256 digests are in
[`benchmark-native.json`](benchmark-native.json).

**The result goes both ways.** The five binaries with closed-form solvers spend 8–31 ns in the solver,
less than Ruckig on the same cases. The three moving-state binaries take **11 to 54 times as long as Ruckig**.

## What was measured, and where

- **Native x86-64**, not emulation: AMD Ryzen 7 9850X3D (8 cores, 16 threads), Linux 6.6 under WSL2, no container.
  One machine, one day.
- **Ruckig:** [`oracle/ruckig/harness.cpp`](../oracle/ruckig/harness.cpp), Ruckig commit
  `4b30fdc917360740092b6a07baa263876d9ba15d`, `g++ -std=c++17 -O3 -DNDEBUG -static` (sha256
  `05b06a8f2af7`).
- **Binaries:** built from `rattle/` with Rattle `3237c14` (the Bazel targets do not set `o3 = True`):
  `velocity` `52fce62b161d`, `position` `70c49cf6d176`, `scurve` `ab8e8af9a25e`, `position_jerk` `f384248a76f3`, `brake` `6782e7ef5944`, `velocity_state` `dfe645bf0828`, `position_state` `60f6512da19d`, `position_jerk_state` `e12f881b2be7`.
- **Cases:** `tests/cases.py PROGRAM -n 20000`, seed 1; 5 alternating runs after a warm-up; medians with min–max.

These are the ordinary generated cases, not the whole input range. Nothing here bounds the worst-case time of a call.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/benchmark-dark.png">
  <img src="media/benchmark-light.png" alt="Three bar charts. Solver-only time and end-to-end time of five verified binaries are below Ruckig's. End-to-end time of the three moving-state binaries is many times above Ruckig's">
</picture>

## Solver only, the five closed-form binaries

All cases are read first; only the solver calls are timed, 50 passes over the cases. Where either program
rejects a case, only the cases both solve are timed.

| Program | Cases | Binary [ns/call] | Ruckig [ns/call] | Binary / Ruckig |
|---|---:|---:|---:|---:|
| Velocity (acc-limited) | 49,633 | 7.6 (7.5–10.4) | 29.1 (28.3–30.9) | 0.26× |
| Position (acc-limited) | 20,057 | 10.8 (10.8–10.9) | 56.2 (55.3–59.1) | 0.19× |
| Velocity (jerk-limited) | 20,057 | 16.3 (16.3–16.4) | 57.9 (57.4–59.5) | 0.28× |
| Position (7-phase) | 20,069 | 31.0 (30.8–31.3) | 143.7 (142.6–145.5) | 0.22× |
| Braking (optimal stop) | 20,000 | 27.1 (27.1–28.2) | 58.7 (58.6–60.6) | 0.46× |

The two programs do unequal work. Each binary solves one fixed one-axis problem and returns a few numbers; Ruckig's
`calculate` is a general solver for arbitrary states and many axes and fills a `Trajectory<1>`.

The earlier builds, for the narrower input range, took 4.3, 8.5, 13.5, 31.0 and 25.5 ns on this machine
(in the order of the table). The checks of the wider range cost the difference. The velocity rows are also not the
same set of cases: the old corpus asks for durations up to `1e13 s`, which the current binary refuses.

## End to end, including text input and output

For the five closed-form binaries this mostly times parsing and printing, not the solvers.

| Program | Cases | Binary [µs/case] | Ruckig [µs/case] | Binary / Ruckig |
|---|---:|---:|---:|---:|
| Velocity (acc-limited) | 49,633 | 0.78 (0.78–0.79) | 2.43 (2.42–2.46) | 0.32× |
| Position (acc-limited) | 20,057 | 0.79 (0.79–0.81) | 2.17 (2.16–2.23) | 0.36× |
| Velocity (jerk-limited) | 20,057 | 0.82 (0.81–0.83) | 2.30 (2.29–2.36) | 0.36× |
| Position (7-phase) | 20,069 | 0.90 (0.89–0.90) | 2.48 (2.47–2.49) | 0.36× |
| Braking (optimal stop) | 20,000 | 1.22 (1.21–1.22) | 2.38 (2.38–2.45) | 0.51× |

## The moving-state binaries

`velocity_state`, `position_state` and `position_jerk_state` have no solver-only timer, so only this end-to-end time
is measured. Their solver dominates it. They search for each duration among the binary64 numbers and decide every
probe in exact arithmetic.

| Program | Cases | Binary [µs/case] | Ruckig [µs/case] | Binary / Ruckig | Solved, binary / Ruckig |
|---|---:|---:|---:|---:|---:|
| Velocity from any state | 20,310 | 112.22 (111.25–114.80) | 2.78 (2.77–2.87) | **40× slower** | 20,310 / 20,310 |
| Position from any state | 20,352 | 149.90 (139.68–154.90) | 2.75 (2.58–2.88) | **54× slower** | 20,352 / 20,333 |
| Position, jerk limit, moving states | 20,046 | 37.98 (35.05–38.27) | 3.41 (3.22–3.51) | **11× slower** | 20,046 / 20,046 |

`velocity_state` and `position_state` have been made faster since this run, with the same output. On a different x86-64
machine (a cloud one, under gVisor) they went from 228 and 259 µs a case to 7.6 and 6.8 µs, where the Ruckig harness
takes 8.0 and 6.7 µs ([data](state-speed.json)). The table and figure above still show the older binaries.

Boundary inputs are slower than these medians. For `position_jerk_state`, over edge-heavy inputs under emulation, the
slowest call measured was about 15 ms ([notes](../rattle/position_jerk_state/NOTES.md#running-time)).

## Refusals and startup

| Program | Cases | Binary solved / refused | Ruckig solved / refused | Both solve | Startup [ms], binary / Ruckig |
|---|---:|---:|---:|---:|---:|
| Velocity (acc-limited) | 81,079 | 49,633 / 31,446 | 67,906 / 13,173 | 49,633 | 0.27 / 0.33 |
| Position (acc-limited) | 20,063 | 20,057 / 6 | 20,063 / 0 | 20,057 | 0.26 / 0.32 |
| Velocity (jerk-limited) | 20,063 | 20,057 / 6 | 20,063 / 0 | 20,057 | 0.26 / 0.32 |
| Position (7-phase) | 20,090 | 20,069 / 21 | 20,090 / 0 | 20,069 | 0.27 / 0.31 |
| Braking (optimal stop) | 20,000 | 20,000 / 0 | 20,000 / 0 | 20,000 | 0.26 / 0.31 |

The binaries refuse durations above `7e3 s`, and `velocity` also refuses a `with_duration` request that no profile
meets; Ruckig returns a longer profile for those.

## Reproducing

On an x86-64 Linux host with Docker, [`jobs/bench_job.sh`](../jobs/bench_job.sh) builds the harness and, with Rattle
in `build/` ([how](reproduce.md#the-rattle-binaries)), the binaries, then writes `build/benchmark-native.json` and the
figure. The run above used the same [`tools/benchmark.py --native`](../tools/benchmark.py) on copies of the binaries
and of a static harness, without Docker on the measuring host:

```sh
python tools/benchmark.py --native --ruckig ruckig-harness --bin-dir bins \
  -n 20000 --seed 1 --runs 5 --reps 50 --json benchmark-native.json --plot benchmark-light.png
```

On a Mac the binaries run under x86-64 emulation while Ruckig can run natively, so such timings do not compare the
two.
