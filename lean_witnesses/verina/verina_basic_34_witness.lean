-- Standalone pure-kernel witness for verina_basic_34 (findEvenNumbers)
-- Repo: sunblaze-ucb/verina @ 66b3ce5014edafb20cb26b87c681e7f31847249f
-- Class A: Order defect via List.idxOf (first-occurrence index only).
-- description.txt:2,13: "while preserving the order in which they appear" /
--   "The relative order of the even integers is preserved as in the input array."
-- Wrong output #[2, 2, 4] violates relative order on arr = #[2, 4, 2] (expected #[2, 4, 2])
-- yet satisfies findEvenNumbers_postcond on HEAD 66b3ce5.

def isEven (n : Int) : Bool :=
  n % 2 = 0

@[reducible, simp]
def findEvenNumbers_precond (_arr : Array Int) : Prop :=
  True

@[reducible, simp]
def findEvenNumbers_postcond (arr : Array Int) (result : Array Int) (_h_precond : findEvenNumbers_precond arr) :=
  result.all (fun x => isEven x ∧ x ∈ arr.toList ∧ result.toList.count x = arr.toList.count x) ∧
  arr.all (fun x => isEven x → x ∈ result.toList) ∧
  arr.all (fun x => arr.all (fun y =>
    isEven x → isEven y →
    arr.toList.idxOf x ≤ arr.toList.idxOf y →
    result.toList.idxOf x ≤ result.toList.idxOf y
  ))

theorem verina_basic_34_order_bug :
    findEvenNumbers_postcond #[2, 4, 2] #[2, 2, 4] trivial = true ∧
    (#[2, 2, 4] : Array Int) ≠ #[2, 4, 2] := by
  simp [findEvenNumbers_postcond, isEven]
  decide

#print axioms verina_basic_34_order_bug
