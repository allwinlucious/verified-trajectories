# Position control from any state

The crate meets [the spec](../../spec/position-state-1dof.md) over its whole range: any finite displacement, limits in
`[1e-6, 1e9)`, end velocities within the velocity limit, moves of at most `7e3 s`, and everything else rejected with
`ErrorInvalidInput` or `ErrorTrajectoryDuration`.

The binary reads `id pstate D v0 vf v_max a_max` and prints `id ok d1 d2 d3 k p_end v_end`, or the error name
followed by six zeros. The accelerations are `k, 0, -k`. The last two fields let the checker reproduce the CLI's
binary64 replay from `(p, v) = (0, v0)`. There is no `with_duration` solver; the spec explains why a prescribed
feasible duration does not fit this profile format (its last acceleration is fixed to `−k`).

The code and proof are `velocity_state`'s, carried over by the substitution `(v, a, jerk) → (p, v, accel)`:
position, velocity and acceleration here play the roles velocity, acceleration and jerk play there, one derivative
lower, with the displacement given directly instead of as a velocity change.

## What the proof covers

[`fastest`](src/check.rt) is total on any five binary64 words; it has no precondition. Its contract,
`specs.Answer`, says which answer each input gets:

* `ErrorInvalidInput` exactly when the words are not valid inputs (`specs.Inputs`).
* `ErrorTrajectoryDuration` for a valid input only when the least duration T* over all real motions is above
  7000 s.
* A profile only for a valid input, with `Safe` and `Fastest`, and then T* is at most 7000 s.

Together the last two make the refusal exact in both directions. Parsing, printing and the diagnostic replay are
outside the contract.

* `Safe` gives finite fields, nonnegative phases, a total T of at most 7000 s and zero time for an already-reached
  target state (`D = 0`, `v0 = vf`). It bounds the velocity at the endpoints of every linear phase by
  `(1 + 2⁻⁵¹) v_max`, the final velocity error by `2⁻⁵¹·v_max` and the final position error by
  `4·2⁻⁵²·v_max·T + 8·2⁻¹⁰⁷⁴·max(1, v_max)`. All are exact real quantities of the returned fields. The final
  velocity bound has no underflow term, so it is slightly tighter than the spec's.
* `Fastest` compares the exact duration sum T with the attained real minimum T*. In [Motion.antt](lemmas/Motion.antt),
  `least` integrates affine velocity bounds to compare a three-phase witness with every admissible competitor.
  [Bridge.antt](proofs/Bridge.antt) constructs the witness times and reflects both the witness and competitors when
  the first acceleration is negative. The spec explains the correspondence with Lean's
  `PositionState1D.fastest_isLeast`.

One more clause, `exact`, says which profile it is, since `Safe` and `Fastest` alone also admit wrong ones: for a small move
under a large limit, standing still for the optimal duration or moving backwards.
[`tests/attacks/position_state`](../../tests/attacks/position_state/src/lib.rt) proves that such programs meet `Answer`, and that the new
clause refuses them. `between` promises the same over its exact displacement (`WordsAt`).

It holds for one displacement `e`: the one asked for or, across a jump of T*, one a rounding error of
the move away, when every motion for the one asked for takes at least `(1 + 2⁻¹⁰) T` (`specs.Aside`). For this one `e` it says:

* `LeastAt`: `e` has a least time, at most 7000 s, and T is that time up to rounding.
* `ExactAt`: real phase times that reach the target exactly and sum to T*, and each returned word is
  its phase time rounded down, so the next word is already above it. `under` in
  [Bridge.antt](proofs/Bridge.antt) proves that strict part from the search's `Bracket`.
* `PinnedAt`: the direction flag, and `Picked` from `ramps`, which leaves one word for each phase.

## Arithmetic

The exact arithmetic and the search are in [`ramps`](../ramps/NOTES.md), which this crate shares with
`velocity_state`. Inputs are dyadic rationals over 64-bit limbs. The exact comparison of q with the larger endpoint
squared preserves the direct-ramp branch even when cancellation leaves only a subnormal residual.

`solve` in [motion.rt](../ramps/src/motion.rt) first decides exactly whether T* is above 7000 s. With `b`, `c` the end
velocities (negated when the first acceleration is negative), `v` and `a` the limits, `q` the squared peak and `s = 7000 a`:

| Shape | Longer than 7000 s when |
|---|---|
| direct ramp, `q ≤ max(b, c)²` | `2 max(b, c) − b − c > s` |
| two ramps, `q ≤ v²` | `w = s + b + c` is negative, or `w² < 4q` |
| ramp, hold, ramp | `v² − v (b + c) + q > s v` |

It then searches nonnegative binary64 words from zero to the encoding of 2⁴⁴ for each phase time. Each probe is one
exact comparison: for triangular ramps it compares the squared peak velocity with q after checking its sign, and for
the direct ramp, saturated ramps and hold it is linear. A floating-point [guess](../ramps/src/guess.rt), about which
nothing is claimed, chooses where to probe, so a phase usually takes two comparisons. The solver has no tolerance
test.

## Errors

Each phase duration is the largest word not above its ideal time, so the returned total never exceeds T* (and so
never exceeds 7000 s). `spacing` bounds the gap to the next word by `2⁻⁵²` times the word, or by the subnormal
spacing `2⁻¹⁰⁷⁴`; one of the two, not their sum.

* **Duration.** `|T − T*| ≤ 2⁻⁵² T* + 3 · 2⁻¹⁰⁷⁴`.
* **Velocity.** `a` times a ramp's rounding is at most `2⁻⁵¹ v` (`miss`): `a t ≤ 2v`, and in the subnormal case
  `a · 2⁻¹⁰⁷⁴` is far below `2⁻⁵¹ · 10⁻⁶`. The peak is not exceeded before the last ramp, and the end can pass the
  limit by at most one ramp's rounding.
* **Position.** `defect` writes the error as the three roundings times velocities that are at most `v`, plus `a`
  times the first rounding times the later phases. The proof's sum is at most `3·2⁻⁵²·v·T + 3·2⁻¹⁰⁷⁴·v`, inside
  the spec's bound.

## Running time

With the present numbers of [`ramps`](../ramps/NOTES.md#arithmetic), on a native x86-64 machine (Xeon Gold 5218, 2.3 GHz), a call takes 5.9 µs on
average on 300 generated cases (9.8 µs with the former ones) and 5.1 µs on 300 cases of the whole range (14.2 µs). The output
is byte-identical on 41,208 cases. The rest of this section was measured before that.

End to end, including reading and writing text, on the 20,352 generated cases:

| Where measured | Before | Now | Ruckig harness |
|---|---:|---:|---:|
| x86-64 cloud machine (Modal, gVisor, CPU not reported) | 259 µs | 6.8 µs | 6.7 µs |
| AMD Ryzen 7 9850X3D, native ([benchmark](../../docs/benchmark.md)), startup included | 150 µs | 2.9 µs | 2.7 µs |
| Apple Silicon Mac, x86-64 emulated in Docker | 199 µs | 3.2 µs | not measured |

Medians of 9 runs on the cloud machine and 7 on the Mac, less the run on empty input, and of 5 on the Ryzen. The output is byte-identical
to the previous binary's, here and on 243,673 edge and extreme inputs, where the average call takes 4.1 µs
under emulation. The slowest inputs found take about 62 µs (previous binary: 1.1 ms): changes of `5e-324`
beside end values near `1e-140`, whose guess underflows. Nothing here bounds the time of a call.

A call runs about 14,000 instructions (the previous binary about 1.7 million). Roughly two fifths are limb
arithmetic, a third allocating and freeing its vectors and a tenth reading and writing text, so going much lower
would take fixed-size numbers or a proved floating-point filter in place of exact probes.

## Verification

`bazel build //position_state/...`, which also proves `ramps`, passes on x86-64 Linux (under emulation on an arm64 Mac, in Docker)
with the pinned Rattle commit and compiler and Bazel 9.3.1, run directly rather than on a CI runner. The query for unproved
modules, axioms and proof-skipping targets is empty. Each of these changes makes the build fail: a cap of 7001 s in
the code; checking `v0` twice and `vf` never; `2⁻⁵²` for `2⁻⁵¹` in the velocity limit or in the final velocity
allowance; `2⁻⁵²` for `4·2⁻⁵²` in the position allowance; `2⁻⁵³` for `2⁻⁵²`, or `2·2⁻¹⁰⁷⁴` for `3·2⁻¹⁰⁷⁴`, in
the duration bound.

Run the following from the project root in the indicated Docker services. The Rattle service needs the Rattle
sources at `build/rattle-src`.

```sh
# rattle service
(cd rattle && bazel --host_jvm_args=-Xmx3g build --local_resources=memory=5000 //position_state/...)
python3 tests/range_test.py position_state rattle/bazel-bin/position_state/position_state_cli
python3 tests/range_test.py edges position_state rattle/bazel-bin/position_state/position_state_cli
# py service
python tests/cases.py position_state > build/cases_pstate.txt
# rattle service
rattle/bazel-bin/position_state/position_state_cli < build/cases_pstate.txt > build/results_pstate.txt
# py service
python tests/check.py position_state build/cases_pstate.txt build/results_pstate.txt --strict
python -m unittest discover -s tests -p 'test_*.py'
# host
docker compose run --rm -T ruckig < build/cases_pstate.txt > build/ruckig_pstate.txt
# py service
python tests/check.py position_state build/cases_pstate.txt build/ruckig_pstate.txt --oracle --strict
# rattle service
python3 tests/range_test.py compare position_state build/cases_pstate.txt build/results_pstate.txt build/ruckig_pstate.txt
```

Results on the built binary, using exact fractions:

- `range_test.py position_state`: 47,891 cases at the edges of the range and across it, 22,986 of them refused for their
  duration and 35 as invalid, no failures. The largest shares of the bounds used were 0.80 of the velocity
  allowance over the limit, 0.96 of the final velocity error and 0.65 of the position error. The worst duration
  error was `0.985·2⁻⁵²·T*`, among durations above 1e-290 s. So the tighter `2⁻⁵²` velocity and position
  allowances and the `2⁻⁵³` duration bound listed above are false, not only unproved.
- `tests/check.py`: all 20,352 profiles of the corpus pass, and they are byte-identical to the previous binary's.
  The 24 edge cases of `range_test.py edges position_state` pass.

The comparison with Ruckig over the current range is in [docs/ruckig-comparison.md](../../docs/ruckig-comparison.md). The figures below are
from the earlier corpus and its narrower range. On it, `range_test.py compare position_state` evaluates T* at 100 decimal digits after an exact branch decision and
divides the absolute error by the binary64 spacing at T*. The largest error was 1.5621513 ulp for this binary
(`p10971`). Ruckig's worst over the same cases, excluding the known `D ≈ D_ramp` differences documented in the spec
and counted by the position-state oracle checker, is 133 ulp (`p06816`, as reported by `tests/check.py position_state … --oracle`); including those known
differences its largest raw error is on a case where it returns the direct-ramp duration at the jump discontinuity.

## Near a jump of `T*`

Where the two velocities have the same sign, `T*` jumps just past the direct ramp. The spec's "Near a jump of `T*`" allows the answer
for a displacement `e` a rounding error away there, on the near side of the jump. `exactly` is the solver without that rule and keeps
its contract. `ramps::guess::aside` estimates in floating point whether the displacement lies just past the jump, and nothing is
claimed about it: a wrong estimate only keeps the exact answer. `nearby` then solves for `e`, the displacement of the direct ramp rounded to the
next word away from 0 (`ramps::jump::ramp_word`, unproved; the tests below check it), and takes that answer only if these exact tests pass:

* `ramps::jump::closes`: the direct ramp lies between the asked displacement and `e` (`Jump`, compared as `2 j d` against
  `(b + c)|c - b|`), the two are at most `2⁻⁴⁹` of the two ends and `2⁻¹⁰` of the asked displacement apart (`Rounding`), and the phases and `e` lie within
  the end tolerance of it.
* The ramp also lies between `e` and the next word on the side of the asked displacement, so `e` is the ramp's own displacement, rounded.
* `ramps::jump::saves`, twice: the phases are shorter than the exact answer (or 7000 s) by more than 2⁻⁹ of their time, and shorter than the answer for
  that next word. So the least time jumps there by that much.

The proof is in `proofs/Near.antt`. The rule is of 2026-12-24 and the third one: the spec tells what the two before it let through. The wrong programs are in
[`elsewhere.rt`](../../tests/attacks/position_state/src/elsewhere.rt) and [`two_ends.rt`](../../tests/attacks/position_state/src/two_ends.rt).
