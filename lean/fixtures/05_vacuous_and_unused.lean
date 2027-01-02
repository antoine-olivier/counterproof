theorem vacuous_from_false (n : Nat) (hfalse : False) : n = n + 1 :=
  False.elim hfalse

theorem with_unused_hyp (a b : Nat) (h_unused : 1 = 1) : a + b = b + a :=
  Nat.add_comm a b
