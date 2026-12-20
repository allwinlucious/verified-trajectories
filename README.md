<div align="center">

# verified-trajectories

**Trajectory generation that is proved correct: the math in Lean, the code in Rattle, both checked by machine,
and tested against an industry motion planner.**

[![Lean proofs](https://github.com/allwinlucious/verified-trajectories/actions/workflows/lean.yml/badge.svg)](https://github.com/allwinlucious/verified-trajectories/actions/workflows/lean.yml)
[![Ruckig vs spec](https://github.com/allwinlucious/verified-trajectories/actions/workflows/spec-tests.yml/badge.svg)](https://github.com/allwinlucious/verified-trajectories/actions/workflows/spec-tests.yml)
[![Lean 4.35 + Mathlib](https://img.shields.io/badge/Lean-4.35%20%2B%20Mathlib-0f4a96)](lean/)
[![sorry: 0](https://img.shields.io/badge/sorry-0-00b894)](.github/workflows/lean.yml)
[![Rattle](https://img.shields.io/badge/Rattle-research%20preview-f47230)](https://github.com/anthropics/rattle)
[![License: MIT](https://img.shields.io/badge/license-MIT-666666)](LICENSE)

<img src="docs/media/optimal.gif" width="760" alt="Animated plot: the set of reachable velocities grows over time; the full-acceleration profile reaches the target velocity first, at T* = 2.5 s, and six other profiles within the limits arrive later">

</div>

Motion planners decide how a robot joint speeds up and slows down. They run in real-time loops on real
hardware, and a wrong answer means a jerk, a limit violation or a crash. This project asks how far
*proof* can replace *testing* for that code, and what it takes when an AI agent writes the code:

1. **A spec** states what every correct answer must satisfy, in physics terms: [`spec/`](spec/).
2. **The math is proved in Lean 4** with Mathlib: no profile within the limits is faster: [`lean/`](lean/).
3. **The code is written in [Rattle](https://github.com/anthropics/rattle)** by an AI agent, from the spec
   alone, with proofs that the compiled program meets it, down to floating point.
4. **[Ruckig](https://github.com/pantor/ruckig)**, a widely used open-source trajectory generator, is the
   independent check that the spec says the right thing.

It starts with one axis, **velocity control** under an acceleration limit, and builds up:
1. Position control with the trapezoid.
2. Many axes.
3. Jerk limits, with the S-curve and the 7-phase profile.
4. Guaranteed braking ("stops within x ms") and the time-optimal stop.
5. Blends through corners, where the proved optimum is not the usual tangent arc.

Each step is proved time-optimal in Lean and tested against Ruckig; see the [roadmap](ROADMAP.md).

## Status

| Layer | What | Status |
|---|---|---|
| Spec | [`velocity-1dof.md`](spec/velocity-1dof.md) (13 numbered guarantees), [`position-1dof.md`](spec/position-1dof.md), [`jerk-velocity-1dof.md`](spec/jerk-velocity-1dof.md), [`position-jerk-1dof.md`](spec/position-jerk-1dof.md), [`brake-1dof.md`](spec/brake-1dof.md), [`blend.md`](spec/blend.md) | ✅ written; the first was revised once by its tests |
| Math, velocity | `fastest_isLeast`: full acceleration is time-optimal<br/>`withDuration_within_iff`: a synchronized profile exists exactly when `t_f ≥ T*` | ✅ proved in Lean, no `sorry` |
| Math, position | `fastest_isLeast`: the trapezoid (or triangle) is time-optimal, rest to rest<br/>`exists_moves_iff`: a motion of duration `T` exists exactly when `T ≥ T*` | ✅ proved in Lean, no `sorry` |
| Math, many axes | `allMove_isLeast`: the optimal common duration of `n` axes is the slowest axis's `T*` | ✅ proved in Lean, no `sorry` |
| Math, jerk limits | `Jerk1D.fastest_isLeast`: the S-curve is time-optimal for a velocity change<br/>`PositionJerk1D.fastest_isLeast`: the 7-phase S-curve is time-optimal rest to rest, under velocity, acceleration and jerk limits | ✅ proved in Lean, no `sorry` |
| Math, blends | `Blend.radius_isLeast`, `Blend.turnRate_isLeast` (`…2` for legs of different lengths, `turnRate_short_isLeast` for short legs): through a corner, arc – straight – arc is the fastest blend, under a turning radius or a turn-rate limit | ✅ proved in Lean, no `sorry` |
| Math, blend zone | `BlendZone.zone_isLeast`: in a zone of radius `r` with speed and acceleration limits, full-speed arc – straight – arc from the circle is fastest when the turn fits (`θ ≤ 118.7°`)<br/>`BlendZone.turnAccel_isLeast(2)`: the turn-rate blend with an acceleration limit<br/>`slowArc_mem`, `zone_lower_bound_tight`: bounds for tight zones | ✅ proved in Lean, no `sorry` |
| Math, blends with jerk | `BlendJerk.jerkZone_lower`, `jerkRate_lower`: the speed-and-acceleration optima are lower bounds for every jerk-limited blend, in a general model (revisits, reversals, stops)<br/>`BlendAstra`: jerk-limited constructions, exact optima for matched legs, forced slowdown in tight zones, `T ≥ θ/ω` | ✅ proved in Lean, no `sorry` |
| Math, braking | `Brake.exists_stop`: from any state within the limits, a stop within the limits in at most `v_max/a_max + 2·a_max/j`<br/>`Brake.optimal_stop`: the time-optimal stop exists and is the least duration the jerk envelopes allow<br/>`BrakeN.all_stop`: `n` axes are all at rest by the largest of their bounds | ✅ proved in Lean, no `sorry` |
| Tests | 161,272 cases, every guarantee checked against Ruckig | ✅ Ruckig meets every spec in its documented range |
| Code | [`rattle/`](rattle/): `fastest` and `with_duration` in Rattle, proved against the spec's guarantees 1–5 down to IEEE 754 rounding, and compiled to a verified x86-64 binary | ✅ proved by Rattle, no axioms or exemptions; the binary meets every guarantee on 81,079 cases |
| Float optimality | the computed time is within a few ulps of the real optimum | 🧪 tested (0.92 ulp at worst), not yet proved |

## How it fits together

```mermaid
flowchart LR
    S["spec/velocity-1dof.md<br/>what must be true"] --> L["Lean 4 + Mathlib<br/>time-optimal over ℝ"]
    S --> R["Rattle code + proofs<br/>written from the spec only"]
    L -. "carried into AnTT (planned)" .-> R
    R --> B["x86-64 binary<br/>proved to meet the spec"]
    S --> T["tests/check.py<br/>every guarantee, exact arithmetic"]
    O["Ruckig<br/>public API, pinned commit"] --> T
    B --> T
```

Proofs show that the code meets the spec. They cannot show that the spec means what you wanted. That is the
job of the tests: an established planner, run on tens of thousands of inputs, has to satisfy the same spec.

## The problem

An axis starts at velocity `v0` and must reach `vf`. Its acceleration must stay within `[a_min, a_max]`, with
`a_min < 0 < a_max`. Two functions:

- **`fastest(v0, vf, a_max, a_min)`** reaches `vf` as soon as possible.
- **`with_duration(t_f, v0, vf, a_max, a_min)`** reaches `vf` at exactly `t_f`, or reports that no profile
  within the limits can. Several axes use it to finish at the same moment:

<div align="center">
<img src="docs/media/sync.gif" width="700" alt="Animated plot: three joints each change velocity; dashed lines show each joint's fastest profile, solid lines show all three synchronized to finish together at 1.8 s">
</div>

## What is proved

### Velocity control

[`lean/Trajectories/Velocity1D.lean`](lean/Trajectories/Velocity1D.lean) proves, for every acceleration
function `u` (no measurability assumed):

```lean
def Reaches (v0 vf aMax aMin T : ℝ) (u : ℝ → ℝ) : Prop :=
  0 ≤ T ∧ (∀ s ∈ Set.Icc 0 T, aMin ≤ u s ∧ u s ≤ aMax) ∧ v0 + ∫ s in (0)..T, u s = vf

theorem fastest_isLeast (hmin : aMin < 0) (hmax : 0 < aMax) :
    IsLeast {T | ∃ u, Reaches v0 vf aMax aMin T u} (tStar v0 vf aMax aMin)
```

where `tStar = (vf − v0)/aMax` when speeding up and `(vf − v0)/aMin` when slowing down. In words: full
acceleration (or full braking) reaches the target in `tStar`, and nothing within the limits is faster.
For `with_duration`, `withDuration_within_iff` proves that for `t_f > 0` the one constant acceleration that
arrives at exactly `t_f` is within the limits **if and only if** `t_f ≥ tStar`. So synchronizing several axes
to the slowest one always works, and asking for less than an axis's fastest time never does.

### Position control

[`lean/Trajectories/Position1D.lean`](lean/Trajectories/Position1D.lean) proves that the trapezoid is the
fastest way to move a distance `D` from rest to rest, under a velocity limit `vMax` and an acceleration limit
`aMax`, or a triangle if the move is too short to reach `vMax`:

<div align="center">
<img src="docs/media/trapezoid.gif" width="700" alt="Animated plot: as the distance grows from 0.05 m to 4 m, the fastest velocity profile grows as a triangle until it touches the velocity limit at 1 m, then widens into a trapezoid; the shaded area under it is the distance">
</div>

A motion is a velocity `v` on `[0, T]` that starts and ends at 0, stays within `±vMax`, and changes no faster
than `aMax` (`|v s − v r| ≤ aMax · |s − r|`, which needs no derivative). The proof bounds `v` at each instant
by `min(vMax, aMax·t, aMax·(T − t))`, integrates the bound, and shows that the trapezoid attains it:

```lean
theorem fastest_isLeast (hD : 0 ≤ D) (hv : 0 < vMax) (ha : 0 < aMax) :
    IsLeast {T | ∃ v, Moves D vMax aMax T v} (tStar D vMax aMax)
```

`exists_moves_iff` adds the converse: **every** duration from `T*` on is possible, by cruising at the smaller
root of `v² − aMax·T·v + aMax·D = 0`, which never exceeds `vMax`. So the feasible durations are exactly
`[T*, ∞)`.

### Many axes

[`lean/Trajectories/Sync.lean`](lean/Trajectories/Sync.lean) follows: when `n` axes, each with its own
distance and limits, must finish together, the least common duration is the largest of their own `T*`, and
every axis can meet it.

```lean
theorem allMove_isLeast [NeZero n] (hD : ∀ i, 0 ≤ D i) (hv : ∀ i, 0 < vMax i) (ha : ∀ i, 0 < aMax i) :
    IsLeast {T | AllMove D vMax aMax T}
      (Finset.univ.sup' Finset.univ_nonempty fun i => tStar (D i) (vMax i) (aMax i))
```

### Jerk limits

[`lean/Trajectories/Jerk1D.lean`](lean/Trajectories/Jerk1D.lean): changing velocity under acceleration and jerk
limits is the position problem one derivative higher. Acceleration plays velocity, jerk plays acceleration,
and the velocity change plays the distance. So the same proof shows that the **S-curve** is time-optimal and
that every longer duration is possible. Ruckig's jerk-limited velocity solver matches the proved `T*` within
1.54 ulp on 20,057 cases.

### Position under jerk limits: the 7-phase S-curve

[`lean/Trajectories/PositionJerk1D.lean`](lean/Trajectories/PositionJerk1D.lean): rest to rest under velocity,
acceleration **and** jerk limits, Ruckig's central problem for one axis. The S-curve rise to a peak velocity,
cruise and S-curve fall is time-optimal, in all its forms (with or without constant acceleration, with or
without cruise).

```lean
theorem fastest_isLeast (hD : 0 ≤ D) (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < jMax) :
    IsLeast {T | ∃ a, Moves D vMax aMax jMax T a} (tStar D vMax aMax jMax)
```

The key step is an envelope. Let `M` be a motion's peak velocity. Then its velocity never exceeds the fastest
S-curve to `M`, neither from the start nor from the end. If the acceleration is high, the jerk limit makes
the velocity keep rising for a while, and it must not pass `M`. Otherwise the acceleration stays below the
S-curve's. So `T ≥ 2 t_r(M)` and `D ≤ M (T − t_r(M))`, and minimizing over `M ≤ v_max` gives `T*`. Ruckig's
jerk-limited position solver is within 2.99 ulp of this `T*` on 20,048 moves.

### Braking: "stops within x ms"

[`lean/Trajectories/Brake.lean`](lean/Trajectories/Brake.lean) proves the guarantee behind a protective stop:
from **any** state `(v0, a0)` within the limits, there is a stop to rest that keeps velocity, acceleration and
jerk within their limits at every instant, and takes at most

```
T_stop = v_max / a_max + 2 · a_max / j        e.g. 1 m/s, 10 m/s², 1000 m/s³  →  120 ms
```

```lean
theorem exists_stop (hv : 0 < vMax) (ha : 0 < aMax) (hj : 0 < j) (hv0 : |v0| ≤ vMax)
    (ha0 : |a0| ≤ aMax) (hstate : a0 ^ 2 ≤ 2 * j * (vMax - |v0|)) :
    ∃ T a, Stops v0 a0 vMax aMax j T a ∧ T ≤ vMax / aMax + 2 * aMax / j
```

On 20,000 random states, Ruckig's time-optimal stop never exceeds `T_stop`, and the worst uses 99.95 % of it:
the bound is tight.

`optimal_stop` goes further: the time-optimal stop exists. Its time is the least `T` for which the needed
velocity change fits between the two acceleration envelopes the jerk limit allows, `max(−a_max, a0 − j s, −j (T − s))` and
`min(a_max, a0 + j s, j (T − s))`. One of the envelopes is the optimal stop itself. Computed this way,
the optimal stop time matches Ruckig's on all 20,000 states.

### Blends through a corner

[`lean/Trajectories/Blend.lean`](lean/Trajectories/Blend.lean): moving from `A` past a corner `B` to `C` at speed
up to `v_max`, without touching `B`, under a **turn rate** limit (the heading turns no faster than `ω`) or a
**minimum turning radius** `R`. The usual blend, one arc tangent to both lines, is
**not** the fastest. The fastest is **arc – straight – arc** at full speed:
1. Turn by half the angle at the tightest radius allowed.
2. Go straight, parallel to the chord.
3. Turn the other half.

<img src="docs/media/blend.gif" width="700" alt="Animation: two dots go from A to C past corner B at the same speed and the same tightest turning radius; the one on the usual tangent arc arrives at 3.18 s, the one turning early and crossing straight at 2.22 s">

```lean
theorem radius_isLeast (hθ : 0 < θ) (hθπ : θ < π) (hv : 0 < vMax) (hR : 0 < R)
    (hfit : R * Real.tan (θ / 2) ≤ L) :
    IsLeast {T | ∃ u φ φ', Motion vMax θ T u φ φ' ∧ Radius R T u φ' ∧ Corner L θ T u φ}
      (tStar L θ R vMax)
```

`tStar = (2 L cos(θ/2) − 2 ρ sin(θ/2) + ρ θ) / v_max`, with `ρ = R` or `ρ = v_max / ω`. The lower bound
for every blend is a calibration argument, `v_max ≥ u cos(φ − ψ) + ρ k(φ − ψ) φ'`, integrated over the motion: the
only analysis it needs is the fundamental theorem of calculus. It also covers blends that loop around extra times.
[`tools/blend.py`](tools/blend.py) checks the formulas numerically on 200 random corners: endpoints, time, the
distance kept from `B`, and the gain over the tangent arc. With legs of different lengths the straight tilts: it
is the outer tangent of the two turning circles, and the fastest time is `(ρ θ + ℓ) / v_max`, with `ℓ` the tangent's
length.

#### The blend zone, with acceleration limits

The second scenario ([`spec/blend.md`](spec/blend.md)) is a **zone**: inside the circle of radius `r` around `B`
the path can be anything, and outside it the path stays on the lines. The motion obeys the stricter of the two
segments' limits, speed `|v| ≤ V` and acceleration `|a| ≤ A` as magnitudes in the plane, so a turn at full speed has
radius at least `V²/A`. The turn-rate scenario gets the same acceleration limit. A direct numerical solution of the
minimum-time problem ([`tools/blend_ocp.py`](tools/blend_ocp.py), CasADi and IPOPT) found:

- **When the turn fits the zone** (`r ≥ (V²/A) tan(θ/2)`) and `θ < 120°`, full-speed arc – straight – arc, starting
  the turn where the path enters the circle, is optimal (proved for `θ ≤ 118.7°`, `BlendZone.zone_isLeast`):
  `T* = (L1 + L2 − 2r + 2r cos(θ/2))/V + (V/A)(θ − 2 sin(θ/2))`. The proof is a calibration in **velocity space**,
  with `G(v) = q²(2 − q)² K̃(φ)`; [`tools/blend_calib.py`](tools/blend_calib.py) checks its inequality.
- **Above 120° it isn't**, however large the zone. The threshold is exact: on the full-speed circle in velocity
  space, the cost of slowing, `δ(2 cos φ − 1)` per unit of turn, is negative past 60° from the bisector. The fastest
  blend then brakes slightly and turns along a **catenary** in velocity space, `1 − v_x = C cosh((v_y − y0)/C)`,
  saving up to 3% of `V/A` near 180° ([`tools/blend_fast.py`](tools/blend_fast.py)). It never stops: even at 178°
  its lowest speed is 0.87 `V`. This is computed two independent ways, but not proved.
- **When the zone is tight**, the motion must slow down. The obvious plan (brake, one arc at the speed that fits,
  speed up) is up to 3.6% slower than the optimum, which carries more speed into the zone and brakes while it turns.
  Proved: the obvious plan is an upper bound (`slowArc_mem`), and a lower bound from the zone's size
  (`zone_lower_bound_tight`) reaches 80–99% of the optimum's extra time for small zones.
- **The turn-rate scenario** with the acceleration limit: arc – straight – arc with `ρ = max(V/ω, V²/A)` is fastest,
  for symmetric and asymmetric corners (`turnAccel_isLeast`, `turnAccel_isLeast2`).

#### With the jerk limit, everywhere

Jerk-limited motion can't switch its sideways acceleration on at the start of a turn, so the full-speed arcs above
are not attainable; they are the limit as `J → ∞`. What holds for the real problem:

- **Proved lower bound** (`BlendJerk.jerkZone_lower`): every jerk-limited blend through the zone takes at least the
  speed-and-acceleration optimum, in a general model where the path may revisit the zone, reverse or stop. The same
  for the turn-rate scenario (`jerkRate_lower`, `…2`), together with `T ≥ θ/ω`.
- **Numerically**, the jerk-limited optimum in a big zone still runs at full speed, ramping the curvature up and
  down, and is slower than that bound by about `0.1–0.3 · A/J` ([`tools/blend_ocp_jerk.py`](tools/blend_ocp_jerk.py)).
- **Upper bounds and exact cases** come from an independent attempt by Cursor's GPT-6.3 Astra
  ([`docs/blend-astra.md`](docs/blend-astra.md), `BlendAstra*.lean`): jerk-limited constructions, a family with
  matched legs where the optimum is exact, a proof that a tight zone forces a slowdown before it, and, once the
  heading was made to cost time to turn even at rest, a proof that every turn-rate trip takes at least `θ/ω`.

All in [`lean/Trajectories/BlendZone.lean`](lean/Trajectories/BlendZone.lean), about 1,500 lines, written by Codex
from the spec's proof sketch. Codex also found three flaws in the first statements, each with a counterexample: the
slow arc fails at `r = 0`, the calibration fails within 0.0003° of a 60° knee, and an unbounded angle condition
admits wrapped angles.

Every theorem depends only on Lean's standard axioms (`propext`, `Classical.choice`, `Quot.sound`), which CI checks.

## The verified code

[`rattle/`](rattle/) holds `fastest` and `with_duration` in Rattle. A Codex agent wrote it in a clean room: it saw the spec
and Rattle's own documentation, never Ruckig or any other trajectory library ([`docs/clean-room.md`](docs/clean-room.md)).
Each function's contract is the spec's Phase 1 guarantees, stated over IEEE 754 binary64 and exact rationals:

- `fastest`: finite results; `a_min ≤ a ≤ a_max` exactly; `0 ≤ t ≤ 1e13`; `|v0 + a·t − vf| < 1e-8` as computed in `f64`;
  it moves the right way.
- `with_duration`: `t = t_f` exactly; the limits hold up to a relative `1e-12`; the target is reached; and it returns a
  profile whenever the exact quotient `(vf − v0)/t_f` is within the limits.

The proofs ([`rattle/proofs/`](rattle/proofs/), about 740 lines of AnTT) bound every rounding, underflow included.
`bazel build //...` checks them and builds the binary. The build on Modal took 10 minutes, and the binary's sha256 is
`c0d8e742…04dd16`. Run on all 81,079 cases, it meets every guarantee of the spec, including the Phase 2 ones it doesn't
yet prove: its durations are within 0.92 ulp of the exact optimum, the same as Ruckig.

## What the tests found

The comparison with Ruckig ([`tests/check.py`](tests/check.py)) checks each numbered guarantee of the spec,
computing real-number quantities exactly, with fractions or 50-digit decimals. Within Ruckig's documented
range, Ruckig meets **every guarantee**. Its durations are within **0.92 ulp** of the exact optimum for
velocity control, and within **1.57 ulp** and **1.54 ulp** of the Lean-proved `T*` for position control and
jerk-limited velocity control. Writing the specs and
the tests also turned up the following:

| Finding | Where it came from |
|---|---|
| A naive implementation divides by zero for `a_min = 0`, or for `t_f = 0`. The spec rules both out in its preconditions | Writing the spec |
| The spec's first draft promised durations below `1e12`, but its own inputs allow `2e12`. Fixed to `1e13` | Writing the test generator |
| `with_duration`'s "fails only when it must" was ambiguous (round the exact quotient, or the `f64` subtraction first?), and its absolute `A_TOL` was below one rounding at large limits. Now exact, with a relative tolerance | The clean-room implementer, before writing code |
| Guarantee 7, a relative float bound on `fastest`'s time, can't hold under underflow: for `vf − v0 = 5e-324`, `T*` is below the smallest `f64`. Now `ε·T* + 2⁻¹⁰⁷⁴` | The first verified binary, on six cases |
| Ruckig supports durations up to `7e3` s, by its README; the spec's range is wider. Those cases are reported, not compared | Running Ruckig |
| Given a `t_f` that is too short, Ruckig returns a longer profile (`t_f` is a minimum); the spec returns no profile | Running Ruckig |
| For a 1-ulp velocity change, Ruckig returns an empty profile; the spec asks for a real one | Running Ruckig |
| Rest to rest under jerk limits (the 7-phase S-curve), Ruckig is within 2.99 ulp of the spec's closed-form `T*` on 20,048 moves | Running Ruckig |
| With jerk limits, at the triangle/trapezoid boundary, Ruckig's peak acceleration exceeds `a_max` by `1e-13`, within its documented `1e-12` | Running Ruckig |

## Try it

Everything runs in Docker, on Linux or macOS:

```sh
# The Lean proofs (downloads Mathlib's prebuilt cache, ~5 GB, once). On macOS, Docker's file sharing can
# run out of file handles when Lean checks modules in parallel; building them one at a time avoids it.
cd lean && docker compose run --rm lean sh -c 'lake exe cache get && for m in Velocity1D Position1D Sync Jerk1D PositionJerk1D Brake BrakeN Blend BlendZone BlendAstra BlendAstraTime BlendAstraBounds BlendAstraJoin BlendAstraUpper BlendAstraRate BlendAstraSharp BlendAstraStop BlendAstraRest BlendAstraPlan BlendAstraPolynomial BlendAstraExamples BlendJerk; do
  lake build Trajectories.$m; done && lake build' && cd ..

# Ruckig against the spec
mkdir -p build
docker compose run --rm -T py python tests/cases.py > build/cases.txt
docker compose run --rm -T ruckig < build/cases.txt > build/ruckig.txt
docker compose run --rm -T py python tests/check.py build/cases.txt build/ruckig.txt --ruckig
for p in position jerk; do
  docker compose run --rm -T py python tests/cases_duration.py $p > build/cases_$p.txt
  docker compose run --rm -T ruckig < build/cases_$p.txt > build/ruckig_$p.txt
  docker compose run --rm -T py python tests/check_duration.py $p build/cases_$p.txt build/ruckig_$p.txt
done
docker compose run --rm -T py python tests/pjerk.py cases > build/cases_pjerk.txt
docker compose run --rm -T ruckig < build/cases_pjerk.txt > build/ruckig_pjerk.txt
docker compose run --rm -T py python tests/pjerk.py check build/cases_pjerk.txt build/ruckig_pjerk.txt
docker compose run --rm -T py python tests/brake.py cases > build/cases_brake.txt
docker compose run --rm -T ruckig < build/cases_brake.txt > build/ruckig_brake.txt
docker compose run --rm -T py python tests/brake.py check build/cases_brake.txt build/ruckig_brake.txt

# The animations, and the blend check
docker compose run --rm py python tools/animate.py
docker compose run --rm py python tools/blend.py
```

Rattle runs on x86-64 Linux only, and building its compiler takes 3–6 hours and 32 GB of memory;
[`jobs/bootstrap_job.sh`](jobs/bootstrap_job.sh) does it on a remote machine.
[`jobs/prove_job.sh`](jobs/prove_job.sh) then proves and builds [`rattle/`](rattle/) and runs the binary on `cases.txt`;
check its output with `tests/check.py build/cases.txt results.txt --strict`.

## Repository layout

| Path | Contents |
|---|---|
| [`spec/`](spec/) | What the code must guarantee. The only input for writing the implementation |
| [`lean/`](lean/) | The math, in Lean 4 + Mathlib |
| [`oracle/ruckig/`](oracle/ruckig/) | A harness for Ruckig's public API; Ruckig is fetched at a pinned commit |
| [`tests/`](tests/) | Case generator and the guarantee-by-guarantee checker |
| [`tools/`](tools/) | The animations, and the numerical check of the blend formulas |
| [`rattle/`](rattle/) | The Rattle crate: code, contracts (`specs/`) and proofs (`proofs/`) |
| [`jobs/`](jobs/) | Remote builds: the Rattle compiler, and building and proving the crate |
| [`docs/clean-room.md`](docs/clean-room.md) | What the agent that writes the Rattle code is and isn't given |
| [`.claude/skills/`](.claude/skills/) | Rattle's own agent skills, Apache-2.0 |

## Roadmap

The full plan is in [ROADMAP.md](ROADMAP.md). In short:

1. **Time-optimal profiles without jerk limits:** velocity ✅, position rest to rest ✅, every duration from
   `T*` on ✅, many axes synchronized ✅.
2. **Jerk limits:** the S-curve for velocity control ✅, the 7-phase S-curve rest to rest ✅; many axes and
   any start state next.
3. **Braking:** from any state within the limits, a stop within a proved time ✅, and the time-optimal stop ✅.
4. **Blends:** from `A` to `C` past a corner `B` without touching it, under a turn rate or a minimum turning radius:
   arc – straight – arc is proved time-optimal ✅, also for legs of different lengths ✅, and for short legs
   under a turn rate, the single arc at reduced speed ✅. In a blend zone of radius `r`, with acceleration limits:
   the fastest blend when the turn fits and `θ ≤ 118.7°` ✅, the turn-rate blend with an acceleration limit ✅, a proved
   bracket when the zone is tight ✅, and the fastest blend above 120°, computed 🟡.
- **Rattle, alongside:** the same results as verified x86-64 code, down to floating point.

## What you have to trust

- **The spec,** and that its statements say what you mean. Read the [`spec/`](spec/) files and the definitions
  and theorem statements of each Lean module (a few lines each, quoted above); the proofs need no reading.
- **Lean's kernel and Mathlib's definitions** for the math.
- **Rattle's trusted base** for the code: its unverified front end, its MIR semantics and its model of x86 and
  Linux. Rattle is a research preview with known holes; see its
  [threat model](https://github.com/anthropics/rattle/blob/main/rattle/docs/THREAT_MODEL.md).
- Until the Lean theorem is carried into Rattle's logic (AnTT), the link between them is by reading: the two
  statements have to say the same thing.

## About

The specs, proofs and code here are written with AI agents: Claude, and Codex for several of the Lean proofs,
from proof plans in the specs. They are checked by Lean and Rattle. The checkers decide what counts as
proved, not the agents. The project is independent, and not affiliated with Anthropic
or with Ruckig's authors. No Ruckig code is in this repository.

MIT licensed. Rattle's skills in `.claude/skills/` are Apache-2.0, with their notice.
