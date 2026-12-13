-- Standalone pure-kernel check for verina_advanced_76 (topKFrequent) [Card G1-02]
-- Repo: sunblaze-ucb/verina @ 66b3ce5014edafb20cb26b87c681e7f31847249f
-- Status on HEAD 66b3ce5: REPAIRED (April 17 commit 75c4669 removed the conflicting tie-breaking constraint).
-- Harmonic Aristotle (Dec 3, 2025) previously disproved the pre-repair spec using `native_decide +revert`
-- on `nums = [4, 1, 2, 1, 4]`, `k = 2`.
-- This file certifies by pure kernel `decide` (ZERO native_decide) that on HEAD 66b3ce5:
--   topKFrequent [4, 1, 2, 1, 4] 2 h_pre = [4, 1] AND satisfies topKFrequent_postcond.

@[reducible]
def topKFrequent_precond (nums : List Int) (k : Nat) : Prop :=
  k ≤ nums.eraseDups.length

def topKFrequent (nums : List Int) (k : Nat) (_h_precond : topKFrequent_precond nums k) : List Int :=
  let freqList : List (Int × Nat) :=
    nums.foldl (init := []) fun acc n =>
      match acc.find? (fun (key, _) => key == n) with
      | some _ => acc.map (fun (key, cnt) => if key == n then (key, cnt + 1) else (key, cnt))
      | none => acc ++ [(n, 1)]
  let sorted := freqList.foldl
    (fun acc pair =>
      let (_x, cx) := pair
      let rec insertSorted (xs : List (Int × Nat)) : List (Int × Nat) :=
        match xs with
        | [] => [pair]
        | (y, cy) :: ys =>
          if cx > cy then
            pair :: (y, cy) :: ys
          else
            (y, cy) :: insertSorted ys
      insertSorted acc
    ) []
  sorted.take k |>.map (fun (n, _) => n)

@[reducible]
def topKFrequent_postcond (nums : List Int) (k : Nat) (result : List Int) (_h_precond : topKFrequent_precond nums k) : Prop :=
  result.length = k ∧
  result.all (· ∈ nums) ∧
  List.Pairwise (· ≠ ·) result ∧
  (result.all (fun x =>
    nums.all (fun y =>
      y ∈ result ∨ nums.count x ≥ nums.count y
    ))) ∧
  List.Pairwise (fun (x, i) (y, j) =>
    i < j → nums.count x ≥ nums.count y
  ) result.zipIdx

theorem verina_advanced_76_aristotle_cex_now_passes :
    ∃ h_pre : topKFrequent_precond [4, 1, 2, 1, 4] 2,
      topKFrequent [4, 1, 2, 1, 4] 2 h_pre = [4, 1] ∧
      topKFrequent_postcond [4, 1, 2, 1, 4] 2 (topKFrequent [4, 1, 2, 1, 4] 2 h_pre) h_pre := by
  refine ⟨by decide, by decide, by decide⟩

#print axioms verina_advanced_76_aristotle_cex_now_passes
