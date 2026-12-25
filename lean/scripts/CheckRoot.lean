-- Fails unless the compiled root module `Trajectories` holds no declaration, so that replay.sh need not
-- replay it: to leanchecker that name means every module below it. Run by replay.sh.
import Lean

open Lean

unsafe def main : IO Unit := do
  initSearchPath (← findSysroot)
  let olean ← findOLean `Trajectories
  let parts := #[OLeanLevel.exported, .server, .private].map (·.adjustFileName olean)
  let parts ← parts.filterM (·.pathExists)
  if parts.isEmpty then throw <| IO.userError s!"{olean} does not exist"
  for (data, _) in ← readModuleDataParts parts do
    unless data.constNames.isEmpty && data.constants.isEmpty do
      throw <| IO.userError s!"Trajectories.lean has declarations, which are not replayed: {data.constNames}"
