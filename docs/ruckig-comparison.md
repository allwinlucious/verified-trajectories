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
speed see [benchmark.md](benchmark.md)). The guaranteed stop was compared again later that day, under emulation, when it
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
  times downward, which costs about 4 units ([notes](../rattle/brake/NOTES.md#checker-results-verified-binary)).
- **End states at large limits.** Where Ruckig answers too, the three binaries for moving states end away from the target
  more often, and for position from any state much farther (table above). Over every case the binaries answer, including
  those Ruckig cannot, the worst misses are `7.1e-8` (stop, which misses in 81 of 46,224 cases), `7.4e-4` (velocity), `1.4e-3` (position, any state),
  `1.6e-3` (velocity, any state) and `2.1e-3` (position, moving states). All are within the proved tolerances, which
  are relative to the limits: at limits near `1e9` and moves near `7e3 s`, rounding the phase times to binary64 costs
  that much. On the CI cases neither side misses at all.
- **Long moves.** The binaries refuse motions longer than `7e3 s`. Ruckig documents the same range but often returns a
  profile beyond it; those inputs are not compared.
- **A target at the end of the slower of two motions.** In position control from any state, with accelerations of the same sign at both ends and a
  small change of speed, two motions with one ramp each way can join the end states, and `T*` jumps at the end of the slower one. For
  12,000 targets within two units in the last place of it, the exact answer is a detour in 2,515, up to 283 times as long. Ruckig returns the short
  motion, which misses the target by a rounding error, in 2,028 of them and the same detour in the other 487. At the end of the direct motion both can
  answer with the short motion: of 12,000 targets 21 get a detour, and Ruckig returns the short motion in 14 of these
  ([`tests/stress_direct.py`](../tests/stress_direct.py), [inputs](library.md#what-is-missing)).
- **Speed for moving states: no current comparison.** In the [full benchmark](benchmark.md#the-moving-state-binaries) the
  versions of that time took 11 times (`position_jerk_state`) and 7 times (`position_jerk_general`) as long as Ruckig end to
  end, text included, and `velocity_state` and `position_state` about as long. All four have
  become faster since ([general solver](general-solver-speed.md#done-enclosures-first),
  [the other three](general-solver-speed.md#done-the-shared-faster-numbers)) and were not timed next to Ruckig again.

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
  one, so since 2026-12-24 the specs allow one short motion too: the direct motion, where `T*` jumps between its end and
  the target by at least a thousandth of the duration, and that end is only a rounding error of the move away
  ([reason](../spec/position-jerk-general-1dof.md#near-a-jump-of-t)). At other inputs the answer is still the exact one.
  The counts here are from before that.

## Other comparisons (specs against Ruckig)

| Problem | Cases | What the tests found |
|---|---:|---|
| Velocity control, `with_duration` | 60,782 inputs, 47,537 in range | Ruckig met the requested time within the checker's tolerance on **33,575** inputs. On **13,962** it returned a longer profile because it treats the request as a minimum. |
| Braking, proved bound and optimal stop | 24,749 states that can stop, 4,749 of them slowing down already | Every Ruckig stop finished within `v_max/a_max + 2 a_max/j`. The largest ratio to the bound was **100.0000%**. A numerical search for the least time allowed by the proved acceleration envelopes agreed with Ruckig on all 24,749 states, with a worst relative difference of **4.2 × 10⁻⁹**. |
| Synchronized axes, arbitrary states | 10,000 cases, 2–6 axes | The common duration agrees with the reference `T_sync`: 0 unexpected differences and 3 known ones, [explained in the spec](../spec/sync-ndof.md). |

The many-axis synchronization modes and per-axis settings have a separate exact reference and oracle run: see the
[many-axes modes report](many-axes-modes.md) for the 12 disagreements found on 190 cases.

The comparisons from any state are also in their specs, each with its known differences:
[velocity](../spec/velocity-state-1dof.md), [position](../spec/position-state-1dof.md),
[jerk-limited moving states](../spec/position-jerk-state-1dof.md) and
[the general case](../spec/position-jerk-general-1dof.md). The verified binary for the general case
(`position_jerk_general`) is newer than the tables above and not in them. On CI's 20,019 generated cases its durations are
within 1.88 ulp of the optimum and Ruckig's within 10.4, except for one case of identical states, where Ruckig takes 4 s and
the optimum is 0. An earlier version was slower than Ruckig, end to end, text included: 25 µs against 3.8 µs a case on a
Ryzen 7 9850X3D ([benchmark](benchmark.md#the-moving-state-binaries)). The current one is
[faster](general-solver-speed.md#done-enclosures-first) and has not been timed next to Ruckig. The wide range has not been
compared.

**Blends through a corner.** The local Community build solves state-to-state motions and has no corner
blend or local intermediate-waypoint support. Community waypoint requests require the optional cloud API,
which the harness omits. A waypoint specifies a position to reach, while the
[blend spec](../spec/blend.md) defines a zone around `B` that permits cutting the corner and bounds the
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
