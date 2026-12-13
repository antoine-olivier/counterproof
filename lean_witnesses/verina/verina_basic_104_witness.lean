-- Standalone pure-kernel witness for verina_basic_104 (update_map)
-- Repo: sunblaze-ucb/verina @ 66b3ce5014edafb20cb26b87c681e7f31847249f
-- Class A: Duplicate keys defect (List.Pairwise (≤) instead of (<), missing List.Nodup).
-- description.txt:19: "It is assumed that the Map structure ensures key uniqueness in the final result using BEq for key comparison."
-- Yet Map has no uniqueness invariant and update_map_postcond omits Nodup and uses non-strict ≤.
-- On test.json[1] inputs m1 = ⟨[(1, 100)]⟩, m2 = ⟨[(1, 200)]⟩ (expected ⟨[(1, 200)]⟩),
-- the duplicated-key output ⟨[(1, 200), (1, 200)]⟩ satisfies update_map_postcond.

structure Map (K V : Type) [BEq K] [BEq V] where
  entries : List (K × V)
deriving Inhabited

instance (K V : Type) [BEq K] [BEq V] : BEq (Map K V) where
  beq m1 m2 := List.length m1.entries = List.length m2.entries ∧ List.beq m1.entries m2.entries

@[reducible, simp]
def update_map_precond (m1 : Map Int Int) (m2 : Map Int Int) : Prop :=
  List.Nodup (m1.entries.map Prod.fst) ∧ List.Nodup (m2.entries.map Prod.fst)

def find? {K V : Type} [BEq K] [BEq V] (m : Map K V) (k : K) : Option V :=
  m.entries.find? (fun p => p.1 == k) |>.map (·.2)

@[reducible, simp]
def update_map_postcond (m1 : Map Int Int) (m2 : Map Int Int) (result : Map Int Int) (_h_precond : update_map_precond m1 m2) : Prop :=
  List.Pairwise (fun a b => a.1 ≤ b.1) result.entries ∧
  m2.entries.all (fun x => find? result x.1 = some x.2) ∧
  m1.entries.all (fun x =>
    match find? m2 x.1 with
    | some _ => true
    | none => find? result x.1 = some x.2
  ) ∧
  result.entries.all (fun x =>
    match find? m1 x.1 with
    | some v => match find? m2 x.1 with
      | some v' => x.2 = v'
      | none => x.2 = v
    | none => find? m2 x.1 = some x.2
  )

theorem verina_basic_104_dup_key_bug :
    let m1 : Map Int Int := ⟨[(1, 100)]⟩
    let m2 : Map Int Int := ⟨[(1, 200)]⟩
    let wrong : Map Int Int := ⟨[(1, 200), (1, 200)]⟩
    let expected : Map Int Int := ⟨[(1, 200)]⟩
    ∃ h_pre : update_map_precond m1 m2,
      update_map_postcond m1 m2 wrong h_pre ∧
      ¬ List.Nodup (wrong.entries.map Prod.fst) ∧
      wrong.entries ≠ expected.entries := by
  refine ⟨by decide, by decide, by decide, by decide⟩

#print axioms verina_basic_104_dup_key_bug
