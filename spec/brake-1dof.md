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

## Checked by tests

[`tests/brake.py`](../tests/brake.py) draws 20,000 random states within the limits and runs Ruckig's
time-optimal stop (velocity interface, target velocity and acceleration 0):

- No optimal stop exceeds `T_stop`, and the worst uses **99.95 %** of it: the bound is tight, so it is the
  worst-case stopping time and not only a safe overestimate.
- The two-phase stop of the proof is at most **1.67×** as long as the optimal stop. Proving the optimal stop
  itself, and the matching lower bound, are next.
