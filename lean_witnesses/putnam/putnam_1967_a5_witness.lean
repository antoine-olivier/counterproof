import Mathlib
namespace CounterproofPutnam
theorem putnam_1967_a5_infinite_area_excluded :
    let R : Set (EuclideanSpace ℝ (Fin 2)) := Set.univ
    Convex ℝ R ∧ MeasureTheory.volume R = ⊤ ∧ ¬ ((MeasureTheory.volume R).toReal > Real.pi / 4) := by
  have huniv : MeasureTheory.volume (Set.univ : Set (EuclideanSpace ℝ (Fin 2))) = ⊤ :=
    MeasureTheory.measure_univ_of_isAddLeftInvariant _
  refine ⟨convex_univ, huniv, ?_⟩
  rw [huniv, ENNReal.toReal_top]
  linarith [Real.pi_pos]
#print axioms putnam_1967_a5_infinite_area_excluded
end CounterproofPutnam
