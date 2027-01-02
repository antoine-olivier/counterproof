#!/usr/bin/env bash
# Counterproof V2 — 3-Phase Hermetic Sandbox Runner (Linux / WSL2)
#
# Phase 1 (Host, NO Lean execution):
#   - Stage repository copy, purge untrusted `.lake/build` artifacts, run static prefilter (`counterproof scan`).
# Phase 2 (Hermetic Elaboration via `bwrap` + OverlayFS RO):
#   - Mount read-only shared Mathlib cache (`lowerdir=/store/mathlib/<K>`) via OverlayFS (or fuse-overlayfs).
#   - Run `lake build` inside `bwrap --unshare-all --unshare-net --die-with-parent --clearenv`.
# Phase 3 (Read-Only Extraction & Multi-Kernel Replay):
#   - Bind workspace strictly read-only (`--ro-bind`) inside fresh network-isolated `bwrap`.
#   - Execute `CpExtract.lean`, `lean4export`, `nanoda_bin`, and `leanchecker`.
#
# Usage:
#   run_sandbox.sh --repo <path-or-git-url> --out <out-dir> [--mathlib-key <K>] [--sign-key <path>]

set -euo pipefail

REPO_SRC=""
OUT_DIR=""
MATHLIB_KEY="default"
SIGN_KEY=""
POLICY="strict"
MATHLIB_STORE="${COUNTERPROOF_MATHLIB_STORE:-/store/mathlib}"
CP_EXTRACT="${COUNTERPROOF_EXTRACT:-/opt/counterproof/lean/CpExtract.lean}"
ELAN_ROOT="${ELAN_HOME:-/opt/elan}"
LEAN_BIN="${COUNTERPROOF_LEAN_BIN:-$ELAN_ROOT/bin/lean}"
LAKE_BIN="${COUNTERPROOF_LAKE_BIN:-$ELAN_ROOT/bin/lake}"
LEAN4EXPORT_BIN="${COUNTERPROOF_LEAN4EXPORT_BIN:-/usr/local/bin/lean4export}"
NANODA_BIN="${COUNTERPROOF_NANODA_BIN:-/usr/local/bin/nanoda_bin}"
LEANCHECKER_BIN="${COUNTERPROOF_LEANCHECKER_BIN:-$ELAN_ROOT/bin/leanchecker}"
COUNTERPROOF_BIN="${COUNTERPROOF_BIN:-/usr/local/bin/counterproof}"
TIMEOUT_SECS="${COUNTERPROOF_TIMEOUT_SECS:-300}"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --repo) REPO_SRC="$2"; shift 2 ;;
    --out) OUT_DIR="$2"; shift 2 ;;
    --mathlib-key) MATHLIB_KEY="$2"; shift 2 ;;
    --sign-key) SIGN_KEY="$2"; shift 2 ;;
    --policy) POLICY="$2"; shift 2 ;;
    *) echo "error: unknown argument: $1" >&2; exit 2 ;;
  esac
done

if [[ -z "$REPO_SRC" || -z "$OUT_DIR" ]]; then
  echo "usage: $0 --repo <path-or-git-url> --out <out-dir> [--mathlib-key <K>] [--sign-key <path>]" >&2
  exit 2
fi

for req in bwrap "$COUNTERPROOF_BIN" "$LEAN_BIN"; do
  if ! command -v "$req" >/dev/null 2>&1 && [[ ! -x "$req" ]]; then
    echo "error: required binary not found: $req" >&2
    exit 127
  fi
done

if [[ ! -f "$CP_EXTRACT" ]]; then
  echo "error: required extractor not found: $CP_EXTRACT" >&2
  exit 127
fi

mkdir -p "$OUT_DIR"
WORK_ROOT="$(mktemp -d /tmp/counterproof-sandbox.XXXXXX)"
STAGE_DIR="$WORK_ROOT/stage"
UPPER_DIR="$WORK_ROOT/overlay_upper"
OVL_WORK_DIR="$WORK_ROOT/overlay_work"
MERGED_DIR="$WORK_ROOT/merged"
OVERLAY_MOUNTED=0

cleanup() {
  if [[ "$OVERLAY_MOUNTED" -eq 1 ]]; then
    fusermount3 -u "$MERGED_DIR" 2>/dev/null || umount "$MERGED_DIR" 2>/dev/null || true
  fi
  rm -rf "$WORK_ROOT"
}
trap cleanup EXIT

mkdir -p "$STAGE_DIR" "$UPPER_DIR" "$OVL_WORK_DIR" "$MERGED_DIR"

# ============================================================================
# PHASE 1: Fetch / Stage OUTSIDE Lean + Purge `.lake/build` + Static Prefilter
# ============================================================================
echo "[phase-1] staging target without executing Lean..." >&2
if [[ -d "$REPO_SRC" ]]; then
  cp -a "$REPO_SRC/." "$STAGE_DIR/"
else
  git clone --depth 1 --no-recurse-submodules "$REPO_SRC" "$STAGE_DIR"
fi

# Purge untrusted prebuilt `.olean`, `.ilean`, `.c`, and native shared libs.
rm -rf "$STAGE_DIR/.lake/build" "$STAGE_DIR/build"

# Run static prefilter (CP001..CP005) BEFORE any Lean or Lake execution.
"$COUNTERPROOF_BIN" scan "$STAGE_DIR" \
  --policy "$POLICY" \
  --sarif "$OUT_DIR/phase1_static.sarif.json" \
  > "$OUT_DIR/phase1_static.json" || true

# ============================================================================
# PHASE 2: Hermetic Build / Elaboration (`bwrap` + OverlayFS RO Mathlib Store)
# ============================================================================
echo "[phase-2] preparing read-only OverlayFS + bwrap hermetic build..." >&2
LOWER_MATHLIB="$MATHLIB_STORE/$MATHLIB_KEY"
if [[ -d "$LOWER_MATHLIB" ]]; then
  if command -v fuse-overlayfs >/dev/null 2>&1; then
    fuse-overlayfs -o "lowerdir=$LOWER_MATHLIB:$STAGE_DIR,upperdir=$UPPER_DIR,workdir=$OVL_WORK_DIR" "$MERGED_DIR"
    OVERLAY_MOUNTED=1
  else
    mount -t overlay overlay -o "lowerdir=$LOWER_MATHLIB:$STAGE_DIR,upperdir=$UPPER_DIR,workdir=$OVL_WORK_DIR" "$MERGED_DIR"
    OVERLAY_MOUNTED=1
  fi
else
  # No shared Mathlib store entry for this key: bind staged dir directly.
  cp -a "$STAGE_DIR/." "$MERGED_DIR/"
fi

if [[ -f "$MERGED_DIR/lakefile.toml" ]]; then
  timeout "$TIMEOUT_SECS" bwrap \
    --unshare-all \
    --unshare-net \
    --die-with-parent \
    --clearenv \
    --setenv PATH "$ELAN_ROOT/bin:/usr/local/bin:/usr/bin:/bin" \
    --setenv ELAN_HOME "$ELAN_ROOT" \
    --setenv HOME "/tmp" \
    --ro-bind /usr /usr \
    --ro-bind /lib /lib \
    --ro-bind-try /lib64 /lib64 \
    --ro-bind "$ELAN_ROOT" "$ELAN_ROOT" \
    --bind "$MERGED_DIR" /work \
    --tmpfs /tmp \
    --proc /proc \
    --dev /dev \
    --chdir /work \
    -- "$LAKE_BIN" build --no-build-deps || true
fi

# ============================================================================
# PHASE 3: Read-Only Extraction (`CpExtract.lean` + `lean4export` + Multi-Kernel)
# ============================================================================
echo "[phase-3] running read-only extraction & multi-kernel replay..." >&2
mkdir -p "$OUT_DIR/extract"

# 3a. Export `.export` artifact if lean4export is present.
EXPORT_PATH="$OUT_DIR/extract/project.export"
if [[ -x "$LEAN4EXPORT_BIN" && -d "$MERGED_DIR/.lake/build/lib/lean" ]]; then
  WORK_LEAN_PATH="/work/.lake/build/lib/lean"
  for pkg in "$MERGED_DIR"/.lake/packages/*; do
    if [[ -d "$pkg/.lake/build/lib/lean" ]]; then
      WORK_LEAN_PATH="$WORK_LEAN_PATH:/work/.lake/packages/$(basename "$pkg")/.lake/build/lib/lean"
    elif [[ -d "$pkg/build/lib/lean" ]]; then
      WORK_LEAN_PATH="$WORK_LEAN_PATH:/work/.lake/packages/$(basename "$pkg")/build/lib/lean"
    fi
  done
  EXPORT_MODS=()
  while IFS= read -r -d '' olean; do
    rel="${olean#$MERGED_DIR/.lake/build/lib/lean/}"
    mod="${rel%.olean}"
    EXPORT_MODS+=("${mod//\//.}")
  done < <(find "$MERGED_DIR/.lake/build/lib/lean" -name '*.olean' -print0 | sort -z)
  if [[ "${#EXPORT_MODS[@]}" -gt 0 ]]; then
    timeout "$TIMEOUT_SECS" bwrap \
      --unshare-all \
      --unshare-net \
      --die-with-parent \
      --clearenv \
      --setenv PATH "$ELAN_ROOT/bin:/usr/local/bin:/usr/bin:/bin" \
      --setenv ELAN_HOME "$ELAN_ROOT" \
      --setenv LEAN_PATH "$WORK_LEAN_PATH" \
      --setenv HOME "/tmp" \
      --ro-bind /usr /usr \
      --ro-bind /lib /lib \
      --ro-bind-try /lib64 /lib64 \
      --ro-bind "$ELAN_ROOT" "$ELAN_ROOT" \
      --ro-bind "$(dirname "$LEAN4EXPORT_BIN")" "$(dirname "$LEAN4EXPORT_BIN")" \
      --ro-bind "$MERGED_DIR" /work \
      --bind "$OUT_DIR/extract" /out \
      --tmpfs /tmp \
      --proc /proc \
      --dev /dev \
      --chdir /work \
      -- "$LEAN4EXPORT_BIN" "${EXPORT_MODS[@]}" > "$EXPORT_PATH" || true
  fi
fi

# 3b. Unified `counterproof audit --sandbox-bwrap` with CpExtract + nanoda_bin + leanchecker.
AUDIT_ARGS=(
  audit "$MERGED_DIR"
  --sandbox-bwrap
  --policy "$POLICY"
  --lean-bin "$LEAN_BIN"
  --cp-extract "$CP_EXTRACT"
  --sarif "$OUT_DIR/audit.sarif.json"
)

if [[ -x "$LEANCHECKER_BIN" ]]; then
  AUDIT_ARGS+=(--leanchecker-bin "$LEANCHECKER_BIN")
fi
if [[ -x "$NANODA_BIN" && -s "$EXPORT_PATH" ]]; then
  AUDIT_ARGS+=(--nanoda-bin "$NANODA_BIN" --export-file "$EXPORT_PATH")
fi
if [[ -n "$SIGN_KEY" ]]; then
  AUDIT_ARGS+=(--receipt "$OUT_DIR/receipt.dsse.json" --sign-key "$SIGN_KEY")
fi

"$COUNTERPROOF_BIN" "${AUDIT_ARGS[@]}" > "$OUT_DIR/audit.json"
