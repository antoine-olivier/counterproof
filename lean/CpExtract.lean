import Lean

open Lean Elab

namespace CpExtract

def cpOptions : Options :=
  (({} : Options).set `Elab.async false).set `autoImplicit false

def dedupSorted (xs : Array String) : Array String := Id.run do
  let sorted := xs.qsort (· < ·)
  let mut out : Array String := #[]
  for x in sorted do
    if out.back? != some x then
      out := out.push x
  return out

def declKind? : ConstantInfo → Option String
  | .thmInfo _ => some "theorem"
  | .defnInfo _ => some "def"
  | .axiomInfo _ => some "axiom"
  | .opaqueInfo _ => some "opaque"
  | .inductInfo _ => some "inductive"
  | .quotInfo _ => some "quot"
  | _ => none

def collectAxiomsFor (env : Environment) (n : Name) : IO (Bool × Array String × Option String) := do
  let coreCtx : Core.Context := {
    fileName := "<cp_extract>"
    fileMap := FileMap.ofString ""
    options := cpOptions
  }
  let coreState : Core.State := { env := env }
  let action : CoreM (Array Name) := Lean.collectAxioms n
  match ← action.run coreCtx coreState |>.toIO' with
  | .ok (axioms, _) => return (true, dedupSorted (axioms.map (·.toString)), none)
  | .error e =>
    let msg ← e.toMessageData.toString
    return (false, #[], some msg)

def collectCompilerAttrs (env : Environment) (n : Name) : Array String := Id.run do
  let mut attrs : Array String := #[]
  if Lean.isExtern env n then
    attrs := attrs.push "extern"
  if (Lean.Compiler.getImplementedBy? env n).isSome then
    attrs := attrs.push "implemented_by"
  if (Lean.Compiler.CSimp.ext.getState env).thmNames.contains n then
    attrs := attrs.push "csimp"
  return dedupSorted attrs

def isNatExpr (e : Expr) : Bool :=
  match e.consumeMData with
  | .const ``Nat _ => true
  | _ => false

partial def collectJunkOpsAux (e : Expr) (acc : Array String) : Array String :=
  let e := e.consumeMData
  let acc :=
    match e with
    | .const ``Nat.sub _ => acc.push "Nat.sub"
    | .const ``Nat.div _ => acc.push "Nat.div"
    | .const ``Nat.mod _ => acc.push "Nat.mod"
    | .const ``Int.toNat _ => acc.push "Int.toNat"
    | .app _ _ =>
      let fn := e.getAppFn.consumeMData
      let args := e.getAppArgs
      if args.size >= 1 && isNatExpr args[0]! then
        match fn with
        | .const ``HSub.hSub _ => acc.push "HSub.hSub"
        | .const ``HDiv.hDiv _ => acc.push "HDiv.hDiv"
        | .const ``HMod.hMod _ => acc.push "HMod.hMod"
        | _ => acc
      else
        acc
    | _ => acc
  match e with
  | .app f a => collectJunkOpsAux a (collectJunkOpsAux f acc)
  | .lam _ t b _ => collectJunkOpsAux b (collectJunkOpsAux t acc)
  | .forallE _ t b _ => collectJunkOpsAux b (collectJunkOpsAux t acc)
  | .letE _ t v b _ => collectJunkOpsAux b (collectJunkOpsAux v (collectJunkOpsAux t acc))
  | .proj _ _ b => collectJunkOpsAux b acc
  | _ => acc

def collectJunkValueOps (ty : Expr) : Array String :=
  dedupSorted (collectJunkOpsAux ty #[])

partial def collectUnusedPropHyps (ty val : Expr) (acc : Array String) : MetaM (Array String) := do
  let ty := ty.consumeMData
  let val := val.consumeMData
  match ty, val with
  | .forallE name dom body bi, .lam _ _ vBody _ =>
    let isP ← try Meta.isProp dom catch _ => pure false
    let acc' :=
      if isP && !vBody.hasLooseBVar 0 && name != .anonymous && !name.isInternal then
        acc.push name.eraseMacroScopes.toString
      else
        acc
    Meta.withLocalDecl name bi dom fun fvar =>
      collectUnusedPropHyps (body.instantiate1 fvar) (vBody.instantiate1 fvar) acc'
  | _, _ => return acc

def extractNegated? (e : Expr) : Option Expr :=
  let e := e.consumeMData
  match e with
  | .app (.const ``Not _) p => some p
  | .forallE _ p (.const ``False _) _ => some p
  | _ => none

def isClosedPropDecidableAs (p : Expr) (expected : Bool) : MetaM Bool := do
  if p.hasFVar then return false
  try
    let decTy := mkApp (mkConst ``Decidable) p
    let some decInst ← Meta.synthInstance? decTy | return false
    let decExpr := mkApp2 (mkConst ``decide) p decInst
    let target := mkConst (if expected then ``Bool.true else ``Bool.false)
    Meta.isDefEq decExpr target
  catch _ =>
    return false

def isTriviallyTrueProp (p : Expr) : MetaM Bool := do
  let p := p.consumeMData
  if (← try Meta.isDefEq p (mkConst ``True) catch _ => pure false) then
    return true
  match p.eq? with
  | some (_, lhs, rhs) =>
    if (← try Meta.isDefEq lhs rhs catch _ => pure false) then
      return true
  | none => pure ()
  isClosedPropDecidableAs p true

def checkVacuity (ty : Expr) : MetaM String := do
  Meta.forallTelescope ty fun xs _ => do
    let mut propHyps : Array Expr := #[]
    let mut dataVars : Array Expr := #[]
    for x in xs do
      let xTy ← Meta.inferType x
      let isP ← try Meta.isProp xTy catch _ => pure false
      if isP then
        propHyps := propHyps.push xTy
      else
        dataVars := dataVars.push x

    -- Phase 1: Bounded deterministic refutation (PROVEN_VACUOUS)
    for hTy in propHyps do
      if (← try Meta.isDefEq hTy (mkConst ``False) catch _ => pure false) then
        return "PROVEN_VACUOUS"
      if (← isClosedPropDecidableAs hTy false) then
        return "PROVEN_VACUOUS"
    for h1 in propHyps do
      if let some negP := extractNegated? h1 then
        for h2 in propHyps do
          if (← try Meta.isDefEq negP h2 catch _ => pure false) then
            return "PROVEN_VACUOUS"

    -- Phase 2: Verified witness / inhabited domain (PROVEN_NON_VACUOUS)
    let mut substFVars : Array Expr := #[]
    let mut substVals : Array Expr := #[]
    for x in dataVars do
      let rawTy ← Meta.inferType x
      let instTy := rawTy.replaceFVars substFVars substVals
      if instTy.hasFVar then
        return "UNKNOWN"
      let u ← try Meta.getLevel instTy catch _ => return "UNKNOWN"
      let inhTy := mkApp (mkConst ``Inhabited [u]) instTy
      let some inhInst ← (try Meta.synthInstance? inhTy catch _ => pure none)
        | return "UNKNOWN"
      let defVal := mkApp2 (mkConst ``Inhabited.default [u]) instTy inhInst
      substFVars := substFVars.push x
      substVals := substVals.push defVal

    if propHyps.isEmpty then
      return "PROVEN_NON_VACUOUS"

    for hTy in propHyps do
      let instHyp := hTy.replaceFVars substFVars substVals
      if instHyp.hasFVar then
        return "UNKNOWN"
      if !(← isTriviallyTrueProp instHyp) then
        return "UNKNOWN"

    return "PROVEN_NON_VACUOUS"

def analyzeTheorem (env : Environment) (info : TheoremVal) : IO (Array String × String) := do
  let coreCtx : Core.Context := {
    fileName := "<cp_extract>"
    fileMap := FileMap.ofString ""
    options := cpOptions
  }
  let coreState : Core.State := { env := env }
  let action : MetaM (Array String × String) := do
    let unused ← collectUnusedPropHyps info.type info.value #[]
    let vacuity ← checkVacuity info.type
    return (unused, vacuity)
  match ← (action.run' {}).run coreCtx coreState |>.toIO' with
  | .ok (res, _) => return res
  | .error _ => return (#[], "UNKNOWN")

def errorsOf (log : MessageLog) : IO (Array String) := do
  let errors ← log.toList.filterMapM fun m => do
    if m.severity matches .error then return some (← m.data.toString) else return none
  return errors.toArray

def runOnFile (path : String) : IO UInt32 := do
  let source ← try
    IO.FS.readFile path
  catch e =>
    let summary := Json.mkObj [
      ("record_type", "summary"),
      ("file", path),
      ("execution", "ERROR"),
      ("decl_count", toJson (0 : Nat)),
      ("theorem_count", toJson (0 : Nat)),
      ("empty_target", toJson true),
      ("errors", toJson #[e.toString])
    ]
    IO.println summary.compress
    return 1

  let input := Parser.mkInputContext source path
  let (header, parser, messages) ← Parser.parseHeader input
  let env ← try
    unsafe enableInitializersExecution
    importModules (loadExts := true) (HeaderSyntax.imports header) cpOptions
  catch e =>
    let summary := Json.mkObj [
      ("record_type", "summary"),
      ("file", path),
      ("execution", "ERROR"),
      ("decl_count", toJson (0 : Nat)),
      ("theorem_count", toJson (0 : Nat)),
      ("empty_target", toJson true),
      ("errors", toJson #[e.toString])
    ]
    IO.println summary.compress
    return 1

  let final ← IO.processCommandsIncrementally input parser (Command.mkState env messages cpOptions) none
  let errors ← errorsOf final.commandState.messages
  let finalEnv := final.commandState.env

  let rawDecls : Array (Name × ConstantInfo) :=
    finalEnv.constants.foldStage2 (fun acc n info =>
      if n.isInternalDetail then acc
      else if (declKind? info).isSome then acc.push (n, info)
      else acc) #[]
  let sortedDecls := rawDecls.qsort (fun a b => a.1.toString < b.1.toString)

  let mut theoremCount : Nat := 0
  for (n, info) in sortedDecls do
    let some kind := declKind? info | continue
    let (axiomsOk, axioms, axiomsErr) ← collectAxiomsFor finalEnv n
    let isUnsafe := info.isUnsafe
    let compilerAttrs := collectCompilerAttrs finalEnv n
    let junkOps := collectJunkValueOps info.type
    let (unusedHyps, vacuityStatus) ← match info with
      | .thmInfo thm =>
        theoremCount := theoremCount + 1
        analyzeTheorem finalEnv thm
      | _ => pure (#[], "UNKNOWN")

    let axiomsErrJson := match axiomsErr with
      | some msg => toJson msg
      | none => Json.null

    let recJson := Json.mkObj [
      ("record_type", "declaration"),
      ("file", path),
      ("name", n.toString),
      ("kind", kind),
      ("axioms_ok", toJson axiomsOk),
      ("axioms_error", axiomsErrJson),
      ("axioms", toJson axioms),
      ("is_unsafe", toJson isUnsafe),
      ("compiler_attrs", toJson compilerAttrs),
      ("junk_value_ops", toJson junkOps),
      ("unused_hyps", toJson unusedHyps),
      ("vacuity_status", vacuityStatus)
    ]
    IO.println recJson.compress

  let execution := if errors.isEmpty then "OK" else "ERROR"
  let summary := Json.mkObj [
    ("record_type", "summary"),
    ("file", path),
    ("execution", execution),
    ("decl_count", toJson sortedDecls.size),
    ("theorem_count", toJson theoremCount),
    ("empty_target", toJson (theoremCount == 0)),
    ("errors", toJson errors)
  ]
  IO.println summary.compress
  (← IO.getStdout).flush
  return if errors.isEmpty then 0 else 1

end CpExtract

def main (args : List String) : IO UInt32 := do
  initSearchPath (← findSysroot)
  match args with
  | [path] => CpExtract.runOnFile path
  | _ =>
    IO.eprintln "usage: lean --run CpExtract.lean <file.lean>"
    return 2
