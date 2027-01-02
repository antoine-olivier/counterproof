#!/usr/bin/env bash
# P0 Condition 1: lake comparator --paranoid under Linux/WSL with bwrap sandbox
# Verifies: faithful solution accepted (RC=0) across 6 kernels, weakened theorem rejected (RC=1), sorry rejected (RC=1).
set -euo pipefail
export PATH="$HOME/.elan/bin:$PATH"

TC="${LEAN_COMPARATOR_TOOLCHAIN:-leanprover/lean4:v4.35.0}"
WORK="$(mktemp -d /tmp/discoveria_comp_p0.XXXXXX)"
trap 'rm -rf "$WORK"' EXIT

cd "$WORK"
git init -q
git config user.email "p0@discoveria.local"
git config user.name "Discoveria P0"

cat > lean-toolchain <<EOF
$TC
EOF

cat > lakefile.toml <<'EOF'
name = "comp_p0"
version = "0.1.0"

[[lean_lib]]
name = "Challenge"

[[lean_lib]]
name = "SolutionOk"

[[lean_lib]]
name = "SolutionWeak"

[[lean_lib]]
name = "SolutionSorry"
EOF

cat > Challenge.lean <<'EOF'
theorem target (a b : Nat) : a + b = b + a := by
  sorry
EOF

cat > SolutionOk.lean <<'EOF'
theorem target (a b : Nat) : a + b = b + a :=
  Nat.add_comm a b
EOF

cat > SolutionWeak.lean <<'EOF'
theorem target (a b : Nat) : a + b = a + b :=
  rfl
EOF

cat > SolutionSorry.lean <<'EOF'
theorem target (a b : Nat) : a + b = b + a := by
  sorry
EOF

cat > comp_ok.json <<'EOF'
{"challenge_module":"Challenge","solution_module":"SolutionOk","theorem_names":["target"],"definition_names":[],"permitted_axioms":["propext","Quot.sound","Classical.choice"]}
EOF

cat > comp_weak.json <<'EOF'
{"challenge_module":"Challenge","solution_module":"SolutionWeak","theorem_names":["target"],"definition_names":[],"permitted_axioms":["propext","Quot.sound","Classical.choice"]}
EOF

cat > comp_sorry.json <<'EOF'
{"challenge_module":"Challenge","solution_module":"SolutionSorry","theorem_names":["target"],"definition_names":[],"permitted_axioms":["propext","Quot.sound","Classical.choice"]}
EOF

lake +"$TC" build Challenge SolutionOk SolutionWeak SolutionSorry
git add -A
git commit -q -m "p0 comparator fixtures"

set +e
lake +"$TC" comparator --paranoid --config=comp_ok.json
RC_OK=$?
lake +"$TC" comparator --paranoid --config=comp_weak.json
RC_WEAK=$?
lake +"$TC" comparator --paranoid --config=comp_sorry.json
RC_SORRY=$?
set -e

echo "TOOLCHAIN=$TC FAITHFUL_RC=$RC_OK WEAKENED_RC=$RC_WEAK SORRY_RC=$RC_SORRY"
[ "$RC_OK" -eq 0 ] && [ "$RC_WEAK" -eq 1 ] && [ "$RC_SORRY" -eq 1 ]
