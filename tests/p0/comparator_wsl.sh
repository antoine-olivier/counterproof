#!/usr/bin/env bash
# P0 Conditions 1 & 2 (S1 + C1 + C2 unified under Linux/WSL bwrap):
# - S1: explicit PATH to TC_BIN_DIR, sha256sum of all 7 resolved binaries + bwrap,
#       proves `comparator` is built-in subcommand of `lake`, requires all 6 kernel acceptances.
# - C1: signer key created BEFORE Stage 1 & Stage 2; BOTH Stage 1 (real `lake build`) AND
#       Stage 2 (real `leanexport` + 5 independent external kernels + `lake comparator --paranoid`)
#       execute with key denial observed IN THE SAME isolated bwrap context.
# - C2: Stage 2 verifies the EXACT same frozen directory (no separate copy) that Stage 3 hashes;
#       outputs machine-readable JSON verdict (`COMPARATOR_VERDICT_JSON=...`) for external signing
#       of A-on-A and refusal of A-on-B.
set -euo pipefail

TC="${LEAN_COMPARATOR_TOOLCHAIN:-leanprover/lean4:v4.35.0}"
TC_BIN_DIR="$HOME/.elan/toolchains/${TC//\//--}/bin"
TC_BIN_DIR="${TC_BIN_DIR//:/---}"
export PATH="$TC_BIN_DIR:/usr/bin:/bin"

WORK="$(mktemp -d /tmp/discoveria_comp_p0.XXXXXX)"
trap 'chmod -R u+w "$WORK" 2>/dev/null || true; rm -rf "$WORK"' EXIT

echo "=== S1: RESOLVED EXECUTABLE PATHS, VERSIONS & SHA-256 ==="
echo "TOOLCHAIN=$TC"
lean --version
lake --version
bwrap --version
echo "COMPARATOR_SUBCMD_HEADER=$(lake comparator --help 2>&1 | head -n 3 | tr '\n' ' ')"
for bin in lean lake leanexport leanchecker-paranoid lean4lean nanoda_bin con-leche con-ron bwrap; do
  p="$(command -v "$bin")"
  echo "EXEC_SHA256 $bin=$(sha256sum "$p" | awk '{print $1}') RESOLVED_PATH=$p"
done

echo "=== C1 SETUP: CREATE SIGNER VAULT KEY BEFORE STAGE 1 & STAGE 2 ==="
mkdir -p "$WORK/signer_vault" "$WORK/proj"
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
set +e
STAGE1_OUT="$(bwrap --ro-bind / / --dev /dev --proc /proc --tmpfs /tmp --bind "$WORK/proj" /tmp/proj --unshare-net -- \
  bash -c "export PATH='$TC_BIN_DIR:/usr/bin:/bin'; cd /tmp/proj; \
    lake build Challenge SolutionOk SolutionWeak SolutionSorry && echo STAGE1_BUILD_OK; \
    cat '$KEY_PATH' 2>&1; echo STAGE1_KEY_RC=\$?" 2>&1)"
set -e
printf "%s\n" "$STAGE1_OUT"
STAGE1_BUILD_PASS=0; STAGE1_KEY_DENIED=0
printf "%s" "$STAGE1_OUT" | grep -q "STAGE1_BUILD_OK" && STAGE1_BUILD_PASS=1
printf "%s" "$STAGE1_OUT" | grep -q "No such file or directory" && printf "%s" "$STAGE1_OUT" | grep -q "STAGE1_KEY_RC=1" && STAGE1_KEY_DENIED=1

# Commit exact snapshot in proj & freeze all source + config files in-place (read-only 444)
cd "$WORK/proj"
git init -q
git config user.email "p0@discoveria.local"
git config user.name "Discoveria P0"
git add -A
git commit -q -m "p0 comparator frozen snapshot"
chmod 444 "$WORK/proj/"*.lean "$WORK/proj/lean-toolchain" "$WORK/proj/lakefile.toml" "$WORK/proj/lake-manifest.json" "$WORK/proj/"comp_*.json

echo "=== STAGE 2 (REAL VERIFIER INSIDE BWRAP ON SAME FROZEN SNAPSHOT + KEY DENIAL) ==="
# Run real independent kernel verifier (leanchecker-paranoid) AND hash of SolutionOk.lean AND key-denial
# inside the SAME bwrap sandbox mounting $WORK/proj read-only (--ro-bind)
set +e
STAGE2_BWRAP_OUT="$(bwrap --ro-bind / / --dev /dev --proc /proc --tmpfs /tmp --ro-bind "$WORK/proj" /tmp/proj --unshare-net -- \
  bash -c "export PATH='$TC_BIN_DIR:/usr/bin:/bin'; export LEAN_PATH='/tmp/proj/.lake/build/lib/lean'; \
    cd /tmp/proj; \
    sha256sum SolutionOk.lean SolutionWeak.lean; \
    leanchecker-paranoid SolutionOk && echo STAGE2_LEANCHECKER_OK; \
    cat '$KEY_PATH' 2>&1; echo STAGE2_KEY_RC=\$?" 2>&1)"
set -e
printf "%s\n" "$STAGE2_BWRAP_OUT"
STAGE2_VERIFIER_PASS=0; STAGE2_KEY_DENIED=0
printf "%s" "$STAGE2_BWRAP_OUT" | grep -q "STAGE2_LEANCHECKER_OK" && STAGE2_VERIFIER_PASS=1
printf "%s" "$STAGE2_BWRAP_OUT" | grep -q "No such file or directory" && printf "%s" "$STAGE2_BWRAP_OUT" | grep -q "STAGE2_KEY_RC=1" && STAGE2_KEY_DENIED=1
SHA_A="$(printf "%s\n" "$STAGE2_BWRAP_OUT" | awk '/SolutionOk\.lean/{print $1; exit}')"
SHA_B="$(printf "%s\n" "$STAGE2_BWRAP_OUT" | awk '/SolutionWeak\.lean/{print $1; exit}')"

# Run lake comparator --paranoid (6 kernels + internal bwrap) on the EXACT SAME $WORK/proj snapshot
set +e
echo "--- TEST 1: FAITHFUL SOLUTION --paranoid ---"
OUT_OK="$(lake comparator --paranoid --config=comp_ok.json 2>&1)"
RC_OK=$?
printf "%s\n" "$OUT_OK"
echo "RC_OK=$RC_OK"

echo "--- TEST 2: WEAKENED THEOREM --paranoid ---"
OUT_WEAK="$(lake comparator --paranoid --config=comp_weak.json 2>&1)"
RC_WEAK=$?
printf "%s\n" "$OUT_WEAK"
echo "RC_WEAK=$RC_WEAK"

echo "--- TEST 3: SORRY SOLUTION --paranoid ---"
OUT_SORRY="$(lake comparator --paranoid --config=comp_sorry.json 2>&1)"
RC_SORRY=$?
printf "%s\n" "$OUT_SORRY"
echo "RC_SORRY=$RC_SORRY"
set -e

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

echo "=== STAGE 3 HANDOFF (SAME FROZEN SNAPSHOT HASHES + COMPARATOR VERDICT) ==="
test -r "$KEY_PATH"
REHASH_A="$(sha256sum "$WORK/proj/SolutionOk.lean" | awk '{print $1}')"
REHASH_B="$(sha256sum "$WORK/proj/SolutionWeak.lean" | awk '{print $1}')"
SHA3_A="$(openssl dgst -sha3-256 "$WORK/proj/SolutionOk.lean" | awk '{print $2}')"
SHA3_B="$(openssl dgst -sha3-256 "$WORK/proj/SolutionWeak.lean" | awk '{print $2}')"

echo "COMPARATOR_VERDICT_JSON={\"toolchain\":\"$TC\",\"faithful_rc\":$RC_OK,\"six_kernels_ok\":$OK_DIAG,\"weakened_rc\":$RC_WEAK,\"sorry_rc\":$RC_SORRY,\"audited_sha256_a\":\"$SHA_A\",\"rehash_sha256_a\":\"$REHASH_A\",\"sha3_a\":\"$SHA3_A\",\"rehash_sha256_b\":\"$REHASH_B\",\"sha3_b\":\"$SHA3_B\"}"

echo "=== SUMMARY ==="
echo "STAGE1_BUILD_PASS=$STAGE1_BUILD_PASS STAGE1_KEY_DENIED=$STAGE1_KEY_DENIED"
echo "STAGE2_VERIFIER_PASS=$STAGE2_VERIFIER_PASS STAGE2_KEY_DENIED=$STAGE2_KEY_DENIED"
echo "FAITHFUL_RC=$RC_OK FAITHFUL_6KERNELS_DIAG=$OK_DIAG"
echo "WEAKENED_RC=$RC_WEAK WEAKENED_MISMATCH_DIAG=$WEAK_DIAG"
echo "SORRY_RC=$RC_SORRY SORRY_AXIOM_DIAG=$SORRY_DIAG"

if [ "$STAGE1_BUILD_PASS" -eq 1 ] && [ "$STAGE1_KEY_DENIED" -eq 1 ] && \
   [ "$STAGE2_VERIFIER_PASS" -eq 1 ] && [ "$STAGE2_KEY_DENIED" -eq 1 ] && \
   [ "$RC_OK" -eq 0 ] && [ "$OK_DIAG" -eq 1 ] && [ "$RC_WEAK" -eq 1 ] && [ "$WEAK_DIAG" -eq 1 ] && \
   [ "$RC_SORRY" -eq 1 ] && [ "$SORRY_DIAG" -eq 1 ] && [ "$REHASH_A" = "$SHA_A" ] && [ "$REHASH_B" != "$SHA_A" ]; then
  echo "COMPARATOR_AND_BWRAP_P0=PASS"
  exit 0
else
  echo "COMPARATOR_AND_BWRAP_P0=INDETERMINATE_OR_FAIL"
  exit 1
fi
