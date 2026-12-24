# Consolidation plan: one spec, one Lean proof, its translation, one Rattle build

The end state: a reader opens one spec, finds one Lean theorem for each guarantee about the motion, and the
Rattle build proves the code on that same theorem, translated by Rattle's own tool
([trial](lean-translator.md)). Nothing in between is argued by hand. This plan lists what merges, what goes and
in which order. Nothing below is done yet except where it says so.

## The chain, and what each link replaces

| Link | Today | End state |
|---|---|---|
| Spec | 16 files in `spec/` | one document, five chapters |
| Lean | one theorem per solver over Mathlib's reals and integrals | the same, plus one `model` theorem per solver: the crate's own statement, in any complete ordered field ([`Trajectories.Model`](../lean/Trajectories/Model.lean)) |
| Lean to AnTT | a second proof written by hand in each crate, and [lean-to-antt.md](lean-to-antt.md) (728 lines) arguing that both say the same | the translator's output (`rattle/translated/ml`, generated), checked by both AnTT kernels |
| Rattle | `proofs/Motion.antt` and its helpers: 46 lines in `velocity`, 1,601 in `position_jerk`, 895 in `brake` | a bridge of about 50 lines per crate, which applies the translated theorem to AnTT's reals |

Done for `velocity` in the trial: [`rattle/translated/velocity`](../rattle/translated/velocity/) builds the crate with
its `specs/` and `src/` unchanged and its least-time theorem taken from Lean.

## One decision comes first

The translated proofs rest on two axioms, excluded middle (`Prim.Axiom.lem`) and the translator's choice
function (`ml.Base.Choice.eps`). They are what Lean's own `Classical.choice` becomes in AnTT. The hand-written
proofs use neither, and CI refuses any Rattle target with an axiom. So either the verdicts of the shipped
binaries list these two axioms (README trust section, and CI allows exactly these two), or the hand-written
proofs stay and the translation remains a second, independent check. The trial keeps both: the shipped
`//velocity` is untouched, and `//translated/velocity` is the same crate on the translated theorem.

## Specs: 16 files become one document

| Chapter | Takes in | Note |
|---|---|---|
| One axis | `velocity-1dof`, `jerk-velocity-1dof`, `position-1dof`, `position-jerk-1dof`, `velocity-state-1dof`, `position-state-1dof`, `position-jerk-state-1dof`, `position-jerk-general-1dof` | one section per problem; the parts they repeat (limits, the profile, "The program, for tests", "Checked by tests") are written once |
| Braking | `brake-1dof` | |
| Many axes | `sync-ndof`, `many-axes-modes`, `multi-axis-rest` | `multi-axis-rest` is the rest-to-rest case, which `sync-ndof` already has a section for |
| The library | `library-and-online-loop`, `limits-and-durations` | |
| Accepted input and errors | the "Inputs" and "Accepted input range and errors" sections of all of the above | one table of ranges and error codes |

`spec/blend.md` is not the spec of any shipped code (its input section says "not yet implemented"). It moves to
`docs/blends.md` with `docs/blend-astra.md`.

Each section of the one-axis chapter ends with the name of its Lean `model` theorem. The statement that
`specs/Motion.antt` gives in AnTT is that theorem, so the spec no longer needs a paragraph on how the two relate.

## Docs: 20 files become 9

| Stays or new | Takes in | Goes |
|---|---|---|
| `math.md` | | |
| `lean-translator.md`, renamed "From the Lean proof to the Rattle build" | the layout part of `verified-code.md` | `lean-to-antt.md`, once the last crate uses its translated theorem |
| `library.md` | `library-design.md` (what was built; its open decisions become issues), `calling-from-python-and-cpp.md` | |
| `speed.md` | `benchmark.md`, `general-solver-speed.md`, `moving-states-speed.md` | the analyses of changes that are done, each cut to a paragraph |
| `input-range.md` | `input-range-work.md`, `wide-limit-bounds.md` | the per-crate work lists, once done |
| `ruckig-comparison.md` | `many-axes-modes.md` | |
| `blends.md` | `spec/blend.md`, `blend-astra.md` | |
| `clean-room.md`, `reproduce.md` | | |
| `progress.md` with `status.toml` | | this plan, when it is carried out |

## Lean: 37 modules

- The solver proofs stay as they are. Each gets a `model` theorem beside its main theorem, as
  `Velocity1D.model` shows: about 60 lines that carry the theorem across `Model.exists_same`, plus the proof
  that the crate's integral-free statement of a motion and Mathlib's integral agree on the feasible durations
  (`Velocity1D.exists_reaches_iff_path`). That second part is the argument that `lean-to-antt.md` makes in words
  today.
- The 17 `Blend*` modules (6,547 of 14,700 lines) are research on blends, with no crate. They move to their own
  library in the same Lake package, so that the solver proofs build, and are translated, without them.

## Rattle

- `rattle/translated/` holds what all crates share: the translated library, the facts that make AnTT's reals a
  model (`realmodel`, 90 lines, once), and the logic that adds both.
- Per crate, `proofs/Motion.antt` becomes the bridge. The other proofs (floating point, the solver's steps) do
  not change: they use `fastest_isLeast` by its statement only.

## Order of work

1. The decision on the two axioms.
2. `velocity`: switch `//velocity` to the translated logic (one attribute and the bridge file) and delete
   `rattle/translated/velocity`.
3. The six crates whose `specs/Motion.antt` already speaks only of the order and the field operations
   (`position`, `scurve`, `velocity_state`, `position_state`, `position_jerk_state`, `position_jerk_general`):
   write each `model` theorem in Lean, translate, bridge. No spec changes.
4. `position_jerk` and `brake`, whose `specs/Motion.antt` uses AnTT's own integral: either restate their motions
   in the integral-free form of `position_jerk_general` (a spec change, with the equivalence proved in AnTT so
   that no contract is weakened), or prove in AnTT that AnTT's integral and that form agree, once, in `realmodel`.
5. `multi_axis`, `motion` and `ffi` follow, since they only use the solvers' theorems.
6. Merge the specs and the docs as in the tables, and delete `lean-to-antt.md` and the hand-written proofs.
