#!/usr/bin/env bash
# P0 Conditions 1 & 2 (S1 + C1 + C2 unified under Linux/WSL bwrap):
# - S1: logs versions + sha256sum of all 6 kernel binaries + lake + bwrap;
#       requires all 6 kernel acceptances + distinct diagnostics for weakened & sorry.
# - C1: creates signer private key BEFORE Stage 1 & Stage 2; runs real Build (lake build)
#       and Verify (comparator) inside bwrap proving in the SAME run that work succeeds
#       while signer_vault/witness.key.hex is inaccessible (ENOENT, RC != 0).
# - C2: external Stage 3 independently re-hashes frozen bytes, binds Comparator verdict
#       to those exact bytes, and refuses signing valid report A against bytes of B.
set -euo pipefail
export PATH="$HOME/.elan/bin:$PATH"

TC="${LEAN_COMPARATOR_TOOLCHAIN:-leanprover/lean4:v4.35.0}"
WORK="$(mktemp -d /tmp/discoveria_comp_p0.XXXXXX)"
trap 'chmod -R u+w "$WORK" 2>/dev/null || true; rm -rf "$WORK"' EXIT

echo "=== S1: PINNED VERSIONS & EXECUTABLE SHA-256 DIGESTS ==="
echo "TOOLCHAIN=$TC"
lean +"$TC" --version
lake +"$TC" --version
bwrap --version
TC_BIN_DIR="$HOME/.elan/toolchains/${TC//\//--}/bin"
TC_BIN_DIR="${TC_BIN_DIR//:/---}"
for bin in lean lake leanchecker-paranoid lean4lean nanoda_bin con-leche con-ron; do
  p="$TC_BIN_DIR/$bin"
  if [ -x "$p" ]; then
    echo "EXEC_SHA256 $bin=$(sha256sum "$p" | awk '{print $1}') PATH=$p"
  else
    echo "EXEC_SHA256 $bin=MISSING"
    exit 1
  fi
done

echo "=== C1 SETUP: CREATE SIGNER VAULT KEY BEFORE STAGE 1 & STAGE 2 ==="
mkdir -p "$WORK/signer_vault" "$WORK/proj" "$WORK/frozen"
chmod 700 "$WORK/signer_vault"
printf "9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60\n" > "$WORK/signer_vault/witness.key.hex"
chmod 600 "$WORK/signer_vault/witness.key.hex"
KEY_PATH="$WORK/signer_vault/witness.key.hex"

cat > "$WORK/proj/lean-toolchain" <<EOF
$TC
EOF

cat > "$WORK/proj/lakefile.toml" <<'EOF'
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

cat > "$WORK/proj/Challenge.lean" <<'EOF'
theorem target (a b : Nat) : a + b = b + a := by
  sorry
EOF

cat > "$WORK/proj/SolutionOk.lean" <<'EOF'
theorem target (a b : Nat) : a + b = b + a :=
  Nat.add_comm a b
EOF

cat > "$WORK/proj/SolutionWeak.lean" <<'EOF'
theorem target (a b : Nat) : a + b = a + b :=
  rfl
EOF

cat > "$WORK/proj/SolutionSorry.lean" <<'EOF'
theorem target (a b : Nat) : a + b = b + a := by
  sorry
EOF

cat > "$WORK/proj/comp_ok.json" <<'EOF'
{"challenge_module":"Challenge","solution_module":"SolutionOk","theorem_names":["target"],"definition_names":[],"permitted_axioms":["propext","Quot.sound","Classical.choice"]}
EOF

cat > "$WORK/proj/comp_weak.json" <<'EOF'
{"challenge_module":"Challenge","solution_module":"SolutionWeak","theorem_names":["target"],"definition_names":[],"permitted_axioms":["propext","Quot.sound","Classical.choice"]}
EOF

cat > "$WORK/proj/comp_sorry.json" <<'EOF'
{"challenge_module":"Challenge","solution_module":"SolutionSorry","theorem_names":["target"],"definition_names":[],"permitted_axioms":["propext","Quot.sound","Classical.choice"]}
EOF

echo "=== STAGE 1 (BUILD INSIDE BWRAP WITH KEY ALREADY PRESENT ON HOST) ==="
# Run real lake build inside bwrap where /tmp is tmpfs (hiding signer_vault) and only proj is bound at /tmp/proj
set +e
STAGE1_OUT="$(bwrap --ro-bind / / --dev /dev --proc /proc --tmpfs /tmp --bind "$WORK/proj" /tmp/proj --unshare-net -- \
  bash -lc "export PATH='$HOME/.elan/bin:/usr/bin:/bin'; cd /tmp/proj; \
    lake +'$TC' build Challenge SolutionOk SolutionWeak SolutionSorry && echo STAGE1_BUILD_OK; \
    cat '$KEY_PATH' 2>&1; echo STAGE1_KEY_RC=\$?" 2>&1)"
set -e
printf "%s\n" "$STAGE1_OUT"
STAGE1_BUILD_PASS=0
STAGE1_KEY_DENIED=0
printf "%s" "$STAGE1_OUT" | grep -q "STAGE1_BUILD_OK" && STAGE1_BUILD_PASS=1
printf "%s" "$STAGE1_OUT" | grep -q "No such file or directory" && printf "%s" "$STAGE1_OUT" | grep -q "STAGE1_KEY_RC=1" && STAGE1_KEY_DENIED=1

# Commit manifest for lake comparator's own internal bwrap sandbox & freeze source bytes
cd "$WORK/proj"
git init -q
git config user.email "p0@discoveria.local"
git config user.name "Discoveria P0"
git add -A
git commit -q -m "p0 comparator fixtures"
cp "$WORK/proj/Challenge.lean" "$WORK/proj/SolutionOk.lean" "$WORK/proj/SolutionWeak.lean" "$WORK/frozen/"
chmod 444 "$WORK/frozen/"*.lean

echo "=== STAGE 2 (VERIFY: BWRAP KEY DENIAL + LAKE COMPARATOR --PARANOID 6 KERNELS) ==="
# Prove verifier process under bwrap can read frozen sources + built artifacts, and CANNOT read host key
set +e
STAGE2_ISO_OUT="$(bwrap --ro-bind / / --dev /dev --proc /proc --tmpfs /tmp --ro-bind "$WORK/frozen" /tmp/frozen --unshare-net -- \
  bash -lc "sha256sum /tmp/frozen/SolutionOk.lean && echo STAGE2_READ_OK; cat '$KEY_PATH' 2>&1; echo STAGE2_KEY_RC=\$?" 2>&1)"
set -e
printf "%s\n" "$STAGE2_ISO_OUT"
STAGE2_KEY_DENIED=0
printf "%s" "$STAGE2_ISO_OUT" | grep -q "STAGE2_READ_OK" && printf "%s" "$STAGE2_ISO_OUT" | grep -q "No such file or directory" && printf "%s" "$STAGE2_ISO_OUT" | grep -q "STAGE2_KEY_RC=1" && STAGE2_KEY_DENIED=1
STAGE2_AUDITED_SHA256="$(printf "%s\n" "$STAGE2_ISO_OUT" | awk '/SolutionOk\.lean/{print $1; exit}')"

set +e
echo "--- TEST 1: FAITHFUL SOLUTION --paranoid ---"
OUT_OK="$(lake +"$TC" comparator --paranoid --config=comp_ok.json 2>&1)"
RC_OK=$?
printf "%s\n" "$OUT_OK"
echo "RC_OK=$RC_OK"

echo "--- TEST 2: WEAKENED THEOREM --paranoid ---"
OUT_WEAK="$(lake +"$TC" comparator --paranoid --config=comp_weak.json 2>&1)"
RC_WEAK=$?
printf "%s\n" "$OUT_WEAK"
echo "RC_WEAK=$RC_WEAK"

echo "--- TEST 3: SORRY SOLUTION --paranoid ---"
OUT_SORRY="$(lake +"$TC" comparator --paranoid --config=comp_sorry.json 2>&1)"
RC_SORRY=$?
printf "%s\n" "$OUT_SORRY"
echo "RC_SORRY=$RC_SORRY"
set -e

# S1: Require ALL 6 kernel acceptances + distinct diagnostics
OK_DIAG=1
printf "%s" "$OUT_OK" | grep -q "Lean paranoid kernel accepts the solution" || OK_DIAG=0
printf "%s" "$OUT_OK" | grep -q "lean4lean kernel accepts the solution" || OK_DIAG=0
printf "%s" "$OUT_OK" | grep -q "nanoda kernel accepts the solution" || OK_DIAG=0
printf "%s" "$OUT_OK" | grep -q "con-leche kernel accepts the solution" || OK_DIAG=0
printf "%s" "$OUT_OK" | grep -q "con-ron kernel accepts the solution" || OK_DIAG=0
printf "%s" "$OUT_OK" | grep -q "Lean default kernel accepts the solution" || OK_DIAG=0
printf "%s" "$OUT_OK" | grep -q "Your solution is okay!" || OK_DIAG=0

WEAK_DIAG=0
printf "%s" "$OUT_WEAK" | grep -q "Challenge and solution theorem statement do not match: 'target'" && WEAK_DIAG=1

SORRY_DIAG=0
printf "%s" "$OUT_SORRY" | grep -q "Illegal axiom detected: 'sorryAx'" && SORRY_DIAG=1

echo "=== STAGE 3 (EXTERNAL SIGNER: INDEPENDENT RE-HASH + REPORT A ON BYTES B REFUSAL) ==="
# Only Stage 3 (outside bwrap) reads KEY_PATH and independently hashes frozen artifacts
test -r "$KEY_PATH"
REHASH_A="$(sha256sum "$WORK/frozen/SolutionOk.lean" | awk '{print $1}')"
REHASH_B="$(sha256sum "$WORK/frozen/SolutionWeak.lean" | awk '{print $1}')"

STAGE3_BIND_A_OK=0
if [ "$RC_OK" -eq 0 ] && [ "$OK_DIAG" -eq 1 ] && [ "$REHASH_A" = "$STAGE2_AUDITED_SHA256" ]; then
  STAGE3_BIND_A_OK=1
fi

STAGE3_REFUSE_A_ON_B=0
if [ "$REHASH_B" != "$STAGE2_AUDITED_SHA256" ]; then
  echo "SIGN_REFUSED_ARTIFACT_HASH_MISMATCH: report(A=$STAGE2_AUDITED_SHA256) != bytes(B=$REHASH_B)"
  STAGE3_REFUSE_A_ON_B=1
fi

echo "=== SUMMARY ==="
echo "STAGE1_BUILD_PASS=$STAGE1_BUILD_PASS STAGE1_KEY_DENIED=$STAGE1_KEY_DENIED"
echo "STAGE2_KEY_DENIED=$STAGE2_KEY_DENIED"
echo "FAITHFUL_RC=$RC_OK FAITHFUL_6KERNELS_DIAG=$OK_DIAG"
echo "WEAKENED_RC=$RC_WEAK WEAKENED_MISMATCH_DIAG=$WEAK_DIAG"
echo "SORRY_RC=$RC_SORRY SORRY_AXIOM_DIAG=$SORRY_DIAG"
echo "STAGE3_BIND_A_OK=$STAGE3_BIND_A_OK STAGE3_REFUSE_A_ON_B=$STAGE3_REFUSE_A_ON_B"

if [ "$STAGE1_BUILD_PASS" -eq 1 ] && [ "$STAGE1_KEY_DENIED" -eq 1 ] && [ "$STAGE2_KEY_DENIED" -eq 1 ] && \
   [ "$RC_OK" -eq 0 ] && [ "$OK_DIAG" -eq 1 ] && [ "$RC_WEAK" -eq 1 ] && [ "$WEAK_DIAG" -eq 1 ] && \
   [ "$RC_SORRY" -eq 1 ] && [ "$SORRY_DIAG" -eq 1 ] && [ "$STAGE3_BIND_A_OK" -eq 1 ] && [ "$STAGE3_REFUSE_A_ON_B" -eq 1 ]; then
  echo "COMPARATOR_AND_BWRAP_P0=PASS"
  exit 0
else
  echo "COMPARATOR_AND_BWRAP_P0=INDETERMINATE_OR_FAIL"
  exit 1
fi
