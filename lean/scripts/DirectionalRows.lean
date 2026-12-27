-- Evaluates the decision table of Trajectories/DirectionalTable.lean on rational numbers.
--
--     lake env lean --run scripts/DirectionalRows.lean < requests > rows
--
-- A request is a line `id n1 d1 ... n11 d11`: the eleven numbers D v0 a0 vf af v_min v_max a_min a_max J T as
-- numerators and positive denominators. The answer is `id low high`, the two row numbers of `rows`.
-- tests/checks/check_fixed_directional.py writes the requests (`rationals`) and compares the answers with its own
-- evaluation of the table (`table`), which is also what it holds the Rattle program to.
import Trajectories.DirectionalTable

open Trajectories.DirectionalTable

def number (n d : String) : Option ℚ := do
  let a ← n.toInt?
  let b ← d.toNat?
  if b = 0 then none else some (mkRat a b)

def answer (words : List String) : String :=
  match words with
  | [] => ""
  | id :: rest =>
    let pairs := (List.range 11).filterMap fun i =>
      match rest[2*i]?, rest[2*i+1]? with
      | some n, some d => number n d
      | _, _ => none
    match rest.length, pairs with
    | 22, [D, v, b, w, f, lo, hi, n, p, j, T] =>
      let r := rows D v b w f lo hi n p j T
      s!"{id} {r.1} {r.2}"
    | _, _ => s!"{id} unreadable"

/-- The words of a line: what stands between blanks. -/
def wordsOf (line : String) : List String :=
  let close := fun (done : List String) (word : List Char) =>
    if word.isEmpty then done else String.ofList word.reverse :: done
  let step := fun (state : List String × List Char) (c : Char) =>
    if c.isWhitespace then (close state.1 state.2, []) else (state.1, c :: state.2)
  let last := line.toList.foldl step ([], [])
  (close last.1 last.2).reverse

partial def loop (input : IO.FS.Stream) : IO Unit := do
  let line ← input.getLine
  if line.isEmpty then return
  let words := wordsOf line
  if !words.isEmpty then IO.println (answer words)
  loop input

def main : IO Unit := do loop (← IO.getStdin)
