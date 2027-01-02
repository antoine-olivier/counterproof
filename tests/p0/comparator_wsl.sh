#!/usr/bin/env bash
# P0 Conditions 1 & 2 (S1 + C1):
# - Condition 1: lake comparator --paranoid under Linux/WSL with bwrap sandbox,
#   pinned versions logged, strict textual diagnostics for accepted/weakened/sorry.
# - Condition 2 (C1): OS-level bwrap namespace isolation proving Build and Verify
#   processes CANNOT read the external Signer's private key directory (ENOENT/EACCES).
set -euo pipefail
export PATH="$HOME/.elan/bin:$PATH"

TC="${LEAN_COMPARATOR_TOOLCHAIN:-leanprover/lean4:v4.35.0}"
WORK="$(mktemp -d /tmp/discoveria_comp_p0.XXXXXX)"
trap 'rm -rf "$WORK"' EXIT

echo "=== VERSIONS ==="
echo "TOOLCHAIN=$TC"
lean +"$TC" --version
lake +"$TC" --version
bwrap --version
for bin in leanchecker-paranoid lean4lean nanoda_bin con-leche con-ron; do
  p="$(command -v "$bin" 2>/dev/null || find "$HOME/.elan/toolchains" -name "$bin" 2>/dev/null | head -n 1 || true)"
  echo "KERNEL_BIN $bin=${p:-MISSING}"
done

echo "=== C1: OS-LEVEL BWRAP ISOLATION (BUILD/VERIFY CANNOT READ SIGNER KEY) ==="
mkdir -p "$WORK/build_ws" "$WORK/signer_vault"
chmod 700 "$WORK/signer_vault"
printf "9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60\n" > "$WORK/signer_vault/witness.key.hex"
chmod 600 "$WORK/signer_vault/witness.key.hex"

printf "build-visible-ok\n" > "$WORK/build_ws/probe.txt"
# Mount read-only root + tmpfs over /tmp (hiding signer_vault), bind only build_ws at /tmp/work
set +e
SANDBOX_OUT="$(bwrap --ro-bind / / --tmpfs /tmp --bind "$WORK/build_ws" /tmp/work --unshare-net -- \
  bash -c "test \"\$(cat /tmp/work/probe.txt)\" = 'build-visible-ok' && echo WORK_OK; cat '$WORK/signer_vault/witness.key.hex' 2>&1")"
KEY_READ_RC=$?
set -e
echo "BWRAP_KEY_READ_RC=$KEY_READ_RC"
echo "BWRAP_SANDBOX_OUT=$SANDBOX_OUT"
if [ "$KEY_READ_RC" -eq 0 ] || ! printf "%s" "$SANDBOX_OUT" | grep -q "WORK_OK" || ! printf "%s" "$SANDBOX_OUT" | grep -q "No such file or directory"; then
  echo "FATAL: bwrap isolation check did not prove work=readable AND key=inaccessible!"
  exit 1
fi

echo "=== C1-B: COMPARTMENTALIZED COMPARATOR PROJECT ==="
PROJ="$WORK/proj"
mkdir -p "$PROJ"
cd "$PROJ"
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
echo "=== TEST 1: FAITHFUL SOLUTION --paranoid ==="
OUT_OK="$(lake +"$TC" comparator --paranoid --config=comp_ok.json 2>&1)"
RC_OK=$?
printf "%s\n" "$OUT_OK"
echo "RC_OK=$RC_OK"

echo "=== TEST 2: WEAKENED THEOREM --paranoid ==="
OUT_WEAK="$(lake +"$TC" comparator --paranoid --config=comp_weak.json 2>&1)"
RC_WEAK=$?
printf "%s\n" "$OUT_WEAK"
echo "RC_WEAK=$RC_WEAK"

echo "=== TEST 3: SORRY SOLUTION --paranoid ==="
OUT_SORRY="$(lake +"$TC" comparator --paranoid --config=comp_sorry.json 2>&1)"
RC_SORRY=$?
printf "%s\n" "$OUT_SORRY"
echo "RC_SORRY=$RC_SORRY"
set -e

# Strict diagnostic assertions (S1: never rely on exit code alone)
OK_DIAG=1
printf "%s" "$OUT_OK" | grep -q "Lean paranoid kernel accepts the solution" || OK_DIAG=0
printf "%s" "$OUT_OK" | grep -q "lean4lean kernel accepts the solution" || OK_DIAG=0
printf "%s" "$OUT_OK" | grep -q "nanoda kernel accepts the solution" || OK_DIAG=0
printf "%s" "$OUT_OK" | grep -q "con-leche kernel accepts the solution" || OK_DIAG=0
printf "%s" "$OUT_OK" | grep -q "con-ron kernel accepts the solution" || OK_DIAG=0
printf "%s" "$OUT_OK" | grep -q "Your solution is okay!" || OK_DIAG=0

WEAK_DIAG=0
printf "%s" "$OUT_WEAK" | grep -q "Challenge and solution theorem statement do not match: 'target'" && WEAK_DIAG=1

SORRY_DIAG=0
printf "%s" "$OUT_SORRY" | grep -q "Illegal axiom detected: 'sorryAx'" && SORRY_DIAG=1

echo "=== SUMMARY ==="
echo "BWRAP_ISOLATION_PASS=$((KEY_READ_RC != 0))"
echo "FAITHFUL_RC=$RC_OK FAITHFUL_6KERNELS_DIAG=$OK_DIAG"
echo "WEAKENED_RC=$RC_WEAK WEAKENED_MISMATCH_DIAG=$WEAK_DIAG"
echo "SORRY_RC=$RC_SORRY SORRY_AXIOM_DIAG=$SORRY_DIAG"

if [ "$KEY_READ_RC" -ne 0 ] && [ "$RC_OK" -eq 0 ] && [ "$OK_DIAG" -eq 1 ] && [ "$RC_WEAK" -eq 1 ] && [ "$WEAK_DIAG" -eq 1 ] && [ "$RC_SORRY" -eq 1 ] && [ "$SORRY_DIAG" -eq 1 ]; then
  echo "COMPARATOR_AND_BWRAP_P0=PASS"
  exit 0
else
  echo "COMPARATOR_AND_BWRAP_P0=INDETERMINATE_OR_FAIL"
  exit 1
fi
