# Trial: Lean theorems to AnTT with Rattle's translator

Question: can Rattle's own Lean-to-AnTT translator (`antt/mathlib/tools`)
replace the hand-written Lean-to-AnTT rewriting documented in
[lean-to-antt.md](lean-to-antt.md)? Trial theorem:
`Trajectories.Velocity1D.fastest_isLeast` (Lean 4.35.0, Mathlib v4.35.0).

Tool: [tools/lean_to_antt/](../tools/lean_to_antt/) — a script plus a
linux/amd64 Dockerfile. The input file lists one fully qualified theorem
name per line from the imports of `lean/Trajectories.lean`. Names must be
dotted, with only ASCII letters, digits, underscores and apostrophes in
each component. The dump found all 126 names in `lean/scripts/CheckAxioms.lean`.
The trial translated and checked three of them together, `fastest_isLeast`,
`BlendAstra.rate_isLeast` and `BlendAstra.Rate.cross` (PASSED, 37,210 declarations).

The script follows the `grh` target of `mathlib/tools/run.sh` (without its GRH bridge):
dump only the listed roots (`-i Mathlib -i Trajectories -r
Trajectories.Velocity1D.fastest_isLeast`), translate over
`tools/translate/base`, then check with `mathlib/tools/check.py`, which
finishes with `antt-core --kernel both`.

## Verdict: PASSED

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
- Cost: 880 s end to end from an empty work folder (Mathlib and most of our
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

## The translated statement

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

## Can `rattle/velocity` use it?

Not as a drop-in proof, for two reasons; the AnTT version is not one of them.

- **Version match: yes.** Rattle builds against the very same AnTT tree
  (`build/rattle-src/rattle/MODULE.bazel`'s `antt_src` symlinks
  `build/rattle-src/antt`, nightly-2026-08-15; the translator produced `antt 0.0.0`, build
  `src-84206f36…`). The translated library `ml` is ordinary AnTT source and
  could be mounted in a crate's project.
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

So with the translator the *proof* no longer needs trust (both kernels check
what was translated from Lean's own proof term), but the translated statement
and its definitions still have to be read against Lean's: the kernels do not
compare the two, and upstream says that "nothing proves that these mean what
Lean's mean". `antt/mathlib/DETAILS.md` ("What a pass rests on") lists the
known differences. Nor does it give the *bridge*: a crate can cite the
translated theorem only behind a hand-proved statement over `lib/reals`,
exactly the pattern `grh/src/Statement.antt` uses. The next trial worth
running is the upstream `client` mode (translating over the prebuilt `mathlib`
library, whose ℝ is AnTT's Dedekind reals copied into `Type 0`), which removes
one layer of that bridge but not the `Reaches` correspondence.
