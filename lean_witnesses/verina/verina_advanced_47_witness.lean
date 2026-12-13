-- Standalone pure-kernel witness for verina_advanced_47 (mergeIntervals)
-- Repo: sunblaze-ucb/verina @ 66b3ce5014edafb20cb26b87c681e7f31847249f
-- Class B: Underspecified postcond omits `rs ≤ re` on output intervals.
-- description.txt:4,15: "Each interval is represented as a pair [start, end]" /
--   "Returns the list of merged, non-overlapping intervals sorted by their start times."
-- Even after the April 17 repair (75c4669) added `noSpuriousMerge`, on intervals = [(1, 2), (3, 4), (5, 6)]
-- (expected [(1, 2), (3, 4), (5, 6)]), the bogus output [(1, 2), (5, 2), (3, 4), (5, 6)] containing
-- an inverted interval (5, 2) with start > end and UNSORTED start times [1, 5, 3, 5] satisfies mergeIntervals_postcond.

@[reducible, simp]
def mergeIntervals_precond (intervals : List (Prod Int Int)) : Prop :=
  intervals.all (fun (s, e) => s ≤ e)

@[reducible, simp]
def mergeIntervals_postcond (intervals : List (Prod Int Int)) (result : List (Prod Int Int)) (_h_precond : mergeIntervals_precond intervals) : Prop :=
  let covered := intervals.all (fun (s, e) =>
    result.any (fun (rs, re) => rs ≤ s ∧ e ≤ re))

  let rec noOverlap (l : List (Prod Int Int)) : Bool :=
    match l with
    | [] | [_] => true
    | (_, e1) :: (s2, e2) :: rest => e1 < s2 && noOverlap ((s2, e2) :: rest)

  let resultBounded := result.all (fun (rs, re) =>
    intervals.any (fun (s, _) => s = rs) ∧
    intervals.any (fun (_, e) => e = re))

  let noSpuriousMerge := result.all (fun (rs, re) =>
    (intervals.filter (fun (s, e) => rs ≤ s ∧ e ≤ re)).all (fun (s, _) =>
      s = rs ∨ intervals.any (fun (s2, e2) => rs ≤ s2 ∧ e2 ≤ re ∧ s2 < s ∧ e2 ≥ s)))

  covered ∧ noOverlap result ∧ resultBounded ∧ noSpuriousMerge

theorem verina_advanced_47_inverted_unsorted_bug :
    let intervals : List (Prod Int Int) := [(1, 2), (3, 4), (5, 6)]
    let wrong : List (Prod Int Int) := [(1, 2), (5, 2), (3, 4), (5, 6)]
    let expected : List (Prod Int Int) := [(1, 2), (3, 4), (5, 6)]
    ∃ h_pre : mergeIntervals_precond intervals,
      mergeIntervals_postcond intervals wrong h_pre ∧
      wrong.any (fun (s, e) => s > e) ∧
      ¬ List.Pairwise (fun a b => a.1 ≤ b.1) wrong ∧
      wrong ≠ expected := by
  refine ⟨by decide, by decide, by decide, by decide, by decide⟩

#print axioms verina_advanced_47_inverted_unsorted_bug
