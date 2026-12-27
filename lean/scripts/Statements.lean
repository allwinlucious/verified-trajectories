-- Locks what the Lean theorems say. Run from lean/:
--   lake env lean scripts/Statements.lean                          fails if statements.txt is out of date
--   LEAN_STATEMENTS=update lake env lean scripts/Statements.lean   rewrites statements.txt
-- What it records, and what it does not guarantee, is in docs/lean-gates.md. It reads the compiled
-- environment, not the source text. scripts/test_statements.sh tests it.
import Trajectories
import Lean

open Lean Elab Command Meta

namespace StatementLock

def record : System.FilePath := "statements.txt"

def isLocalModule (n : Name) : Bool :=
  n == `Trajectories || (`Trajectories).isPrefixOf n

def isLocal (env : Environment) (n : Name) : Bool :=
  match env.getModuleIdxFor? n with
  | some idx => isLocalModule env.header.moduleNames[idx.toNat]!
  | none => false

/-- The public claims of the `Trajectories` modules: the theorems, by the same test as `CheckAxioms.lean`,
and the definitions whose type is a proposition. -/
def claims (env : Environment) : TermElabM (Array Name) :=
  env.constants.foldM (init := #[]) fun acc name info => do
    if isPrivateName name || name.isInternalDetail || env.isProjectionFn name || !isLocal env name then
      return acc
    let claim ← match info with
      | .thmInfo _ => pure true
      | .defnInfo _ | .opaqueInfo _ => Meta.isProp info.type
      | _ => pure false
    if !claim || (← isAutoDeclOrPrivate_Internal name) then return acc
    return acc.push name

/-- The declaration under which `n` is recorded: a constructor, recursor or field belongs to its type. -/
partial def owner (env : Environment) (n : Name) : Name :=
  match env.find? n with
  | some (.ctorInfo c) => c.induct
  | some (.recInfo _) => owner env n.getPrefix
  | _ =>
    if env.isProjectionFn n || isAuxRecursor env n || isNoConfusion env n then
      match env.find? n.getPrefix with
      | some _ => owner env n.getPrefix
      | none => n
    else n

/-- The terms that give a declaration its meaning. A theorem's proof does not. -/
def meaning (env : Environment) (n : Name) : Array Expr :=
  match env.find? n with
  | some (.thmInfo i) => #[i.type]
  | some (.defnInfo i) => #[i.type, i.value]
  | some (.opaqueInfo i) => #[i.type, i.value]
  | some (.inductInfo i) =>
    #[i.type] ++ (i.ctors.toArray.filterMap fun c => (env.find? c).map (·.type))
  | some i => #[i.type]
  | none => #[]

/-- Every `Trajectories` declaration that the meaning of `roots` rests on, and `roots`. -/
partial def closure (env : Environment) (roots : Array Name) : NameSet :=
  go roots.toList {}
where
  go : List Name → NameSet → NameSet
  | [], seen => seen
  | n :: rest, seen =>
    if seen.contains n then go rest seen else
    let used := (meaning env n).foldl (init := #[]) fun acc e => acc ++ e.getUsedConstants
    let used := used ++ (match env.find? n with
      | some (.inductInfo i) => i.all.toArray
      | _ => #[])
    let next := used.filterMap fun c => if isLocal env c then some (owner env c) else none
    go (next.toList ++ rest) (seen.insert n)

-- The exact term, as one line for each distinct subterm. Binder names and annotations are left out:
-- the kernel does not read them.

structure Canon where
  ids : Std.HashMap String Nat := {}
  seen : Std.HashMap Expr Nat := {}
  lines : Array String := #[]

def level (params : List Name) : Level → String
  | .zero => "0"
  | .succ l => s!"(S {level params l})"
  | .max a b => s!"(max {level params a} {level params b})"
  | .imax a b => s!"(imax {level params a} {level params b})"
  | .param n => s!"p{params.idxOf n}"
  | .mvar _ => "?"

def node (line : String) : StateM Canon Nat := do
  match (← get).ids[line]? with
  | some i => return i
  | none =>
    let i := (← get).lines.size
    modify fun c => { c with ids := c.ids.insert line i, lines := c.lines.push line }
    return i

partial def canon (params : List Name) (e : Expr) : StateM Canon Nat := do
  if let some i := (← get).seen[e]? then return i
  let i ← match e with
    | .bvar n => node s!"bvar {n}"
    | .sort l => node s!"sort {level params l}"
    | .const n ls => node s!"const {n} {ls.map (level params)}"
    | .app f a => node s!"app {← canon params f} {← canon params a}"
    | .lam _ t b _ => node s!"lam {← canon params t} {← canon params b}"
    | .forallE _ t b _ => node s!"forall {← canon params t} {← canon params b}"
    | .letE _ t v b _ => node s!"let {← canon params t} {← canon params v} {← canon params b}"
    | .lit (.natVal n) => node s!"nat {n}"
    | .lit (.strVal s) => node s!"str {s.quote}"
    | .proj s k b => node s!"proj {s} {k} {← canon params b}"
    | .mdata _ b => canon params b
    | .fvar _ | .mvar _ => node "open term"
  modify fun c => { c with seen := c.seen.insert e i }
  return i

def kindOf (env : Environment) (n : Name) : String :=
  match env.find? n with
  | some (.thmInfo _) => "theorem"
  | some (.defnInfo i) => if i.safety == .safe then "def" else "unsafe or partial def"
  | some (.opaqueInfo i) => if i.isUnsafe then "unsafe opaque" else "opaque"
  | some (.axiomInfo _) => "axiom"
  | some (.inductInfo i) =>
    if i.isUnsafe then "unsafe inductive" else if isStructure env n then "structure" else "inductive"
  | _ => "other"

/-- The text that is hashed: the kind, the number of universes and every term of the meaning. -/
def canonical (env : Environment) (n : Name) : String :=
  let params := (env.find? n).map (·.levelParams) |>.getD []
  let parts := (meaning env n).map fun e =>
    let (root, c) := canon params e |>.run {}
    s!"root {root}\n{"\n".intercalate c.lines.toList}"
  let ctors := match env.find? n with
    | some (.inductInfo i) =>
      s!"parameters {i.numParams} indices {i.numIndices} constructors {i.ctors} " ++
        s!"fields {if isStructure env n then getStructureFields env n else #[]}\n"
    | _ => ""
  s!"{kindOf env n} universes {params.length}\n{ctors}{"\n".intercalate parts.toList}\n"

/-- The same declaration for a reader. -/
def readable (n : Name) : TermElabM String := do
  let env ← getEnv
  let some info := env.find? n | return ""
  let show' (e : Expr) : TermElabM String := return (← ppExpr e).pretty 110
  let type ← show' info.type
  match info with
  | .defnInfo i => return s!"{type}\n:= {← show' i.value}"
  | .opaqueInfo i => return s!"{type}\n:= {← show' i.value}"
  | .inductInfo i =>
    let fields := if isStructure env n then s!"\nfields {(getStructureFields env n).toList}" else ""
    let ctors ← i.ctors.mapM fun c => do
      let some ci := (← getEnv).find? c | return ""
      return s!"\n| {c} : {← show' ci.type}"
    return s!"{type}{fields}{String.join ctors}"
  | _ => return type

/-- The SHA-256 of each text, by `sha256sum`. -/
def sha256 (dir : System.FilePath) (texts : Array String) : IO (Array String) := do
  let mut files := #[]
  for h : i in [0:texts.size] do
    let file := dir / toString i
    IO.FS.writeFile file texts[i]
    files := files.push file.toString
  let mut hashes := #[]
  let mut rest := files.toList
  while !rest.isEmpty do
    let out ← IO.Process.output { cmd := "sha256sum", args := ("--" :: rest.take 500).toArray }
    if out.exitCode != 0 then throw <| IO.userError s!"sha256sum: {out.stderr}"
    for line in out.stdout.splitOn "\n" do
      if !line.isEmpty then hashes := hashes.push (line.take 64).toString
    rest := rest.drop 500
  if hashes.size != files.size then throw <| IO.userError "sha256sum answered for another number of files"
  return hashes

structure Package where
  name : String
  rev : String
  url : String

/-- The packages of `lake-manifest.json`. A package without a commit is refused. -/
def packages : IO (Array Package) := do
  let manifest ← IO.ofExcept <| Json.parse (← IO.FS.readFile "lake-manifest.json")
  let all ← IO.ofExcept <| manifest.getObjValAs? (Array Json) "packages"
  all.mapM fun p => do
    let field (key : String) : IO String := IO.ofExcept <| p.getObjValAs? String key
    return { name := ← field "name", rev := ← field "rev", url := ← field "url" }

/-- Fails if the environment holds what the other gates do not look at, or is not that of the sources. -/
def checkModules (env : Environment) : IO Unit := do
  if ← System.FilePath.pathExists "lakefile.lean" then
    throw <| IO.userError "lakefile.lean is not recorded: the project is configured by lakefile.toml"
  let fresh ← IO.Process.output { cmd := "lake", args := #["build", "--no-build"] }
  if fresh.exitCode != 0 then
    throw <| IO.userError s!"the compiled files are not those of the sources: run `lake build`\n{fresh.stdout}{fresh.stderr}"
  let loaded := env.header.moduleNames
  let unread := (← System.FilePath.walkDir "Trajectories").filter fun file =>
    file.extension == some "lean" &&
      !loaded.contains ((file.withExtension "").components.foldl Name.str .anonymous)
  if !unread.isEmpty then
    throw <| IO.userError s!"files that Trajectories.lean does not import: {unread}"
  -- A module is this library's, the toolchain's or a package's. Anything else is neither recorded nor replayed.
  let root ← IO.currentDir
  -- Real paths: a package may be a symbolic link.
  let roots ← (#[(← findSysroot) / "lib" / "lean"] ++ (← packages).map fun p =>
    root / ".lake" / "packages" / p.name).mapM IO.FS.realPath
  let mut others := #[]
  for m in loaded do
    if !isLocalModule m then
      let olean := (← IO.FS.realPath (← findOLean m)).toString
      if !roots.any fun r => olean.startsWith (r.toString ++ "/") then
        others := others.push s!"{m} ({olean})"
  if !others.isEmpty then
    throw <| IO.userError <| "imported modules that are not of Trajectories, the toolchain or a package: " ++
      ", ".intercalate (others.toList.take 10)

/-- What fixes the meaning of the names that are not this library's. The bytes of the packages' compiled
files are fixed by scripts/check_packages.sh, before anything loads them. -/
def pins : IO (Array (String × String)) := do
  let commits := (← packages).map fun p => s!"{p.name} {p.rev} {p.url}"
  return #[("toolchain", (← IO.FS.readFile "lean-toolchain").trimAscii.toString),
    ("packages", "\n".intercalate (commits.qsort (· < ·)).toList),
    ("lakefile.toml", (← IO.FS.readFile "lakefile.toml").trimAscii.toString)]

def render (sections : Array (String × String)) : String :=
  String.join (sections.toList.map fun (title, body) => s!"== {title}\n{body}\n\n")

def sectionsOf (text : String) : Std.HashMap String String :=
  ((("\n" ++ text).splitOn "\n== ").drop 1).foldl (init := {}) fun map part =>
    let title := ((part.splitOn "\n").headD "")
    map.insert title (part.drop title.length).toString.trimAscii.toString

def main : CommandElabM Unit := do
  let env ← getEnv
  checkModules env
  let theorems ← liftTermElabM <| claims env
  if theorems.isEmpty then throwError "no public theorems in the Trajectories modules"
  let names := (closure env theorems).toList.toArray.qsort (fun a b => a.toString < b.toString)
  let new ← IO.FS.withTempDir fun dir => do
    let pinned ← pins
    let hashes ← sha256 dir (names.map (canonical env))
    let texts ← liftTermElabM <| withOptions (fun o => o
        |>.setBool `pp.fullNames true |>.setBool `pp.funBinderTypes true
        |>.setBool `pp.coercions.types true |>.setBool `pp.deepTerms true
        |>.set `pp.maxSteps (10000000 : Nat)) <|
      names.mapM readable
    let entries := names.mapIdx fun i n =>
      -- Two modules may have private declarations of one name: the title says whose it is.
      let whose := match env.getModuleIdxFor? n with
        | some idx => if isPrivateName n then s!" (private to {env.header.moduleNames[idx.toNat]!})" else ""
        | none => ""
      (s!"{kindOf env n} {privateToUserName n}{whose}",
        s!"sha256 {hashes[i]!}\n{texts[i]!}")
    return render (pinned ++ entries)
  if (← IO.getEnv "LEAN_STATEMENTS") == some "update" then
    IO.FS.writeFile record new
    logInfo m!"wrote {record}: {theorems.size} public theorems, {names.size} declarations"
    return
  let old ← if ← record.pathExists then IO.FS.readFile record else pure ""
  if old == new then
    logInfo m!"STATEMENTS_OK {theorems.size} public theorems, {names.size} declarations match {record}"
    return
  let was := sectionsOf old
  let now := sectionsOf new
  let differ := (now.toList.filterMap fun (title, body) =>
      match was[title]? with
      | none => some s!"not recorded: {title}"
      | some b => if b == body then none else some s!"changed: {title}")
    ++ (was.toList.filterMap fun (title, _) =>
      if now.contains title then none else some s!"recorded and gone: {title}")
  let diff ← IO.FS.withTempDir fun dir => do
    IO.FS.writeFile (dir / "now") new
    let out ← IO.Process.output
      { cmd := "diff", args := #["-u", "--label", "statements.txt (recorded)", "--label", "statements.txt (now)",
          if ← record.pathExists then record.toString else "/dev/null", (dir / "now").toString] }
    return out.stdout
  let lines := diff.splitOn "\n"
  let diff := "\n".intercalate (lines.take 400) ++ (if lines.length > 400 then "\n(diff cut at 400 lines)" else "")
  throwError m!"the Lean statements differ from {record}:\n{"\n".intercalate (differ.toArray.qsort (· < ·)).toList}\n\n{diff}\n\nIf this is meant, give the reason in spec/motion.md or docs/math.md and run, in lean/:\n  docker compose run --rm -e LEAN_STATEMENTS=update lean lake env lean scripts/Statements.lean"

end StatementLock

run_cmd StatementLock.main
