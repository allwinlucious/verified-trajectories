# Crates on theorems translated from Lean (a trial)

`velocity` and `position_jerk` again, with the least-time theorem of each taken from the Lean proof and not
written a second time by hand. Rattle's own translator turns the Lean theorem into AnTT, both AnTT kernels
check it, and a short bridge applies it to AnTT's reals. The shipped crates in `rattle/velocity` and
`rattle/position_jerk` are not changed and do not use anything here.
[docs/lean-translator.md](../docs/lean-translator.md) has the results and the cost.

| Folder | What it is | Written by |
|---|---|---|
| `theorems.txt` | the Lean theorems to translate | hand |
| `ml/src` | their translation, with all of Lean's core and Mathlib that they use (100 MB, not in git) | `generate.sh` |
| `statements/` | each translated theorem as the kernels read it, with every definition it mentions | `generate.sh` |
| `realmodel/` | AnTT's reals as a complete ordered field, in the form the theorems ask for (92 lines) | hand |
| `logic/` | Rattle's logic with `ml`, `realmodel` and the library `reals_classical` added | hand |
| `velocity/` | the crate; `proofs/Motion.antt` is the bridge (59 lines) | hand; all else links to `rattle/velocity` |
| `position_jerk/` | the crate; `proofs/Motion.antt` is the bridge and the proof that the S-curve attains the time | hand; all else links to `rattle/position_jerk` |

## What is the same as in the shipped crates, and what is not

- **Same:** `src/` and `specs/` are symbolic links to the shipped crate, so the contracts, and the statement of
  the least time in `specs/Motion.antt`, are the same files. Every proof file but `proofs/Motion.antt` is a
  link too. `fastest_isLeast` in `proofs/Motion.antt` has the statement of the shipped file, and the other
  proofs use it by that statement.
- **Different:** how `fastest_isLeast` is proved, and what the proof rests on. The verdicts here are
  conditional on two axioms, which `NAME_cli.verdict.axioms` lists: excluded middle (`Prim.Axiom.lem`) and the
  translator's choice function (`ml.Base.Choice.eps`). They are what Lean's `Classical.choice` becomes in
  AnTT. The shipped crates use no axiom. That is why this is a trial beside them, in a Bazel workspace of its
  own: nothing that builds, checks or packages `rattle/` (`bazel build //...` there, CI, `tools/release.py`)
  sees this folder, and CI does not build it.

## How a Lean theorem reaches a crate

1. **Lean.** Beside its theorem over Mathlib's reals, a solver gets a theorem named `model`
   (`Trajectories.Velocity1D.model`, `Trajectories.PositionJerk1D.model`). It says the same for any type `R`
   with operations `zero one add mul neg le` that obey the 17 laws of a complete ordered field, and it
   writes every definition out, so that its statement uses nothing of Mathlib.
   [`Trajectories.Model`](../lean/Trajectories/Model.lean) proves once that such a type is the reals.
2. **Translation.** `generate.sh` translates the `model` theorems. Because the statement is about an
   arbitrary `R`, it can be applied to AnTT's own reals, which are not Mathlib's.
3. **Bridge.** `proofs/Motion.antt` applies the translated theorem to `reals.Dedekind.ℝ`, with the laws from
   AnTT's `reals` library and from `realmodel`, and turns the result into the statement of
   `specs/Motion.antt`.

The idea of the `model` theorem and most of `realmodel` come from Rattle's translation of the Generalized
Riemann Hypothesis (`antt/mathlib/grh`).

## Build

```
translated/generate.sh        # makes ml/src; about 4 minutes once AnTT is built
docker compose run --rm rattle sh -c 'cd translated && bazel build \
    //velocity:velocity_cli //position_jerk:position_jerk_cli'
```

Rattle only runs on x86-64 Linux; see [docs/reproduce.md](../docs/reproduce.md) for the Rattle sources and
the compiler that the build needs.
