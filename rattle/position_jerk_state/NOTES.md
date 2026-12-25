# Position control between moving states

The crate meets [the spec](../../spec/position-jerk-state-1dof.md) over its whole range: any finite displacement,
limits in `[1e-6, 1e9)`, end velocities within the velocity limit, moves of at most `7e3 s`, and everything else
rejected with `ErrorInvalidInput` or `ErrorTrajectoryDuration`.

The binary reads `id pjstate D v0 vf v_max a_max j_max` and prints `id ok r1 h1 c r2 h2 k p_end v_end a_end`, or the
error name followed by nine zeros. The jerks are `k, 0, -k, 0, -k, 0, k`. The last three fields let the checker
reproduce the CLI's binary64 replay. The diagnostic `p_end` uses binary64 trapezoidal sums.

## What the proof covers

[`fastest`](src/check.rt) is total on any six binary64 words; it has no precondition. Its contract has three clauses.
`specs.Answer` says which answer each input gets:

* `ErrorInvalidInput` exactly when the words are not valid inputs (`specs.Inputs`).
* `ErrorTrajectoryDuration` for a valid input only when the least duration T* over all real motions is above 7000 s,
  or the phases that the solver built for the move, rounded to binary64, sum to more than 7000 s
  (`specs.Refused`: `TooLong` and `SolvedAny … none`). Until 2026-12-24 the contract stated only `TooLong`, that
  *some* time above 7000 s is within the duration error bound of T*. No phases are named there, so a solver
  that refused every move with T* above `7000 (1 − 2⁻⁵²) s` satisfied it.
* A profile only for a valid input, with `Safe` and `Fastest`, and then T* is at most 7000 s.

So the refusal is not exact from below: the durations are rounded one by one, and a move whose T* is within about
`1.6e-12 s` under 7000 s may be refused when its phases add up to more. In a search over 2,614 rest-to-rest
moves with T* just under the cap, 547 were refused, the farthest `6.9e-13 s` below it. Making it exact would mean returning
phases that sum to at most 7000 s for every such move, which the searches do not do: a hold phase is the rounded
remainder of the others, and the sum of the rounded phases can pass the exact total. Parsing, printing and the diagnostic
replay are outside the contract.

The clause `rounded` (`specs.WordsAt`) says more of a profile, all for one displacement `e`: `D` itself or,
[next to a jump](#next-to-a-jump-of-the-least-time), that of the direct ramp. T is the least time for `e` up to rounding, and `specs.Arrived` and `specs.Rounded` below hold for `e`.
A refusal is one for `D` itself.

`specs.Arrived` bounds the end errors by the move itself: with s the largest of `|v0|`, `|vf|` and the returned peak
speed, the final velocity error is at most `8·2⁻⁵²·s + 2⁻¹⁰⁰⁰` and the final position error at most
`8·2⁻⁵²·s·T + 2⁻¹⁰⁰⁰`.

`specs.Rounded` says which words. The three cases of the spec (direct ramp, cruise, root of `B`) are decided on the
exact input, and each phase is the last word that keeps the exact peak or the exact distance within the optimum's. A
refusal means that T* is above 7000 s or that exactly these words sum past it. It is the `ensures` of `motion::solve`,
published.

`specs.Answer` alone accepts wrong programs. One stands still for the optimal duration when the move is shorter than
`8·2⁻⁵²·v_max·T`, because `Safe` measures the end errors by `v_max`. Another refuses a move of exactly 7000 s.
[Both are proved](../../tests/attacks/position_jerk_state/src/lib.rt) against that clause, with the proofs that the new
clauses refuse them. The second one meets only the `optimal` of before 2026-12-24: `specs.Refused` now names the phases too.

`specs.Rounded` leaves nothing open for one sign. [Only.antt](../../tests/attacks/position_jerk_state/proofs/Only.antt) proves that two profiles it admits for one
displacement `e` and one sign are the same words. With different signs the move is exactly the direct ramp, written as the first or as
the second ramp; then only a hold after a rise that stops below the full acceleration may differ, by at most `2⁻⁵⁰` of that
rise. So no answer with swapped phases, a wrong sign or a changed rise meets the contract. This needs the exact
`specs.RampPicked` and `specs.Settled`, which say when the floor on the velocity changes the first hold.

* `Safe` gives finite fields, nonnegative phases, a total T of at most 7000 s, zero time for identical states, the
  acceleration within `(1 + 2⁻⁵¹) a_max`, the velocity at the peak and at the end within `(1 + 2⁻⁵¹) v_max`, a final
  velocity error of at most `8·2⁻⁵²·v_max + 1e7·2⁻¹⁰⁷⁴·max(1, v_max)` and a final position error of at most
  `8·2⁻⁵²·v_max·T + 8·2⁻¹⁰⁷⁴·max(1, v_max)`. All are exact real quantities of the returned fields. Its
  [`safe_motion` corollary](proofs/Bridge.antt) applies the seven-phase proof to the returned durations and computed
  endpoints, which establishes the limits throughout and zero final acceleration.
* `Fastest` compares the exact duration sum T with the attained real minimum T*, to
  `|T − T*| ≤ 2⁻⁵²·T* + 4·2⁻¹⁰⁷⁴`. T* is the minimum for the displacement asked for or, next to a jump of T*, for that
  of the direct ramp (the next section). [Envelope.antt](proofs/Envelope.antt) integrates the bounds on an arbitrary
  competitor, [Optimum.antt](proofs/Optimum.antt) attains the bound with a seven-phase motion and shows that nothing
  is faster, and [Bridge.antt](proofs/Bridge.antt) places the solver's words next to it, including the mirrored
  orientation. The spec explains the correspondence with Lean's `PositionJerkState1D.fastest_isLeast`.

The crate has no axioms or exempt modules.

## Next to a jump of the least time

A displacement computed in binary64 often lies a rounding error past the direct ramp's, where the least motion is a long
detour. The spec lets the solver answer for the ramp's own displacement there. `pjstate 0.3 0.1 0.2 1 0.1
0.1` takes 2 s this way, and 6.24 s without it.

`exactly` in [check.rt](src/check.rt) is the solver without the tolerance. `fastest` returns its answer unless `aside` in
[guess.rt](src/guess.rt) estimates that the displacement `d` lies past the jump by less than the bounds below,
with both velocities of the same sign. Then `nearby` also solves for `e`, the ramp's displacement rounded to the next binary64 number across
the jump. It takes that answer only if the exact tests of [near.rt](src/near.rt) pass:

* The direct ramp's displacement `D₀` lies between `d` and `e` (`Jump`): the exact comparison `d0_cmp` puts `d` strictly past it
  and `e` not.
* `D₀` lies between `e` and the next binary64 number `x` on the side of `d` too. So `e` is `D₀`, rounded.
* `e` is a rounding error away, at most `2⁻⁴⁹ (|from| + |to|)` and at most `2⁻¹⁰ |d|` (`Rounding`). `between` takes
  the two positions for this, and `fastest` is the move from 0 to `d`.
* The phases end within the tolerance of `d`, `e` lies within it, and `d` is not 0.
* The time `t` satisfies `t(1 + 2⁻⁹) + 2⁻¹⁰⁰⁰ ≤ b`, where `b` is the time of the exact answer for `d`, or 7000 s if that
  is a refusal. The same holds with the answer for `x`: the least time jumps by that much.

[Near.antt](proofs/Near.antt) proves that this suffices. The limits, the final velocity and the final acceleration do not
depend on the displacement, so they carry over from the answer for `e`. The exact answer or refusal for `d` gives a time of
at least `b` that is within the duration bound of T*, or a T* above 7000 s. The `2⁻⁹` covers that rounding and leaves the
`(1 + 2⁻¹⁰) t` that the spec asks of every motion for `d` and for `x`. Nothing is claimed about the estimate: a wrong one can only miss
a nearby answer or cost time.

## Arithmetic and search

Each input is decoded as an exact dyadic rational over 64-bit limbs, with the arithmetic of [`ramps`](../ramps/NOTES.md#arithmetic).
The `size` clauses state the sum of the operands' sizes, and the type invariant ties the stored exponents to that bound,
which is what rules out overflow.

[motion.rt](src/motion.rt) compares the input displacement with the direct ramp's exactly, including its square roots,
then searches the binary64 words for every duration: the rise and hold of each ramp, and the cruise. The hold uses the
rounded rise, so a zero hold in the real optimum can become positive. Each probe is decided exactly, so this
search has no tolerance test. The peak velocity is never rounded to a float first; the spec says why.

[guess.rt](src/guess.rt) estimates the words in floating point, and `pick` probes the estimate first, then takes
growing steps away from it, then bisects. The searches' contracts hold for any probe strictly inside the bracket, so
nothing is claimed about the estimates, and a wrong one costs only time. The estimates work in gap coordinates and
double-double next to the direct-ramp jump, and on a scaled copy of the problem for motions that would underflow.

**The 7000 s test.** `surely_short` settles most moves with no case analysis: the two ramps and the cruise last at
most `(4jv + 2a²)/(aj) + |D|/v`, and when that is at most 6999 s the answer is a profile. Otherwise `fits` decides
`T* ≤ 7000` exactly: the direct ramp by its own duration, a cruise by the lag of its two ramps behind `v_max`, and a
root below `v_max` by the displacement of the peak whose two ramps last 7000 s. Last, `within_time` adds the rounded
phases.

**The velocity floor.** Each rise is rounded down on its own, so the first ramp can fall further short of the peak
than the second, and a move ending at `vf = −v_max` could end below the floor `−(1 + 2⁻⁵¹) v_max`. For
`pjstate 1 -0.9999999999999999 -1 1 10 1.9999999999999991` the previous code ended `7·2⁻⁵³` beyond `v_max`. `settle`
checks the floor exactly when `vf < −v_max/2`, and if the ramps would end below it, searches again for the first
ramp's hold with the rounded rise.

## Running time

With the numbers of [`ramps`](../ramps/NOTES.md#arithmetic), on a native x86-64 machine (Xeon Gold 5218, 2.3 GHz), a call takes 26 µs on
average on 300 generated cases (141 µs with the crate's former numbers) and 21 µs on 300 cases of the whole range (189 µs).
The output is byte-identical on 47,212 cases. What follows was measured before that.

Measured, not proved, under x86-64 emulation on an Apple Silicon Mac. On the 20,046 generated cases (limits up to
`1e6`) a call takes 53 µs on average, against 49 µs for the previous binary on the same machine; the 8% goes into the
input checks and the two quick tests above. Every profile of those cases is byte-identical to the previous binary's.
The wider range has slower inputs that the previous binary refused: over 3,800 edge-heavy inputs of the range test
(`range_test.py range position_jerk_state`), the median answered call took 0.3 ms and the slowest 15 ms (a displacement of
`5e-17` next to a jerk limit just under `1e9`).

On a native x86-64 cloud machine the previous binary took about 90 µs on average (9.6 ms before its search and
arithmetic were reworked). That one took 35 µs a call end to end on a native x86-64 PC (another machine; [docs/benchmark.md](../../docs/benchmark.md)).

![Time per case by input class, before and after that rework](../../docs/media/pjstate-speed-light.png)

## Verification

`bazel build //position_jerk_state/...` passes on x86-64 Linux (under emulation on an arm64 Mac, in Docker) with the
pinned Rattle commit and compiler and Bazel 9.3.1, run directly rather than on a CI runner. The query for unproved
modules, axioms and proof-skipping targets is empty. Each of these changes makes the build fail: a cap of 7001 s in
the code; `2⁻⁵²` for `2⁻⁵¹` in the velocity limit; `2⁻⁵³` for `2⁻⁵²`, or `3·2⁻¹⁰⁷⁴` for `4·2⁻¹⁰⁷⁴`, in the
duration bound. The last three are false and not only unproved: the range test below uses up more than half of the
`2⁻⁵¹` velocity allowance, `D = 3 + 2⁻⁵¹, v0 = vf = v_max = 3, a_max = j_max = 1` exceeds the second bound, and
`D = 2⁻¹⁰⁷⁴, v0 = vf = 0.2501, v_max = a_max = j_max = 1` the third.

Run the following from the project root in the indicated Docker services. The Rattle service needs the Rattle
sources at `build/rattle-src`.

```sh
# rattle service
(cd rattle && bazel --host_jvm_args=-Xmx3g build --local_resources=memory=5000 //position_jerk_state/...)
python3 tests/range_test.py range position_jerk_state rattle/bazel-bin/position_jerk_state/position_jerk_state_cli
python3 tests/range_test.py edges position_jerk_state rattle/bazel-bin/position_jerk_state/position_jerk_state_cli
# py service
python tests/cases.py position_jerk_state > build/cases_pjstate.txt
# rattle service
rattle/bazel-bin/position_jerk_state/position_jerk_state_cli < build/cases_pjstate.txt > build/results_pjstate.txt
# py service
python tests/check.py position_jerk_state build/cases_pjstate.txt build/results_pjstate.txt --strict
python -m unittest discover -s tests -p 'test_*.py'
# host
docker compose -p verified-trajectories run --rm -T ruckig < build/cases_pjstate.txt > build/ruckig_pjstate.txt
# py service
python tests/check.py position_jerk_state build/cases_pjstate.txt build/ruckig_pjstate.txt --oracle --strict
python tests/range_test.py compare position_jerk_state build/cases_pjstate.txt build/results_pjstate.txt build/ruckig_pjstate.txt
```

Results on the built binary, using exact fractions:

- `range_test.py range position_jerk_state`: 58,711 cases at the edges of the range and across it, 27,120 of them
  refused for their duration and 45 as invalid, no failures. The largest shares of the bounds used were 0.999 of the
  velocity allowance over the limit, 0.50 of the final velocity error and 0.56 of the position error; the acceleration
  never exceeded `a_max`. The worst duration error was `0.991·2⁻⁵²·T*`, among durations above 1e-290 s.
- `check.py position_jerk_state --strict`: all 20,046 profiles of the corpus pass the strict rational checks, and they
  are byte-identical to the previous binary's. The 424 edge cases of `range_test.py edges position_jerk_state` pass.
  The checker compares rational time probes with T* exactly by evaluating the displacement envelope at each probe.

The comparison with Ruckig over the current range is in [docs/ruckig-comparison.md](../../docs/ruckig-comparison.md). The figures below are
from the earlier corpus and its narrower range. On it, `range_test.py compare position_jerk_state` evaluates T* with 80-digit Decimal arithmetic after an exact
branch decision and divides the absolute error by the binary64 spacing at T* rounded to binary64; just below a power
of two, rounding up can double the spacing. The largest error was 1.725251 ulp for this binary (`pj18363_random`);
the profiles are the ones measured before. Ruckig's largest, outside the four known differences in the spec, was
50.720733 ulp (`pj17296_random`). Among the four is a zero T* where Ruckig returns a loop, which makes its error in
ulps about 10³²⁴.

**What a small distance can lose.** The position allowance scales with `v_max·T`, at most about `0.0125` at
`v_max = 1e9`, `T = 7e3`, so for a target closer than that it is larger than the distance asked for. The earlier
long-reversal example `pjstate 1 -1000000 -1000000 1000000 1e-6 1e-6`, which missed by 181, is now refused for its
duration.

**The answers next to a jump** (2026-12-24, native x86-64). Three aimed runs of `tests/stress_states.py` accepted 15,212 nearby
answers in 259,049 cases by the second rule of that day (the spec tells the difference), and refused no row. In its `jump` mode, targets as a replanning
controller gives them, 58,536 of 113,871 cases lie past the jump, and Ruckig, which ends next to the target there, is quicker in 27.
Those keep the detour: past the jump by more than 4/5 of the smaller bound, or with a very short ramp, where a displacement
that far away takes a longer motion itself.
