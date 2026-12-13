import Mathlib
namespace CounterproofPutnam
-- Proves that condition (iii) in putnam_2012_a3 (PutnamBench@5fb50bb lean4/src/putnam_2012_a3.lean:26),
-- `(exists y : R, leftLim (fun x => f x / sqrt (1 - x)) 1 = y)`, is a tautology holding for ANY f : R -> R,
-- including f(x) = 1 where f(x)/sqrt(1-x) -> +infty as x -> 1^-!
theorem putnam_2012_a3_leftlim_tautology (f : ℝ → ℝ) :
    ∃ y : ℝ, Function.leftLim (fun x : ℝ => f x / Real.sqrt (1 - x)) 1 = y :=
  ⟨_, rfl⟩
#print axioms putnam_2012_a3_leftlim_tautology
end CounterproofPutnam
