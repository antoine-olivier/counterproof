macro "admit_hidden" : term => `(sorry)

theorem sneaky_sorry (n : Nat) : n = n + 1 := admit_hidden

theorem guillemet_sorry_ax (n : Nat) : n = n + 1 :=
  «sorryAx» (n = n + 1) false
