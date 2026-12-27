# Speed: how long a call takes

| Call | Time | Machine | Version timed |
|---|---|---|---|
| Closed-form solvers, the solver alone | 7.5–31 ns | Ryzen PC | 2026-12-24; [`brake` and `velocity` have changed since](#the-stop-and-velocity-since) |
| General jerk-limited solver, any states, printing included | 4.4–7.0 µs mean, by class of input | Modal | [enclosures first](#enclosures-first), before [the rule at a jump](#the-rule-at-a-jump-of-t) |
| The library's `plan` for one joint | 0.04–10.3 µs mean, by kind of motion | Modal | [current `sample`](#the-librarys-sample-before-and-after), before [the rule at a jump](#the-rule-at-a-jump-of-t) |
| The library's `sample` | 0.47–0.89 µs mean, by kind of motion | Modal | the same |

These are times on ordinary generated cases. None is a bound: [what the numbers do not show](#what-the-numbers-do-not-show).
The time of a control cycle is measured [with the step counts](determinism-and-running-time.md) and in
[the library's page](library.md).

## The machines

All are x86-64 and run without emulation, unless a section says otherwise.

| Name here | Machine |
|---|---|
| Ryzen PC | AMD Ryzen 7 9850X3D (8 cores, 16 threads), Linux 6.6 under WSL2, in Docker, otherwise idle for the run of 2026-12-24 |
| Modal | a Modal cloud machine, CPU not reported |
| Xeon Gold | Intel Xeon Gold 5218, 2.30 GHz, a shared cluster node; about half as fast as Modal |
| Rented | cloud machines, each named where its numbers are |

## The closed-form solvers and Ruckig

Measured on 2026-12-24 on the Ryzen PC, one machine on one day, with binaries built and proved there. Raw timings and
binary SHA-256 digests are in [`benchmark-native.json`](benchmark-native.json).

- **Ruckig:** [`oracle/ruckig/harness.cpp`](../oracle/ruckig/harness.cpp), Ruckig commit
  `4b30fdc917360740092b6a07baa263876d9ba15d`, `g++ -std=c++17 -O3 -DNDEBUG` (sha256
  `b096f9d1eb7d`).
- **Binaries:** built from `rattle/` as of commit `9805acc` with Rattle `3237c14`. The Bazel targets of the five
  closed-form binaries do not set `o3 = True`; those of the four moving-state binaries do.
  `velocity` `d3bdcb7f5005`, `position` `ff13aa0da262`, `scurve` `2eec065e968d`, `position_jerk` `6654eb1665ec`, `brake` `6782e7ef5944`, `velocity_state` `037c4b445f1c`, `position_state` `6955edaccf66`, `position_jerk_state` `1210e004a241`, `position_jerk_general` `8ed79665e933`.
- **Cases:** `tests/cases.py PROGRAM -n 20000`, seed 1; 5 alternating runs after a warm-up; medians with min–max.

Since then `position` takes two ends and answers for `scurve`, which is gone. The solver code of `position_jerk` is still
the one timed here. The text programs of `velocity`, `position`, `position_jerk`, `brake` and `multi_axis` have changed
(stricter reading of rows), as have the C interface and the Python wrapper of the library; none of these were timed again
on this machine.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/benchmark-dark.png">
  <img src="media/benchmark-light.png" alt="Three bar charts. Solver-only time and end-to-end time of five verified binaries are below Ruckig's. End-to-end time, text included, of two of the four moving-state binaries is near Ruckig's, of the other two many times above">
</picture>

### The solver alone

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

### End to end, with text input and output

For these five binaries this mostly times parsing and printing, not the solvers.

| Program | Cases | Binary [µs/case] | Ruckig [µs/case] | Binary / Ruckig |
|---|---:|---:|---:|---:|
| Velocity (acc-limited) | 49,633 | 0.80 (0.80–0.83) | 2.42 (2.40–2.46) | 0.33× |
| Position (acc-limited) | 20,057 | 0.88 (0.88–0.91) | 2.34 (2.28–2.36) | 0.38× |
| Velocity (jerk-limited) | 20,057 | 0.89 (0.89–0.90) | 2.46 (2.44–2.46) | 0.36× |
| Position (7-phase) | 20,069 | 0.90 (0.89–0.91) | 2.40 (2.39–2.42) | 0.37× |
| Braking (optimal stop) | 20,000 | 1.25 (1.24–1.26) | 2.37 (2.36–2.42) | 0.52× |

### Refusals and startup

| Program | Cases | Binary solved / refused | Ruckig solved / refused | Both solve | Startup [ms], binary / Ruckig |
|---|---:|---:|---:|---:|---:|
| Velocity (acc-limited) | 81,079 | 49,633 / 31,446 | 67,906 / 13,173 | 49,633 | 0.29 / 0.68 |
| Position (acc-limited) | 20,063 | 20,057 / 6 | 20,063 / 0 | 20,057 | 0.27 / 0.61 |
| Velocity (jerk-limited) | 20,063 | 20,057 / 6 | 20,063 / 0 | 20,057 | 0.30 / 0.66 |
| Position (7-phase) | 20,090 | 20,069 / 21 | 20,090 / 0 | 20,069 | 0.28 / 0.65 |
| Braking (optimal stop) | 20,000 | 20,000 / 0 | 20,000 / 0 | 20,000 | 0.27 / 0.64 |

The binaries refuse durations above `7e3 s`, and `velocity` also refuses a `with_duration` request that no profile
meets; Ruckig returns a longer profile for those.

## The stop and velocity, since

`brake` got a new, more accurate algorithm, and `velocity` now skips an exact comparison that it rarely needs. Both were
timed on three rented machines, named by the model number that Linux reports: solver only, 9 runs, median with min–max,
ns a call. Ruckig was not timed there, and these numbers do not compare with the Ryzen PC's, which is faster. Old and
new, every run and the SHA-256 of each program and case file: [`stop-speed.json`](stop-speed.json).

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

**A stop during a stop** was made faster later the same day, with float tests for states that slow down already. One
rented machine (AMD EPYC 7763), both proved programs with `o3 = True`, solver only, 9 runs in turn, median with min–max
per call ([every run](stop-during-stop-speed.json)):

| Inputs | Before | After |
|---|---:|---:|
| Stop, ordinary limits | 57.4 ns (55.9–61.5) | 58.2 ns (57.5–64.0) |
| In the first ramp of a stop | 44.2 ns (42.8–51.7) | 44.2 ns (43.5–47.6) |
| In its hold, at full deceleration | 63.6 µs (62.4–70.9) | 47.1 ns (46.2–53.2) |
| In its last ramp | 42.9 µs (42.4–44.2) | 59.2 ns (58.8–61.5) |

The inputs are `python tests/cases.py brake_during -n 6000`, 2,000 of each phase, and `corpus brake ci`.

## Moves from moving states

### The moving-state binaries

**There is no current comparison with Ruckig.** The times next to Ruckig are of older versions, built from commit
`9805acc` and timed on the Ryzen PC on 2026-12-24. The four searched for each duration among the binary64 numbers and
decided every probe in exact arithmetic. `position_state` is now a part of `velocity_state`, and `position_jerk_general`
[answers for `position_jerk_state`](../spec/position-jerk-state-1dof.md#who-answers-it).

| Program | Cases | Binary [µs/case] | Ruckig [µs/case] | Binary / Ruckig | Solved, binary / Ruckig |
|---|---:|---:|---:|---:|---:|
| Velocity from any state | 20,310 | 2.91 (2.69–2.95) | 2.99 (2.92–3.01) | 0.97× | 20,310 / 20,310 |
| Position from any state | 20,352 | 2.93 (2.91–2.99) | 2.65 (2.62–2.67) | 1.11× | 20,352 / 20,333 |
| Position, jerk limit, moving states | 20,046 | 35.47 (34.41–38.21) | 3.18 (3.14–3.57) | 11.17× | 20,046 / 20,046 |
| Position, jerk limit, any states | 20,019 | 25.26 (23.43–26.13) | 3.81 (3.52–3.97) | 6.63× | 20,019 / 20,019 |

These times include reading and writing text, which the two programs do at different cost, so **they do not compare the
solvers**. On the five programs above, end to end less solver only is 0.8–1.2 µs a case for the binaries and 2.3–2.4 µs
for Ruckig's harness. The text cost of these four was not measured. If it is about the same, most of Ruckig's 2.7–3.8 µs
is text, its solver is the faster one in all four rows, and the two jerk-limited binaries spend nearly all their time in
the solver. In the run of 2026-12-23 on the same PC the first two took 112 and 150 µs.

Later the same day, versions with better floating-point estimates but from before
[the rule at a jump](#the-rule-at-a-jump-of-t) were timed on the Ryzen PC, end to end. 20,047 cases of `tests/cases.py`
took 29 µs each for `position_jerk_state` and 20,020 cases of `position_jerk_general` 43 µs, against 7 and 8 µs for the
Ruckig harness; the slowest inputs found by search went from 32.6 to 1.7 ms and from 6.3 to 1.2 ms. With the shared
faster numbers and enclosures too, the same cases took 18 and 11 µs, and the slowest inputs found about 1.0 and 0.66 ms.
The Ruckig times of this run are more than twice those in the table; why is not recorded.

Edge inputs are far slower than these averages. For `position_jerk_state`, under emulation, the slowest call measured was
about 15 ms ([notes](https://github.com/allwinlucious/verified-trajectories/blob/39a607e7/rattle/position_jerk_state/NOTES.md#running-time)).

### The general jerk-limited solver

[`position_jerk_general`](../rattle/position_jerk_general/NOTES.md), mean µs a call of the compiled and proved binary,
printing included, 300 cases of each class (129 edge cases), measured on 2026-12-24
([data](general-solver-native.json)). This is before the rule at a jump.

| Cases | Modal: mean | Modal: median | Xeon Gold: mean | Xeon Gold: median |
|---|---:|---:|---:|---:|
| generated states | 7.0 | 7.5 | 15.4 | 10.9 |
| one constant-jerk interval ahead | 5.3 | 7.0 | 14.4 | 10.9 |
| gaps, speed saturation, small moves | 5.9 | 6.7 | 14.6 | 10.8 |
| near the changes of regime | 6.1 | 6.9 | 15.2 | 11.1 |
| the same over the whole range | 5.8 | 6.1 | 14.0 | 10.0 |
| least times of about 7000 s | 4.6 | 4.5 | 11.5 | 5.7 |
| the whole accepted range | 4.9 | 5.8 | 13.0 | 9.1 |
| ends of the range | 4.4 | 4.8 | 12.2 | 7.7 |
| edge cases (129) | 5.0 | 3.1 | 13.0 | 4.4 |

- The Xeon Gold columns are of the version just before the final one, whose input checks were still exact.
- Use the means. The median is of single rows, each repeated 40 times in one process, and is above the mean in seven of
  nine classes on Modal, likely because the cost of a process's first solved rows weighs more in it.
- **Slow inputs.** Four known from random searches take 15, 169, 595 and 632 µs on Modal. A one-minute random search
  there found nothing above 0.18 ms, so such a search misses slow inputs. On the Xeon Gold one found 0.97 ms, in the
  version timed there.
- **The exact solver** was needed in none of the first four classes (2,349 to 3,019 cases each), in 30 to 56 of 3,000
  cases in the next four and in 14 of the 129 edge cases. This was counted in an unproved prototype; the binary has no
  counter.

### The rule at a jump of `T*`

Where the target may lie just past a [jump of the least time `T*`](../spec/position-state-1dof.md#near-a-jump-of-t), the
solvers solve more than once: for the end of the direct motion, and for the number beside it. Three solves can take about
three times as long as one, and no search for slow inputs was made at jumps.

When the rule came in (2026-12-24, Ryzen PC), µs a call, end to end, the least of nine runs. "Without" is the same code
with the search switched off. "Ordinary" are about 20,000 cases of `tests/cases.py` for each solver; "at a jump" about
5,800 random inputs each whose target lies within 3 binary64 numbers of the direct motion's end and whose answer is the
direct motion. `position_jerk_state` is gone.

| Solver | ordinary: without | with | at a jump: without | with |
|---|---:|---:|---:|---:|
| `velocity_state` | 3.0 | 3.3 | 3.1 | 12.0 |
| `position_state` | 2.6 | 3.3 | 2.8 | 9.5 |
| `position_jerk_state` | 18.0 | 18.0 | 22.6 | 58.3 |
| `position_jerk_general` | 11.1 | 11.8 | 8.8 | 49.7 |

`position_jerk_general` now applies the rule at all
[five known kinds of motion at which `T*` jumps](../spec/position-jerk-general-1dof.md#near-a-jump-of-t), instead of
two; that there is no sixth rests on a search, not a proof. The library's `plan`, ns a call, Ryzen PC, one core, median
of 31 runs, measured on 2026-12-25 while other work ran on the machine:

| Inputs | rule at two places | at five | answers changed |
|---|---:|---:|---:|
| 4,019 cases of `tests/cases.py position_jerk_general` | 5,544 | 5,680 | 0 |
| 4,000 ordinary robot moves between any states | 3,690 | 3,706 | 0 |
| 4,000 targets at the end of the direct motion | 8,254 | 8,556 | 3 |
| 2,590 after a pause | 8,189 | 9,786 | 36 |
| 2,038 before a pause | 4,178 | 14,479 | 848 |
| 1,518 at the furthest motion of a duration, with a hold | 4,438 | 16,651 | 749 |
| 3,778 the same without a hold | 4,479 | 16,398 | 1,852 |

On the same day without other work, going from one place to two took the first three rows from 3,695, 3,486 and 7,207 ns
to 3,761, 3,543 and 7,558 ns (0, 0 and 5 answers changed), and 4,000 targets at the end of the slower motion from 3,072
to 7,057 ns (856 changed).

## The library and several axes

### The library's sample, before and after

Where it succeeds, `sample` returns the exact state of the planned phases, rounded toward zero; it returns an error, for
example, at a time so large that the continued position does not fit binary64. It used to work only in exact numbers of
any length, and searched each of the three values among all binary64 numbers. It now computes with
[128-bit enclosures](../rattle/ramps/NOTES.md#enclosures), looks for each value from a
[floating-point guess](../rattle/motion/src/guess.rt), and takes the exact numbers only where a comparison is not known,
with the same output bit for bit on 1.1 million samples: of planned motions, at the ends of their phases, at odd times
and of made-up words. That made it 11 to 17 times faster. Measured on 2026-12-24 on Modal, both libraries in turn, 3
rounds of 7 runs each, median with min–max of the mean time per call ([data](sample-speed.json)):

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/sample-speed-dark.png">
  <img src="media/sample-speed-light.png" width="800" alt="Time per sample for eight kinds of motion: 7.9 to 10.2 microseconds before, 0.47 to 0.89 now">
</picture>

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

"Before" is commit `64913fc`, which already had the [shared faster numbers](#shared-faster-numbers). `plan` takes as long
as before, 0.04 to 10.3 µs by kind of motion. Another machine of the same cloud took 0.36–0.67 µs for `sample` with the
same library.

Between the start and the end of the 1,182 motions, no sample of 138,294 took more than 3 µs. At and after the end, 184
of 7,092 did, and at the ends of phases 41 of 3,143. Those took up to 6.6 µs; before, the slowest took 21 µs. There is
no counter in the library: more than 3 µs is taken as the sign that the exact numbers were needed, as where a value lies
so close to a binary64 number that an enclosure cannot tell on which side. On words that `plan` never returned (any
64-bit words) the slowest call took 29 µs, 39 µs before.

### An earlier library, and several axes

The Ryzen PC timed the library and `multi_axis` only in older versions, from C++ with no text and from Python
([data](library-speed.json)). There `sample` took 18–66 µs and `multi_axis` milliseconds; both are far faster now. The
[current `multi_axis` times](../rattle/multi_axis/NOTES.md#running-time) were taken on another machine.
`fixed_duration_general` and `moving_axes_general` have not been timed natively.

## Measuring again

Timings need an x86-64 Linux host; under x86-64 emulation on a Mac the binaries are slowed and Ruckig need not be, so
such times do not compare the two. Rattle is built [as described here](reproduce.md#the-rattle-binaries). New timings
are of the current sources, not of the versions above.

- **The binaries next to Ruckig:** [`jobs/bench_job.sh`](../jobs/bench_job.sh), with Docker, builds the harness and the
  binaries and writes `build/benchmark-native.json`. It also overwrites `docs/media/benchmark-{light,dark}.png`, the figure
  of 2026-12-24 above. By hand:

  ```sh
  python tools/benchmark.py --native --ruckig ruckig-harness --bin-dir bins \
    -n 20000 --seed 1 --runs 5 --reps 50 --json benchmark-native.json --plot benchmark-light.png
  ```

- **The stop and velocity,** with the cases of `python tests/range_test.py corpus brake ci` (or `wide`) in a file (since
  commit `50a2f31` these include states that slow down already; the tables above are from the inputs before that):

  ```sh
  python3 tools/solver_timing.py --out times.json --cases ci=ci.txt:200 --cases wide=wide.txt:4 old=OLD_BRAKE new=NEW_BRAKE
  ```

- **The library:** `docker compose run --rm rattle python3 tools/library_speed.py --json build/library-speed.json`, with
  the crates built. [`library-speed.json`](library-speed.json) is the record of an older run.
- **The other measurements** (general solver, stop during a stop, jumps) have no script of their own in the repository;
  their data files and the text above say how they were made.

## What the numbers do not show

- **No worst case.** Nothing here bounds the time of a call. The slowest inputs known come from short random searches.
  A number of steps per call [can be proved](determinism-and-running-time.md); a time cannot, since Rattle has no contract
  about time, its threat model excludes timing, and memory and stack can still run out.
- **Not the whole input range.** Most tables are of ordinary generated cases.
- **One machine each.** Numbers from different machines do not compare.
- **Not equal work.** Against Ruckig, the binaries solve narrower problems, and end-to-end times are partly text.
- **Older versions.** Much of the code has changed since it was timed; each section says what it timed.

## How the solvers became faster

The general solver took 1.2–5.1 ms a call by class of input on the Xeon Gold at first: about 97% of a call went into
searches that tried 64 binary64 words one after the other, each with exact integers of about 34 limbs, and up to 275.
The changes below kept its output. Data: [`general-solver-native.json`](general-solver-native.json), the
[study's prototypes](general-solver-speed.json) with their [figure](media/general-solver-speed-light.png), and a
[figure of the steps](media/general-solver-native-light.png).

### Guesses before exact probes

Tests that nothing read were left out, and the searches probe a floating-point guess first; nothing is claimed about the
guess, and a poor one costs only time. This took the general solver to 81–359 µs; the slowest input that a one-minute
search then found, with subnormal accelerations, took 14 ms.

### Shared faster numbers

The numbers of [`ramps`](../rattle/ramps/NOTES.md#arithmetic) got one limb vector and an exponent that counts whole limbs,
and all four state solvers use them. Mean µs a call on the Xeon Gold, before → after: the general solver 93–292 → 16–27
by class of input; on generated cases / over the whole range, `position_jerk_state` 141 → 26 / 189 → 21,
`position_state` 9.8 → 5.9 / 14.2 → 5.1 and `velocity_state` 10.3 → 6.3 / 15.9 → 5.1. The slowest input that a
one-minute search found went from 6.6 to 0.23 ms.

### Enclosures first

The general solver first compares [enclosures](../rattle/ramps/NOTES.md#enclosures) of 128-bit integers, which need no
heap memory, and answers the whole question in exact numbers where a comparison is not known. This gave the
[times above](#the-general-jerk-limited-solver); slow inputs did not get faster, because they still need the exact
numbers.

### `position_jerk_state`, which is gone

It took about 10 ms a case under emulation, because exact numbers kept zero limbs that grew with every operation and the
searches visited tiny durations, where those numbers are longest; canonical numbers and guesses brought the mean of its
20,046 cases from 9,646 to about 90 µs on a native Xeon at 2.1 GHz ([figure](media/pjstate-speed-light.png)). The times
before, by class of input and for single edge inputs up to 109.74 ms, are in
[`pjstate-baseline-speed.json`](pjstate-baseline-speed.json).

### Velocity and position from any state

The same changes (64-bit limbs, sums aligned to the larger exponent, guesses first, fewer copies) took the two from
161 and 200 µs to 3.2 µs each on a Mac under emulation:

| Step | Velocity from any state | Position from any state |
|---|---:|---:|
| before | 161 µs | 200 µs |
| 64-bit limbs, aligned sums | 36 µs | 42 µs |
| searches probe floating-point guesses first | 4.1 µs | 4.0 µs |
| fewer copies and reallocations | 3.2 µs | 3.2 µs |

A separate run on a Modal machine, end to end, went from 228.25 and 259.29 µs to 7.56 and 6.76 µs, beside 7.99 and
6.66 µs for the Ruckig harness of that day, 2026-12-23 ([data](state-speed.json), [figure](media/state-speed-light.png)).
