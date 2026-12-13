-- Standalone pure-kernel witness for verina_basic_41 (hasOnlyOneDistinctElement)
-- Repo: sunblaze-ucb/verina @ 66b3ce5014edafb20cb26b87c681e7f31847249f
-- Class C (precondition over-restriction / doc-precond contradiction):
-- description.txt:2,10: "The method should return true if the array is empty or if every element in the array is the same" /
--   "Returns true if the array is empty or if all elements in the array are identical."
-- Yet task.lean:16 sets `a.size > 0` (rejecting #[]), even though both `code` and the postcondition body
-- handle #[] cleanly (`List.Pairwise (· = ·) []` holds and `[].any ...` is false).

@[reducible, simp]
def hasOnlyOneDistinctElement_precond (a : Array Int) : Prop :=
  a.size > 0

@[reducible, simp]
def hasOnlyOneDistinctElement_postcond_body (a : Array Int) (result : Bool) : Prop :=
  let l := a.toList
  (result → List.Pairwise (· = ·) l) ∧
  (¬ result → (l.any (fun x => x ≠ l[0]!)))

theorem verina_basic_41_precond_rejects_empty :
    ¬ hasOnlyOneDistinctElement_precond #[] ∧
    hasOnlyOneDistinctElement_postcond_body #[] true ∧
    ¬ hasOnlyOneDistinctElement_postcond_body #[] false := by
  decide

#print axioms verina_basic_41_precond_rejects_empty
