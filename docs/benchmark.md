# Speed: the verified binaries and Ruckig

Measured on 2026-12-24 with binaries built and proved on the measuring PC. Raw timings and binary SHA-256 digests are in
[`benchmark-native.json`](benchmark-native.json).

**The five binaries with closed-form solvers** spend 8–31 ns in the solver, less than Ruckig on the same cases. The
solver code of `position_jerk` is still the one timed here; `brake` and `velocity` were changed
[since](#the-stop-and-velocity-since). `position` takes two ends now and answers for `scurve`, which is gone, and
`position_jerk_general` answers for `position_jerk_state`, which is gone too.

**The four moving-state binaries have no current comparison with Ruckig.** They have become faster since, and only the
versions of that day were timed next to it. End to end, those took about as long as Ruckig for velocity and position from any
state (0.97× and 1.11×), and **11 and 7 times as long** for the two jerk-limited ones. Those four ratios include reading and
writing text, which [costs the two programs differently](#the-moving-state-binaries): they do not compare the solvers.

## What was measured, and where

- **Native x86-64**, not emulation: AMD Ryzen 7 9850X3D (8 cores, 16 threads), Linux 6.6 under WSL2, in Docker, otherwise idle.
  One machine, one day.
- **Ruckig:** [`oracle/ruckig/harness.cpp`](../oracle/ruckig/harness.cpp), Ruckig commit
  `4b30fdc917360740092b6a07baa263876d9ba15d`, `g++ -std=c++17 -O3 -DNDEBUG` (sha256
  `b096f9d1eb7d`).
- **Binaries:** built from `rattle/` as of commit `9805acc` with Rattle `3237c14`. The Bazel targets of the five
  closed-form binaries (the first five below) do not set `o3 = True`; those of the four moving-state binaries do.
  `velocity` `d3bdcb7f5005`, `position` `ff13aa0da262`, `scurve` `2eec065e968d`, `position_jerk` `6654eb1665ec`, `brake` `6782e7ef5944`, `velocity_state` `037c4b445f1c`, `position_state` `6955edaccf66`, `position_jerk_state` `1210e004a241`, `position_jerk_general` `8ed79665e933`.
- **Cases:** `tests/cases.py PROGRAM -n 20000`, seed 1; 5 alternating runs after a warm-up; medians with min–max.

The text programs of `velocity`, `position`, `position_jerk`, `brake` and `multi_axis` have changed since
(stricter reading of rows), as have the C interface and the Python wrapper of the library; none of these were timed again on this machine.
`brake` has a new, more accurate algorithm since and now sets `o3 = True`, and `velocity` skips an exact comparison
it rarely needs ([timings on other machines](#the-stop-and-velocity-since)); their rows here are the older ones too. The four moving-state binaries have become faster since, with the same output
([general solver](general-solver-speed.md#done-enclosures-first), [the others](general-solver-speed.md#done-the-shared-faster-numbers), on other machines); their rows here are the older ones. `fixed_duration_general` and `moving_axes_general` have not been timed natively.

These are the ordinary generated cases, not the whole input range. Nothing here bounds the worst-case time of a call.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/benchmark-dark.png">
  <img src="media/benchmark-light.png" alt="Three bar charts. Solver-only time and end-to-end time of five verified binaries are below Ruckig's. End-to-end time, text included, of two of the four moving-state binaries is near Ruckig's, of the other two many times above">
</picture>

## Solver only, the five closed-form binaries

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/speed-dark.png">
  <img src="media/speed-light.png" width="800" alt="Bar chart of the time per call of five closed-form solvers, proved binary against Ruckig, in nanoseconds: change of speed 7.5 against 29, move from rest to rest 11 against 58, change of speed with a jerk limit 18 against 63, move from rest to rest with a jerk limit 31 against 144, emergency stop 27 against 60">
</picture>

All cases are read first; only the solver calls are timed, 50 passes over the cases. Where either program
rejects a case, only the cases both solve are timed.

| Program | Cases | Binary [ns/call] | Ruckig [ns/call] | Binary / Ruckig |
|---|---:|---:|---:|---:|
| Velocity (acc-limited) | 49,633 | 7.5 (7.5–7.8) | 29.1 (29.0–29.3) | 0.26× |
| Position (acc-limited) | 20,057 | 10.9 (10.8–11.3) | 57.5 (55.8–59.8) | 0.19× |
| Velocity (jerk-limited) | 20,057 | 17.6 (17.5–17.7) | 63.5 (62.1–65.5) | 0.28× |
| Position (7-phase) | 20,069 | 30.8 (30.6–42.3) | 144.1 (143.9–145.7) | 0.21× |
| Braking (optimal stop) | 20,000 | 27.1 (27.0–27.1) | 59.8 (58.9–60.9) | 0.45× |

The two programs do unequal work. Each binary solves one fixed one-axis problem and returns a few numbers; Ruckig's
`calculate` is a general solver for arbitrary states and many axes and fills a `Trajectory<1>`.

The earlier builds, for the narrower input range, took 4.3, 8.5, 13.5, 31.0 and 25.5 ns on this machine
(in the order of the table). The checks of the wider range cost the difference. The velocity rows are also not the
same set of cases: the old corpus asks for durations up to `1e13 s`, which the current binary refuses.

### The stop and velocity, since

`brake` and `velocity` were changed after the table above. Old and new were timed in turn on three rented cloud machines,
solver only, 9 runs, median with min–max, in ns per call ([every run, with the SHA-256 of each program and case
file](stop-speed.json)). These figures are not comparable with the table, which is from a faster machine, and Ruckig was
not timed there. The machines are named by the model number that Linux reports.

| Inputs | Machine | Old | New | Old, built with `o3 = True` |
|---|---|---:|---:|---:|
| Stop, ordinary limits | Xeon 143 | 43.0 (42.9–43.1) | 41.3 (41.3–41.5) | 35.3 (35.2–35.4) |
| Stop, ordinary limits | Xeon 106 | 39.5 (39.4–39.5) | 42.3 (42.1–42.3) | 33.0 (32.9–33.1) |
| Stop, ordinary limits | EPYC 1 | 47.6 (47.4–47.8) | 44.6 (44.4–44.8) | 36.9 (36.8–37.1) |
| Stop, random, whole range | Xeon 143 | 15,026 (14,992–15,260) | 13,011 (12,974–13,416) | 12,985 (12,941–13,019) |
| Stop, random, whole range | Xeon 106 | 13,757 (13,743–13,982) | 12,059 (11,948–12,297) | 11,923 (11,874–12,034) |
| Stop, random, whole range | EPYC 1 | 9,067 (9,038–9,222) | 7,153 (7,092–7,246) | 6,828 (6,725–6,926) |
| Velocity, ordinary limits | Xeon 143 | 13.1 (13.1–13.2) | 12.1 (12.1–12.2) | — |
| Velocity, ordinary limits | Xeon 106 | 12.8 (12.8–12.9) | 11.9 (11.9–12.0) | — |
| Velocity, ordinary limits | EPYC 1 | 14.1 (14.0–14.2) | 13.1 (13.1–13.2) | — |
| Velocity, random, whole range | Xeon 143 | 13.8 (13.8–13.9) | 13.1 (13.0–13.2) | — |
| Velocity, random, whole range | Xeon 106 | 13.3 (13.2–13.3) | 12.8 (12.7–12.8) | — |
| Velocity, random, whole range | EPYC 1 | 14.6 (14.5–14.7) | 13.9 (13.8–13.9) | — |

**At ordinary limits the new stop is about as fast as the old one**, from 6% faster to 7% slower by machine; over the whole
range it takes 12 to 21% less time. It does more work per call, for the [smaller error](ruckig-comparison.md), and makes up
for it with `o3 = True`, which its target now sets: the old code built that way would be faster still, by 6 to 10 ns at
ordinary limits and by up to 5% over the whole range. There, the inputs whose acceptance needs exact arithmetic dominate the
average. Velocity takes about 7% less time at ordinary limits.

"New" is the proved program, and so is the old stop. The old velocity and the last column were compiled without the proof
step, which is only an approximation: such a build links Rattle's standard library at `-O3` whatever its own level, while a
proved program is compiled whole at its own. Without `o3`, the two builds of the old stop agree within 2% at ordinary limits,
but over the whole range the unproved one is 13 to 35% slower. For the new velocity they differ by up to 3%.

To repeat it, with the cases of `python tests/range_test.py corpus brake ci` (or `wide`) in a file (since `50a2f31` these
include states that slow down already; the table is from the inputs before that):

```sh
python3 tools/solver_timing.py --out times.json --cases ci=ci.txt:200 --cases wide=wide.txt:4 old=OLD_BRAKE new=NEW_BRAKE
```

**A stop during a stop.** Later that day `brake` got float tests for states that slow down already. Before and after, both
proved programs with `o3 = True`, solver only, 9 runs in turn on one rented x86-64 cloud machine, median with min–max per call
([every run](stop-during-stop-speed.json)):

| Inputs | Before | After |
|---|---:|---:|
| Stop, ordinary limits | 57.4 ns (55.9–61.5) | 58.2 ns (57.5–64.0) |
| In the first ramp of a stop | 44.2 ns (42.8–51.7) | 44.2 ns (43.5–47.6) |
| In its hold, at full deceleration | 63.6 µs (62.4–70.9) | 47.1 ns (46.2–53.2) |
| In its last ramp | 42.9 µs (42.4–44.2) | 59.2 ns (58.8–61.5) |

The inputs are `python tests/cases.py brake_during -n 6000`, 2,000 of each phase, and `corpus brake ci`.

## End to end, including text input and output

For the five closed-form binaries this mostly times parsing and printing, not the solvers.

| Program | Cases | Binary [µs/case] | Ruckig [µs/case] | Binary / Ruckig |
|---|---:|---:|---:|---:|
| Velocity (acc-limited) | 49,633 | 0.80 (0.80–0.83) | 2.42 (2.40–2.46) | 0.33× |
| Position (acc-limited) | 20,057 | 0.88 (0.88–0.91) | 2.34 (2.28–2.36) | 0.38× |
| Velocity (jerk-limited) | 20,057 | 0.89 (0.89–0.90) | 2.46 (2.44–2.46) | 0.36× |
| Position (7-phase) | 20,069 | 0.90 (0.89–0.91) | 2.40 (2.39–2.42) | 0.37× |
| Braking (optimal stop) | 20,000 | 1.25 (1.24–1.26) | 2.37 (2.36–2.42) | 0.52× |

## The moving-state binaries

**The times in this section are of older versions**, built from commit `9805acc`. The current ones were only timed on other
machines and without Ruckig ([general solver](general-solver-speed.md#done-enclosures-first),
[the other three](general-solver-speed.md#done-the-shared-faster-numbers)).

`velocity_state`, `position_state`, `position_jerk_state` and `position_jerk_general` search for each duration among
the binary64 numbers and decide every probe in exact arithmetic. They have no solver-only timer. Ruckig's harness has one
for their kinds of case, but it was not run on them. **Only end-to-end time is recorded, and the solvers alone are not
compared.**

That time includes reading and writing text, which the two programs do at different cost. On the five programs above,
where both times are recorded, end to end less solver only is 0.8–1.2 µs a case for the binaries and 2.3–2.4 µs for
Ruckig's harness. The text cost of the four below was not measured, and their rows have other columns. If it is about
the same:

- Most of Ruckig's 2.7–3.8 µs is text. Its solver is then the faster one in all four rows, by more than the ratios show:
  0.97× and 1.11× do not mean that the solvers are equally fast.
- The two jerk-limited binaries, at 35 and 25 µs, spend nearly all their time in the solver.

| Program | Cases | Binary [µs/case] | Ruckig [µs/case] | Binary / Ruckig | Solved, binary / Ruckig |
|---|---:|---:|---:|---:|---:|
| Velocity from any state | 20,310 | 2.91 (2.69–2.95) | 2.99 (2.92–3.01) | 0.97× | 20,310 / 20,310 |
| Position from any state | 20,352 | 2.93 (2.91–2.99) | 2.65 (2.62–2.67) | 1.11× | 20,352 / 20,333 |
| Position, jerk limit, moving states | 20,046 | 35.47 (34.41–38.21) | 3.18 (3.14–3.57) | 11.17× | 20,046 / 20,046 |
| Position, jerk limit, any states | 20,019 | 25.26 (23.43–26.13) | 3.81 (3.52–3.97) | 6.63× | 20,019 / 20,019 |

The first two took 112 and 150 µs in the run of 2026-12-23 on the same PC, before they were
[made faster](moving-states-speed.md#velocity-and-position-from-any-state).

Boundary inputs are slower than these medians. For `position_jerk_state`, over edge-heavy inputs under emulation, the
slowest call measured was about 15 ms ([notes](https://github.com/allwinlucious/verified-trajectories/blob/39a607e7/rattle/position_jerk_state/NOTES.md#running-time)).

## The library and several axes

**The times in this table are of an older version.** Since then `sample` has become 11 to 17 times faster
([next section](#the-librarys-sample-before-and-after)), and `plan` uses the [shared faster numbers](general-solver-speed.md#done-the-shared-faster-numbers)
and, for moves between any states, [enclosures first](general-solver-speed.md#done-enclosures-first). This PC has not timed the library since.

Same PC, 7 runs, median with min–max ([data](library-speed.json), [`tools/library_speed.py`](../tools/library_speed.py)), on the motions of
`tests/check_library.py` that have an answer. Calls from C++, no text. "Slowest" is the slowest case, not a bound.

| Motion | Cases | `motion_plan` [µs] | Slowest plan [µs] | `motion_sample` [µs] |
|---|---:|---:|---:|---:|
| velocity, no jerk limit | 150 | 0.0179 (0.0165–0.025) | 0.0309 | 18.3 (17.3–18.8) |
| velocity, jerk limit | 150 | 0.0184 (0.0182–0.0211) | 0.0406 | 36.1 (34.6–36.2) |
| velocity, jerk limit, any state | 150 | 1.63 (1.62–1.66) | 3.7 | 33.2 (32.9–34.1) |
| rest to rest | 150 | 0.249 (0.237–0.252) | 0.271 | 42.2 (41.8–44.8) |
| position, no jerk limit, moving | 150 | 2.67 (2.65–2.74) | 3.97 | 34.3 (34.2–34.3) |
| position, jerk limit, moving | 150 | 31 (29.3–31.9) | 70.2 | 66 (62.5–68.1) |
| position, jerk limit, any state | 132 | 35 (32.8–35.2) | 68 | 37 (36.4–39.1) |
| position, start away from 0 | 150 | 9.99 (9.44–10.1) | 63.7 | 45.2 (43.7–47.2) |

**A sample cost 18–66 µs** in that version, often more than the plan. From Python, on one rest-to-rest move, `plan` took 1.71 (1.62–1.76) µs
and `sample` 39.8 (38.6–41) µs.

`multi_axis`, solver only, one random move each:

| Axes | `together` [ms] | `straight` [ms] |
|---:|---:|---:|
| 7 | 1.20 | 0.79 |
| 30 | 5.84 | 3.63 |

`multi_axis` has become over a hundred times faster since: the [current times](../rattle/multi_axis/NOTES.md#running-time)
were taken on another machine.

### The library's sample, before and after

`sample` returns the exact state of the planned phases, rounded toward zero. It used to do everything in exact numbers of any length, and to find
each of the three rounded values by halving the range of all binary64 numbers, up to 63 exact comparisons each. In a profile that search was 84% of its instructions.
Now ([`near.rt`](../rattle/motion/src/near.rt)):

- It computes with [128-bit enclosures](../rattle/ramps/NOTES.md#enclosures), which need no heap memory. Where a comparison is not known, the exact
  numbers answer the whole call as before.
- It looks for each rounded value from a [floating-point guess](../rattle/motion/src/guess.rt). A comparison on either side of the right value settles it.
  Nothing is assumed about the guess: a poor one costs time.
- It skips phases of length 0.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/sample-speed-dark.png">
  <img src="media/sample-speed-light.png" width="800" alt="Time per sample for eight kinds of motion: 7.9 to 10.2 microseconds before, 0.47 to 0.89 now">
</picture>

Native x86-64 cloud machine (Modal, CPU not reported), 2026-12-24, both libraries in turn, 3 rounds of 7 runs each: median with min–max of the
mean time per call, on the motions of the table above ([data](sample-speed.json)).

| Motion | Cases | Before [µs] | Now [µs] | Before / now |
|---|---:|---:|---:|---:|
| velocity, no jerk limit | 150 | 7.93 (7.88–8.29) | **0.47** (0.47–0.48) | 16.8× |
| velocity, jerk limit | 150 | 9.81 (9.69–9.93) | **0.67** (0.67–0.67) | 14.7× |
| velocity, jerk limit, any state | 150 | 9.46 (9.37–9.61) | **0.68** (0.68–0.72) | 13.9× |
| rest to rest | 150 | 9.00 (8.88–9.11) | **0.71** (0.70–0.73) | 12.7× |
| position, no jerk limit, moving | 150 | 8.06 (8.02–8.15) | **0.55** (0.55–0.57) | 14.6× |
| position, jerk limit, moving | 150 | 10.21 (10.15–10.32) | **0.89** (0.89–0.91) | 11.4× |
| position, jerk limit, any state | 132 | 10.04 (9.87–57.26) | **0.80** (0.80–0.84) | 12.5× |
| position, start away from 0 | 150 | 9.32 (9.13–9.39) | **0.76** (0.76–0.79) | 12.2× |

"Before" is commit `64913fc`, which already had the shared faster numbers: they are not part of this gain, and the two machines cannot be compared.
`plan` takes as long as before, 0.04 to 10.3 µs by kind of motion. Another machine of the same cloud took 0.36–0.67 µs with the same library.

- **When the exact numbers are still needed.** Between the start and the end of the 1,182 motions, no sample of 138,294 took more than 3 µs. At and after the
  end, 184 of 7,092 did, and at the ends of phases 41 of 3,143, where a value can lie so close to a binary64 number that the enclosure
  cannot tell on which side. Those took up to 6.6 µs; before, the slowest took 21 µs. There is no counter in the library: more than 3 µs is
  taken as the sign that the exact numbers were needed.
- **No bound on the time of a call.** On words that `plan` never returned (any 64-bit words) the slowest call took 29 µs, 39 µs before.
- **Same output.** Bit for bit the same as before on 1.1 million samples: of planned motions, at the ends of their phases, at odd times and
  of made-up words.
- **Proof.** The contract of `sample` did not change, and both ways are proved to meet it. The lemmas are in
  [`Enclosed`](../rattle/motion/proofs/Enclosed.antt) and [`EnclosedGoals`](../rattle/motion/proofs/EnclosedGoals.antt).

## Refusals and startup

| Program | Cases | Binary solved / refused | Ruckig solved / refused | Both solve | Startup [ms], binary / Ruckig |
|---|---:|---:|---:|---:|---:|
| Velocity (acc-limited) | 81,079 | 49,633 / 31,446 | 67,906 / 13,173 | 49,633 | 0.29 / 0.68 |
| Position (acc-limited) | 20,063 | 20,057 / 6 | 20,063 / 0 | 20,057 | 0.27 / 0.61 |
| Velocity (jerk-limited) | 20,063 | 20,057 / 6 | 20,063 / 0 | 20,057 | 0.30 / 0.66 |
| Position (7-phase) | 20,090 | 20,069 / 21 | 20,090 / 0 | 20,069 | 0.28 / 0.65 |
| Braking (optimal stop) | 20,000 | 20,000 / 0 | 20,000 / 0 | 20,000 | 0.27 / 0.64 |

The binaries refuse durations above `7e3 s`, and `velocity` also refuses a `with_duration` request that no profile
meets; Ruckig returns a longer profile for those.

## Reproducing

On an x86-64 Linux host with Docker, [`jobs/bench_job.sh`](../jobs/bench_job.sh) builds the harness and, with Rattle
in `build/` ([how](reproduce.md#the-rattle-binaries)), the binaries, then writes `build/benchmark-native.json` and the
figure. The run above used it; by hand:

```sh
python tools/benchmark.py --native --ruckig ruckig-harness --bin-dir bins \
  -n 20000 --seed 1 --runs 5 --reps 50 --json benchmark-native.json --plot benchmark-light.png
```

On a Mac the binaries run under x86-64 emulation while Ruckig can run natively, so such timings do not compare the
two.
