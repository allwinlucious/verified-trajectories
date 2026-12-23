# Comparison with Ruckig

The [harness](../oracle/ruckig/) calls Ruckig's public API at a pinned commit. The tests compare its durations
and selected profile values with the specs, using exact fractions or 50-digit decimals for the reference
times. Counts below distinguish the inputs sent to Ruckig from the cases checked within its documented
7,000 s duration range.

| Problem | Cases | What the tests found |
|---|---:|---|
| Velocity control, `fastest` | 20,297 inputs, 16,058 in range | The checker tests acceleration, target arrival, direction of motion and the exact optimum. All applicable checks passed, with six empty profiles recorded separately. The worst duration error was **0.92 ulp**. |
| Velocity control, `with_duration` | 60,782 inputs, 47,537 in range | The checker compares feasibility, the requested time, acceleration and target arrival. Ruckig met the requested time within the checker's tolerance on **33,575** inputs. On **13,962** it returned a longer profile because it treats the request as a minimum. |
| Rest-to-rest position, acceleration limited | 20,063 inputs, 20,057 in range | Final position and peak velocity passed the checks. The worst duration error against the Lean-proved triangle or trapezoid was **1.57 ulp**. |
| Jerk-limited velocity | 20,063 inputs, 20,057 in range | Final velocity and peak acceleration passed within the numerical tolerances. The worst duration error against the Lean-proved S-curve was **1.54 ulp**. |
| Rest-to-rest position, jerk limited | 20,090 inputs, 20,069 in range | Final position and midpoint velocity passed the checks. The worst duration error against the Lean-proved 7-phase S-curve was **2.99 ulp**. |
| Braking, proved bound and optimal stop | 20,000 admissible states | Every Ruckig stop finished within `v_max/a_max + 2 a_max/j`. The largest ratio to the bound was **99.9543%**. The numerical search for the least time allowed by the proved acceleration envelopes agreed with Ruckig on all 20,000 states, with a worst relative difference of **1.75 × 10⁻⁹**. |
| Synchronized axes, arbitrary states | 10,000 cases, 2–6 axes | The common duration agrees with the reference `T_sync`: 0 unexpected differences and 3 known ones, [explained in the spec](../spec/sync-ndof.md). |

The many-axis synchronization modes and per-axis settings have a separate
exact reference and oracle run: see the [many-axes modes report](many-axes-modes.md)
for the 12 disagreements found on 190 cases.

The comparisons from any state are in their specs, each with its known differences:
[velocity](../spec/velocity-state-1dof.md), [position](../spec/position-state-1dof.md),
[jerk-limited moving states](../spec/position-jerk-state-1dof.md) and
[the general case](../spec/position-jerk-general-1dof.md).

The verified x86-64 **velocity binary** was run on the same **81,079 velocity inputs**. It passed
[`tests/check.py`](../tests/check.py) (`velocity --strict`) on the full spec range, with a worst `fastest` duration error
of **0.92 ulp**. On the shared range, all **16,058** `fastest` durations were identical. Of the **33,575**
`with_duration` cases where both implementations met the requested time within tolerance, **33,573**
durations were identical and two differed by at most **1 ulp**. The strict check also confirmed that Rattle rejects the infeasible
requests for which Ruckig returns a longer trajectory.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/ruckig-duration-error-dark.png">
  <img src="media/ruckig-duration-error-light.png" alt="Six histograms of Ruckig duration error by problem, in relative binary64 epsilon units">
</picture>

The plots use the checkers' ulp convention, where one unit is `2^-52` times the reference duration.
The optimum panels omit zero reference times and the six empty `fastest` profiles. The `with_duration`
panel uses accepted requests and measures error against `t_f`. The braking error panel evaluates the proved
optimal envelope directly at 50-digit precision and uses a symmetric log horizontal scale to show the tail
up to **15.14 ulp**. The brake comparison in [`tests/check.py`](../tests/check.py) (`brake --oracle`) uses a relative tolerance of `1e-8` for the envelope search.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="media/ruckig-braking-bound-dark.png">
  <img src="media/ruckig-braking-bound-light.png" alt="Histogram of Ruckig stop time divided by the proved bound for 20,000 admissible states">
</picture>

The braking harness asks for zero terminal velocity and acceleration using Ruckig's velocity interface.
`v_max` defines the admissible initial states and the bound in the test. The harness compares stop times
and leaves continuous limit satisfaction to the [braking proof](../lean/Trajectories/Brake.lean).
To regenerate both plots after running the harness, run
`docker compose run --rm py python tools/benchmark.py ruckig`. [Plot tool](../tools/benchmark.py)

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
| The rest-to-rest 7-phase solver stayed within 2.99 ulp of the closed-form optimum on the current in-range corpus. | Running Ruckig |
| At the jerk-limited velocity triangle/trapezoid boundary, peak acceleration exceeded `a_max` by about `1e-13` on two cases, within Ruckig's documented `1e-12` tolerance. | Running Ruckig |
