# Performance: how long a call takes, and how accurate the answers are

Times first, then [accuracy](#the-eight-binaries-over-their-whole-input-range) next to Ruckig, an independent time-optimal trajectory
generator.

| Call | Time | Machine | Version timed |
|---|---|---|---|
| Closed-form solvers, the solver alone | 7.5–31 ns | Ryzen PC | 2026-12-24; [`brake` and `velocity` have changed since](#the-stop-and-velocity-since) |
| General jerk-limited solver, any states, printing included | 4.4–7.0 µs mean, by class of input | Modal | [enclosures first](#enclosures-first), before [the rule at a jump](#the-rule-at-a-jump-of-t) |
| The library's `plan` for one joint | 0.04–10.3 µs mean, by kind of motion | Modal | [current `sample`](#the-librarys-sample-before-and-after), before [the rule at a jump](#the-rule-at-a-jump-of-t) |
| The library's `sample` | 0.47–0.89 µs mean, by kind of motion | Modal | the same |
| A control cycle that follows a motion, and one that plans | [table](#the-control-loop) | | |

These are times on ordinary generated cases. None is a bound: [what the numbers do not show](#what-the-numbers-do-not-show).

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
binary SHA-256 digests are in [`benchmark-native.json`](data/benchmark-native.json).

- **Ruckig:** [`tests/ruckig/harness.cpp`](../tests/ruckig/harness.cpp), Ruckig commit
  `4b30fdc917360740092b6a07baa263876d9ba15d`, `g++ -std=c++17 -O3 -DNDEBUG` (sha256
  `b096f9d1eb7d`).
- **Binaries:** built from `rattle/` as of commit `9805acc` with Rattle `3237c14`. The Bazel targets of the five
  closed-form binaries do not set `o3 = True`; those of the four moving-state binaries do.
  `velocity` `d3bdcb7f5005`, `position` `ff13aa0da262`, `scurve` `2eec065e968d`, `position_jerk` `6654eb1665ec`, `brake` `6782e7ef5944`, `velocity_state` `037c4b445f1c`, `position_state` `6955edaccf66`, `position_jerk_state` `1210e004a241`, `position_jerk_general` `8ed79665e933`.
- **Cases:** `tests/checks/cases.py PROGRAM -n 20000`, seed 1; 5 alternating runs after a warm-up; medians with min–max.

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
new, every run and the SHA-256 of each program and case file: [`stop-speed.json`](data/stop-speed.json).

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
range it takes 12 to 21% less time. It does more work per call, for the [smaller error](#where-the-binaries-are-worse), and makes up
for it with `o3 = True`, which its target now sets: the old code built that way would be faster still, by 6 to 10 ns at
ordinary limits and by up to 5% over the whole range. There, the inputs whose acceptance needs exact arithmetic dominate the
average. Velocity takes about 7% less time at ordinary limits.

"New" is the proved program, and so is the old stop. The old velocity and the last column were compiled without the proof
step, which is only an approximation: such a build links Rattle's standard library at `-O3` whatever its own level, while a
proved program is compiled whole at its own. Without `o3`, the two builds of the old stop agree within 2% at ordinary limits,
but over the whole range the unproved one is 13 to 35% slower. For the new velocity they differ by up to 3%.

**A stop during a stop** was made faster later the same day, with float tests for states that slow down already. One
rented machine (AMD EPYC 7763), both proved programs with `o3 = True`, solver only, 9 runs in turn, median with min–max
per call ([every run](data/stop-during-stop-speed.json)):

| Inputs | Before | After |
|---|---:|---:|
| Stop, ordinary limits | 57.4 ns (55.9–61.5) | 58.2 ns (57.5–64.0) |
| In the first ramp of a stop | 44.2 ns (42.8–51.7) | 44.2 ns (43.5–47.6) |
| In its hold, at full deceleration | 63.6 µs (62.4–70.9) | 47.1 ns (46.2–53.2) |
| In its last ramp | 42.9 µs (42.4–44.2) | 59.2 ns (58.8–61.5) |

The inputs are `python tests/checks/cases.py brake_during -n 6000`, 2,000 of each phase, and `corpus brake ci`.

## Moves from moving states

### The moving-state binaries

**There is no current comparison with Ruckig.** The times next to Ruckig are of older versions, built from commit
`9805acc` and timed on the Ryzen PC on 2026-12-24. The four searched for each duration among the binary64 numbers and
decided every probe in exact arithmetic. `position_state` is now a part of `velocity_state`, and `position_jerk_general`
answers for `position_jerk_state`.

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
[the rule at a jump](#the-rule-at-a-jump-of-t) were timed on the Ryzen PC, end to end. 20,047 cases of `tests/checks/cases.py`
took 29 µs each for `position_jerk_state` and 20,020 cases of `position_jerk_general` 43 µs, against 7 and 8 µs for the
Ruckig harness; the slowest inputs found by search went from 32.6 to 1.7 ms and from 6.3 to 1.2 ms. With the shared
faster numbers and enclosures too, the same cases took 18 and 11 µs, and the slowest inputs found about 1.0 and 0.66 ms.
The Ruckig times of this run are more than twice those in the table; why is not recorded.

Edge inputs are far slower than these averages. For `position_jerk_state`, under emulation, the slowest call measured was
about 15 ms.

### The general jerk-limited solver

[`position_jerk_general`](../rattle/position_jerk_general/), mean µs a call of the compiled and proved binary,
printing included, 300 cases of each class (129 edge cases), measured on 2026-12-24
([data](data/general-solver-native.json)). This is before the rule at a jump.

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

Where the target may lie just past a [jump of the least time `T*`](math.md#4-where-the-least-time-jumps), the
solvers solve more than once: for the end of the direct motion, and for the number beside it. Three solves can take about
three times as long as one, and no search for slow inputs was made at jumps.

When the rule came in (2026-12-24, Ryzen PC), µs a call, end to end, the least of nine runs. "Without" is the same code
with the search switched off. "Ordinary" are about 20,000 cases of `tests/checks/cases.py` for each solver; "at a jump" about
5,800 random inputs each whose target lies within 3 binary64 numbers of the direct motion's end and whose answer is the
direct motion. `position_jerk_state` is gone.

| Solver | ordinary: without | with | at a jump: without | with |
|---|---:|---:|---:|---:|
| `velocity_state` | 3.0 | 3.3 | 3.1 | 12.0 |
| `position_state` | 2.6 | 3.3 | 2.8 | 9.5 |
| `position_jerk_state` | 18.0 | 18.0 | 22.6 | 58.3 |
| `position_jerk_general` | 11.1 | 11.8 | 8.8 | 49.7 |

`position_jerk_general` now applies the rule at all
[five known kinds of motion at which `T*` jumps](math.md#the-five-places), instead of
two; that there is no sixth rests on a search, not a proof. The library's `plan`, ns a call, Ryzen PC, one core, median
of 31 runs, measured on 2026-12-25 while other work ran on the machine:

| Inputs | rule at two places | at five | answers changed |
|---|---:|---:|---:|
| 4,019 cases of `tests/checks/cases.py position_jerk_general` | 5,544 | 5,680 | 0 |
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
[128-bit enclosures](../rattle/ramps/), looks for each value from a
[floating-point guess](../rattle/motion/src/guess.rt), and takes the exact numbers only where a comparison is not known,
with the same output bit for bit on 1.1 million samples: of planned motions, at the ends of their phases, at odd times
and of made-up words. That made it 11 to 17 times faster. Measured on 2026-12-24 on Modal, both libraries in turn, 3
rounds of 7 runs each, median with min–max of the mean time per call ([data](data/sample-speed.json)):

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
([data](data/library-speed.json)). There `sample` took 18–66 µs and `multi_axis` milliseconds; both are far faster now. On a shared cloud machine (2026-12-24, least of nine runs) `together` of `multi_axis` took 0.72 µs for 1 axis, 6.3 µs
for 7 and 27 µs for 30 on ordinary moves, and `straight` 0.80, 4.9 and 20 µs.
`fixed_duration_general` and `moving_axes_general` have not been timed natively.

## The control loop

Not bounds. Each is one run on one machine.

| What | Time | Machine, date |
|---|---|---|
| `motion_controller_update` that plans, 99th percentile over eight motions | 57 µs | AMD EPYC 7763, shared cloud machine, 2026-12-24 |
| `motion_controller_update` that follows: highest median of three runs over eight motions | 0.87 µs | AMD Ryzen 7 9850X3D, under other load, 2026-12-25 |
| `motion_controller_stop`, 99th percentile | 0.26 µs | the same |

Random searches miss slow inputs: those that make a search longest are the ones whose guess is useless, and those are changes so small that a product underflows.

Median time of one `motion_joints_controller_update` in µs, C calls on a desktop PC (AMD Ryzen 7 9850X3D), three of four joints in one group:

| Joints | 1 | 3 | 6 | 32 | 43 | 128 |
|---|---:|---:|---:|---:|---:|---:|
| A cycle that follows | 0.7 | 2.0 | 4.1 | 22 | 29 | 86 |
| A cycle that plans all joints from rest | 1.0 | 4.9 | 8.8 | 50 | 68 | 205 |

Plans that take longer have their times where they are explained: [limits per direction](library.md#limits-for-each-direction), [a new target for a group](library.md#several-joints),
[a detour that is avoided](library.md#a-start-that-misses-a-limit-by-its-rounding).

### A cycle before and after the numbers left the heap

[`tools/cycle_speed.cpp`](../tools/cycle_speed.cpp) times every call of the cases of [the allocator test](determinism-and-running-time.md#the-allocator-counted) through
the C library, each call at its fastest of five passes, so that what is left is the work of the call and not
an interruption. Three libraries in turn, three rounds, all with the same bits: one with the exact numbers on the heap (commit
`c2c8fd3`), one with them in arrays that are returned by value (`2c32083`), and one with numbers that the caller lends (`97a36939`). Native x86-64,
Intel Xeon 2.20 GHz, two cores of a shared cloud machine, 2026-12-25 ([data](data/cycle-speed.json)).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/cycle-speed-dark.png">
  <img src="media/cycle-speed-light.png" alt="The usual and the slowest call of update, sample and duration in three libraries, on a logarithmic axis: the usual update that follows fell from 5.5 to 1.4 microseconds; its slowest call was 11 microseconds on the heap, 69 with arrays returned by value and 15 with lent numbers">
</picture>

| Call, in microseconds | Calls | Usual (median): heap → by value → lent | **Slowest**: heap → by value → lent |
|---|---:|---:|---:|
| `update` that follows | 197,549 | 5.5 → 1.4 → **1.4** | 11.0–11.2 → 68–71 → **14.8–15.5** |
| `update` after a protective stop | 68,881 | 5.1 → 1.3 → 1.3 | 11.2–11.4 → 32–33 → **6.7–7.8** |
| `sample` of a planned motion | 75,240 | 1.25 → 1.22 → 1.22 | 13.0–13.4 → 82–83 → **21.7–22.4** |
| `sample` on arbitrary words | 2,000 | 1.65 → 1.64 → 1.63 | 28.2–28.6 → 88.5–88.8 → **27.0–27.3** |
| `duration` | 1,254 | 1.52 → 0.52 → 0.47 | 2.7–2.8 → 17.0–17.2 → **3.5–3.8** |

**The usual cycle is answered by the enclosures**, which the library on the heap did not ask in a cycle. **The slowest calls are those where an enclosure cannot tell**, which compute on
exact numbers: 322 of the 197,549 following cycles. Right after the same call, with its code and its numbers in the caches, the slowest following cycle takes 9 µs, less than on the heap. In its place among the others it takes
15 to 19 µs: an exact cycle comes once in some 600 and finds its code and its numbers outside the caches. That is accepted, for a cycle that asks for no memory.

A sample of a shared motion takes 6.3 µs in the usual case where it took 3.6 µs on the heap: it has no enclosures, so every sample makes some 60 exact numbers, and making one copies its 2,760 bytes. At the 99th percentile both take 12 µs.

## How the solvers became faster

The general solver took 1.2–5.1 ms a call by class of input on the Xeon Gold at first: about 97% of a call went into
searches that tried 64 binary64 words one after the other, each with exact integers of about 34 limbs, and up to 275.
The changes below kept its output. Data: [`general-solver-native.json`](data/general-solver-native.json), the
[study's measurements and unproved prototypes](data/general-solver-speed.json) with their [figure](media/general-solver-speed-light.png), and a
[figure of the steps](media/general-solver-native-light.png).

### Guesses before exact probes

Tests that nothing read were left out, and the searches probe a floating-point guess first; nothing is claimed about the
guess, and a poor one costs only time. This took the general solver to 81–359 µs; the slowest input that a one-minute
search then found, with subnormal accelerations, took 14 ms.

### Shared faster numbers

The numbers of [`ramps`](../rattle/ramps/) got one limb vector and an exponent that counts whole limbs,
and all four state solvers use them. Mean µs a call on the Xeon Gold, before → after: the general solver 93–292 → 16–27
by class of input; on generated cases / over the whole range, `position_jerk_state` 141 → 26 / 189 → 21,
`position_state` 9.8 → 5.9 / 14.2 → 5.1 and `velocity_state` 10.3 → 6.3 / 15.9 → 5.1. The slowest input that a
one-minute search found went from 6.6 to 0.23 ms.

### Enclosures first

The general solver first compares [enclosures](../rattle/ramps/) of 128-bit integers, which need no
heap memory, and answers the whole question in exact numbers where a comparison is not known. This gave the
[times above](#the-general-jerk-limited-solver); slow inputs did not get faster, because they still need the exact
numbers.

### `position_jerk_state`, which is gone

It took about 10 ms a case under emulation, because exact numbers kept zero limbs that grew with every operation and the
searches visited tiny durations, where those numbers are longest; canonical numbers and guesses brought the mean of its
20,046 cases from 9,646 to about 90 µs on a native Xeon at 2.1 GHz ([figure](media/pjstate-speed-light.png)). Every
measured step, the times before by class of input and for edge inputs, and those of an unproved C prototype are in
[`pjstate-speed.json`](data/pjstate-speed.json).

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
6.66 µs for the Ruckig harness of that day, 2026-12-23 ([data](data/state-speed.json), [figure](media/state-speed-light.png)).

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
- **Speed for moving states:** [no current comparison](#the-moving-state-binaries).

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
the optimum is 0. It has not been timed next to Ruckig, and the wide range has not been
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
times came from [a script that solved the discretized problem](blends.md#what-is-computed-only); the proved values use the zone formula and were
cross-checked with another one there.

What was found while writing the first specs is in [their record](https://github.com/allwinlucious/verified-trajectories/blob/81df63d/docs/ruckig-comparison.md#other-comparisons-specs-against-ruckig),
such as that the inputs of the velocity spec allowed durations of `2e12` s where its draft promised less than `1e12` s; the bound was then raised to `1e13` s.

## Measuring again

Timings need an x86-64 Linux host; under x86-64 emulation on a Mac the binaries are slowed and Ruckig need not be, so
such times do not compare the two. Rattle is built [as described here](reproduce.md#the-rattle-binaries). New timings
are of the current sources, not of the versions above.

- **The binaries next to Ruckig:** [`tools/bench_job.sh`](../tools/bench_job.sh), with Docker, builds the harness and the
  binaries and writes `build/benchmark-native.json` and `build/benchmark-{light,dark}.png`. By hand:

  ```sh
  python tools/benchmark.py --native --ruckig ruckig-harness --bin-dir bins \
    -n 20000 --seed 1 --runs 5 --reps 50 --json benchmark-native.json --plot benchmark-light.png
  ```

- **The stop and velocity,** with the cases of `python tests/random/range_test.py corpus brake ci` (or `wide`) in a file (since
  commit `50a2f31` these include states that slow down already; the tables above are from the inputs before that):

  ```sh
  python3 tools/solver_timing.py --out times.json --cases ci=ci.txt:200 --cases wide=wide.txt:4 old=OLD_BRAKE new=NEW_BRAKE
  ```

- **The library:** `docker compose run --rm rattle python3 tools/library_speed.py --json build/library-speed.json`, with
  the crates built. [`library-speed.json`](data/library-speed.json) is the record of an older run.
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
