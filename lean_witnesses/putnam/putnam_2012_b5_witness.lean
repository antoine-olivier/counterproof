import Mathlib
namespace CounterproofPutnam
theorem putnam_2012_b5_unattained_sup :
    let S : Set ℝ := {y | ∃ t : ℝ, -(1 / (1 + t ^ 2)) = y}
    sSup S = 0 ∧ ¬ IsGreatest S 0 := by
  intro S
  have hne : S.Nonempty := ⟨-1, 0, by norm_num⟩
  have hbdd : BddAbove S := ⟨0, by
    rintro y ⟨t, rfl⟩
    have hpos : (0 : ℝ) < 1 + t ^ 2 := by positivity
    linarith [div_pos one_pos hpos]⟩
  constructor
  · apply le_antisymm
    · apply csSup_le hne
      rintro y ⟨t, rfl⟩
      have hpos : (0 : ℝ) < 1 + t ^ 2 := by positivity
      linarith [div_pos one_pos hpos]
    · by_contra hlt
      have hneg : 0 < -sSup S := by linarith
      set t : ℝ := Real.sqrt (1 / (-sSup S)) + 1
      have h1 : 0 < 1 + t ^ 2 := by positivity
      have hsq : (Real.sqrt (1 / (-sSup S))) ^ 2 = 1 / (-sSup S) := Real.sq_sqrt (by positivity)
      have h2 : 1 / (-sSup S) < 1 + t ^ 2 := by
        dsimp [t]
        nlinarith [Real.sqrt_nonneg (1 / (-sSup S))]
      have h3 : 1 / (1 + t ^ 2) < -sSup S := by
        rw [div_lt_iff₀ h1]
        have hmul := mul_lt_mul_of_pos_right h2 hneg
        have hcan : 1 / (-sSup S) * (-sSup S) = 1 := one_div_mul_cancel (ne_of_gt hneg)
        linarith
      have hle : -(1 / (1 + t ^ 2)) ≤ sSup S := le_csSup hbdd ⟨t, rfl⟩
      linarith
  · rintro ⟨⟨t, ht⟩, _⟩
    have hpos : (0 : ℝ) < 1 + t ^ 2 := by positivity
    have hgt : (0 : ℝ) < 1 / (1 + t ^ 2) := div_pos one_pos hpos
    linarith
#print axioms putnam_2012_b5_unattained_sup
end CounterproofPutnam
