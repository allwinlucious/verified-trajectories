# Spec: braking, one axis, under velocity, acceleration and jerk limits

The safety guarantee behind a protective or emergency stop: **from any state within the limits, the axis can
come to rest within the limits, in at most a time known in advance.**

## The state and the limits

The axis moves at velocity `v0` with acceleration `a0`, under `|v| ≤ v_max`, `|a| ≤ a_max` and `|jerk| ≤ j`,
all positive. The state is **within the limits** when

- `|v0| ≤ v_max` and `|a0| ≤ a_max`, and
- `|v0 + a0 |a0| / (2 j)| ≤ v_max`.

The last condition says that the velocity is still within the limit once the acceleration is brought back to 0 at full
jerk. No controller can do that with less change of velocity, so there is no stop if it fails. The side matters: an `a0`
that speeds the axis up needs `a0² ≤ 2 j (v_max − |v0|)`, and one that slows it down needs only
`a0² ≤ 2 j (v_max + |v0|)`, so a state at `|v0| = v_max` may be braking already. The condition
is exact: **a stop within the limits exists from a state if and only if the state is within the limits** in this sense
(`Trajectories.Brake.exists_stop_iff` in Lean). It is the condition of
[position-jerk-general-1dof.md](position-jerk-general-1dof.md) and
[limits-and-durations.md](limits-and-durations.md).

An earlier version asked for `a0² ≤ 2 j (v_max − |v0|)`, whichever way `a0` points. That refused states that can stop:
at `v_max = 1`, `a_max = 10`, `j = 1000`, the state `v0 = 1`, `a0 = −10` is already braking and stops in 0.105 s. It also
refused states one rounding off the ramp that leaves a cruise at `v_max`.

A stop is an acceleration `a(t)` on `[0, T]` with `a(0) = a0`, `a(T) = 0`, `|a| ≤ a_max`, the jerk limit as
`|a(s) − a(r)| ≤ j · |s − r|`, the velocity `v0 + ∫₀ᵗ a` within `±v_max` at every instant, and velocity 0 at `T`.

## Guarantees

1. **A stop always exists:** for every state within the limits, there is a stop within the limits.
2. **Worst-case time:** it takes at most

   `T_stop = v_max / a_max + 2 · a_max / j`

   For `v_max = 1 m/s`, `a_max = 10 m/s²` and `j = 1000 m/s³`, that is 100 + 20 = **120 ms**.

3. **Limits at every instant,** not only at the end: velocity, acceleration and jerk stay within their limits
   throughout the stop.

Items 1 to 3 over the reals are proved in Lean: `Trajectories.Brake.exists_stop` in
[`Brake.lean`](../lean/Trajectories/Brake.lean), and `exists_stop_iff` proves that no other state has a stop. The proof
constructs the stop in two phases: bring the acceleration to 0 at full jerk (at most `a_max / j`), then the
jerk-limited S-curve to rest (at most `v_max / a_max + a_max / j`).

## The time-optimal stop (ROADMAP: braking)

From `(v0, a0)`, every stop of duration `T` has its acceleration between two envelopes. The jerk limit and the two
end values `a(0) = a0` and `a(T) = 0` force

    H_T(s) = max(−a_max, a0 − j s, −j (T − s))  ≤  a(s)  ≤  G_T(s) = min(a_max, a0 + j s, j (T − s))

So a stop of duration `T` needs `T ≥ |a0| / j` and `∫ H_T ≤ −v0 ≤ ∫ G_T`. **The optimal stop time `T_opt` is the
least such `T`, and the stop that achieves it is an envelope itself.** Proved in Lean: `Brake.Stops.allowed` and
`Brake.optimal_stop`. At `T_opt` one of the two inequalities is
an equality. Its envelope keeps the velocity within `±v_max` because the state is within the limits: if
`a0` points the other way, the velocity first moves to `v0 + a0|a0|/(2j)`, and from there or from `v0` it moves
monotonically to 0.

[`tests/check.py`](../tests/check.py) with `brake --oracle` finds `T_opt` numerically: exact integrals of the piecewise-linear
envelopes, then bisection. It matches Ruckig's time-optimal stop on all 24,749 states, to a relative `4.2e-9`,
which is the bisection's tolerance.

## The profile

`stop(v0, a0, v_max, a_max, j) -> Profile` returns this binary64 record:

```
Profile { d1: f64, j1: f64, d2: f64, j2: f64,
          d3: f64, j3: f64, d4: f64, j4: f64 }
```

In order, phases 1 through 4 hold jerk `ji` for duration `di`.
Start at `(v0, a0)`. In each phase with initial values `(v_i, a_i)`, at elapsed time
`s` the real acceleration is `a_i + ji s` and the real velocity is
`v_i + a_i s + ji s²/2`. Carry both end values into the next phase. Skip
zero-length phases. The real total time is `T = d1 + d2 + d3 + d4`. There is
no prescribed final position.

Four phases fit the construction in `exists_stop`: the ramp to zero acceleration,
followed by three phases of the velocity S-curve. Three phases suffice for an
optimal envelope, with a zero-duration fourth phase.

The jerks are `j1 = ±j`, `j2 = 0`, `j3 = −j1`, `j4 = 0` with `d4 = 0`, or all eight fields are zero
(`ensures shape`, `specs.Shaped`). The motion library's stop reads a profile as its own phases of jerk, hold and
opposite jerk ([library-and-online-loop.md](library-and-online-loop.md)), which is only right for this shape, so it is
part of the contract.

## Inputs

`stop` requires finite f64 inputs. Range endpoints are the binary64 encodings of the
literals. Interpret the state inequalities over the reals using the exact values denoted by
the inputs.

| Input | Range or condition |
|---|---|
| `v_max, a_max, j` | `L_LO ≤ limit < L_HI`, with `L_LO = 1e-6` and `L_HI = 1e9` (upper endpoint exclusive) |
| `v0, a0` | finite, `\|v0\| ≤ v_max`, `\|a0\| ≤ a_max`, and `\|v0 + a0\|a0\|/(2j)\| ≤ v_max` |

Zero and subnormal state components are allowed. `L_LO` is kept because the proof needs the
limits bounded away from zero: `limit-positive`, `inv-bound` (`≤ 1000100`), and `hold-denominator`
bound the reciprocals of the limits and of `j · a`; without a positive lower bound those divisions
and rounding bounds break. The old upper cap `1e6` and duration cap `1e13` are replaced by limits
below `1e9` and a maximum output duration of `7e3 s`. The real worst-case bound is now
`T_stop = v_max/a_max + 2a_max/j < 2.001e15 s` (the crude `3.001e15` bound is superseded; both are
far above `7e3`).

**Errors.** Non-finite inputs, a limit outside `[L_LO, 1e9)`, or a state outside the condition
`|v0| ≤ v_max`, `|a0| ≤ a_max`, `|v0 + a0|a0|/(2j)| ≤ v_max` are `ErrorInvalidInput`. For finite inputs and limits
in range, that error means that no stop within the limits exists (the clause `refused` of `stop`). If the least stop
duration exceeds `7e3 s`, the call is `ErrorTrajectoryDuration`; a returned profile has duration at
most `7e3 s`. The real existence theorem and `T_stop` bound over the reals do not depend on the
duration cap; the cap is an accepted-output rule for the solver.

**Range and bound status.** The `brake` crate implements and proves this spec: the range and errors above,
exact limits on `|a|` and `|v|`, `T ≤ T_stop` and `T ≤ 7e3 s`, the relative rest bounds with `75u` and `22u`, the rest
bounds relative to the stop, the full jerks, and the optimality bounds below (`u = 2⁻⁵³`). Whether the headroom condition holds and whether the least stop duration
exceeds `7e3 s` are decided in exact arithmetic when floating point is too close to tell
([`check.rt`](../rattle/brake/src/check.rt)). The `42u`/`11u` rest bounds remain unproved targets.

## What `stop` guarantees

The safety proof, proved first. Comparisons of polynomials and tolerances below are over the reals
using the exact values denoted by the binary64 inputs and fields. Decimal tolerances are exact.

1. **Safe:** `#[total]`, terminates without panicking and returns finite fields.
2. **Within limits:** every `|ji| ≤ j` exactly. The required bound is
   `|a(s)| ≤ a_max` and `|v(s)| ≤ v_max` exactly. Rounded phase times can move an acceleration switch and change the
   integrated velocity, including at a state with zero headroom; the proof must handle this without
   the old `1 + 1e-12` slack. Acceleration extrema are at phase endpoints. Velocity extrema are at
   endpoints or interior zeros of acceleration.
3. **Sensible duration:** every `di ≥ 0` and `T ≤ T_stop`, exactly; on an accepted output
   `T ≤ T_HI = 7e3`. At `v0 = a0 = 0` all durations are zero. Rounding each exact construction
   duration downward is one way to preserve the bound on the real sum; testing the finished phase
   times is another (see "Rounded to nearest, then tested" below). If the least stop exceeds
   `T_HI`, the call returns `ErrorTrajectoryDuration` instead.
4. **Reaches rest:** `|v_end| ≤ 75·2⁻⁵³·v_max + 4·2⁻¹⁰⁷⁴·max(1, v_max)` and
   `|a_end| ≤ 22·2⁻⁵³·a_max + 4·2⁻¹⁰⁷⁴·max(1, a_max)`, relative to the limits with
   limit-scaled underflow terms. These derived constants replace the fixed `1e-8` bounds, which
   are below one ulp at `1e9`; the observed worst cases are about `48u·v_max` and `13u·a_max`, and
   `42u`/`11u` (or `44u`/`12u`) are tighter targets for later proof/code tightening
   (`docs/wide-limit-bounds.md`).

The optimality proof is in AnTT, by the `ensures optimal` clause of [`stop`](../rattle/brake/src/motion.rt).
[`specs.Optimal`](../rattle/brake/specs/Lib.antt) uses the same real `T_opt` for both guarantees.

5. **Real optimality.** [`Motion.IsLeast`](../rattle/brake/specs/Motion.antt) gives an acceleration
   that stops the axis in time `T_opt` and proves `T_opt ≤ T'` for every real stop of duration `T'`.
   The contract also gives `T_opt ≤ T_stop`.
6. **Float optimality.** `specs.Accurate` requires `|T - T_opt| ≤ 8·2⁻⁵² T_opt + 4η`, where
   `η = 2⁻¹⁰⁷⁴`. The additive term allows underflow when several phase durations are rounded separately.

Guarantees 1 to 6 alone admit a wrong program. Guarantee 4 is relative to the limits, so with `v_max` near `1e9` an axis
may end at `8.3e-6 m/s`, and guarantee 6 speaks only of the duration. From `v0 = 1e-7`, `a0 = 0` with `v_max = 999999999` and
`a_max = j = 1`, a program could return the optimal duration `6.3e-4 s` with every jerk 0, and the axis would keep its
`1e-7 m/s` and never brake. [`tests/attacks/brake`](../tests/attacks/brake) proves that such a program meets all six. So
two more clauses hold the answer to the size of the stop itself:

7. **At rest relative to the stop** (`ensures stops`, `specs.Stopped`). With `u = 2⁻⁵³` and `a₁` the acceleration at the end of
   phase 1 (the peak):

   `|v_end| ≤ 75u · (|v0| + a0²/(2j)) + 2 · 2⁻¹⁰⁷⁴` and `|a_end| ≤ 12u · (|a0| + |a₁|) + 2 · 2⁻¹⁰⁷⁴ · j`

   `a0²/(2j)` is the velocity that the initial acceleration adds while it is brought to 0. The additive terms cover ramp times
   that underflow, and are below any input that is not subnormal. By the headroom condition `|v0| + a0²/(2j) ≤ v_max`, so the
   velocity bound also gives that of guarantee 4, up to the underflow terms.
8. **Full jerk** (`ensures full_jerk`, `specs.FullJerk`). Unless all four durations are 0, the jerks are exactly `±j, 0, ∓j`, and the
   fourth phase has no duration.

One more clause is about the bits and not about the motion:

9. **One result per input** (`ensures exact`). The result is a function of the arguments that the crate's specs define
   (`specs.answered`), refusals included. Reason: guarantees 1 to 8 are allowances, so two results could meet them all: the
   times may trade a rounding, and a hold time of 0 could be -0.0
   ([`signed_zero`](../tests/attacks/brake/src/wrong.rt)). So
   [equal input bits give equal result bits](determinism-and-running-time.md#deterministic). The clause adds no promise about
   the motion, and nothing is promised about bits across versions. Added on 2026-12-24.

AnTT's `Motion.Stops` uses Dedekind reals and computes velocity with the integral of acceleration
from 0 to each `t`. It asks for uniform continuity on `[0, T]` explicitly. Every Lean `Brake.Stops`
has it by the jerk inequality, so both integrals agree for every such motion. The comparison
includes accelerations of arbitrary shape, even though the optimal witness is piecewise linear.

The exact envelope can also be constructed from the input state. Let
`w = v0 + a0 |a0|/(2j)`, the velocity after removing the initial acceleration at full
jerk. When `w = 0`, that ramp alone stops the axis, including the zero-time case at rest.
Otherwise take `σ = -sign(w)`, `b = σ a0`, `q = -σ j v0 + b²/2` and
`p = min(a_max, sqrt(q))`. In the coordinate with sign `σ`, ramp from `b` to `p`
in `(p-b)/j`, hold at `p` for `(q-a_max²)/(j a_max)` if `q > a_max²` (zero
otherwise), then ramp to zero in `p/j`. The real jerks are `σ j, 0, -σ j`.
The sum of these durations is `T_opt`.

In [`proofs/Motion.antt`](../rattle/brake/proofs/Motion.antt), `optimal_stop_pos` proves the result
for `w ≤ 0` using the upper envelope `G` and the duration `T_pos` above. Integrating `a(s) ≤ G_T(s)`
gives the lower bound on every competing time. `optimal_stop_neg` reflects both velocity and
acceleration for `w ≥ 0`, and `optimal_stop_zero` gives the zero-time witness at rest.
This proves the least stop time directly. Lean's `Brake.optimal_stop` also characterizes it
as the least time satisfying `Allowed`. AnTT bounds the envelope duration itself by `T_stop`
in `T_pos_le_stop`, giving the existence guarantee of `Brake.exists_stop`.

[`Landing.lands`](../rattle/brake/proofs/Landing.antt) proves guarantees 2 to 4 from the tests of the phases rounded to
nearest, `Landing.lands-optimal` guarantee 6, and
[`Close.lands-stopped`](../rattle/brake/proofs/Close.antt) and `Close.lands-full` guarantees 7 and 8. What follows is the proof for the times rounded downward.

[`Area.choose`](../rattle/brake/proofs/Area.antt) proves that the rounded branch test selects
an optimal envelope, even when the rounded products cancel. Either envelope works at a tie.
[`Accuracy.scaled_time_accurate`](../rattle/brake/proofs/Accuracy.antt) bounds the relative
duration error by `15.5 · 2⁻⁵³` before undoing any scaling. It covers both sides of the
acceleration cap, including cases where rounding changes whether the profile has a hold.

[`Bridge.optimal`](../rattle/brake/proofs/Bridge.antt) connects the real witness to the returned
profile. Near rest the program multiplies acceleration and its limit by `k = 2⁶⁵⁰` and velocity
by `k²`. The real optimum scales by exactly `k` (`scale-time`). The hold is then zero, and
`aggregate` bounds the combined rounding error from scaling both ramp times back down by `4η`.

### Rounded to nearest, then tested

Rounding every phase time downward keeps the limits without a test, but it costs accuracy: each time is short by
several units in the last place, so the stop ends a little before rest, and the duration is typically 4 units of
`2⁻⁵² T_opt` from the least time. For this reason `stop` first tries phase times that are rounded to nearest, and returns
them only if a few tests prove guarantees 1 to 4 and 6 for exactly these numbers. In the coordinates of the
construction above, with `p' = b + j d1` for the returned `d1` and `u = 2⁻⁵³`, the tests give, over the reals:

- `0 < p' ≤ a_max`, and `b ≤ 0` or `b² ≤ q`, which on the last ramp of a stop, where the two agree up to rounding, is
  told by the sign of a compensated `q − b²`: the acceleration limit, and no velocity beyond the start's;
- `|p'² + p' j d2 − q| ≤ k u q`: the area under the acceleration is the velocity to remove;
- `|p' − j d3| ≤ 5u p'`: the last ramp ends at rest;
- `p' ≥ a_max (1 − c u)`, or `q − p'² ≤ 2·10⁻⁹ q`: the peak is the optimal one, or close enough to it that the
  time lost is of second order;
- `(d1 + d2 + d3) a_max j ≤ v_max j + 2 a_max²` and `d1 + d2 + d3 ≤ 7e3`: guarantee 3.

Here `k + c ≤ 15.4`, which leaves guarantee 6 unchanged. The tests run in floating point with room for their own rounding
([`quick.rt`](../rattle/brake/src/quick.rt), `sound`). Where they fail, and above `2e7 m/s²` or `2e7 m/s`, where one
rounding of a phase time can move the end by `1e-8`, nearby floats are tried in the same way. Only where that too is
too close to tell are the tests decided in exact arithmetic (`slow`). If no candidate passes, the times rounded
downward are returned as before, so an answer never depends on a test passing. That is the case for states near the
smallest floats, and for those a rounding past the last ramp of a stop, where the other first jerk is the right one.

## The program, for tests

The binary `brake_cli` reads whitespace-separated lines, skips blank lines and lines whose first
nonwhitespace character is `#`, and writes one result with the same ID per case. A line of another kind, with a column missing
or too many, or with a number that cannot be read stops the program with an error: a skipped case would go unnoticed.

```
in:   id brake v0 a0 a_max j v_max
out:  id ok d1 j1 d2 j2 d3 j3 d4 j4 v_end a_end
```

Starting with the input `v0, a0`, for each phase in order compute
`next_a = a + ji*di`, then `next_v = v + (a + next_a)*(di*0.5)`, then assign
`a = next_a, v = next_v`. Use one f64 round-to-nearest, ties-to-even per operation
and no fused operations. Report the resulting `v_end, a_end`. A rejected input writes its error and ten zeros
instead: `id ErrorInvalidInput 0 0 0 0 0 0 0 0 0 0`, likewise `ErrorTrajectoryDuration`.
Write numbers with
shortest round-trip or 17 significant digits. I/O and parsing are outside the verified
function.

## Checked by tests

[`tests/cases.py`](../tests/cases.py) with `brake` draws 20,000 random states within the limits and runs Ruckig's
time-optimal stop (velocity interface, target velocity and acceleration 0):

- No sampled optimal stop exceeds `T_stop`, and the longest relative to its bound comes within 0.0001 % of it.
- On these states the two-phase stop of `Brake.exists_stop` is at most **1.67×** as long as the optimal stop.

`tests/check.py brake CASES RESULTS --strict` checks the binary's rows, including which inputs
are rejected and with which error, recomputes the end values, and checks the real whole-profile limits,
total time bounds, endpoints and optimal envelope time with rational arithmetic. `tests/cases.py brake --profiles` includes
the limit corners, zero and subnormal states, and states with tight velocity headroom or
at the switch between the two stopping envelopes.
[`tests/range_test.py`](../tests/range_test.py) (`brake`) runs the binary at the edges of the accepted range, at
stops within a few ulps of `7e3 s`, and across the range, without Ruckig.
