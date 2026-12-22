# scurve: velocity control of one axis under acceleration and jerk limits

> **Range and bounds covered by this proof.** This crate's proof and binary cover the earlier spec: limits in
> `[1e-6, 1e6]`, `v0, vf ∈ [-2e3, 2e3]`, `t_f ∈ [1e-9, 1e13]`, `0 ≤ t ≤ 1e13`, `|k| r ≤ (1 + 1e-12) a_max`,
> `|v0 + k r (t − r) − vf| < 1e-8`, feasibility margin `1 + 1e-12`, code padding `1.0000000000005`, and duration
> bound `8·2⁻⁵²·T* + 2⁻¹⁰⁷⁴`. The linked spec now states the target range (limits `[1e-6, 1e9)`, duration at most
> `7e3 s`, errors otherwise) and relative/ulp bounds; this binary does not yet implement them.

This package implements the earlier range and bounds of `spec/jerk-velocity-1dof.md` (see the note above). It was written from that spec alone (clean room).

## What is implemented

- `src/motion.rt` (Rattle dialect), every function `#[total]`:
  - `with_duration(t_f, v0, vf, a_max, j_max) -> Option<Profile>`:
    - If `v0 == vf`, it returns `Some(t_f, 0, 0)`.
    - Otherwise it takes the ramp `r = min(fl(a/j), fl(t_f · 0.49999999999999994))` and the jerk
      `m = Δv / (r (t_f − r))`.
    - It returns `None` when `m > fl(j · (1 + 5e-13))`. Otherwise `k = ±min(m, j)`, with `1e-300` used
      when `m` underflows to 0.
  - `fastest(v0, vf, a_max, j_max) -> Profile`:
    - If `v0 == vf`, it returns the zero profile.
    - Otherwise the closed form gives a candidate:
      - triangle: `r = √Δv / √j`, `t = 2r`;
      - trapezoid: `t = Δv/a + a/j`, `r = a/j`, or `t/2` if that is smaller.
    - It returns `(t, r, ±j)`, choosing the sign of the velocity change. The proof of
      `candidate` now establishes the limits and endpoint bounds directly. This removes
      the runtime acceptance test and its conservative, potentially slow fallback.
  - `run_case` checks the input ranges, then dispatches: `t_f = 0` goes to `fastest`, a `t_f` in
    `[1e-9, 1e13]` goes to `with_duration`, and anything else gives `None`.
- `src/main.rt` handles the text protocol (unverified I/O, as the spec allows):
  - It skips blank lines and lines whose first non-whitespace character is `#`.
  - It prints `id ok t r k v_end 0`, with `v_end = v0 + (k*r)*(t-r)` in f64, or `id none 0 0 0 0 0`.

## The contracts, as stated in the code (`specs/Lib.antt`)

- `Inputs v0 vf a j`: finite, `v0, vf ∈ [-2e3, 2e3]`, and `a, j ∈ [1e-6, 1e6]`, with the bounds being the
  binary64 encodings of the literals. `Duration t`: `t ∈ [1e-9, 1e13]`.
- `fastest` ensures `Shape v0 vf a j result`, `AtRest v0 vf result` (`v0 = vf → t = 0`)
  and `Optimal v0 vf a j result.0` (items 6–7).
- `with_duration` ensures three things:
  - `Accepted`: on `Some p`, `p.t ≡ t_f` and `Shape … p`.
  - `Feasible → IsSome`, where `Feasible` is `Δv ≤ C`.
  - `Infeasible → IsNone`, where `Infeasible` is `(1 + 1e-12) C < Δv`.
  - Here `C = j R (t_f − R)` and `R = min(t_f/2, a/j)`, all over the exact reals.
- `Shape` means that all three fields are finite and `Guarantees` holds over the reals:
  - `|k| ≤ j` and `|k| r ≤ (1 + 1e-12) a`;
  - `0 ≤ t ≤ 1e13` and `0 ≤ 2r ≤ t`;
  - `v0 = vf → r = 0 ∧ k = 0`;
  - `|v0 + k r (t − r) − vf| < 1e-8`;
  - `a_end = k r + 0·(t − 2r) − k r = 0`;
  - `v0 < vf → k > 0` and `vf < v0 → k < 0`.

  Together these are items 2–5 of the spec's safety proof. Item 1 (safe, total, finite fields) comes from
  `#[total]`, the NaN goals and the `IsFinite` fields. Velocity is monotone because `k` has the sign of
  `vf − v0`, `r ≥ 0` and `t − 2r ≥ 0`, so every phase's acceleration has that sign.

## Optimality

The `optimal` clause of `fastest` quantifies over real paths, so the function uses
logic level at least 1. `specs/Motion.antt` defines `Changes` using acceleration and
velocity on every subinterval. The spec explains how integrating any Lean motion
gives such a path. In `proofs/Motion.antt`, `area` bounds the velocity change by
integrating affine bounds on three intervals. `least` uses that estimate first at
half the competing duration and then, for a trapezoid, at the saturation time.
`longer` takes the smaller quadratic root and `profile` constructs a path at that
duration. Together `triangle-least` and `trapezoid-least` prove attainment and
feasibility exactly from the minimum onward.

`Kin.rounded` uses the binary64 input format to prove a relative error bound on
the change even when subtraction gives a subnormal. `Roots` bounds the squared
ramp and `Trapezoid` handles clipping at half the total time. `Close` handles
all four combinations of rounded and exact branch choices. `Optimal.optimal`
lifts those bounds to the same real minimum `T*`, proving
`|t − T*| ≤ 8·2⁻⁵² T* + 2⁻¹⁰⁷⁴`. The zero-change branch has exact time zero.

## Verification

Run the following inside the respective Docker services from the project root.
The checker compares exact rational capacities at the two ends of the allowed
interval for `T*`, avoiding a rounded square root.

```sh
# rattle
(cd rattle && bazel --host_jvm_args=-Xmx3g build --local_resources=memory=5000 //scurve/...)
# py
python tests/cases_duration.py jerk --profiles > build/cases_scurve.txt
# rattle
rattle/bazel-bin/scurve/scurve < build/cases_scurve.txt > build/results_scurve.txt
# py
python tests/check_profiles.py scurve build/cases_scurve.txt build/results_scurve.txt --strict
python -m unittest discover -s tests -p 'test_*_checker.py'
```

The theorem and verdict passed without axioms or exemptions. Halving the relative
allowance in `Motion.Accurate` made the theorem fail in `Optimal.accurate`.
All 40,273 results passed the strict checker and matched the previous binary
byte for byte. Across the 20,112 fastest cases with nonzero change, the largest
distance from the closed form was 2.14 ulp (`j16808`, 100-digit decimal calculation).

Even the smallest nonzero binary64 change gives a normal `T*` in this domain,
since the triangle time is at least `2 √(2⁻¹⁰⁷⁴ / 10⁶)`. The checker regression
uses a rational change of `η²` at unit limits to exercise the allowance at `T* = 2η`.
