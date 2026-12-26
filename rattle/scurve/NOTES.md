# scurve: velocity control of one axis under acceleration and jerk limits

This package implements [`spec/jerk-velocity-1dof.md`](../../spec/jerk-velocity-1dof.md) over its whole input
range, with its errors and relative accuracy bounds. It was written from that spec alone (clean room).

## What is implemented

`src/motion.rt` (Rattle dialect), every function `#[total]`:

- `fastest(v0, vf, a_max, j_max) -> Result<Profile, Error>` returns `(t, r, k)` with `k = 0` or `±j_max`.
  The duration and ramp come from `plan`:
  - `v0 == vf` is the zero profile.
  - Velocities beyond `±1e30` that differ, or a rounded change above `1e13`, are refused: the change is then
    far above what 7000 s can do.
  - Otherwise the closed form gives a candidate (triangle: `r = √Δv / √j`, `t = 2r`; trapezoid:
    `t = Δv/a + a/j`, `r = a/j`, or `t/2` if that is smaller).
  - A candidate above 6999 s is refused unless the exact test says the change fits in 7000 s. Rounding can
    carry an accepted duration just above 7000, so `t` is capped there.
- `with_duration(t_f, v0, vf, a_max, j_max) -> Result<Option<Profile>, Error>`:
  - It calls `plan` first, so a move whose least duration exceeds 7000 s is refused for every `t_f`.
  - `v0 == vf` returns `Some(t_f, 0, 0)`.
  - Otherwise it takes the ramp `r = min(a/j, t_f/2)` as rounded and the rate `m = Δv / (r (t_f − r))`.
    `m ≤ j_max` fits, `m > j_max (1 + 2⁻⁵⁰)` does not, and in between `exact::within` decides `Δv ≤ C`.
  - On success `k = ±min(m, j_max)`, or a tiny jerk when `m` underflows to 0.
- `run_case` checks the inputs, then dispatches: `t_f = 0` goes to `fastest`, a valid `t_f` to
  `with_duration`. Its errors are `ErrorInvalidInput` and `ErrorTrajectoryDuration`.

`src/exact.rt` compares `Δv` with `C = j R (t − R)` in integer arithmetic on the inputs' binary expansions.
`src/main.rt` handles the text protocol (unverified I/O, as the spec allows).

## The contracts (`specs/Lib.antt`)

- `Inputs v0 vf a j`: finite, and `a, j ∈ [1e-6, 1e9)`, the bounds being the binary64 encodings of the
  literals. `Duration t`: `t ∈ [1e-9, 7e3]`.
- `run_case` ensures `Answer`: the valid cases get the guarantees below, `ErrorInvalidInput` only for inputs
  outside the range, and `ErrorTrajectoryDuration` only for `t_f > 7000` or a least duration above 7000.
- `fastest` ensures `Fastest` (guarantees 1 to 4, `t = 0` when `v0 = vf`) and `OptimalResult` (6 and 7).
- `with_duration` ensures `Timed`: `Some` with `p.t ≡ t_f` and the guarantees, `Some` whenever `Δv ≤ C`,
  `None` whenever `Δv > (1 + 2⁻⁵⁰) C`.
- `Guarantees`, over the exact reals:
  - `|k| ≤ j` and `|k| r ≤ (1 + 2⁻⁵⁰) a`;
  - `0 ≤ t ≤ 7000` and `0 ≤ 2r ≤ t`;
  - `v0 = vf → r = 0 ∧ k = 0`;
  - `|v0 + k r (t − r) − vf| < 2⁻⁴⁹·Δv + 2⁻⁹⁰⁰`;
  - `a_end = 0`;
  - `v0 < vf → k > 0` and `vf < v0 → k < 0`.

- `Full` (`fastest`): for `v0 ≠ vf`, `|k| = j` and `|v0 + k r (t − r) − vf| ≤ 10·2⁻⁵³·Δv`, without the `2⁻⁹⁰⁰`.
- `Paced` (`with_duration`): for `v0 ≠ vf`, `r` is `min(t_f/2, a/j)` to within `2⁻⁵³`, and `|k|` is the jerk that this ramp needs
  (to within `4·2⁻⁵³`) rounded once, or `j` if that is less, or `1e-300` if it rounds to 0.
- `Measured` (`run_case`) is `Full` for `t_f = 0` and `Paced` otherwise.

  Item 1 of the spec (safe, total, finite fields) comes from `#[total]`, the NaN goals and the `IsFinite`
  fields. Velocity is monotone because `k` has the sign of `vf − v0`, `r ≥ 0` and `t − 2r ≥ 0`.

## The proofs

- `Exact` and `Capacity` prove the integer comparison; `Bits` ties bit literals to their values.
- `Rate` bounds the rounded rate within `2⁻⁵¹·Δv + 2⁻⁹⁵⁰`, and `With` turns that into the three decisions.
- `Reach` relates durations to capacities, including the refusal of huge and opposite velocities. `Plan` proves
  both the accepted answers and the refusals of `plan`.
- `Candidate`, `Trapezoid` and `Roots` bound the closed form; `Kin` bounds the rounded change.

### Optimality

`specs/Motion.antt` defines `Changes` using acceleration and velocity on every subinterval, so the contract
quantifies over real paths and the functions use logic level at least 1. In `proofs/Motion.antt`,
`triangle-least` and `trapezoid-least` prove attainment and feasibility exactly from `T*` onward. `Close`
handles all four combinations of rounded and exact branch choices, and `Optimal.optimal` lifts the bounds to
the real minimum: `|t − T*| ≤ 8·2⁻⁵² T* + 2⁻¹⁰⁷⁴`. The same `T*` justifies the duration refusal.

### Attacks on the contract

Without `full` and `paced`, an axis that stands still from 0 to `2⁻⁹⁰¹ m/s` met every clause, in `fastest` and in `with_duration`:
the change is smaller than the `2⁻⁹⁰⁰` in the end tolerance. [`tests/attacks/scurve`](../../tests/attacks/scurve/) proves that,
and that the new clauses refuse it. It also proves that the contract refuses, for every input, a motion more than `2⁻⁴⁹`
slower than any real one, a refusal where a real motion takes at most 7000 s, and a wrong verdict on the validity of the
input; and on one input each, standing still, a jerk that does nothing, twice the jerk limit, and `None` or a refusal where
there is an answer.

Those clauses fix the ramp of a fastest profile near `t/2` only to about a relative `7e-8`, because the end velocity barely
depends on it there; duration, end velocity and jerk are fixed to a few roundings.

**One result per input.** The clause `exact` of every function of `src/motion.rt`, and of `within`, says that the result is a
function of the arguments, defined in [`specs/One.antt`](specs/One.antt): the arithmetic of the program over the binary64
model, with `within` as a comparison over the rationals. The code is in the strict dialect, so the default tactic proves
all but two of these clauses; those two are in [`proofs/One.antt`](proofs/One.antt). The clauses say which bits come back from
this version, and nothing about motions. A program that answers with a jerk of -0.0 for a move from 0 to 0 met all the
older clauses (`signed_zero` in [`tests/attacks/scurve`](../../tests/attacks/scurve/src/attack.rt)); `exact` refuses it.
The recursions of `src/exact.rt` count their steps in the parameter `work`: `run_case_counted` takes at most 140,356, and
at most 70,178 without a requested duration (`quickest`), proved ([what a step is](../../spec/determinism-and-running-time.md#the-work-of-the-exact-numbers-in-a-stop)).

## Verification

Run the following inside the respective Docker services from the project root (the Rattle service needs
`build/rattle-src`; it also has `python3`).

```sh
# rattle
(cd rattle && bazel --host_jvm_args=-Xmx3g build --local_resources=memory=5000 //scurve/...)
python3 tests/cases.py scurve --profiles -n 40000 > build/cases_scurve.txt
rattle/bazel-bin/scurve/scurve_cli < build/cases_scurve.txt > build/results_scurve.txt
python3 tests/check.py scurve build/cases_scurve.txt build/results_scurve.txt --strict
# py
python -m unittest discover -s tests -p 'test_*_checker.py'
```

`bazel build //scurve/...` passes with its verdict, and the query for unproved modules, axioms and
proof-skipping targets is empty. Removing `2r ≤ t` from the ramp clamp, or passing the limits to `within` the
wrong way round, makes the build fail in the matching proof.

Tests on the built binary, using exact fractions: 86,430 cases for each of the seeds 1, 2 and 3 (edges and
errors of the range, and durations around capacity), no failures. On the seed-3 run the worst fastest duration
was 1.34 units of `2⁻⁵²` from `T*`, the peak exceeded `a_max` by at most `1.38u`, the endpoint missed by at
most `5.38u·Δv` (changes above `2⁻⁵⁰⁰`), and no accepted duration had `Δv` above `(1 + 1.73u) C`.

After `exact` was added the binary is the same file. It was run again on 20,063 cases of `tests/cases.py scurve`, on 60,000 small changes
under limits near `1e9` and `1e-6`, and by `tests/range_test.py scurve` on 46,430: no failures.

The comparison with Ruckig over this range is in [docs/ruckig-comparison.md](../../docs/ruckig-comparison.md).
