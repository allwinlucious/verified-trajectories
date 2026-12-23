<div align="center">

# verified-trajectories

**AI agents wrote this robot motion code, and machine-checked proofs say what it does.**

[![Lean proofs](https://github.com/allwinlucious/verified-trajectories/actions/workflows/lean.yml/badge.svg)](https://github.com/allwinlucious/verified-trajectories/actions/workflows/lean.yml)
[![Rattle crates](https://github.com/allwinlucious/verified-trajectories/actions/workflows/rattle.yml/badge.svg)](https://github.com/allwinlucious/verified-trajectories/actions/workflows/rattle.yml)
[![Ruckig vs spec](https://github.com/allwinlucious/verified-trajectories/actions/workflows/spec-tests.yml/badge.svg)](https://github.com/allwinlucious/verified-trajectories/actions/workflows/spec-tests.yml)
[![License: PolyForm Noncommercial](https://img.shields.io/badge/license-PolyForm%20Noncommercial-666666)](LICENSE)

<a href="examples/README.md">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="examples/media/rail-dark.gif">
  <img src="examples/media/rail-light.gif" width="900" alt="A camera carriage on a linear rail, moved by the recorded answers of the verified one-joint binaries. Beside it: the camera's path in 3D, and position, velocity, acceleration and jerk within their limits">
</picture>
</a>
</div>

A motion planner decides how a robot joint speeds up and slows down. If it is wrong, the robot jerks, breaks a limit
or crashes, and tests can only sample its answers. So here **AI agents prove the math, carry it into
[Rattle](https://github.com/anthropics/rattle), and build binaries proved to meet the specs they were written from.**

> **One of the eight binaries is proved for an earlier input range.** The specs now ask for wider limits, shorter
> durations and tighter bounds; [`velocity`](rattle/velocity/), [`position`](rattle/position/),
> [`scurve`](rattle/scurve/), [`brake`](rattle/brake/), [`position_jerk`](rattle/position_jerk/),
> [`velocity_state`](rattle/velocity_state/) and [`position_state`](rattle/position_state/) implement them. Each
> spec's status paragraph says what its binary's proof covers.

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

## Fastest, as a theorem

Each of these moves, computed by the binaries, pushes against its limits. **No motion within the limits is faster**,
and the returned duration is within a proved rounding error of that optimum.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/media/moves-dark.png">
  <img src="docs/media/moves-light.png" width="900" alt="Velocity, acceleration and jerk over time for three moves computed by the verified binaries, each with its limits as dashed lines: 1 m from rest to rest in 1.483 s; a joint moving forward that must reach a target behind it in 1.084 s; an emergency stop while still speeding up in 0.517 s. Every curve stays within its limits">
</picture>

The bounds are at most 8 parts in 2⁵², about 2 femtoseconds on a one-second move. Measured on 262,593 cases,
every answer passed its strict checker and every fastest duration stayed inside its bound
([evaluation](https://github.com/allwinlucious/verified-trajectories/wiki/Evaluation)).

## What works, and what does not yet

Eight verified binaries, each solving one problem for **one joint**:

| The binary computes the fastest… | No jerk limit | Jerk limit |
|---|---|---|
| change of velocity | [`velocity`](rattle/velocity/) | [`scurve`](rattle/scurve/), [`velocity_state`](rattle/velocity_state/) (from any state) |
| move, rest to rest | [`position`](rattle/position/) | [`position_jerk`](rattle/position_jerk/) |
| move, between moving states | [`position_state`](rattle/position_state/) (from any state) | [`position_jerk_state`](rattle/position_jerk_state/) (zero end accelerations) |
| emergency stop | | [`brake`](rattle/brake/) |

**Not yet:**

- **No library.** The binaries are test programs that read text; a robot controller can't call them. The
  [control-loop library](spec/library-and-online-loop.md) is only a spec.
- **No fully proved binary for the general jerk-limited move** (any state to any state). Its math is
  [proved in Lean](lean/Trajectories/PositionJerkGeneral1D.lean), and a
  [binary](rattle/position_jerk_general/NOTES.md#what-is-proved) passes the tests, but its optimality is proved
  only for a few exact inputs.
- **One axis only.** Synchronized axes and blends through a corner have [math, partly proved](docs/math.md).
- `position_jerk_state` takes about 0.1 ms per call on average over the generated cases, and a few ms on the slowest
  edge inputs found. Nothing is proved about its running time.

## Try it

With Docker, from a clone of this repository:

```sh
# the checkers that judge the binaries reject bad answers
docker compose run --rm -T py python -m unittest discover -s tests -p 'test_*_checker.py'

# check the math (downloads about 5 GB)
cd lean && docker compose run --rm lean sh -c 'lake exe cache get && lake build && lake env lean scripts/CheckAxioms.lean'
```

CI builds and proves all eight Rattle crates too. To build them yourself, see
[reproducing it](https://github.com/allwinlucious/verified-trajectories/wiki/Reproducing-It).

## What you have to trust

The proofs are machine-checked, so you need not read them. You do have to trust the **statements** (specs, theorems,
contracts), the **hand-made step from Lean to AnTT**, and the **checkers** (Lean's kernel and Rattle, a research
preview). The contracts cover the solver functions, not the text input and output around them, and not speed.
[The full list](https://github.com/allwinlucious/verified-trajectories/wiki/Limitations-and-Threats-to-Validity) includes a case
where an old contract allows a miss of about 181 m.

## Read more

- [Method](https://github.com/allwinlucious/verified-trajectories/wiki/Method): how agents prove and build it, with one guarantee followed from Lean to AnTT to Rattle code
- [Robot demos](https://github.com/allwinlucious/verified-trajectories/wiki/Robot-Demos): only the one-joint demo is planned by verified code
- [Conclusion and future work](https://github.com/allwinlucious/verified-trajectories/wiki/Conclusion-and-Future-Work) and [progress log](docs/progress.md)

This project is independent, and not affiliated with Anthropic or with Ruckig's authors. It contains no Ruckig code.
Free for noncommercial use under [PolyForm Noncommercial](LICENSE); [commercial use needs a paid license](COMMERCIAL.md). Rattle's skills in [`.claude/skills/`](.claude/skills/) are Apache-2.0.
