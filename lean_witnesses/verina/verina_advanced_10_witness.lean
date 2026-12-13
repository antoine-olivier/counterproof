-- Standalone pure-kernel witness for verina_advanced_10 (findExponents)
-- Repo: sunblaze-ucb/verina @ 66b3ce5014edafb20cb26b87c681e7f31847249f
-- Requires Mathlib (same import as task.lean: run with `lake env lean` in Mathlib workspace).
-- Class A: Duplicate prime entries & wrong split exponents (missing List.Nodup on output primes).
-- description.txt:2-4,13: "it determines the exponent e for each prime p." /
--   "Return a list of pair/Cartesian product of two natural numbers (p, e), where p is the prime and e is the exponent of p in the factorization."
-- On n = 4, primes = [2] (expected [(2, 2)]), BOTH [(2, 1), (2, 1)] (neither pair has the true exponent 2!)
-- and [(2, 0), (2, 2)] (contradictory exponents 0 and 2 for prime 2) satisfy findExponents_postcond.

import Mathlib.Data.Nat.Prime.Defs

def removePrimeFactor (n : Nat) (p : Nat) : Nat :=
  if h : p > 1 ∧ n > 0 then
    if n % p = 0 then
      have : n / p < n := Nat.div_lt_self h.2 h.1
      removePrimeFactor (n / p) p
    else n
  else n
termination_by n

def removeAllPrimeFactors (n : Nat) (primes : List Nat) : Nat :=
  primes.foldl removePrimeFactor n

@[reducible]
def findExponents_precond (n : Nat) (primes : List Nat) : Prop :=
  n > 0 ∧
  primes.length > 0 ∧
  primes.all (fun p => Nat.Prime p) ∧
  List.Nodup primes ∧
  removeAllPrimeFactors n primes = 1

@[reducible]
def findExponents_postcond (n : Nat) (primes : List Nat) (result : List (Nat × Nat)) (_h_precond : findExponents_precond n primes) : Prop :=
  (n = result.foldl (fun acc (p, e) => acc * p ^ e) 1) ∧
  result.all (fun (p, _) => p ∈ primes) ∧
  primes.all (fun p => result.any (fun pair => pair.1 = p))

theorem verina_advanced_10_precond_holds : findExponents_precond 4 [2] := by
  refine ⟨by decide, by decide, by simp [Nat.prime_two], by decide, ?_⟩
  unfold removeAllPrimeFactors
  simp only [List.foldl]
  rw [removePrimeFactor]; simp
  rw [removePrimeFactor]; simp
  rw [removePrimeFactor]; simp

theorem verina_advanced_10_dup_prime_bug :
    findExponents_postcond 4 [2] [(2, 1), (2, 1)] verina_advanced_10_precond_holds ∧
    findExponents_postcond 4 [2] [(2, 0), (2, 2)] verina_advanced_10_precond_holds ∧
    ¬ List.Nodup (([(2, 1), (2, 1)] : List (Nat × Nat)).map Prod.fst) ∧
    ([(2, 1), (2, 1)] : List (Nat × Nat)) ≠ [(2, 2)] := by
  decide

#print axioms verina_advanced_10_dup_prime_bug
