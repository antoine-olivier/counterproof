import Mathlib.Logic.Equiv.Fin.Basic
import Mathlib.Tactic.Common

/-!
# Kernel checks behind three label decisions of dataset 3-A

Each section copies the upstream definition it talks about, so this file can be
compiled alone. It is evidence for the changelog, not part of any prompt.
-/

/-! ## `verina_basic_27`: why the sample was removed

The task asks for "the first character that appears more than once". On `abba`
two readings of that sentence disagree: `b` is the first character met twice,
`a` is the first character of the string that has a second occurrence.
The upstream postcondition accepts only the first reading. -/

namespace Basic27

def postcond (s : String) (result : Option Char) : Prop :=
  let cs := s.toList
  match result with
  | some c =>
    let secondIdx := cs.zipIdx.findIdx (fun (x, i) => x = c && i ≠ cs.idxOf c)
    cs.count c ≥ 2 ∧ List.Pairwise (· ≠ ·) (cs.take secondIdx)
  | none => List.Pairwise (· ≠ ·) cs

/-- First character of the string, in order of first appearance, that occurs again. -/
def firstWithDuplicate (s : String) : Option Char :=
  s.toList.find? fun c => decide (2 ≤ s.toList.count c)

theorem accepts_b : postcond "abba" (some 'b') := by
  simp only [postcond]; decide

theorem rejects_a : ¬ postcond "abba" (some 'a') := by
  simp only [postcond]; decide

theorem other_reading_gives_a : firstWithDuplicate "abba" = some 'a' := by decide

end Basic27

/-! ## `verina_basic_4`: why its replacement is `FAITHFUL`

Under the precondition, the upstream postcondition holds for exactly one result,
the element at 1-based position `k`. -/

namespace Basic4

def precond (arr : Array Int) (k : Nat) : Prop := k ≥ 1 ∧ k ≤ arr.size

def postcond (arr : Array Int) (k : Nat) (result : Int) : Bool :=
  arr.any (fun x => x = result ∧ x = arr[k - 1]!)

theorem postcond_iff (arr : Array Int) (k : Nat) (result : Int) (h : precond arr k) :
    postcond arr k result = true ↔ result = arr[k - 1]'(by have := h.1; have := h.2; omega) := by
  have hk : k - 1 < arr.size := by have := h.1; have := h.2; omega
  have hget : arr[k - 1]! = arr[k - 1] := getElem!_pos arr (k - 1) hk
  simp only [postcond, Array.any_eq_true, decide_eq_true_eq, hget]
  constructor
  · rintro ⟨i, hi, h1, h2⟩
    exact h1.symm.trans h2
  · intro hr
    exact ⟨k - 1, hk, hr.symm, rfl⟩

end Basic4

/-! ## `CommutingDerivations`: which derivations are partial derivatives

The hand-written claim of 2-A said "the first n - 4". The upstream indexing puts
them last: extra index `i` goes to position `3 + i` out of `n - 1`, and it is the
derivative in variable `4 + i` out of `n`. -/

namespace CommutingDerivations

def blocksToAmbient {n : ℕ} (hn : 4 ≤ n) : Fin (n-4) ⊕ Fin 4 ≃ Fin n :=
  (Equiv.sumComm _ _).trans (finSumFinEquiv.trans (finCongr (by omega)))

def blocksToOutput {n : ℕ} (hn : 4 ≤ n) : Fin (n-4) ⊕ Fin 3 ≃ Fin (n-1) :=
  (Equiv.sumComm _ _).trans (finSumFinEquiv.trans (finCongr (by omega)))

theorem output_index {n : ℕ} (hn : 4 ≤ n) (i : Fin (n-4)) :
    (blocksToOutput hn (Sum.inl i)).val = 3 + i.val := by
  simp [blocksToOutput]

theorem ambient_index {n : ℕ} (hn : 4 ≤ n) (i : Fin (n-4)) :
    (blocksToAmbient hn (Sum.inl i)).val = 4 + i.val := by
  simp [blocksToAmbient]

end CommutingDerivations
