# Spec: braking, one axis, under velocity, acceleration and jerk limits

The safety guarantee behind a protective or emergency stop: **from any state within the limits, the axis can
come to rest within the limits, in at most a time known in advance.**

## The state and the limits

The axis moves at velocity `v0` with acceleration `a0`, under `|v| ≤ v_max`, `|a| ≤ a_max` and `|jerk| ≤ j`,
all positive. The state is **within the limits** when

- `|v0| ≤ v_max` and `|a0| ≤ a_max`, and
- `a0² ≤ 2 j (v_max − |v0|)`.

The last condition is Ruckig's: with less room than that, the acceleration can't be brought back to 0 before the
velocity passes `v_max`, whatever the controller does.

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
[`Brake.lean`](../lean/Trajectories/Brake.lean). The proof constructs the stop in two phases: bring the acceleration to 0 at full jerk (at most `a_max / j`), then
the jerk-limited S-curve to rest (at most `v_max / a_max + a_max / j`).

## The time-optimal stop (ROADMAP 3.1)

From `(v0, a0)`, every stop of duration `T` has its acceleration between two envelopes. The jerk limit and the two
end values `a(0) = a0` and `a(T) = 0` force

    H_T(s) = max(−a_max, a0 − j s, −j (T − s))  ≤  a(s)  ≤  G_T(s) = min(a_max, a0 + j s, j (T − s))

So a stop of duration `T` needs `T ≥ |a0| / j` and `∫ H_T ≤ −v0 ≤ ∫ G_T`. **The optimal stop time `T_opt` is the
least such `T`, and the stop that achieves it is an envelope itself.** Proved in Lean: `Brake.Stops.allowed` and
`Brake.optimal_stop`. At `T_opt` one of the two inequalities is
an equality. Its envelope keeps the velocity within `±v_max` because the state is within the limits: the velocity
rises by at most `a0²/2j` first, then moves monotonically to 0.

[`tests/stop_opt.py`](../tests/stop_opt.py) finds `T_opt` numerically: exact integrals of the piecewise-linear
envelopes, then bisection. It matches Ruckig's time-optimal stop on all 20,000 states, to a relative `1.8e-9`,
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

## Inputs

`stop` requires finite f64 inputs. Range endpoints are the binary64 encodings of the
literals. Interpret the state inequalities over the reals using the exact values denoted by
the inputs.

| Input | Range or condition |
|---|---|
| `v_max, a_max, j` | `L_LO .. L_HI`, with `L_LO = 1e-6` and `L_HI = 1e6`, inclusive |
| `v0, a0` | `|v0| ≤ v_max`, `|a0| ≤ a_max`, and `a0² ≤ 2j(v_max - |v0|)` |

Zero and subnormal state components are allowed. The positive lower bounds avoid division
by zero in the ramp and time bound. Products and squares for the state and envelope
formulas fit in binary64, with underflow possible near rest. Throughout the domain,
`T_stop = v_max/a_max + 2a_max/j < 3.001e12 < T_HI = 1e13`.

## What `stop` guarantees

Phase 1, proved first. Comparisons of polynomials and tolerances below are over the reals
using the exact values denoted by the binary64 inputs and fields. Decimal tolerances are exact.

1. **Safe:** `#[total]`, terminates without panicking and returns finite fields.
2. **Within limits:** every `|ji| ≤ j` exactly. At every instant
   `|a(s)| ≤ (1 + 1e-12)a_max` and `|v(s)| ≤ (1 + 1e-12)v_max`. Rounded phase
   times can move an acceleration switch and change the integrated velocity, including
   at a state with zero headroom. The relative allowances cover these effects. Acceleration
   extrema are at phase endpoints. Velocity extrema are at endpoints or interior zeros
   of acceleration.
3. **Sensible duration:** every `di ≥ 0` and `T ≤ T_stop < T_HI`, exactly. At
   `v0 = a0 = 0` all durations are zero. Rounding each exact construction duration
   downward is one way to preserve the bound on the real sum.
4. **Reaches rest:** `|v_end| < 1e-8` and `|a_end| < 1e-8`.

Phase 2, proved later:

5. **Real optimality:** `Brake.optimal_stop` proves that the envelope time `T_opt`
   above is attained and is least among all real stops. `Brake.exists_stop`
   bounds it by `T_stop`.
6. **Float optimality:** `|T - T_opt| ≤ 8·2⁻⁵² T_opt + 4η`, where `η = 2⁻¹⁰⁷⁴`.
   The additive term allows underflow when several phase durations are rounded separately.

The exact envelope can also be constructed from the input state. Let
`w = v0 + a0 |a0|/(2j)`, the velocity after removing the initial acceleration at full
jerk. When `w = 0`, that ramp alone stops the axis, including the zero-time case at rest.
Otherwise take `σ = -sign(w)`, `b = σ a0`, `q = -σ j v0 + b²/2` and
`p = min(a_max, sqrt(q))`. In the coordinate with sign `σ`, ramp from `b` to `p`
in `(p-b)/j`, hold at `p` for `(q-a_max²)/(j a_max)` if `q > a_max²` (zero
otherwise), then ramp to zero in `p/j`. The real jerks are `σ j, 0, -σ j`.
The sum of these durations is `T_opt`.

## The program, for tests

The binary `brake` reads whitespace-separated lines, skips blank lines and lines whose first
nonwhitespace character is `#`, and writes one result with the same ID per case.

```
in:   id brake v0 a0 a_max j v_max
out:  id ok d1 j1 d2 j2 d3 j3 d4 j4 v_end a_end
```

Starting with the input `v0, a0`, for each phase in order compute
`next_a = a + ji*di`, then `next_v = v + (a + next_a)*(di*0.5)`, then assign
`a = next_a, v = next_v`. Use one f64 round-to-nearest, ties-to-even per operation
and no fused operations. Report the resulting `v_end, a_end`. Write numbers with
shortest round-trip or 17 significant digits. I/O and parsing are outside the verified
function.

## Checked by tests

[`tests/brake.py`](../tests/brake.py) draws 20,000 random states within the limits and runs Ruckig's
time-optimal stop (velocity interface, target velocity and acceleration 0):

- No optimal stop exceeds `T_stop`, and the worst uses **99.95 %** of it: the bound is tight, so it is the
  worst-case stopping time and not only a safe overestimate.
- The two-phase stop of the proof is at most **1.67×** as long as the optimal stop. Proving the optimal stop
  itself, and the matching lower bound, are next.

`tests/check_profiles.py brake CASES RESULTS` strictly checks the binary's rows, recomputes
the end values, and checks the real whole-profile limits, total time bound, endpoints and
optimal envelope time with rational arithmetic. `tests/brake.py cases --profiles` includes
the limit corners, zero and subnormal states, and states with tight velocity headroom or
at the switch between the two stopping envelopes.
