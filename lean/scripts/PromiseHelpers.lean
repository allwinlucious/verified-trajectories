/-
Imported by the copy of Promises.lean that scripts/compare.sh compiles. It changes no definition, only the names of
helper proofs, which `lake comparator` compares too.

To write the number 2 as a real number, Lean needs a proof that 2 is at least two. It makes that proof a theorem of its
own once in each module, named after the definition that needs it first. Here every heading `/-! … -/` starts as a
module does, without such proofs. `leftOut` lists, by a part of the heading, the definitions of the library that
Promises.lean leaves out and that such proofs are named after, with terms that need the same proofs in the same order.
-/
import Mathlib.Analysis.SpecialFunctions.Integrals.Basic
open Lean Meta Elab Command

def leftOut : List (String × Name × List (TermElabM Term)) := [
  ("The rows of the table", `Trajectories.PositionJerkGeneral1D.total, [`((2 : ℝ))]),
  ("back from a state outside the limits", `Trajectories.Recovery.shed, [`((2 : ℝ))]),
  ("docs/blends.md", `Trajectories.Blend.Motion, [`(HasDerivWithinAt (id : ℝ → ℝ) 1 Set.univ 0), `((2 : ℝ))])]

@[command_elab Lean.Parser.Command.moduleDoc] def startModule : CommandElab := fun stx => do
  modifyEnv (auxLemmasExt.setState · {})
  for (heading, definition, terms) in leftOut do
    if (stx[1].getAtomVal.splitOn heading).length > 1 then
      liftTermElabM <| withDeclNameForAuxNaming definition do
        for term in terms do
          discard <| abstractNestedProofs (← instantiateMVars (← Term.elabTermAndSynthesize (← term) none))
  elabModuleDoc stx
