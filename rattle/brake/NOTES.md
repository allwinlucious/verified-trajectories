# Brake

This crate implements and proves the current `spec/brake-1dof.md`: every finite state from which a stop within the
limits exists, limits in `[1e-6, 1e9)`, a stop of at most `7e3 s`, the two errors otherwise, and the relative accuracy bounds.

## What is implemented

`rattle/brake/` implements the one-axis jerk-limited emergency braking spec from `spec/brake-1dof.md` as a verified Rattle library, with a text program over it (`brake_cli`):

- `src/motion.rt` defines the verified `Profile` record (`d1, j1, d2, j2, d3, j3, d4, j4`), the `Error` type, `empty`, `check_range`, and `stop(v0, a0, v_max, a_max, j) -> Result<Profile, Error>`. The three-phase envelope uses FMA residuals to preserve the sign and area near the switch between envelopes. The fourth phase has zero duration.
  When `|v| < 1e-240` and `|a| < 1e-120`, the code scales acceleration up by `2^650` and velocity by `2^1300` exactly. Scaling the ramp times back down by `2^-650` can round in the subnormal range. The factor `TIME_SCALE = 1 - 8 * 2^-53` keeps the sum of the rounded durations at or below `T_stop`.
- `src/quick.rt` is the fast and accurate path, which `stop` tries first: `attempt` rounds the phase times to nearest and
  returns them only if `sound` (a few float tests) proves the contract for them. If they fail, or if the speed is above
  `2e7`, where one rounding of a phase time can move the end by more than `1e-8`, `src/guess.rt` proposes nearby times,
  with a first ramp a few floats shorter or longer, that end nearest to rest.
  Those are tested by `sound` too, and only if that cannot decide by `exact`, the same tests over the rationals. Nothing
  is claimed about a guess, so its code needs no proof beyond totality.
- For speed, the rare paths (`guess::careful`, `slow`, `exact_short`, `exact_room`) are not inlined, since inside `stop` they
  cost the common path its registers, and `brake_cli` sets `o3 = True`, as the shared library does. In a simulation of its float
  tests, none of the states sampled from stops at ordinary limits needs `exact`, which takes far longer than everything
  else here.
- A stop that is asked for again during a stop is common, so its states have float tests too. At full deceleration there is
  no first ramp, and `reaches` compares `b` itself with the limit. On the last ramp only that ramp is left and `q` is `b²` up
  to rounding: `turns`, the sign of the compensated difference of the two products, says which side the state is on. That took the time of
  such a call from 40–65 µs to about 50 ns ([benchmark](../../docs/benchmark.md#the-stop-and-velocity-since)).
- What `attempt` declines takes the older path in `src/motion.rt` described above: states near the smallest floats, and states a rounding
  past the last ramp of a stop, where the other first jerk is the right one and `q` is tiny.
- `src/check.rt` decides which inputs are accepted (see "The accepted inputs" below), and `src/nat.rt` holds the
  exact binary64 arithmetic it uses (natural numbers in units of a power of two).
- `src/main.rt`: Rust CLI wrapper reading `id brake v0 a0 a_max j v_max` lines (skipping blank and `#` lines), invoking `motion::stop`, writing `ErrorInvalidInput` or `ErrorTrajectoryDuration` and ten zeros for a rejected input, and otherwise computing `v_end, a_end` with the prescribed unfused binary64 operations (`next_a = a + jerk * d`, `next_v = v + (a + next_a) * (d * 0.5)`), and printing 17 significant digits (`{:.16e}`).
- `specs/Lib.antt` defines the safety-proof predicates over exact rational values and the optimality-proof contract `Optimal` over Dedekind reals. `specs/Motion.antt` defines a real stop and the least stop time.

## Contracts (as stated in the code)

- `empty() -> Profile` (`#[total]`): `ensures { specs.Empty result }` (all eight fields are `+0.0`).
- `check_range(v0, a0, v_max, a_max, j) -> bool` (`#[total]`): `valid` (every valid input passes), `bounded` and
  `strict` (what passes is in range).
- `headroom(v0, a0, v_max, a_max, j) -> bool` (`#[total]`): decides `|v0 + a0|a0|/(2j)| ≤ v_max`, both ways.
- `short_enough(v0, a0, v_max, a_max, j) -> bool` (`#[total]`): `true` gives `specs.Short` (the least stop lasts at
  most `7e3 s`), `false` gives `specs.Long` (it lasts more).
- `stop(v0, a0, v_max, a_max, j) -> Result<Profile, Error>` (`#[total]`), with no `requires`:
  - `decision`: a profile is returned only for valid inputs, `InvalidInput` exactly when the inputs are invalid;
  - `refused`: `InvalidInput` for finite inputs with limits in range only if no stop within the limits exists, over all
    real accelerations;
  - `too_long`: `TrajectoryDuration` only if the least stop lasts more than `7e3 s`;
  - of every returned profile, `safe`, `within_limits`, `sensible_duration`, `reaches_rest`, `optimal`, `stops`,
    `full_jerk` and `shape` (the jerks are `±j`, `0`, `∓j`, `0`, or there are no phases).

The comparisons in `specs/Lib.antt` are over exact rationals (`ℚ`), using the exact values denoted by the binary64
inputs and returned fields:
- `Valid`: finite inputs, `1e-6 ≤ v_max, a_max, j < 1e9`, `|v0| ≤ v_max`, `|a0| ≤ a_max`, and `|2 j v0 + a0|a0|| ≤ 2 j v_max`,
  which is `|v0 + a0|a0|/(2j)| ≤ v_max` without the division.
- `WithinLimits`: for each of the four phases, `|ji| ≤ j`, endpoint accelerations within `±a_max`, endpoint
  velocities within `±v_max`, and any interior acceleration zero `turn = -a_i / ji ∈ (0, di)` has velocity within
  `±v_max`. All are exact, with no allowance.
- `Duration`: `d1, d2, d3, d4 ≥ 0`, `d1 + d2 + d3 + d4 ≤ v_max / a_max + 2 a_max / j`, at `v0 = a0 = 0` all four
  durations are `0`, and the sum is at most `7e3`.
- `Rest`: after all four phases, `|v_end| ≤ 75u v_max + 4η max(1, v_max)` and
  `|a_end| ≤ 22u a_max + 4η max(1, a_max)`, with `u = 2⁻⁵³` and `η = 2⁻¹⁰⁷⁴`.
- `Stopped`: `|v_end| ≤ 75u (|v0| + a0²/(2j)) + 2η` and `|a_end| ≤ 12u (|a0| + |a₁|) + 2ηj`, where `a₁` is the acceleration
  after phase 1. `Rest` is relative to the limits, so for a slow axis with high limits it also accepts a profile that never
  brakes, or one with reversed jerks that doubles the speed (`tests/attacks/brake`). `Stopped` is relative to the state and
  refuses both.
- `FullJerk`: either all durations are 0, or the jerks are `±j, 0, ∓j` and `d4 = 0`.

## One result per input

The clause `exact` of `stop` says that the result is `specs.answered` of the arguments, refusals included. That function
([`specs/One.antt`](specs/One.antt)) is the code again over the binary64 model, with the exact tests over the rationals. The
functions below `stop` have such a clause too, or decide a statement both ways.

- **Bits of a NaN.** `src/quick.rt` and `src/guess.rt` are in the Rust dialect, where an operation without a result may give any
  NaN. So the clauses of `src/guess.rt` and the tests of `src/quick.rt` speak of floats with every NaN made the canonical one
  (`plain`). [`proofs/Plain.antt`](proofs/Plain.antt) shows for each operation and test that the bits of a NaN do not matter
  to it.
- **What is returned is a number.** A phase time of `attempt` has passed `0 ≤ d ≤ 7000`, which no NaN does
  (`One.timed`), so there the clause gives the bits themselves.
- **The loops of `careful`** are the recursions `shorter` and `longer`, with 16 and 4 as fuel. The invariants say that what is
  left to do gives what all of the work gives.

The lemmas are in [`proofs/One.antt`](proofs/One.antt), the answers in [`proofs/Guess.antt`](proofs/Guess.antt). The two
equations that all paths of `attempt` share, and the one that `careful` reaches before its loops, are stated once in the bodies with
`prove!`, which is never run and is no part of a contract.

**Steps.** There is no search in this crate, so no count of probes. The two loops of `careful` are ranges, 16 and 4, and each pass is a step. The recursions of
[`src/nat.rt`](src/nat.rt) run in the exact tests only, and they count their steps in the parameter `work`. `stop_counted` proves that a stop takes
**at most 1,788,924** ([what a step is](../../spec/determinism-and-running-time.md#the-work-of-the-exact-numbers-in-a-stop)). `stop` is the same function
without the counter. The proofs are in [`proofs/Work.antt`](proofs/Work.antt).

## The accepted inputs

Both conditions can be closer than rounding can tell, so each has a floating-point shortcut and an exact test.

- **Headroom.** The speed once the acceleration is gone, `v0 + a0|a0|/(2j)`, must be within the limit. With the speed
  `ahead` in the direction of `a0` (`v0` or `−v0`), that is `a0² ≤ 2 j (v_max − ahead)`: the limit on the other side
  holds because `|v0| ≤ v_max` (`proofs/Room.antt`). The shortcut accepts when `a0² ≤ 2 j (v_max − ahead) (1 − 9u)` as
  computed and the bound is above `1e-100`, so that underflow cannot matter. Otherwise `exact_room` compares both sides
  as exact binary fractions.
  Until 2026-12-24 the test had `|v0|` in place of `ahead`, and refused states that slow down already.
- **Duration.** The shortcut accepts when `v_max j + 2 a_max² ≤ 6999.999 a_max j` as computed, which bounds the least
  stop and needs no division. Otherwise `exact_short` turns the state so that the first jerk is positive, forms the square `q` of the
  peak acceleration as a natural number, and compares the stop time with `7e3` without a square root:
  `(2√q − b)/j ≤ 7e3` below the acceleration limit, `(a_max² − b a_max + q)/(j a_max) ≤ 7e3` above it.

`proofs/Check.antt` proves both, and connects the two duration formulas to `Motion.IsLeast`.

## Optimality proof

For every returned profile, `Optimal` supplies one real time `T_opt` with these properties.

- `Motion.IsLeast` gives a real stop of that duration and a lower bound on every admissible stop. In `proofs/Motion.antt`, integrating the jerk and acceleration envelopes bounds the velocity change of any competitor. The attaining envelope respects the velocity limit by the input headroom inequality. `stop_only_within` proves that a state with a stop satisfies that inequality.
- `T_opt ≤ T_stop` follows from the same envelope formula, including the zero-time case at rest.
- `T_opt ≤ 7e3`, from `short_enough`, and the returned durations sum to at most `7e3` too.
- `Accurate` compares the exact sum of the four returned durations to that same optimum. The absolute error is at most `8 · 2⁻⁵² T_opt + 4 · 2⁻¹⁰⁷⁴`.

In the coordinates where the first jerk is positive, `q` is the square of the peak acceleration. If the initial
acceleration `b` is negative, `q ≤ j v_max`. If `b` points towards rest already, `q ≤ j v_max + b²/2`, up to twice as
much, but then the first ramp is short and the speed cannot fall below `v0`. `Envelope` and `Final` treat the two cases
with one bound `q ≤ j w`, and the rest bounds `75u` and `22u` hold for both.

### Times rounded to nearest

`specs.Lands` is what `attempt` promises of its profile, in the coordinates where the first jerk is positive: the phases
have the jerks `±(j, 0, −j)`, the peak `p = b + j d1` is positive and at most `a_max`, the area `p² + p j d2` is within
`k u` of the exact `q`, the last ramp ends within `5u p` of rest, and the peak is within `c u` of the limit or has
`q − p² ≤ 2·10⁻⁹ q`, with `k + c ≤ 15.4`. `stop` gets its clauses from that alone:

- `Landing.lands`: the limits, the duration bounds and the end at rest. No tolerance is needed for the limits, because
  `p ≤ a_max` is tested without rounding: `reaches` computes the rounding errors of `b + j d1` exactly, also when the
  rounded sum lands one float above `a_max`, and `Accept.reached` proves the test.
- `Landing.lands-optimal`: with `s = sqrt(q)`, stopping the first ramp at `p` instead of the optimal peak costs
  `(s − p)²/(j p)`, which is of second order, so the duration error is `k + c` plus small terms: at most `15.5u`.
- `Close.lands-stopped` (`stops`): with `e = p − j d3`, `j` times the end velocity is exactly the error of the area minus
  `e²/2`. So the stop ends within about `9u` of rest by its own size, where the clause allows `75u`. `Close.lands-full`
  (`full_jerk`): the jerks of `Lands` are `±(j, 0, −j)`.

`Steps` holds the float operations with their sizes, `Fast` the rational arithmetic, `Accept.accepted` goes from the
float tests to `specs.Sound`, `Square` and `Propose` show that the rounded `q` is close to the exact one for either sign,
`Propose.ahead` that a set `turns` means `q ≥ b²`, and `Exact.decoded-bits` that the bit pattern of a finite float gives its value. `Quick` answers the goals.

### Times rounded downward

The proof follows the computations in `stop`. `Scale` proves that scaling near rest is exact and gives a lower bound on the magnitude of the two products together. `FloatOpt` and `Area` prove the sign decision and bound the compensated area error. When the rounded products cancel, the FMA residuals are exact. `Modes` relates the chosen peak and hold to the rounded root.

`Accuracy.scaled_time_accurate` combines these facts with the ramp and hold rounding bounds. With `s = sqrt(q)` for the exact area and acceleration cap `A`, the triangular and plateau time formulas differ by `(s − A)² / (j A)`. This controls the error when rounding crosses the cap. The resulting relative bound is `15.5 · 2⁻⁵³` before rescaling. `Bridge.optimal` proves that undoing the scale restores the original real optimum and accounts for underflow in the two returned ramps.

## End error relative to the stop

For the times rounded downward, `Relative.antt` proves `Stopped` in the scaled coordinates in which the first jerk is `+j`. There `Turn.turned` gives the area
error in units of `m = j|v0| + a0²/2` and not of `j v_max`, with `m ≥ 2⁻⁸⁵⁰`, so every underflow term is far below `u m`. `shape`
bounds the area under the peak and the hold by `18u m`, `ends` turns that and the ramp errors into the two bounds, and
`returned` undoes the scale, where each ramp time can move by `2⁻¹⁰⁷⁵`.

## Verification

Run from the repository root with the Rattle source available in `build/rattle-src`.

```sh
docker compose run --rm rattle sh -c 'cd rattle && bazel --host_jvm_args=-Xmx3g build --local_resources=memory=5000 //brake/...'
docker compose run --rm -T py python tests/cases.py brake --profiles > build/cases_brake.txt
docker compose run --rm -T rattle rattle/bazel-bin/brake/brake_cli < build/cases_brake.txt > build/results_brake.txt
docker compose run --rm -T py python tests/check.py brake build/cases_brake.txt build/results_brake.txt --strict
docker compose run --rm -T rattle python3 -B tests/range_test.py edges brake rattle/bazel-bin/brake/brake_cli
docker compose run --rm -T rattle python3 -B tests/range_test.py brake rattle/bazel-bin/brake/brake_cli
docker compose run --rm -T py python -m unittest discover -s tests -p 'test_*_checker.py'
```

The build checks the theorem of the library `//brake:brake`, which the motion library's stop also calls, and the verdict of the text program `//brake:brake_cli`. The crate uses no axioms or exempt modules. The checker uses rational envelope areas to compare the duration with both tolerance endpoints, including for irrational optima.

## Checker results (verified binary)

- `tests/check.py brake … --strict` on `tests/cases.py brake --profiles`: 22,180 cases pass. Another 6,000 states that slow
  down already with more acceleration than one that speeds up may have (`brake_slowing`: 5,700 can stop and 300 just past
  the edge are refused) and 6,000 inside a stop (`brake_during`) pass too. In CI's oracle check, 24,749 states that can stop,
  Ruckig's stop time agrees with the optimum to `4.2e-9` relative.
- `tests/range_test.py` (`brake`): 48,907 cases pass, of which 29,510 are answered, 9,683 refused as invalid and 9,714 as
  too long. It covers the ends of every input range, both edges of the headroom condition and stops within a few
  ulps of `7e3 s`.
- `tests/range_test.py edges brake`: the 32 edge cases pass.
- Adding `exact` left `brake_cli` the same file, byte for byte. The strict checker also passes 40,000 states of small speeds and
  accelerations, down to `1e-24`, under limits of which most are just below `1e9`.
- `tests/stop_accuracy.py`, by exact replay, on the inputs of [the comparison](../../docs/ruckig-comparison.md). A miss is
  an end more than `1e-8` from rest. No stop is past a limit.

  | Inputs | Stops | Median error [2⁻⁵² T_opt] | 99th percentile | Worst | Misses | Worst miss |
  |---|---:|---:|---:|---:|---:|---:|
  | Ordinary limits (`ci`) | 20,000 | 0.24 | 1.64 | 3.71 | 0 | — |
  | Random, whole range (`wide`) | 16,132 | 0.10 | 1.31 | 3.29 | 15 | 5.2e-8 |
  | Boundary cases (`edges`) | 10,092 | 0.12 | 4.59 | 4.78 | 66 | 7.1e-8 |
  | Inside a stop: first ramp | 2,000 | 0.26 | 1.30 | 1.91 | 0 | — |
  | Inside a stop: hold | 2,000 | 0.30 | 1.18 | 1.57 | 0 | — |
  | Inside a stop: last ramp | 2,000 | 3.77 | 4.72 | 5.04 | 0 | — |

  About half the states of a last ramp take the older path, which rounds every time downward and so is about 4 units
  off. On random stops that path had a median of 4.0, on inputs without the states that slow down already.
  With `--expect`, CI fails if random stops get less accurate again, which the contract would allow.

The stop has not been timed on the PC of [docs/benchmark.md](../../docs/benchmark.md) since; that page also has the
[timings on other machines](../../docs/benchmark.md#the-stop-and-velocity-since).
