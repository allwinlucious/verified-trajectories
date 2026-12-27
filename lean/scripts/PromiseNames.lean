/-
Prints the configuration of `lake comparator` for Promises.lean, read from its compiled file. Fails if a definition
of Promises.lean stands under no theorem of it, since nothing would compare that definition, or if its theorems are not
those of the list that is the argument.
-/
import Lean
open Lean

def main (args : List String) : IO UInt32 := do
  initSearchPath (← findSysroot)
  let env ← importModules #[{ module := `Promises }] {}
  let some idx := env.getModuleIdx? `Promises | throw <| IO.userError "Promises is not compiled"
  let own := env.header.moduleData[idx.toNat]!.constants
  -- What Lean itself adds to a structure.
  let generated (n : Name) := n.isInternalDetail || isAuxRecursor env n || isNoConfusion env n ||
    env.isProjectionFn n || env.isConstructor n.getPrefix || n matches .str _ "ctorIdx" | .str _ "noConfusionType"
  let mut reached : NameSet := {}
  let mut todo := own.filter (fun c => c matches .thmInfo _ && !generated c.name) |>.map (·.name)
  while !todo.isEmpty do
    let name := todo.back!
    todo := todo.pop
    if !reached.contains name && env.getModuleIdxFor? name == some idx then
      reached := reached.insert name
      if let some c := env.find? name then
        todo := todo ++ if c matches .thmInfo _ then c.type.getUsedConstants else c.getUsedConstantsAsSet.toArray
  -- With the proofs inside definitions, which Lean makes theorems with generated names.
  let theorems := own.filter fun c => c matches .thmInfo _ && reached.contains c.name
  let loose := own.filter fun c =>
    (c matches .inductInfo _ || c matches .defnInfo _) && !reached.contains c.name && !generated c.name
  let listed := (← IO.FS.lines args[0]!).toList
  let written := own.toList.filter (fun c => c matches .thmInfo _ && !generated c.name) |>.map (·.name.toString)
  let missing := listed.filter (!written.contains ·)
  let unlisted := written.filter (!listed.contains ·)
  if !missing.isEmpty || !unlisted.isEmpty then
    IO.eprintln s!"::error::Promises.lean and promises.txt differ: missing theorems {missing}, unlisted theorems {unlisted}"
    return 1
  if theorems.isEmpty || !loose.isEmpty then
    IO.eprintln s!"::error::Promises.lean: {theorems.size} theorems, and definitions that no theorem uses: \
      {loose.map (·.name)}"
    return 1
  IO.println <| Json.pretty <| .mkObj [
    ("challenge_module", "Promises"),
    ("solution_module", "Trajectories"),
    ("theorem_names", toJson (theorems.map (·.name.toString))),
    ("permitted_axioms", toJson #["propext", "Classical.choice", "Quot.sound"]),
    ("external_kernels", .mkObj [("nanoda", toJson #["nanoda_bin"])])]
  return 0
