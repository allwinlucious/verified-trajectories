<div align="center">

# verified-trajectories

**Trajectory generation that is proved correct: the math in Lean, the code in Rattle, both checked by machine,
and tested against an industry motion planner.**

[![Lean proofs](https://github.com/allwinlucious/verified-trajectories/actions/workflows/lean.yml/badge.svg)](https://github.com/allwinlucious/verified-trajectories/actions/workflows/lean.yml)
[![Ruckig vs spec](https://github.com/allwinlucious/verified-trajectories/actions/workflows/spec-tests.yml/badge.svg)](https://github.com/allwinlucious/verified-trajectories/actions/workflows/spec-tests.yml)
[![Lean 4.35 + Mathlib](https://img.shields.io/badge/Lean-4.35%20%2B%20Mathlib-0f4a96)](lean/)
[![theorems: 98](https://img.shields.io/badge/theorems-98-0f4a96)](lean/scripts/CheckAxioms.lean)
[![sorry: 0](https://img.shields.io/badge/sorry-0-00b894)](.github/workflows/lean.yml)
[![Rattle](https://img.shields.io/badge/Rattle-research%20preview-f47230)](https://github.com/anthropics/rattle)
[![License: MIT](https://img.shields.io/badge/license-MIT-666666)](LICENSE)

<img src="docs/media/optimal.gif" width="760" alt="Animated plot: the set of reachable velocities grows over time; the full-acceleration profile reaches the target velocity first, at T* = 2.5 s, and six other profiles within the limits arrive later">

</div>

Motion planners decide how a robot joint speeds up and slows down. They run in real-time loops on real hardware,
and a wrong answer means a jerk, a limit violation or a crash. This project asks how far *proof* can replace
*testing* for that code, and what it takes when AI agents write it:

1. **A spec** states what every correct answer must satisfy, in physics terms: [`spec/`](spec/).
2. **The math is proved in Lean 4** with Mathlib: nothing within the limits is faster: [`lean/`](lean/).
3. **The code is written in [Rattle](https://github.com/anthropics/rattle)** by an AI agent from the spec alone,
   with proofs that the compiled program meets it, down to floating point: [`rattle/`](rattle/).
4. **[Ruckig](https://github.com/pantor/ruckig)**, a widely used open-source trajectory generator, is the
   independent check that the spec says the right thing: [`tests/`](tests/).

The goal is to show that, from a good spec, AI agents can prove the math, translate it into Rattle and build a
binary that provably meets the spec. Each phase is checked against the spec on tens of thousands of cases, with
Ruckig as an independent check that the spec says the right thing. The [roadmap](ROADMAP.md) lists the phases.

## Contents

- [The plan](#the-plan) · [Progress](#progress)
- [Results at a glance](#results-at-a-glance)
- [How it fits together](#how-it-fits-together)
- [One axis](#one-axis) · [Many axes](#many-axes) · [Braking](#braking) · [Blends through a corner](#blends-through-a-corner)
- [Comparison with Ruckig](#comparison-with-ruckig)
- [The verified code](#the-verified-code)
- [From Lean to AnTT](#from-lean-to-antt)
- [Open problems](#open-problems) · [Try it](#try-it) · [Repository layout](#repository-layout) ·
  [What you have to trust](#what-you-have-to-trust) · [About](#about)

## The plan

The goal is a complete library of proved trajectory generators, with every guarantee machine-checked. In order:

1. Replace the hand-written Lean → AnTT versions with [Rattle's translator](https://github.com/anthropics/rattle), so a
   machine, not a reader, links the two provers.
2. Finish the one-axis binaries (any state to any state).
3. One library with an online control loop.
4. Many synchronized axes, then limits in each direction, states outside the limits, and duration settings.
5. Robot demos: an industrial arm, a collaborative arm and a humanoid (MuJoCo for quick tests, Isaac Sim for the
   demos here).
6. Intermediate waypoints, position limits, tracking a moving target, then blends.

A feature counts as done only when it is proved; passing tests is not enough. The
[roadmap](ROADMAP.md#the-plan-from-here-2026-12-22) has the steps.

## Progress

<img src="docs/media/status.png" width="900" alt="Progress matrix: eight phases (velocity, position, S-curve, 7-phase, braking, arbitrary states, many axes, blends) against five steps (spec, Lean proof, Rattle binary, Ruckig meets the spec, binary vs Ruckig). The first five phases are done in all five steps, each binary proving its own optimality; arbitrary states have the spec and Lean proof partly done; many axes are planned; blends have the spec done and the Lean proof partly">

<details>
<summary>How the matrix filled in, commit by commit (animation)</summary>

<img src="docs/media/status-history.gif" width="900" alt="Animation of the progress matrix filling in over 14 commits, with the cells each commit changed outlined">

</details>

The matrix is generated from [`docs/status.toml`](docs/status.toml) by
[`tools/status_matrix.py`](tools/status_matrix.py), in the same commit as the work it records. The log, newest first:

| Date | Step |
|---|---|
| 2026-12-22 | **Docs: quality bar, self-contained specs.** Added the roadmap's Quality bar (one library with one interface and shared math and proofs; readable code; a short README; C++ and Python bindings; x86-64 verified binaries) and its accepted input range (all kinematic limits below `1e9`, duration at most `7e3`, reject otherwise, not yet implemented). Removed statements of an aim to match another planner, restated the specs in their own words, and kept the measured comparisons. |
| 2026-12-22 | **Specs written for the control-loop library, many-axes modes, and limits and durations.** [`spec/library-and-online-loop.md`](spec/library-and-online-loop.md) (one library with an online control loop), [`spec/many-axes-modes.md`](spec/many-axes-modes.md) (many-axis synchronization modes and per-axis settings), and [`spec/limits-and-durations.md`](spec/limits-and-durations.md) (limits per direction, states outside the limits, minimum and discrete durations). Specs written only: nothing built or proved from them yet. |
| 2026-12-22 | **Eighth verified binary: jerk-limited moving states.** `rattle/position_jerk_state/` is total, carries `PositionJerkState1D.fastest_isLeast` into AnTT, and is within `2⁻⁵²·T* + 4·2⁻¹⁰⁷⁴` of the optimum in floats. Tightening either constant (`2⁻⁵²` to `2⁻⁵³`, or 4 to 3) makes the proof fail. It solves position control from `(p0, v0, 0)` to `(pf, vf, 0)` under velocity, acceleration and jerk limits, including moves that leave the wrong way first or overshoot and return. On 20,046 cases (and 424 edge cases) it passes the strict checker, worst 1.73 ulp; Ruckig's largest outside the four known differences is 50.72 ulp. Open limitation: on long reversals the position allowance can permit travel in the opposite direction — for `pjstate 1 -1000000 -1000000 1000000 1e-6 1e-6` exact replay gives about −180.01 against an allowance of about 40,000. It is also slow: about 10 ms a case (the 20,046-case run took 209 s including container startup). |
| 2026-12-22 | **Translator trial.** Rattle's translator translated one theorem, `Velocity1D.fastest_isLeast`, and both AnTT kernels checked it ([trial](docs/lean-translator.md)). The `rattle/velocity` crate cannot use it yet without a bridge proof. |
| 2026-12-21 | [From Lean to AnTT](#from-lean-to-antt) pairs the Lean statements with the contracts of all five binaries (eight with velocity from any state, position from any state and jerk-limited moving states). CI checks the excerpts against their sources. |
| 2026-12-21 | **The arbitrary-states closed form is a minimum over a finite list.** `PositionJerkGeneral1D.roots_finite` and `tClosed_eq_min'`: the candidate times are finite (each branch is the image of an explicit nonzero quartic or quadratic's roots, or a single value), so the least time is the `min` of a finite set. Written by Muse Wonder; reviewed by Claude Sonnet. |
| 2026-12-21 | **Many axes meets Ruckig.** On 10,000 synchronized cases with 2–6 axes from arbitrary states, Ruckig's common duration agrees with the reference `T_sync` (`tests/sync.py`, built on the envelope test of `exists_motion_iff`): 0 unexpected differences, worst relative error 8.5·10⁻¹⁶. In 600 cases, blocked intervals push `T_sync` past the slowest axis's own optimum, by up to 28 s, and Ruckig agrees there too. The three known differences carry over the arbitrary-states identical-state case. Written by Muse Wonder; reviewed by Claude Sonnet. |
| 2026-12-21 | **Seventh verified binary: position from any state.** `rattle/position_state/` is total, carries `PositionState1D.fastest_isLeast` into AnTT, and is within `2⁻⁵²·T* + 3·2⁻¹⁰⁷⁴` of the optimum in floats. Tightening either constant fails the build. Position from any state is velocity from any state one derivative down: position, velocity and acceleration take the places of velocity, acceleration and jerk. The proof carries over by that substitution, which the reviewer checked term by term. On 20,352 cases and 26,940 extra extreme ones it passes the strict checker, worst 1.56 ulp; Ruckig 133 ulp. `with_duration` comes later: a feasible longer duration can need two ramps of the same sign, which this profile format cannot express. Written by Muse Wonder; reviewed by Claude Opus. |
| 2026-12-21 | **Many axes begins: synchronized, from arbitrary states.** [`spec/sync-ndof.md`](spec/sync-ndof.md) and `SyncGeneral`: each axis's set of feasible durations is closed. When the axes share any duration, the earliest common one `T_sync` exists, and every axis has a motion of exactly that length. It is at least the slowest axis's own optimum, and can be strictly later because of blocked intervals; the spec gives a worked example with `T_sync = 4 > 3.17`. Rest to rest, it equals the slowest axis's optimum. Written by Meta's Muse Wonder; reviewed by Claude Opus, which found no errors in the proofs. |
| 2026-12-21 | **Sixth verified binary: velocity from any state.** `rattle/velocity_state/` is written from the spec, total for every valid input, and carries `VelocityState1D.fastest_isLeast` into AnTT. The duration it returns is the least over every real motion from `(v0, a0)` to `(vf, af)` within the acceleration and jerk limits, and within `2⁻⁵²·T* + 3·2⁻¹⁰⁷⁴` of it in floats. Tightening either constant makes the build fail. On 20,310 cases it passes the strict checker, worst 1.54 ulp; Ruckig is off by 8·10¹⁵ ulp on one case (0 where about 10⁻¹⁶ s is needed). Built by Codex, finished by Meta's Muse Wonder; two Claude Opus reviews, which made it total and tightened its bound. |
| 2026-12-21 | **The arbitrary-states math is complete: the closed form is proved.** `PositionJerkGeneral1D.closed_isLeast` and `tStar_eq_tClosed` prove that the least time from any `(p0, v0, a0)` to any `(pf, vf, af)` is `tClosed`, the least of the polynomial envelope contacts. The candidates come from five branches (no hold, one hold, two holds, cruise, reflection), and each is an explicit quartic, quadratic or cruise formula on an explicit interval (`PositionJerkContact1D`, `PositionJerkRoots1D`). It reduces to jerk-limited moving states at zero acceleration. 114 theorems, only the standard axioms. Ruckig still agrees on all 20,019 cases. |
| 2026-12-21 | **Arbitrary states, general case: jerk-limited position between arbitrary states.** From any `(p0, v0, a0)` to any `(pf, vf, af)` under velocity, acceleration and jerk limits, Ruckig's central one-axis problem ([spec](spec/position-jerk-general-1dof.md)). `PositionJerkGeneral1D.fastest_isLeast` proves the least time exists and no admissible motion is faster, and that it equals that of jerk-limited moving states when both accelerations are zero. The closed form for that time (polynomial envelope contacts) is checked, not yet proved: against Ruckig on 20,019 cases there are 0 unexpected differences, worst relative error 1.4·10⁻¹⁵. In the one known difference, an identical start and goal, Ruckig plans a 4-second loop where 0 s suffices. |
| 2026-12-21 | **All five binaries now prove their optimality: the guaranteed stop joins.** `Brake.optimal_stop` and `exists_stop` are carried into AnTT inside `rattle/brake/`: the stop time is attained by a real motion, no motion within the limits stops sooner, and the returned time is within `8·2⁻⁵²·T_opt + 4·2⁻¹⁰⁷⁴` of it in floats. Tightening either constant makes the build fail. The binary is byte-identical to before (all 20,148 states unchanged, worst 10.6 ulp). Built by Gemini 4 Neon through OpenCode, then Codex, as quotas ran out; reviewed by Claude Opus. |
| 2026-12-21 | **The S-curve binary proves its optimality.** `Jerk1D.fastest_isLeast` and `exists_changes_iff` are carried into AnTT inside `rattle/scurve/`: the duration `fastest` returns is the least over every real motion within the acceleration and jerk limits, and within `8·2⁻⁵²·T* + 2⁻¹⁰⁷⁴` of it in floats. Halving the bound makes the build fail. Output unchanged on all 40,273 cases, worst 2.14 ulp. Four of five crates now carry their optimality theorem. |
| 2026-12-21 | **The jerk-limited 7-phase binary proves its optimality.** `PositionJerk1D.fastest_isLeast` is carried into AnTT inside `rattle/position_jerk/`: the duration `fastest` returns is the least over every real motion within the velocity, acceleration and jerk limits (by time-scaling of admissible motions), and within `8·2⁻⁵²·T* + 2⁻¹⁰⁷⁴` of it in floats. A stricter bound makes the build fail. Output unchanged on all 20,259 cases, worst 1.90 ulp. |
| 2026-12-20 | **The position binary proves its optimality too.** `Position1D.fastest_isLeast` and `exists_moves_iff` are carried into AnTT inside `rattle/position/`: the duration `fastest` returns is the least over every real motion within the limits, within `8·2⁻⁵²·T* + 2⁻¹⁰⁷⁴` of it in floats, and `with_duration` succeeds exactly when a motion exists. Halving the tolerance makes the build fail. Output unchanged on all 40,126 cases. |
| 2026-12-20 | **The first binary that proves it is time-optimal.** The Lean theorem for velocity control is now carried into AnTT inside `rattle/velocity/`: the binary's own proofs show that the duration `fastest` returns is the least over every real velocity path within the limits, and within `2⁻⁵¹·T* + 2⁻¹⁰⁷⁴` of that optimum in floats, and that `with_duration` succeeds at any duration at or above it. A reviewer checked that the build fails when the bound is made one bit too strong. The output is unchanged (byte-identical on all 81,079 cases). The other crates follow. |
| 2026-12-20 | **Jerk-limited moving states.** `PositionJerkState1D` proves the minimum time from any `(p0, v0, 0)` to any `(pf, vf, 0)` under velocity, acceleration and jerk limits, including moves that leave the wrong way first or overshoot and return: the least root of the displacement envelope, or the cruise time. Against Ruckig on 20,046 moves: 0 unexpected differences, worst relative error 9.4·10⁻¹⁵ outside four cases explained in the [spec](spec/position-jerk-state-1dof.md). Nonzero start and end accelerations come next. |
| 2026-12-20 | **Speed benchmark.** With I/O taken out of the timing on both sides, the five verified solvers take 4.3–31 ns per call on an AMD Ryzen 7 9850X3D, against 29–143 ns for a release-built Ruckig (`-O3 -DNDEBUG`): 2.4–7× faster. Each verified binary solves one problem class in closed form while Ruckig's `calculate` is a general solver, so this is per problem class ([benchmark](docs/benchmark.md)). |
| 2026-12-20 | **Position from any state (acceleration-limited).** `PositionState1D` proves the closed-form minimum time from any `(p0, v0)` to any `(pf, vf)`, including moves that overshoot and come back, and characterizes exactly which durations are feasible: when both velocities share a sign and the distance is short, there is a gap of impossible durations (Ruckig's "blocked interval"), now proved. Against Ruckig on 20,352 moves and 1,513 prescribed durations: no unexpected differences ([spec](spec/position-state-1dof.md)). |
| 2026-12-20 | **Arbitrary states begin with velocity from any state.** `VelocityState1D` proves the closed-form minimum time from any `(v0, a0)` to any `(vf, af)` under acceleration and jerk limits, including reversals and target accelerations of either sign; on 20,310 cases Ruckig's velocity interface agrees within 1.82 ulp, with 7 listed edge-case differences ([spec](spec/velocity-state-1dof.md)). The roadmap now includes many axes (time-synchronized) and blends. |
| 2026-12-20 | **Fifth verified binary: the guaranteed stop.** `rattle/brake/` was written from the spec by three clean-room agents in turn (Codex twice, then Gemini through agy, as quotas ran out) and its safety proof covers: from every state within the limits, a stop that keeps velocity, acceleration and jerk within the limits at every instant, ends at rest, and takes at most `v_max/a_max + 2a_max/j`. On 20,148 states it passes the strict checker; durations are within 10.6 ulp (5.9·2⁻⁵² relative, inside the spec's 8·2⁻⁵²) of the proved optimum. Ruckig is closer on ordinary states (3.1 ulp) but returns a wrong stop on 35 near-rest states. |
| 2026-12-20 | **Fourth verified binary: the jerk-limited S-curve** (velocity control). A clean-room Claude agent wrote `rattle/scurve/` from the spec and its safety proof covers that `with_duration` returns a profile exactly when one exists (up to the spec's `1e-12` margin). On 40,273 cases it passes the strict checker and is within **2.14 ulp** of the exact optimum; Ruckig is within 2.50 ulp, and returns 0 on 6 subnormal changes. |
| 2026-12-20 | **Third verified binary: the jerk-limited 7-phase profile.** A clean-room Codex agent wrote `rattle/position_jerk/` from the spec in 30 minutes and its safety proof covers: limits at every instant of every phase, distance within `1e-8`, zero end velocity and acceleration. On 20,259 cases the binary passes the strict checker and is within **1.90 ulp** of the exact optimum; Ruckig is within 4.56 ulp, and returns 0 on 60 tiny distances. |
| 2026-12-20 | **Second verified binary: position control.** A clean-room Codex agent wrote `rattle/position/` from the spec alone in 20 minutes; its safety proof covers limits, exact durations, distance within `1e-8`, feasibility of `with_duration`. On 40,126 cases the binary passes the strict checker; its durations are within **1.14 ulp** of the exact optimum (Ruckig: 1.57 ulp, and 0 instead of the optimum on two subnormal distances), and identical to Ruckig's on 16,211 of 20,062 shared cases. |
| 2026-12-20 | **The 120° threshold is exact.** Above 120°, a slight inward slowdown is strictly faster than the full-speed blend whenever the zone has room (`BlendSharp.zone_not_optimal`); with `zone_isLeast` (up to 118.7°) the threshold is proved from both sides. **Rattle runs on a laptop** now (x86-64 emulation in Docker: the standard library proves once in 15 min, a crate in under a minute), so the crates for position, the S-curve, the 7-phase profile and braking are being written in parallel, one clean-room agent each. |
| 2026-12-20 | **Jerk-limited blends, bracketed.** A blend that never slows down, its turn rate ramped up and down within the jerk limit, is proved feasible (`BlendJerkUpper.jerkZone_upper`). With the proved lower bound, the fastest jerk-limited blend lies between `zoneTime` and `zoneTime + τ(1 − cos(θ/2))`, with `τ ≈ A/J` (`jerkZone_bracket2`, `jerk_gap_le`); the same for the turn-rate scenario. Numerically, the construction with the fastest possible ramp *is* the optimum. [Figure](#with-the-jerk-limit-everywhere) |
| 2026-12-20 | **Comparison with Ruckig**, in one place, with plots: every problem both solve, and the closest Ruckig baseline for blends, stopping at `B`, which takes 30–55 % longer. [Section](#comparison-with-ruckig) |
| 2026-12-20 | **Above 120°**, plotted: how much the fastest blend slows down and what it saves. [Figure](#the-blend-zone) |
| 2026-12-20 | **The jerk limit applies everywhere.** The speed-and-acceleration blend optima are lower bounds for every jerk-limited blend, in a general model with revisits, reversals and stops (`BlendJerk`). An independent attempt by another agent (Cursor's GPT-6.3 Astra) is merged alongside (`BlendAstra*`). |
| 2026-12-20 | **Blend zone with acceleration limits:** full-speed arc – straight – arc proved fastest up to 118.7° (`BlendZone.zone_isLeast`), the turn-rate scenario with an acceleration limit, and bounds for tight zones. Above 120°, the optimum is computed: catenaries in velocity space. |
| 2026-12-20 | **Verified binary:** `fastest` and `with_duration` in Rattle, proved against the spec down to IEEE 754 rounding, and compiled to a verified x86-64 binary that meets every guarantee on 81,079 cases. |
| 2026-12-20 | Braking (a proved bound, the time-optimal stop, many axes); blends under a turn rate or a turning radius; the 7-phase S-curve. |
| 2026-12-20 | Velocity and position control, many axes and the S-curve, proved; the spec tested against Ruckig. |

## Results at a glance

| Problem | The optimum | Proved in Lean | Ruckig | Rattle code |
|---|---|---|---|---|
| Velocity, acceleration limit | full acceleration | ✅ `Velocity1D` | ✅ within 0.92 ulp | ✅ verified binary |
| Position, rest to rest | trapezoid or triangle | ✅ `Position1D` | ✅ within 1.57 ulp | ✅ verified binary, 1.14 ulp |
| Many axes, synchronized | the slowest axis's `T*` | ✅ `Sync` | not yet tested | out of scope for now |
| Velocity, jerk limit | S-curve | ✅ `Jerk1D` | ✅ within 1.54 ulp | ✅ verified binary, 2.14 ulp |
| Position, jerk limit | 7-phase S-curve | ✅ `PositionJerk1D` | ✅ within 2.99 ulp | ✅ verified binary, 1.90 ulp |
| Braking from any state | a stop within `v/a + 2a/j`; the optimal stop | ✅ `Brake`, `BrakeN` | ✅ all 20,000 states | ✅ verified binary, 10.6 ulp |
| Blend, turning radius or turn rate | arc – straight – arc | ✅ `Blend` | has no blends | ⬜ |
| Blend zone, acceleration limit, θ ≤ 118.7° | arc – straight – arc from the circle | ✅ `BlendZone` | has no blends | ⬜ |
| Blend zone, θ > 120° | slow slightly, catenary in velocity space | 🟡 computed | has no blends | ⬜ |
| Blend zone, tight | carry speed in, brake while turning | 🟡 bracket proved | has no blends | ⬜ |
| Arbitrary start and target states | any state to any state under velocity, acceleration and jerk limits | 🟡 velocity from any state (`VelocityState1D`); position without jerk limit, with blocked intervals (`PositionState1D`); jerk-limited position between moving states (`PositionJerkState1D`); nonzero end accelerations next | ✅ all three: no unexpected differences | ⬜ |
| Blends, jerk limit everywhere | full speed, curvature ramped within the jerk limit | 🟡 bracket proved, gap `≤ τ(1 − cos(θ/2))` | has no blends | ⬜ |

## How it fits together

```mermaid
flowchart LR
    S["spec/<br/>what must be true"] --> L["Lean 4 + Mathlib<br/>time-optimal over ℝ"]
    S --> R["Rattle code + proofs<br/>written from the spec only"]
    L -. "carried into AnTT" .-> R
    R --> B["x86-64 binary<br/>proved to meet the spec"]
    S --> T["tests/<br/>every guarantee, exact arithmetic"]
    O["Ruckig<br/>public API, pinned commit"] --> T
    B --> T
```

Proofs show that the code meets the spec. They cannot show that the spec means what you wanted. That is the job
of the tests: an established planner, run on tens of thousands of inputs, has to satisfy the same spec.

Every theorem below depends only on Lean's standard axioms (`propext`, `Classical.choice`, `Quot.sound`). CI checks
all 98 of them with [`CheckAxioms.lean`](lean/scripts/CheckAxioms.lean).

## One axis

**Velocity control** ([spec](spec/velocity-1dof.md), [`Velocity1D.lean`](lean/Trajectories/Velocity1D.lean)). An
axis at velocity `v0` must reach `vf` with acceleration in `[a_min, a_max]`. Full acceleration (or full braking) is
fastest, against every acceleration function, measurable or not; and a profile of exactly `t_f` exists **iff**
`t_f ≥ T*` (`fastest_isLeast`, `withDuration_within_iff`). That is what lets several axes finish together:

<div align="center">
<img src="docs/media/sync.gif" width="700" alt="Animated plot: three joints each change velocity; dashed lines show each joint's fastest profile, solid lines show all three synchronized to finish together at 1.8 s">
</div>

```lean
theorem fastest_isLeast (hmin : aMin < 0) (hmax : 0 < aMax) :
    IsLeast {T | ∃ u, Reaches v0 vf aMax aMin T u} (tStar v0 vf aMax aMin)
```

**Position control** ([spec](spec/position-1dof.md), [`Position1D.lean`](lean/Trajectories/Position1D.lean)). Rest
to rest over a distance `D`, under velocity and acceleration limits, the trapezoid (a triangle for short moves) is
fastest, and the feasible durations are exactly `[T*, ∞)`. The proof bounds the velocity at each instant by
`min(v_max, a_max·t, a_max·(T − t))` and integrates.

<div align="center">
<img src="docs/media/trapezoid.gif" width="700" alt="Animated plot: as the distance grows from 0.05 m to 4 m, the fastest velocity profile grows as a triangle until it touches the velocity limit at 1 m, then widens into a trapezoid; the shaded area under it is the distance">
</div>

**Jerk limits** ([spec](spec/jerk-velocity-1dof.md), [`Jerk1D.lean`](lean/Trajectories/Jerk1D.lean),
[`PositionJerk1D.lean`](lean/Trajectories/PositionJerk1D.lean)). A velocity change under acceleration and jerk
limits is the position problem one derivative higher, so the **S-curve** is fastest by the same proof. Rest to rest
under all three limits, the **7-phase S-curve** is fastest in all its shapes. The key step is that a motion's
velocity never exceeds the fastest S-curve to its own peak velocity, from either end.

## Many axes

[`Sync.lean`](lean/Trajectories/Sync.lean): when `n` axes, each with its own distance and limits, must finish
together, the least common duration is the largest of their own `T*`, and every axis can meet it
(`allMove_isLeast`).

## Braking

[`Brake.lean`](lean/Trajectories/Brake.lean), [`BrakeN.lean`](lean/Trajectories/BrakeN.lean): the guarantee behind a
protective stop. From **any** state `(v0, a0)` within the limits there is a stop that keeps velocity, acceleration
and jerk within their limits at every instant, and takes at most

```
T_stop = v_max / a_max + 2 · a_max / j        e.g. 1 m/s, 10 m/s², 1000 m/s³  →  120 ms
```

(`exists_stop`). The time-optimal stop exists: it is the least time for which the velocity change fits between the
two acceleration envelopes the jerk limit allows (`optimal_stop`). `n` axes all stop by the largest of their bounds
(`all_stop`). Ruckig's stops stay under the bound, using up to 99.95 % of it.

## Blends through a corner

The task is to move from `A` past a corner `B` to `C` without stopping and without touching `B`
([spec](spec/blend.md)). The motion obeys the stricter of the two segments' limits on speed `V`, acceleration `A`
and jerk `J`, as magnitudes in the plane. There are two scenarios, with one constraint each:

- **Blend zone:** inside the circle of radius `r` around `B` the path can be anything; outside, it stays on the
  lines.
- **Turn rate:** the tool's heading turns no faster than `ω`, even when the tool is at rest.

### The usual blend is not the fastest

[`Blend.lean`](lean/Trajectories/Blend.lean): under a turn-rate limit or a minimum turning radius, a single arc tangent
to both lines is **not** fastest. Arc – straight – arc at full speed is: turn half the angle as tightly as allowed,
cross straight, then turn the other half (`radius_isLeast`, `turnRate_isLeast`, and `…2` for legs of different
lengths).

<img src="docs/media/blend.gif" width="700" alt="Animation: two dots go from A to C past corner B at the same speed and the same tightest turning radius; the one on the usual tangent arc arrives at 3.18 s, the one turning early and crossing straight at 2.22 s">

The lower bound for every blend is a calibration, `v_max ≥ u cos(φ − ψ) + ρ k(φ − ψ) φ'`, integrated over the
motion. It needs no analysis beyond the fundamental theorem of calculus, and it also covers blends that loop.

### The blend zone

[`BlendZone.lean`](lean/Trajectories/BlendZone.lean), with speed and acceleration limits:

- **The turn fits** (`r ≥ (V²/A) tan(θ/2)`) **and `θ ≤ 118.7°`:** full-speed arc – straight – arc, starting where the
  path enters the circle, is fastest (`zone_isLeast`):
  `T* = (L1 + L2 − 2r + 2r cos(θ/2))/V + (V/A)(θ − 2 sin(θ/2))`. The proof is a calibration in *velocity space*,
  `G(v) = q²(2 − q)² K̃(φ)`, which [`tools/blend_calib.py`](tools/blend_calib.py) also checks numerically.
- **Above 120° that blend is no longer fastest**, however large the zone (`BlendSharp.zone_not_optimal`: a slight
  inward slowdown is strictly faster). The threshold is exact: more than 60° from
  the bisector, slowing down a little changes the time by `δ(2 cos φ − 1) < 0`. The fastest blend brakes slightly on
  the leg and turns along a **catenary** in velocity space, `1 − v_x = C cosh((v_y − y0)/C)`, before rejoining full
  speed ([`tools/blend_fast.py`](tools/blend_fast.py)). It never stops. This is computed two independent ways, but not
  proved:

<img src="docs/media/blend-above-120.png" width="900" alt="Left: speed through the turn against the direction of motion for corners of 150, 165 and 178 degrees; each dips below full speed near the ends, to about 0.976, 0.926 and 0.857 V. Right: time saved over the full-speed blend, zero at 120 degrees and rising to 0.03 V/A at 178 degrees">

- **Tight zones** force a slowdown. The obvious plan (brake, one arc at the speed that fits, speed up) is a proved
  upper bound (`slowArc_mem`), and the zone's size gives a lower bound (`zone_lower_bound_tight`). The optimum
  carries speed into the zone and brakes while turning; it is up to 3.6 % faster than the obvious plan.
- **Turn rate with an acceleration limit:** arc – straight – arc with `ρ = max(V/ω, V²/A)` is fastest
  (`turnAccel_isLeast`, `…2`).

### With the jerk limit everywhere

A jerk-limited motion cannot switch its sideways acceleration on at once, so the arcs above are only reached in the
limit `J → ∞`. For the real problem:

- **Lower bound** ([`BlendJerk.lean`](lean/Trajectories/BlendJerk.lean)): every jerk-limited blend takes at least the
  speed-and-acceleration optimum (`jerkZone_lower`, `jerkRate_lower`). This holds in a general model where the path
  may revisit the zone, reverse or stop, because the velocity-space calibration doesn't depend on where the point is.
- **Upper bound** ([`BlendJerkUpper.lean`](lean/Trajectories/BlendJerkUpper.lean)): a blend that never slows down,
  with its turn rate ramped up and down linearly within the jerk limit, is feasible (`jerkZone_upper`,
  `jerkRate_upper`). So the fastest time lies in `[zoneTime, zoneTime + E]`. The gap is `E ≤ τ(1 − cos(θ/2))`, with
  `τ` the ramp time, so it is at most `(2A/J)(1 − cos(θ/2))` for `J ≥ 2A²/V` (`jerk_gap_le`).
- **Numerically** ([`tools/blend_ocp_jerk.py`](tools/blend_ocp_jerk.py)), the optimum is that construction, with the
  turn rate ramped as fast as the jerk limit allows. Whether it is exactly optimal is open:

<img src="docs/media/blend-jerk.png" width="900" alt="Two panels, for 60 and 90 degree corners: time above the no-jerk optimum against the jerk limit, on a log scale. The full-speed construction's curve falls from 0.09 and 0.21 toward zero as J grows; the points of the direct numerical optimum lie on it">

An independent attempt by another agent (Cursor's GPT-6.3 Astra, [`docs/blend-astra.md`](docs/blend-astra.md),
`BlendAstra*.lean`) adds three results: exact jerk-limited optima for a family with matched legs, a proof that a
tight zone forces a slowdown before it, and `T ≥ θ/ω` for every turn-rate trip, stops included. Turning on the spot
costs time.

## Comparison with Ruckig

The [harness](oracle/ruckig/) calls Ruckig's public API at a pinned commit. The checkers test every numbered
guarantee of the specs, computing the reference times exactly (as fractions or 50-digit decimals). Within its
documented range, **Ruckig meets every spec**. All the details are in
[`docs/ruckig-comparison.md`](docs/ruckig-comparison.md).

| Problem | Cases in range | Result |
|---|---:|---|
| Velocity, `fastest` | 16,058 | worst **0.92 ulp** from the exact optimum |
| Velocity, `with_duration` | 47,537 | 33,575 met `t_f`; on 13,962 Ruckig returned a longer profile, because it treats `t_f` as a minimum where the spec rejects |
| Position, rest to rest | 20,057 | worst **1.57 ulp** from the Lean-proved `T*` |
| Velocity, jerk limit | 20,057 | worst **1.54 ulp** from the Lean-proved S-curve |
| Position, jerk limit (7-phase) | 20,069 | worst **2.99 ulp** from the Lean-proved `T*` |
| Braking | 20,000 states | every stop within the proved bound, using up to **99.95 %** of it; the proved optimal stop matches Ruckig's within `1.75e-9` |
| Verified Rattle binary vs Ruckig | 81,079 | all 16,058 shared `fastest` durations identical; `with_duration` identical on 33,573 of 33,575, the other two within 1 ulp |

<img src="docs/media/ruckig-duration-error.png" width="760" alt="Six histograms of Ruckig's duration error in ulp, one per problem: velocity fastest up to 1 ulp, with_duration mostly 0, position rest to rest up to 1.6, jerk-limited velocity up to 1.6, 7-phase up to 3, and the optimal stop mostly under 2 with a tail to 15">

**Blends:** Ruckig's community version has no blends or local intermediate waypoints. The closest baseline is to stop
at `B`, with two rest-to-rest moves and per-axis limits `V/√2`, `A/√2`, `J/√2` so that the planar limits hold. With
`V = 1 m/s`, `A = 1 m/s²`, `J = 4 m/s³` and legs of `r + 4 m`:

| Turn | Zone `r` | Proved lower bound (no jerk) | Fastest jerk-limited blend (numerical) | Ruckig, stop at `B` |
|---:|---:|---:|---:|---:|
| 45° | 2 m | 11.72 s | 11.73 s | 18.18 s |
| 60° | 2 m | 11.51 s | 11.54 s | 17.20 s |
| 90° | 3 m | 12.40 s | 12.47 s | 16.50 s |

This is not apples to apples, since the blend starts and ends at full speed and may cut the corner, but it shows
what a blend is for.

**What writing the specs and running the tests found:**

| Finding | Where it came from |
|---|---|
| `with_duration`'s "fails only when it must" was ambiguous, and its absolute tolerance was below one rounding at large limits. It is now exact, with a relative tolerance | The clean-room implementer, before writing code |
| Guarantee 7, a relative float bound on `fastest`'s time, can't hold under underflow (`vf − v0 = 5e-324` makes `T*` smaller than the smallest `f64`). It is now `ε·T* + 2⁻¹⁰⁷⁴` | The first verified binary, on six cases |
| The spec promised durations below `1e12`, but its inputs allow `2e12`. Fixed to `1e13` | Writing the test generator |
| Given a `t_f` that is too short, Ruckig returns a longer profile; the spec returns none | Running Ruckig |
| For a 1-ulp velocity change, Ruckig returns an empty profile; the spec asks for a real one | Running Ruckig |
| At the jerk-limited triangle/trapezoid boundary, Ruckig's peak acceleration exceeds `a_max` by `1e-13`, within its documented `1e-12` | Running Ruckig |

## The verified code

[`rattle/velocity/`](rattle/velocity/) holds `fastest` and `with_duration` for velocity control in Rattle;
[`rattle/position/`](rattle/position/) the same for position control ([notes](rattle/position/NOTES.md)),
[`rattle/position_jerk/`](rattle/position_jerk/) the jerk-limited 7-phase profile ([notes](rattle/position_jerk/NOTES.md)),
[`rattle/scurve/`](rattle/scurve/) the jerk-limited S-curve ([notes](rattle/scurve/NOTES.md)),
[`rattle/brake/`](rattle/brake/) the guaranteed stop ([notes](rattle/brake/NOTES.md)),
[`rattle/velocity_state/`](rattle/velocity_state/) velocity control from any state ([notes](rattle/velocity_state/NOTES.md)),
[`rattle/position_state/`](rattle/position_state/) position control from any state ([notes](rattle/position_state/NOTES.md)),
[`rattle/position_jerk_state/`](rattle/position_jerk_state/) jerk-limited position control between moving states ([notes](rattle/position_jerk_state/NOTES.md)), and more
packages follow, one per phase. A Codex agent wrote them in a clean room: it saw
the spec and Rattle's documentation, never Ruckig or another trajectory library
([`docs/clean-room.md`](docs/clean-room.md)). Each function's contract is the spec's safety-proof guarantees, over IEEE 754
binary64 and exact rationals:

- `fastest`: finite results; `a_min ≤ a ≤ a_max` exactly; `0 ≤ t ≤ 1e13`; `|v0 + a·t − vf| < 1e-8` as computed in
  `f64`; and it moves the right way.
- `with_duration`: `t = t_f` exactly; the limits hold up to a relative `1e-12`; the target is reached; and it returns a
  profile whenever the exact quotient `(vf − v0)/t_f` is within the limits.

The proofs ([`rattle/velocity/proofs/`](rattle/velocity/proofs/), about 740 lines of AnTT) bound every rounding, underflow included.
`bazel build //...` checks them and builds the binary. The binary also carries the optimality proof, the Lean theorem carried into
AnTT: `fastest`'s duration is the least over every real velocity path within the limits (`Motion.fastest_isLeast`),
and in floats it is within `2⁻⁵¹·T* + 2⁻¹⁰⁷⁴` of that optimum; `with_duration` succeeds at any `t_f` at or above it.
On all 81,079 cases it meets every guarantee of the spec, within 0.92 ulp of the exact optimum.

## From Lean to AnTT

Lean and AnTT prove the optimality claim independently. A reader compares the statements
and checks each spec’s argument that the motion models agree. Neither prover checks that translation.

For velocity control, Lean integrates acceleration `u`. AnTT bounds the change in velocity
`v` on every interval. The two parts of `IsLeast` say a path takes time `best` and every path
takes at least that long.

[lean/Trajectories/Velocity1D.lean:64-65](lean/Trajectories/Velocity1D.lean#L64-L65)

```lean
theorem fastest_isLeast (hmin : aMin < 0) (hmax : 0 < aMax) :
    IsLeast {T | ∃ u, Reaches v0 vf aMax aMin T u} (tStar v0 vf aMax aMin) :=
```

[rattle/velocity/specs/Motion.antt:6-15](rattle/velocity/specs/Motion.antt#L6-L15)

```antt
abbrev pub Reaches : ℝ → ℝ → ℝ → ℝ → ℝ → (ℝ → ℝ) → Type 1
Reaches v0 vf hi lo t v =
    (𝟘 ≤ t) × (v 𝟘 ≡ v0) × (v t ≡ vf)
    × ((s r : ℝ) → 𝟘 ≤ s → s ≤ r → r ≤ t →
        (lo * (r - s) ≤ v r - v s) × (v r - v s ≤ hi * (r - s)))

abbrev pub IsLeast : ℝ → ℝ → ℝ → ℝ → ℝ → Type 1
IsLeast v0 vf hi lo best =
    ((v : ℝ → ℝ) × Reaches v0 vf hi lo best v)
    × ((t : ℝ) (v : ℝ → ℝ) → Reaches v0 vf hi lo t v → best ≤ t)
```

[rattle/velocity/specs/Lib.antt:87-94](rattle/velocity/specs/Lib.antt#L87-L94)

```antt
abbrev pub Accurate : ℚ → Float → Type 0
Accurate best t = abs (val t - best) ≤ 1 // (2 ^ 51) * best + 1 // (2 ^ 1074)

abbrev pub Optimal : Float → Float → Float → Float → Float → Type 1
Optimal v0 vf hi lo t =
    let best = t_star v0 vf hi lo in
    (t ≡ fast_time v0 vf hi lo) × Accurate best t
    × Motion.IsLeast (real v0) (real vf) (real hi) (real lo) (rat best)
```

Each crate links to its statements and Rattle contract. The last column bounds the absolute
error in the returned duration, where `T*` is the minimum over real motions.

| Crate | Lean | AnTT | Float error bound |
|---|---|---|---|
| [velocity](docs/lean-to-antt.md#velocity) | `Velocity1D.fastest_isLeast` | `Motion.IsLeast`, `Optimal` | `2⁻⁵¹·T* + 2⁻¹⁰⁷⁴` |
| [position](docs/lean-to-antt.md#position) | `Position1D.fastest_isLeast`, `Position1D.exists_moves_iff` | `Motion.IsLeast`, `Optimal`, `RealFeasibility` | `8·2⁻⁵²·T* + 2⁻¹⁰⁷⁴` |
| [scurve](docs/lean-to-antt.md#scurve) | `Jerk1D.fastest_isLeast`, `Jerk1D.exists_changes_iff` | `Motion.IsLeast`, `Optimal` | `8·2⁻⁵²·T* + 2⁻¹⁰⁷⁴` |
| [position_jerk](docs/lean-to-antt.md#position_jerk) | `PositionJerk1D.fastest_isLeast` | `Motion.IsLeast`, `Optimal` | `8·2⁻⁵²·T* + 2⁻¹⁰⁷⁴` |
| [brake](docs/lean-to-antt.md#brake) | `Brake.optimal_stop`, `Brake.exists_stop` | `Motion.IsLeast`, `Optimal` | `8·2⁻⁵²·T* + 4·2⁻¹⁰⁷⁴` |
| [velocity_state](docs/lean-to-antt.md#velocity_state) | `VelocityState1D.fastest_isLeast` | `Motion.IsLeast`, `Optimal` | `2⁻⁵²·T* + 3·2⁻¹⁰⁷⁴` |
| [position_state](docs/lean-to-antt.md#position_state) | `PositionState1D.fastest_isLeast` | `Motion.IsLeast`, `Optimal` | `2⁻⁵²·T* + 3·2⁻¹⁰⁷⁴` |
| [position_jerk_state](docs/lean-to-antt.md#position_jerk_state) | `PositionJerkState1D.fastest_isLeast` | `Motion.IsLeast`, `Optimal` | `2⁻⁵²·T* + 4·2⁻¹⁰⁷⁴` |

## Open problems

- **Blend zone above 120°:** prove the catenary blend optimal. An argument in velocity space alone can reach about
  172° at most; closer to 180° the proof has to use positions too.
- **Jerk-limited blends:** prove the full-speed construction exactly optimal, closing the `O(A/J)` bracket.
- **Tight zones:** find the exact optimum between the proved bounds.

The full plan is in [ROADMAP.md](ROADMAP.md).

## Try it

Everything runs in Docker, on Linux or macOS:

```sh
# The Lean proofs (downloads Mathlib's prebuilt cache, ~5 GB, once). On macOS, Docker's file sharing can run out of
# file handles when Lean checks modules in parallel; building them one at a time avoids it.
cd lean && docker compose run --rm lean sh -c 'lake exe cache get && for m in Velocity1D Position1D Sync Jerk1D \
  PositionJerk1D Brake BrakeN Blend BlendZone BlendAstra BlendAstraTime BlendAstraBounds BlendAstraJoin \
  BlendAstraUpper BlendAstraRate BlendAstraSharp BlendAstraStop BlendAstraRest BlendAstraPlan BlendAstraPolynomial \
  BlendAstraExamples BlendJerk BlendJerkUpper; do lake build Trajectories.$m; done && lake build' && cd ..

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

# Figures, and the numerical blend checks
docker compose run --rm py python tools/animate.py
docker compose run --rm py python tools/ruckig_plots.py
docker compose run --rm py python tools/blend_plots.py
docker compose run --rm py python tools/blend.py
```

Rattle runs on x86-64 Linux only, and building its compiler takes 3–6 hours and 32 GB of memory;
[`jobs/bootstrap_job.sh`](jobs/bootstrap_job.sh) does it on a remote machine. With the compiler in
`build/rattle-src/rattle/build/rattle`, the crates prove and build locally, also on Apple silicon under emulation
(the standard library once, about 15 minutes; then a crate in under a minute):

```sh
docker compose run --rm rattle sh -c 'cd rattle && bazel --host_jvm_args=-Xmx3g build --local_resources=memory=5000 //...'
```

On a remote host, [`jobs/prove_job.sh`](jobs/prove_job.sh) proves and builds [`rattle/`](rattle/) and runs the binary on `cases.txt`. Check its output with
`tests/check.py build/cases.txt results.txt --strict`.

## Repository layout

| Path | Contents |
|---|---|
| [`spec/`](spec/) | What the code must guarantee. The only input for writing the implementation |
| [`lean/`](lean/) | The math, in Lean 4 + Mathlib |
| [`rattle/`](rattle/) | The Rattle crates, one package per phase (`velocity/`, …): code, contracts (`specs/`) and proofs (`proofs/`) |
| [`oracle/ruckig/`](oracle/ruckig/) | A harness for Ruckig's public API; Ruckig is fetched at a pinned commit |
| [`tests/`](tests/) | Case generators and the guarantee-by-guarantee checkers |
| [`tools/`](tools/) | Figures, and numerical checks: the blend formulas, the calibration, the optimal-control solvers |
| [`jobs/`](jobs/) | Remote builds: the Rattle compiler, and building and proving the crate |
| [`docs/`](docs/) | The Ruckig comparison, the independent blend attempt, the clean-room rules, the figures |
| [`.claude/skills/`](.claude/skills/) | Rattle's own agent skills, Apache-2.0 |

## What you have to trust

- **The spec,** and that its statements say what you mean. Read the [`spec/`](spec/) files and the definitions and
  theorem statements of each Lean module; the proofs need no reading.
- **Lean's kernel and Mathlib's definitions** for the math.
- **Rattle's trusted base** for the code: its unverified front end, its MIR semantics and its model of x86 and Linux.
  Rattle is a research preview with known holes; see its
  [threat model](https://github.com/anthropics/rattle/blob/main/rattle/docs/THREAT_MODEL.md).
- For all eight verified binaries (velocity control, position control, the S-curve, the jerk-limited 7-phase profile,
  the guaranteed stop, velocity and position control from any state, and jerk-limited position control between
  moving states) the Lean theorems are carried into Rattle's logic (AnTT), so the binaries themselves prove
  they are time-optimal. What links the two provers is by reading: AnTT uses bounded increments or antiderivatives,
  depending on the crate, and each spec argues that the two models agree.

## About

The specs, proofs and code are written with AI agents: Claude; Codex for most of the Lean proofs and the Rattle code;
Cursor's GPT-6.3 Astra for an independent blend attempt; Gemini and Meta's Muse Wonder for some builds and fixes. Lean and Rattle check the results: the checkers decide
what counts as proved, not the agents. The project is independent, and not affiliated with Anthropic or with Ruckig's
authors. No Ruckig code is in this repository.

MIT licensed. Rattle's skills in `.claude/skills/` are Apache-2.0, with their notice.
