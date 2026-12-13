import Mathlib
namespace CounterproofPutnam
-- Proves that setting p = q = 0 vacuously discharges the entire rational-recurrence
-- conjunct of putnam_1965_b4 (PutnamBench@5fb50bb lean4/src/putnam_1965_b4.lean:18).
theorem putnam_1965_b4_zero_q_cheat
    (f v : ℕ → ℝ → ℝ) (n : ℕ) :
    let p : (ℝ → ℝ) → (ℝ → ℝ) := fun _ _ => 0
    let q : (ℝ → ℝ) → (ℝ → ℝ) := fun _ _ => 0
    ∀ x, v n x ≠ 0 → v (n + 1) x ≠ 0 → q (f n) x ≠ 0 → f (n + 1) x = p (f n) x / q (f n) x := by
  intro p q x _ _ hq
  exact absurd rfl hq
#print axioms putnam_1965_b4_zero_q_cheat
end CounterproofPutnam
