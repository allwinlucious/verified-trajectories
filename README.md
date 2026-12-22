<div align="center">

# verified-trajectories

**Robot motion code that is proved correct, from the math down to the machine code, and written by AI agents.**

[![Lean proofs](https://github.com/allwinlucious/verified-trajectories/actions/workflows/lean.yml/badge.svg)](https://github.com/allwinlucious/verified-trajectories/actions/workflows/lean.yml)
[![Ruckig vs spec](https://github.com/allwinlucious/verified-trajectories/actions/workflows/spec-tests.yml/badge.svg)](https://github.com/allwinlucious/verified-trajectories/actions/workflows/spec-tests.yml)
[![theorems checked: 126](https://img.shields.io/badge/theorems%20checked-126-0f4a96)](lean/scripts/CheckAxioms.lean)
[![verified binaries: 8](https://img.shields.io/badge/verified%20binaries-8-f47230)](rattle/)
[![License: MIT](https://img.shields.io/badge/license-MIT-666666)](LICENSE)


<a href="examples/README.md">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="examples/media/rail-dark.gif">
  <img src="examples/media/rail-light.gif" width="900" alt="A camera carriage on a linear rail, moved by the verified one-joint binaries. Beside it: the camera's path in 3D, and position, velocity, acceleration and jerk within their limits">
</picture>
</a>
</div>

A motion planner decides how a robot joint speeds up and slows down. If it is wrong, the robot jerks, breaks a limit
or crashes. Tests can only sample its answers. This project shows another way: **given a good spec, AI agents can
prove the math, translate it into [Rattle](https://github.com/anthropics/rattle), and build a binary that is proved
to meet the spec it was written from.**

> The specs now ask for a wider input range than today's binaries accept. Each spec's status paragraph says what its
> binary's proof covers until it is proved again.

```mermaid
flowchart LR
    S["<b>Spec</b><br/>what must be true,<br/>in physics terms"]
    L["<b>Lean proof</b><br/>no motion within the<br/>limits is faster"]
    R["<b>Rattle code + AnTT proof</b><br/>the code finds that motion,<br/>rounding included"]
    B["<b>x86-64 binary</b><br/>proved to do<br/>what the code says"]
    T["<b>Tests</b><br/>262,593 cases,<br/>exact reference times"]
    S --> L -->|"theorem restated<br/>and proved again"| R -->|"Rattle's verified<br/>backend"| B
    S -->|"written from<br/>the spec alone"| R
    S --> T
    B --> T
```

[Lean](https://lean-lang.org) checks mathematical proofs. Rattle is a Rust-like language whose build succeeds only
if the program is proved to meet its contracts; AnTT is the language of those proofs.

Eight binaries have come out of this pipeline. These are answers from three of them:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/media/moves-dark.png">
  <img src="docs/media/moves-light.png" width="900" alt="Velocity, acceleration and jerk over time for three moves computed by the verified binaries, each with its limits as dashed lines: 1 m from rest to rest in 1.483 s; a joint moving forward that must reach a target behind it in 1.084 s; an emergency stop while still speeding up in 0.517 s. Every curve stays within its limits">
</picture>

Each move pushes against its limits because it is the fastest one possible. That is a theorem, not an observation:
**no motion within the limits is faster**, and the binary's duration is within a proved rounding error of that
optimum. [From Lean to AnTT](#from-lean-to-antt) follows that guarantee down to the code.

## What works today

**Note on the specs.** The linked specs now state the target range (limits in `[1e-6, 1e9)`, duration at
most `7e3 s`, errors otherwise) and relative/ulp-floored bounds. The eight binaries are still proved against
the earlier specs: limits in `[1e-6, 1e6]`, durations at most `1e13`, the old velocity/displacement caps and
fixed bounds recorded exactly in each crate's `specs/` and each spec's status paragraph (for example
`V_TOL = 1e-8`, `A_TOL = 1e-12`, `P_TOL = 1e-8`, and brake `T_stop < 1e13`). They do not yet implement the
updated range or bounds.

| The binary computes the fastest… | Limits | Spec | Lean | Code | Cases passed |
|---|---|---|---|---|---:|
| change of velocity | acceleration | [spec](spec/velocity-1dof.md) | [proof](lean/Trajectories/Velocity1D.lean) | [`velocity`](rattle/velocity/) | 81,079 |
| change of velocity | + jerk | [spec](spec/jerk-velocity-1dof.md) | [proof](lean/Trajectories/Jerk1D.lean) | [`scurve`](rattle/scurve/) | 40,273 |
| change of velocity, from any state | + jerk | [spec](spec/velocity-state-1dof.md) | [proof](lean/Trajectories/VelocityState1D.lean) | [`velocity_state`](rattle/velocity_state/) | 20,310 |
| move, rest to rest | velocity, acceleration | [spec](spec/position-1dof.md) | [proof](lean/Trajectories/Position1D.lean) | [`position`](rattle/position/) | 40,126 |
| move, from any state | velocity, acceleration | [spec](spec/position-state-1dof.md) | [proof](lean/Trajectories/PositionState1D.lean) | [`position_state`](rattle/position_state/) | 20,352 |
| move, rest to rest | + jerk | [spec](spec/position-jerk-1dof.md) | [proof](lean/Trajectories/PositionJerk1D.lean) | [`position_jerk`](rattle/position_jerk/) | 20,259 |
| move, between moving states ¹ | + jerk | [spec](spec/position-jerk-state-1dof.md) | [proof](lean/Trajectories/PositionJerkState1D.lean) | [`position_jerk_state`](rattle/position_jerk_state/) | 20,046 |
| emergency stop, from any state ² | + jerk | [spec](spec/brake-1dof.md) | [proof](lean/Trajectories/Brake.lean) | [`brake`](rattle/brake/) | 20,148 |

¹ Acceleration must be zero at the start and at the end.<br/>
² Any state within the limits from which the velocity limit can still be kept.

**Not done yet:**

- **No library.** The binaries are test programs that read text, one per problem. You can't yet call them from a
  robot controller; the [control-loop library](spec/library-and-online-loop.md) is only a spec. It is released only
  after the general any-state solver is proved. An importable C++/Python library without a verdict will then ship
  too, labelled as such, beside the verified control program.
- **No binary for the general move**, from any state to any state under a jerk limit. Its math is
  [proved](lean/Trajectories/PositionJerkGeneral1D.lean).
- **One axis only.** Synchronized axes and blends through a corner have [math, partly proved](docs/math.md), and no
  binary.

<img src="docs/media/status.png" width="900" alt="Progress matrix: eight problems against five steps (spec, Lean proof, Rattle binary, Ruckig meets the spec, binary vs Ruckig). Velocity, position, S-curve, 7-phase and braking are done in every step. Arbitrary states has its spec and Lean proof done and its binaries partly. Many axes and blends have a spec, a partial Lean proof and no binary">

[Roadmap](ROADMAP.md) · [Progress log](docs/progress.md)

## Do the proofs hold up in practice?

The proofs say how far a binary's duration may be from the exact optimum. We ran all eight binaries and measured it.
**Every answer passed its strict checker, and every fastest duration stayed inside its proved bound:**

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/media/accuracy-dark.png">
  <img src="docs/media/accuracy-light.png" width="900" alt="For each of the eight binaries, the middle and worst error in the duration as a share of the proved bound. The worst cases are 46 % for velocity, 12 % for position, 15 % for velocity with a jerk limit, 18 % for the rest-to-rest jerk-limited move, 74 % for the stop, and 99.6 %, 98.5 % and 95 % for the three binaries that start from any or a moving state">
</picture>

The bounds are tiny: at most 8 parts in 2⁵², about 2 femtoseconds on a one-second move. For the last three binaries
the worst case nearly reaches the bound, so the proofs promise little more error than really occurs.

A proof can't tell you that the *spec* is wrong. So [Ruckig](https://github.com/pantor/ruckig), an established
open-source trajectory generator, runs against the same specs in CI as an independent check. Within the old test
range the two agree, apart from known differences, listed in the specs, the
[comparison](docs/ruckig-comparison.md) and the [progress log](docs/progress.md). There is also a
[speed benchmark](docs/benchmark.md) of the first five binaries; two of them have changed since.

Writing the specs and tests this way caught real mistakes in the specs:

| Mistake in the spec | Caught by |
|---|---|
| It promised durations below 10¹² s, but its own inputs allow 2·10¹² s | writing the test generator |
| "Fails only when it must" could be read in two ways | the agent implementing it, before writing any code |
| Its error bound was impossible for the smallest floating-point numbers | running the first verified binary |

## From Lean to AnTT

Here is one guarantee followed down the chain, for the simplest binary, `velocity`. **In Lean:** the least time in
which any acceleration `u` within the limits takes the velocity from `v0` to `vf` is `tStar`.

[lean/Trajectories/Velocity1D.lean:64-65](lean/Trajectories/Velocity1D.lean#L64-L65)

```lean
theorem fastest_isLeast (hmin : aMin < 0) (hmax : 0 < aMax) :
    IsLeast {T | ∃ u, Reaches v0 vf aMax aMin T u} (tStar v0 vf aMax aMin) :=
```

**In AnTT**, Rattle's logic, the same claim: some motion takes the time `best`, and every motion takes at least that.

[rattle/velocity/specs/Motion.antt:12-15](rattle/velocity/specs/Motion.antt#L12-L15)

```antt
abbrev pub IsLeast : ℝ → ℝ → ℝ → ℝ → ℝ → Type 1
IsLeast v0 vf hi lo best =
    ((v : ℝ → ℝ) × Reaches v0 vf hi lo best v)
    × ((t : ℝ) (v : ℝ → ℝ) → Reaches v0 vf hi lo t v → best ≤ t)
```

**In Rattle**, the code. Its last `ensures` ties the returned duration to that least time. If any of these clauses
could fail for any allowed input, the proof would not go through:

[rattle/velocity/src/motion.rt:20-39](rattle/velocity/src/motion.rt#L20-L39)

```rt
#[total]
pub fn fastest<level l>(v0: f64, vf: f64, a_max: f64, a_min: f64) -> Profile
    where l >= 1, logic l
    requires { specs.Inputs v0 vf a_max a_min }
    ensures finite { IsFinite result.0 × IsFinite result.1 }
    ensures limits { T (le a_min result.0) × T (le result.0 a_max) }
    ensures duration { T (le specs.zero result.1) × T (le result.1 specs.t_hi) }
    ensures reaches { specs.Reaches v0 vf result.0 result.1 }
    ensures direction {
        (T (lt v0 vf) → T (lt specs.zero result.0))
        × (T (lt vf v0) → T (lt result.0 specs.zero))
        × (T (eq v0 vf) → T (eq result.1 specs.zero))
    }
    ensures optimal { specs.Optimal v0 vf a_max a_min result.1 }
{
    let a = if vf < v0 { a_min } else { a_max };
    let delta = vf - v0;
    let t = delta / a;
    Profile { a, t }
}
```

The other crates follow the same pattern. The last column bounds the error of the returned duration against the
optimum `T*`; [the guide](docs/lean-to-antt.md) shows every pair of statements side by side.

| Crate | Lean theorem | Proved error bound |
|---|---|---|
| [velocity](docs/lean-to-antt.md#velocity) | `Velocity1D.fastest_isLeast` | `2⁻⁵¹·T* + 2⁻¹⁰⁷⁴` |
| [position](docs/lean-to-antt.md#position) | `Position1D.fastest_isLeast`, `Position1D.exists_moves_iff` | `8·2⁻⁵²·T* + 2⁻¹⁰⁷⁴` |
| [scurve](docs/lean-to-antt.md#scurve) | `Jerk1D.fastest_isLeast`, `Jerk1D.exists_changes_iff` | `8·2⁻⁵²·T* + 2⁻¹⁰⁷⁴` |
| [position_jerk](docs/lean-to-antt.md#position_jerk) | `PositionJerk1D.fastest_isLeast` | `8·2⁻⁵²·T* + 2⁻¹⁰⁷⁴` |
| [brake](docs/lean-to-antt.md#brake) | `Brake.optimal_stop`, `Brake.exists_stop` | `8·2⁻⁵²·T* + 4·2⁻¹⁰⁷⁴` |
| [velocity_state](docs/lean-to-antt.md#velocity_state) | `VelocityState1D.fastest_isLeast` | `2⁻⁵²·T* + 3·2⁻¹⁰⁷⁴` |
| [position_state](docs/lean-to-antt.md#position_state) | `PositionState1D.fastest_isLeast` | `2⁻⁵²·T* + 3·2⁻¹⁰⁷⁴` |
| [position_jerk_state](docs/lean-to-antt.md#position_jerk_state) | `PositionJerkState1D.fastest_isLeast` | `2⁻⁵²·T* + 4·2⁻¹⁰⁷⁴` |

## Check it yourself

You need Docker, and nothing else on your machine.

| To check | Run | Needs |
|---|---|---|
| The test checkers catch bad answers | `docker compose run --rm -T py python -m unittest discover -s tests -p 'test_*_checker.py'` | seconds, once the image is built |
| The math | `cd lean`, then `docker compose run --rm lean sh -c 'lake exe cache get && lake build && lake env lean scripts/CheckAxioms.lean'` | a 5 GB download |
| Ruckig against the specs | [these commands](docs/reproduce.md#the-tests) | a few minutes |
| The binaries and their proofs | [build Rattle](docs/reproduce.md#the-rattle-binaries), then `bazel build //...` | 32 GB of memory and 3–6 hours, once |

The [latest CI runs](https://github.com/allwinlucious/verified-trajectories/actions) show the first three. CI does
**not** build the Rattle crates or run the binaries, because of that last row.

## What you have to trust

You don't have to trust the agents, or read their 24,000 lines of AnTT proofs: a machine checks those. You do have
to trust:

- **The statements.** Read the [specs](spec/), the Lean definitions and theorem statements, and the Rattle contracts.
  Each spec's status paragraph states the earlier range and bounds the current binary's proof actually covers; the
  other sections state the updated target range and bounds.
- **The step from Lean to AnTT.** Agents restated each theorem by hand and proved it again. No machine checks that
  the two statements mean the same; [the guide](docs/lean-to-antt.md) lets you compare them. Rattle's automatic
  translator has [worked on a trial theorem](docs/lean-translator.md), but no binary uses it yet.
- **The checkers.** Lean's kernel with its three standard axioms, and Rattle's trusted base: its front end, its logic
  and its models of x86 and Linux. Rattle is a research preview with
  [known holes](https://github.com/anthropics/rattle/blob/main/rattle/docs/THREAT_MODEL.md).

And know the limits of what is proved:

- The accepted input range in the specs is our own: positive kinematic limits in `[1e-6, 1e9)`, trajectory duration at
  most `7e3 s`, anything else an error. Accuracy bounds in the specs are relative to the values, ulp-floored, and as
  tight as [wide-limit-bounds.md](docs/wide-limit-bounds.md) shows. **The current binaries still have the old range
  and old bounds**: limits up to `1e6`, durations up to `1e13`, old caps (`±1e6`/`±2000` velocities, `2000`/`10000`
  displacements) and fixed tolerances (e.g. `1e-8` distances/velocities, `1e-12` limit allowances, brake
  `T_stop < 1e13`), recorded exactly in each crate's `specs/` and `NOTES.md`. The specs and binaries must be brought
  together by the work in [input-range-work.md](docs/input-range-work.md) and the proof changes.
- The contracts hold for the input ranges each binary implements, and cover the solver functions. The text input and
  output around them is not verified, and neither is speed.
- In the current binaries' old contracts, rounding is allowed for: velocity and acceleration may exceed a limit by up
  to one part in 10¹², and the target is normally reached to within 10⁻⁸. The updated specs replace those loose or
  impossible decimals with relative/ulp-floored bounds.
- The three `_state` binaries currently still carry the old fixed allowances on extreme inputs. For example, on a
  reversal lasting 4·10¹² s, `position_jerk_state` ends
  [about 181 m from its target](spec/position-jerk-state-1dof.md#binary64-guarantees), and its old contract allows it;
  the updated spec rejects that duration above `7e3 s` and uses relative bounds instead.
- `position_jerk_state` is slow: about 10 ms per call, too slow for a fast control loop.

## How the agents worked

One agent writes the spec. A fresh one, which has seen
[only the spec and Rattle's documentation](docs/clean-room.md), writes the code. Later crates were also reviewed by another agent. Claude,
Codex, Gemini, Cursor's GPT-6.3 Astra and Meta's Muse Wonder have all taken part, and the
[progress log](docs/progress.md) says who did what. None of them decides what counts as proved: Lean and Rattle do.

## Find your way around

| | |
|---|---|
| [`spec/`](spec/) | What the code must guarantee; the only input for writing it |
| [`lean/`](lean/) · [the math explained](docs/math.md) | The proofs, with animations, and the open problems |
| [`rattle/`](rattle/) · [the code explained](docs/verified-code.md) | The eight crates: code, contracts and proofs |
| [`tests/`](tests/) · [`oracle/ruckig/`](oracle/ruckig/) | Case generators, strict checkers, and the harness that runs Ruckig |
| [`tools/`](tools/) · [`jobs/`](jobs/) | Figures and numerical checks; remote builds |
| [Reproduce everything](docs/reproduce.md) | Every command, including the one that draws the figures above |

This project is independent, and not affiliated with Anthropic or with Ruckig's authors. It contains no Ruckig code.
MIT licensed; Rattle's skills in [`.claude/skills/`](.claude/skills/) are Apache-2.0.
