import Lean

/-!
# Context minimiser and canonical terms

Two questions a benchmark builder has to answer about a Lean statement, both
decided by the elaborator instead of by reading the text:

* `minimize`: which commands of this file does the target theorem not need?
  A command is removed only when the target theorem, and every local constant it
  depends on, elaborate to the same kernel terms without it.
* `terms`: what exactly does this file state? Prints the kernel type of the target
  theorem and of every local constant it depends on, in a canonical form. Two
  files state the same thing when these texts are equal. Bound-variable names,
  the name of the theorem, metadata, and the source position stored by `sorry`
  are left out.

Usage, from an environment where `LEAN_PATH` gives access to Mathlib:

    lean --run ContextTool.lean minimize target_statement a.lean b.lean ...
    lean --run ContextTool.lean terms jobs.json

`jobs.json` is a list of `{"id", "file", "target", "rename"}` objects, where the
optional `rename` maps name components of the file to other name components.
Each file prints one JSON line on standard output.

All files of one run must share the same imports: a Lean process cannot hold two
different sets of environment extensions.
-/

open Lean Elab

namespace ContextTool

/-- One elaborated file: its commands and the constants each command added. -/
structure Elaborated where
  source : String
  commands : Array Syntax
  added : Array (Array Name)
  env : Environment
  errors : Array String

abbrev HeaderCache := IO.Ref (Option (String × Environment))

/-- `autoImplicit false` is the Mathlib setting: it makes an undeclared universe an error. -/
def options : Options := (({} : Options).set `Elab.async false).set `autoImplicit false

/-- Import a header once per process: loading Mathlib dominates the run time. -/
def headerEnv (cache : HeaderCache) (imports : Array Import) : IO Environment := do
  let key := toString (imports.map (·.module))
  if let some (known, env) ← cache.get then
    if known == key then return env
    throw <| IO.userError s!"one set of imports per run: {known}, then {key}"
  unsafe enableInitializersExecution
  let env ← importModules (loadExts := true) imports options
  cache.set (some (key, env))
  return env

def errorsOf (log : MessageLog) : IO (Array String) := do
  let errors ← log.toList.filterMapM fun m => do
    if m.severity matches .error then return some (← m.data.toString) else return none
  return errors.toArray

/-- Names declared by the file itself, as opposed to imported ones. -/
def localNames (env : Environment) : NameSet :=
  env.constants.foldStage2 (fun s n _ => s.insert n) {}

/-- Run the same frontend as the `lean` command, so that no error is missed: the
compiler reports some of them (a missing `noncomputable`) outside the main log. -/
partial def elaborate (cache : HeaderCache) (source : String) : IO Elaborated := do
  let input := Parser.mkInputContext source "<input>"
  let (header, parser, messages) ← Parser.parseHeader input
  let env ← headerEnv cache (HeaderSyntax.imports header)
  let final ← IO.processCommandsIncrementally input parser (Command.mkState env messages options) none
  let mut commands := #[]
  let mut added : Array (Array Name) := #[]
  let mut known : NameSet := {}
  let mut next := some final.initialSnap
  while true do
    let some snap := next | break
    let now := localNames snap.elabSnap.resultSnap.get.cmdState.env
    commands := commands.push snap.stx
    added := added.push (now.toList.filter (!known.contains ·)).toArray
    known := now
    next := snap.nextCmdSnap?.map (·.get)
  let errors ← errorsOf final.commandState.messages
  return { source, commands, added, env := final.commandState.env, errors }

/-- Drop the source position that `sorry` carries: it is not part of the meaning. -/
def dropSorryLabels (e : Expr) : Expr :=
  e.replace fun
    | .app (.app (.app (.const ``sorryAx us) ty) flag) _ =>
      some (.app (.app (.app (.const ``sorryAx us) ty) flag) (.const `position []))
    | _ => none

def renameName (table : List (String × String)) : Name → Name
  | .anonymous => .anonymous
  | .str p s => .str (renameName table p) ((table.lookup s).getD s)
  | .num p n => .num (renameName table p) n

def renameConsts (newName : Name → Name) (isLocal : Name → Bool) (e : Expr) : Expr :=
  e.replace fun
    | .const n us => if isLocal n then some (.const (newName n) us) else none
    | _ => none

/-- Lean stores proofs and `match` compilations in helper constants, and reuses the
helper of an earlier declaration when it fits. Their names therefore depend on
unrelated declarations: a proof is replaced by the proposition it proves, and any
other helper by its definition. -/
partial def expandHelpers (env : Environment) (e : Expr) : Expr :=
  e.replace fun
    | .const n us =>
      if !n.isInternalDetail || (env.getModuleIdxFor? n).isSome then none else
        match env.find? n with
        | some (.thmInfo i) => some (.app (.const `proof [])
            (expandHelpers env (i.type.instantiateLevelParams i.levelParams us)))
        | some (.defnInfo i) =>
          some (expandHelpers env (i.value.instantiateLevelParams i.levelParams us))
        | _ => none
    | _ => none

def usedBy (env : Environment) (skipValue : Bool) (info : ConstantInfo) : Array Name :=
  let fromType := (expandHelpers env info.type).getUsedConstants
  let fromValue := if skipValue then #[] else
    match info.value? (allowOpaque := true) with
    | some v => (expandHelpers env v).getUsedConstants
    | none => #[]
  let related := match info with
    | .inductInfo i => i.ctors.toArray
    | .ctorInfo c => #[c.induct]
    | .recInfo r => r.all.toArray
    | _ => #[]
  fromType ++ fromValue ++ related

/-- Local constants the statement of `target` depends on, `target` included. -/
partial def closure (env : Environment) (target : Name) : NameSet :=
  go #[target] {}
where
  go (todo : Array Name) (seen : NameSet) : NameSet :=
    match todo.back? with
    | none => seen
    | some n =>
      let rest := todo.pop
      if seen.contains n || (env.getModuleIdxFor? n).isSome then go rest seen else
        match env.find? n with
        | none => go rest seen
        | some info => go (rest ++ usedBy env (n == target || info matches .thmInfo _) info) (seen.insert n)

/-- What must stay equal: types, definition bodies, and constructors. -/
structure Meaning where
  type : Expr
  value : Option Expr
  levels : Nat
  parts : List Name

instance : BEq Meaning where
  beq a b := a.type == b.type && a.value == b.value && a.levels == b.levels && a.parts == b.parts

def meanings (table : List (String × String)) (env : Environment) (target : Name) :
    Std.HashMap Name Meaning := Id.run do
  let names := closure env target
  -- The name of the theorem is not part of its meaning, so it is always `target`.
  let newName := fun n => renameName table (n.replacePrefix target `target)
  let fix := fun e => renameConsts newName names.contains (dropSorryLabels (expandHelpers env e))
  let mut out := {}
  for n in names.toList do
    if let some info := env.find? n then
      let isProof := n == target || info matches .thmInfo _
      let parts := match info with
        | .inductInfo i => i.ctors.map newName
        | _ => []
      out := out.insert (newName n)
        { type := fix (info.type.instantiateLevelParams info.levelParams
            ((List.range info.levelParams.length).map fun k => .param (.num `u k)))
          value := if isProof then none else (info.value? (allowOpaque := true)).map fun v =>
            fix (v.instantiateLevelParams info.levelParams
              ((List.range info.levelParams.length).map fun k => .param (.num `u k)))
          levels := info.levelParams.length
          parts }
  return out

def sameMeaning (a b : Std.HashMap Name Meaning) : Bool :=
  a.size == b.size && a.toList.all fun (n, m) => b[n]? == some m

def findTarget (env : Environment) (suffix : Name) : Option Name :=
  (localNames env).toList.find? fun n => suffix.isSuffixOf n

/-! ## Minimiser -/

/-- One command of the file, with its current text (`""` once removed). -/
structure Piece where
  text : String
  original : String
  kind : Name
  firstLine : Nat
  lastLine : Nat
  added : Array Name
deriving Inhabited

def isScopeStart (p : Piece) : Bool :=
  p.kind == ``Parser.Command.namespace || p.kind == ``Parser.Command.section

def isScopeEnd (p : Piece) : Bool := p.kind == ``Parser.Command.end

def render (header : String) (pieces : Array Piece) : String :=
  header ++ String.join (pieces.map (·.text)).toList

def lineOf (map : FileMap) (pos : String.Pos.Raw) : Nat := (map.toPosition pos).line

def slice (s : String) (a b : String.Pos.Raw) : String := String.Pos.Raw.extract s a b

/-- Cut the file into a header and one piece per command. -/
def cut (e : Elaborated) : String × Array Piece := Id.run do
  let map := FileMap.ofString e.source
  let stop := e.source.rawEndPos
  let starts := e.commands.map fun c => (c.getPos?).getD stop
  let mut pieces := #[]
  for i in [0:e.commands.size] do
    let a := starts[i]!
    let b := if i + 1 < starts.size then starts[i + 1]! else stop
    if a < b then
      let text := slice e.source a b
      pieces := pieces.push
        { text, original := text, kind := e.commands[i]!.getKind, firstLine := lineOf map a
          lastLine := if b == stop then (map.toPosition stop).line else lineOf map b - 1
          added := e.added[i]! }
  return (slice e.source 0 (starts[0]?.getD stop), pieces)

/-- `open A B` and `open scoped A B` split into keyword and names. -/
def openWords (p : Piece) : Option (String × List String × String) :=
  if p.kind != ``Parser.Command.open then none else
    let body := p.text.trimAsciiEnd.toString
    let tail := (p.text.drop body.length).toString
    let words := (body.split Char.isWhitespace).toList.map (·.toString) |>.filter (· ≠ "")
    match words with
    | "open" :: "scoped" :: ns => some ("open scoped", ns, tail)
    | "open" :: ns => if ns.any (fun w => w.contains '(' || w == "hiding" || w == "renaming") then none
        else some ("open", ns, tail)
    | _ => none

partial def matchingEnd (pieces : Array Piece) (i : Nat) : Option Nat := go (i + 1) 0
where
  go (j depth : Nat) : Option Nat :=
    if h : j < pieces.size then
      let p := pieces[j]
      if p.text.isEmpty then go (j + 1) depth
      else if isScopeStart p then go (j + 1) (depth + 1)
      else if isScopeEnd p then if depth == 0 then some j else go (j + 1) (depth - 1)
      else go (j + 1) depth
    else none

def clear (pieces : Array Piece) (js : List Nat) : Array Piece :=
  js.foldl (fun ps j => ps.modify j fun p => { p with text := "" }) pieces

def minimize (cache : HeaderCache) (suffix : Name) (path : String) : IO Json := do
  let source ← IO.FS.readFile path
  let full ← elaborate cache source
  unless full.errors.isEmpty do
    return Json.mkObj [("file", path), ("ok", false), ("errors", toJson full.errors)]
  let some target := findTarget full.env suffix
    | return Json.mkObj [("file", path), ("ok", false), ("errors", toJson #["target not found"])]
  let wanted := meanings [] full.env target
  let needed := closure full.env target
  let (header, start) := cut full
  let trials ← IO.mkRef 0
  let keeps := fun (pieces : Array Piece) => do
    trials.modify (· + 1)
    let e ← elaborate cache (render header pieces)
    unless e.errors.isEmpty do return false
    let some t := findTarget e.env suffix | return false
    return t == target && sameMeaning wanted (meanings [] e.env t)
  let mut pieces := start
  -- Declarations outside the dependency closure, all at once, then one by one if that fails.
  let idle := (List.range pieces.size).filter fun i =>
    let p := pieces[i]!
    !p.added.isEmpty && !p.added.any needed.contains
  if !idle.isEmpty then
    let next := clear pieces idle
    if ← keeps next then pieces := next
    else
      for i in idle.reverse do
        let next := clear pieces [i]
        if ← keeps next then pieces := next
  -- Commands that declare nothing, until a full pass removes nothing more.
  let mut changed := true
  while changed do
    changed := false
    for i in (List.range pieces.size).reverse do
      let p := pieces[i]!
      if p.text.isEmpty || !p.added.isEmpty || isScopeEnd p || p.kind == ``Parser.Command.moduleDoc then continue
      if isScopeStart p then
        if let some j := matchingEnd pieces i then
          let inside := (List.range pieces.size).filter fun k => i < k && k < j && !pieces[k]!.text.isEmpty
          -- A namespace gives its content a name, so only an empty one can go.
          if p.kind == ``Parser.Command.section || inside.isEmpty then
            let next := clear pieces [i, j]
            if ← keeps next then
              pieces := next
              changed := true
        continue
      let next := clear pieces [i]
      if ← keeps next then
        pieces := next
        changed := true
        continue
      if let some (keyword, names, tail) := openWords p then
        let mut kept := names
        for name in names do
          let fewer := kept.filter (· != name)
          if fewer.isEmpty then continue
          let next := pieces.modify i fun q => { q with text := s!"{keyword} {" ".intercalate fewer}{tail}" }
          if ← keeps next then
            pieces := next
            kept := fewer
            changed := true
  let final ← keeps pieces
  let edits := pieces.filter fun p => p.text != p.original
  return Json.mkObj
    [("file", path), ("ok", final), ("target", target.toString), ("trials", toJson (← trials.get)),
     ("commands", toJson start.size), ("closure", toJson (needed.toList.map (·.toString))),
     ("edits", toJson (edits.map fun p => Json.mkObj
        [("first_line", p.firstLine), ("last_line", p.lastLine), ("text", p.text.trimAsciiEnd.toString),
         ("declares", toJson (p.added.map (·.toString))),
         ("was", ((p.original.splitOn "\n").headD "").take 100 |>.toString)]))]

/-! ## Canonical terms -/

structure Encoder where
  ids : Std.HashMap Expr Nat := {}
  lines : Array String := #[]

/-- Number every distinct subterm in visiting order, one line each. -/
partial def encode (e : Expr) : StateM Encoder Nat := do
  if let .mdata _ b := e then return ← encode b
  if let some i := (← get).ids[e]? then return i
  let line ← match e with
    | .bvar i => pure s!"bvar {i}"
    | .sort u => pure s!"sort {u}"
    | .const n us => pure s!"const {n} {us}"
    | .app f a => pure s!"app {← encode f} {← encode a}"
    | .lam _ t b _ => pure s!"lam {← encode t} {← encode b}"
    | .forallE _ t b _ => pure s!"pi {← encode t} {← encode b}"
    | .letE _ t v b _ => pure s!"let {← encode t} {← encode v} {← encode b}"
    | .lit (.natVal k) => pure s!"nat {k}"
    | .lit (.strVal t) => pure s!"str {t.quote}"
    | .proj n i b => pure s!"proj {n} {i} {← encode b}"
    | .mvar _ | .fvar _ | .mdata .. => pure "open term"
  modifyGet fun st =>
    (st.lines.size, { ids := st.ids.insert e st.lines.size, lines := st.lines.push line })

def encodeMeanings (ms : Std.HashMap Name Meaning) : String := Id.run do
  let sorted := (ms.toList.map fun (n, m) => (n.toString, m)).toArray.qsort fun a b => a.1 < b.1
  let mut st : Encoder := {}
  let mut heads := #[]
  for (n, m) in sorted do
    let (t, next) := (encode m.type).run st
    st := next
    let mut head := s!"{n} : {m.levels} {t}"
    if let some v := m.value then
      let (k, next) := (encode v).run st
      st := next
      head := head ++ s!" := {k}"
    unless m.parts.isEmpty do head := head ++ s!" | {m.parts}"
    heads := heads.push head
  return "\n".intercalate (st.lines ++ heads).toList

structure Job where
  id : String
  file : String
  target : String
  rename : List (String × String)

def readJob (j : Json) : Except String Job := do
  let table := match j.getObjVal? "rename" with
    | .ok (.obj kvs) => kvs.toList.filterMap fun (k, v) => v.getStr?.toOption.map (k, ·)
    | _ => []
  return { id := ← j.getObjValAs? String "id", file := ← j.getObjValAs? String "file"
           target := ← j.getObjValAs? String "target", rename := table }

def terms (cache : HeaderCache) (job : Job) : IO Json := do
  let e ← elaborate cache (← IO.FS.readFile job.file)
  let fail := fun (errors : Array String) =>
    Json.mkObj [("id", job.id), ("ok", false), ("errors", toJson errors)]
  unless e.errors.isEmpty do return fail e.errors
  let some target := findTarget e.env job.target.toName | return fail #["target not found"]
  let ms := meanings job.rename e.env target
  return Json.mkObj
    [("id", job.id), ("ok", true), ("lean", Lean.versionString), ("target", target.toString),
     ("constants", toJson ms.size), ("terms", encodeMeanings ms)]

end ContextTool

def main (args : List String) : IO UInt32 := do
  initSearchPath (← findSysroot)
  let cache : ContextTool.HeaderCache ← IO.mkRef none
  match args with
  | "minimize" :: target :: files =>
    for f in files do
      IO.println (← ContextTool.minimize cache target.toName f).compress
      (← IO.getStdout).flush
    return 0
  | ["terms", path] =>
    let jobs ← IO.ofExcept (Json.parse (← IO.FS.readFile path) >>= (·.getArr?))
    for j in jobs do
      let job ← IO.ofExcept (ContextTool.readJob j)
      IO.println (← ContextTool.terms cache job).compress
      (← IO.getStdout).flush
    return 0
  | _ =>
    IO.eprintln "usage: ContextTool.lean minimize TARGET FILE... | terms JOBS.json"
    return 2
