# Trial: Lean theorems to AnTT with Rattle's translator

Question: can Rattle's own Lean-to-AnTT translator (`antt/mathlib/tools`)
replace the hand-written Lean-to-AnTT rewriting documented in
[lean-to-antt.md](lean-to-antt.md)? Lean 4.35.0, Mathlib v4.35.0. Short answer: yes for the
statement of the least time, on two axioms; the first trial's theorem was
`Trajectories.Velocity1D.fastest_isLeast`.

Tool: [tools/lean_to_antt/](../tools/lean_to_antt/) — a script plus a
linux/amd64 Dockerfile. The input file lists one fully qualified theorem
name per line from the imports of `lean/Trajectories.lean`. Names must be
dotted, with only ASCII letters, digits, underscores and apostrophes in
each component. The dump found all 126 names that `lean/scripts/CheckAxioms.lean` listed at the time of the trial.
The trial translated and checked three of them together, `fastest_isLeast`,
`BlendAstra.rate_isLeast` and `BlendAstra.Rate.cross` (PASSED, 37,210 declarations).

The script follows the `grh` target of `mathlib/tools/run.sh` (without its GRH bridge):
dump only the listed roots (`-i Mathlib -i Trajectories -r
Trajectories.Velocity1D.fastest_isLeast`), translate over
`tools/translate/base`, then check with `mathlib/tools/check.py`, which
finishes with `antt-core --kernel both`.

Two trials are recorded here. The first translated the theorem as Lean states it, over Mathlib's reals, and
found that a crate cannot use it without a bridge between two kinds of reals and two definitions of a motion.
The second removed both obstacles in Lean, and two crates now build on translated theorems:
[translated](../translated/README.md).

## Second trial: two crates on translated theorems

### What was done

- **Lean.** [`Trajectories.Model`](../lean/Trajectories/Model.lean) (203 lines) proves once that a type with
  operations `zero one add mul neg le` obeying 17 laws of a complete ordered field is the reals
  (`exists_same`). Each solver then gets a theorem `model`: its least-time theorem for any such type, with
  every definition written out, so the statement mentions nothing of Mathlib.
  `Trajectories.Velocity1D.model` and `Trajectories.PositionJerk1D.model` exist; `#print axioms` shows
  `propext`, `Classical.choice` and `Quot.sound` for both, and the whole of `scripts/CheckAxioms.lean`
  passes (385 theorems, 1,544 declarations).
- **Translation.** `translated/generate.sh` runs the translator on both. Both AnTT kernels pass:

  ```
  PASSED: 41200 of 41200 declarations; each kernel checked 50219 items.
  ```

  Nothing was refused or left out. Two runs gave the same statements, byte for byte
  (`translated/statements/`). Each theorem rests on exactly `Prim.Axiom.lem` and `ml.Base.Choice.eps`.
- **Rattle.** `translated/velocity` and `translated/position_jerk` are the shipped crates with
  one proof file replaced. Bazel proved both libraries and both programs. Their `specs/` and `src/` are links
  to the shipped folders, and `fastest_isLeast` keeps its statement.

| | `velocity` | `position_jerk` |
|---|---|---|
| Hand proof replaced | all of `proofs/Motion.antt` (46 lines) | the lower bound: 666 of its 1,601 lines |
| Bridge | 59 lines | 90 lines (`between`, `tied`, `from_lean`) |
| Still by hand | nothing | that the S-curve attains the time (`moves_scurve`) |
| Interface files (`.rti`, `.rtc`, `.rtg`) against the shipped crate | identical | identical |
| Machine code of the program (`.text`) | identical, 194,160 bytes | identical, 207,936 bytes |
| Output against the shipped program | identical on 81,079 cases | identical on 20,090 cases |
| A wrong bridge | refused | refused (two kinds tried) |

The two programs differ from the shipped ones only in the build id and in the source paths they print on a
failure (72 and 201 bytes).

### What translates

Everything that was asked for: 41,200 declarations of Lean's core, Mathlib and this repository, among them
the Lebesgue integral and the fundamental theorem of calculus that the Lean proofs use. Lean's `=` becomes a
path, `∧` a pair, `¬ P` a function to the empty type, `∃` and `∨` their truncated forms, and a hypothesis
`le x y` the type `El (le x y)` of proofs of a truth value.

### What does not carry over

- **An `∃` cannot give a spec its witness.** Lean's `∃` becomes a propositional truncation, and a spec that
  asks for a motion as data (`(a : ℝ → ℝ) × Moves … a`) cannot take one out of it. `velocity` avoids this:
  its `model` names the profile (`t ↦ v0 + a t`) and proves that it reaches the target. The S-curve of
  `position_jerk` is defined by cases, which a field given by bare operations cannot express without `if`,
  so its attained half stays a hand proof in AnTT, and only the lower bound comes from Lean. The lower
  bound is the hard half: the 666 lines it replaces.
- **Mathlib's reals are not AnTT's.** The `model` form is what gets around this; a theorem that mentions
  `ℝ` translates and checks, but no crate can use it (first trial, below).
- **Integrals.** `specs/Motion.antt` of `position_jerk` uses AnTT's own integral. The `model` theorem instead
  ties the velocity to the acceleration by bounds: between two times, the velocity changes by at least the
  least and at most the greatest acceleration there, times the time between them. In Lean,
  `Travels.moves` and `Moves.travels` prove that this allows the same durations as the integral; in AnTT,
  `between` (15 lines) proves that the spec's antiderivative satisfies it. No spec changed.
- **Names.** With one `model` the translator names it `model`; with two it names them
  `Trajectories-Velocity1D-model` and `Trajectories-PositionJerk1D-model`. A bridge must be edited when a
  second theorem of the same short name is added.
- **Axioms.** The translated proofs rest on excluded middle and the translator's choice function. The
  hand-written proofs rest on no axiom, and CI refuses any shipped crate with one. This is the one thing
  that the shipped crates would give up.
- **What a pass means.** The kernels check the translated proof against the translated statement. That
  the translated statement says what the Lean one says is read by a person: `statements/` has each one
  with every definition it mentions, about 100 lines, since the `model` form uses none of Mathlib's.

### Cost

On a MacBook with Docker limited to 7.8 GB, under x86-64 emulation, `JOBS=1`:

| | `velocity` alone | both |
|---|---|---|
| Declarations translated | 20,241 | 41,200 |
| Items each kernel checks | 27,574 | 50,219 |
| Translated library | 41 MB (5.9 MB compressed) | 100 MB in 2,147 files (14.6 MB compressed) |
| From nothing, with AnTT built on the way | 886 s | not measured |
| With AnTT and the Lean modules built | not measured | 207 s |
| The kernel check alone | 28 s, 0.46 GB | 64 s, 0.91 GB |

Bazel then checks the library once more, builds the logic and proves the crates. The trial is a Bazel
workspace of its own (`translated/`), so its first build also proves Rattle's standard library: 904 s for
both crates and programs from nothing. After that the library check takes under a minute, the logic 25 s
and a crate 30 to 50 s. The second theorem doubled the library because the 7-phase proof uses Mathlib's integral
and the first does not; further solvers of the same kind should add little.

### What all solvers would take

| Crates | `specs/Motion.antt` speaks of | Work for each |
|---|---|---|
| `position`, `scurve`, `velocity_state`, `position_state`, `position_jerk_state`, `position_jerk_general` | the order and the field operations only | a `model` theorem in Lean (60 lines if the proof can name its profile, as in `velocity`; about 500 with a change of form, as in `position_jerk`), and a bridge of 60 to 90 lines |
| `brake` | AnTT's integral | the same, with `between` reused |
| `fixed_duration_general`, `moving_axes_general`, `multi_axis`, `motion`, `ffi` | the solvers' theorems | nothing of their own |

For each crate the attained half follows `velocity` if the fastest profile is one formula, and stays in AnTT
if it is defined by cases. The floating-point proofs, which are most of every crate, are not Lean's and do
not change.

## First trial: the theorem over Mathlib's reals

### Verdict: PASSED

Run on this machine in Docker (`JOBS=1`, `TASK_MEMORY=6GiB`, linux/amd64
under emulation; full output in the run's `check.log`):

```
PASSED: 30186 of 30186 declarations; each kernel checked 38331 items.
```

- 30,186 of 30,186 translated declarations kept, 0 refused, 0 left out;
  both AnTT kernels (`new` and `proved`) checked 38,331 items.
- Axioms of the translated theorem, as printed by `antt-core`: exactly
  `Prim.Axiom.lem` and `ml.Base.Choice.eps` — the translator's documented
  ones. (`Prim.Axiom.ac` appears only under `eps_exists`, the justification
  of `eps`; `check.py` refuses any shown theorem resting on `ac`, and none
  did.) 13,298 of the items it rests on took an answer from the native
  `nat` extension, as documented upstream.
- Cost: 880 s end to end from an empty work folder (Mathlib and most of the
  modules already compiled), of which 590 s was building AnTT itself under
  amd64 emulation; a rerun with everything cached took 224 s, since cargo and
  lake are asked every time what is stale (dump 35,825 constants, translation
  19 s for 36,112 items / 84 MB of drafts, `check.py` about 44 s). Work
  folder: 1.3 GB, including 83 MB of kernel statement output (it lists
  everything the statement mentions).
- Memory, peak RSS by step: dump 6.3 GB (that includes the compiled Lean files
  it maps), translate 836 MB, check 730 MB (its largest single process). The
  AnTT build is heavier than the last two: its container peaked at 6.7 GiB of
  anonymous memory (10 cores, cargo's default parallelism). `JOBS=1` finishes
  in the 7.8 GiB Docker VM for this theorem; Anthropic's 26 GiB figure was for
  all of GRH at high parallelism.

### The translated statement

Kernel form (abbreviated names expanded in the readable tree under
`WORK/tree/src/Trajectories/Velocity1D.antt`):

```
ml.Trajectories.Velocity1D.fastest_IsLeast :
  (v0 vf aMax aMin : ml.Mathlib.Basic.Real.Basic.Real) →
  aMin < 0 → 0 < aMax →
  IsLeast {T | ∃ u, Reachesᵖ v0 vf aMax aMin T u} (t_star v0 vf aMax aMin)
```

- **Reals** become translated Mathlib's `Real`
  (`ml.Mathlib.Basic.Real.Basic.Real`), with its translated instances
  (`Real-add`, `Real-inst_lt`, …) and its `Real-coded` code — not AnTT's
  Dedekind reals from `lib/reals`.
- **The integral stays an integral**: `Reachesᵖ` is
  `0 ≤ T ∧ (∀ s ∈ Set.Icc 0 T, aMin ≤ u s ∧ u s ≤ aMax) ∧
  v0 + interval_integral u 0 T volume = vf`, over the translated Lebesgue
  measure. Nothing is rewritten to the Lipschitz formulation that the
  hand-written spec uses.
- Names are the translator's: `fastest_IsLeast`, `t_star`, `Reachesᵖ`
  (with a record `Reaches` whose field is `El (Reachesᵖ …)`),
  `IsLeast` from `ml.Mathlib.Order.Bounds.Defs`, sets as `Set-of_pred`
  over Ω-valued predicates.

### Can `rattle/velocity` use it?

Using this proof would require a bridge between the two statements and
would change the axioms the velocity verdict assumes.

- **AnTT versions match.** Rattle's `antt_src` in
  `build/rattle-src/rattle/MODULE.bazel` points to the same
  `build/rattle-src/antt` tree the translator built with nightly-2026-08-15
  (`antt 0.0.0`, build `src-84206f36…`).
- **Library.** Rattle's `bazel/check_antt.sh` allows only `Prim.Axiom.lem`
  and `Prim.Axiom.ac` by default. It rejected the generated `ml` manifest
  (`WORK_DIR/tree/antt-project.json`) before invoking AnTT because it also
  lists `ml.Base.Choice.eps`. With that extra axiom allowed, the check passed
  on the full library using its original `/src/antt` mounts. In Bazel this
  requires `axioms = ["ml.Base.Choice.eps"]` on `antt_library`.
- **Logic.** The `rattle_logic` that includes `ml` must list every axiom the
  library declares or uses, including `Prim.Axiom.ac` for `eps_exists`.
  This requires `axioms = ["Prim.Axiom.lem", "Prim.Axiom.ac", "ml.Base.Choice.eps"]`.
- **Crate opt-in.** The `rattle_binary` in
  [velocity/BUILD.bazel](../rattle/velocity/BUILD.bazel) allows no axioms.
  Even with a bridge, it would have to select that `logic` and explicitly
  allow the theorem's two axioms with
  `axioms = ["Prim.Axiom.lem", "ml.Base.Choice.eps"]`.
- **Different reals.** The crate's contracts state optimality over
  `reals.Dedekind.Real` (ℝ), with floats embedded by `rat`/`real`. The
  translated theorem speaks about translated Mathlib `Real`. These are
  different types with no given identification, so the theorem cannot be
  applied to the crate's `best : ℝ` without a bridge (the analogue of the
  GRH `Statement`/`Bridge` step: restate over `lib/reals`, then prove the
  two real structures and the two `Reaches` notions agree — the
  correspondence [lean-to-antt.md](lean-to-antt.md) currently argues by
  hand, including integral vs Lipschitz bounds).
- **Different library shape.** `ml` mounts only `std` and `native`;
  importing it also imports 30k declarations of translated Mathlib into
  the crate's cache, to use one theorem.

Both kernels check the translated proof term under the stated axioms.
They do not compare the translated statement and its definitions with
Lean's. That comparison still needs human review. See
`antt/mathlib/DETAILS.md` ("What a pass rests on") for known differences.
The crate would still need a hand-proved statement over `lib/reals`,
exactly the pattern `grh/src/Statement.antt` uses. The next trial worth
running is the upstream `client` mode (translating over the prebuilt `mathlib`
library, whose ℝ is AnTT's Dedekind reals copied into `Type 0`), which removes
one layer of that bridge but not the `Reaches` correspondence.
