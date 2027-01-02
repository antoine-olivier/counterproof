//! Real E2E integration tests for `counterproof audit` against Lean 4.36.0 (`CpExtract.lean`).

use counterproof::extract::{
    DEFAULT_EXTRACT_TIMEOUT, ExecutionMode, ExtractConfig, ExtractError, VacuityStatus,
    run_cp_extract,
};
use counterproof::policy::{CoverageLevel, ExecutionStatus, SemanticStatus, TrustTier};
use counterproof::receipt::VerificationReport;
use serde::Deserialize;
use std::fs;
use std::path::{Path, PathBuf};
use std::process::Command;
use std::sync::atomic::{AtomicU64, Ordering};

fn lean_4_36_bin() -> PathBuf {
    if let Ok(p) = std::env::var("COUNTERPROOF_LEAN_BIN") {
        return PathBuf::from(p);
    }
    let home = std::env::var("USERPROFILE")
        .or_else(|_| std::env::var("HOME"))
        .unwrap_or_default();
    let bin = if cfg!(windows) { "lean.exe" } else { "lean" };
    PathBuf::from(home)
        .join(".elan")
        .join("toolchains")
        .join("leanprover--lean4---v4.36.0")
        .join("bin")
        .join(bin)
}

static E2E_SEQ: AtomicU64 = AtomicU64::new(0);

struct TempFixtureDir {
    path: PathBuf,
}

impl TempFixtureDir {
    fn new(label: &str) -> Self {
        let id = E2E_SEQ.fetch_add(1, Ordering::Relaxed);
        let pid = std::process::id();
        let path = std::env::temp_dir().join(format!("counterproof_audit_e2e_{label}_{pid}_{id}"));
        let _ = fs::remove_dir_all(&path);
        fs::create_dir_all(&path).expect("create temp dir");
        Self { path }
    }

    fn path(&self) -> &Path {
        &self.path
    }
}

impl Drop for TempFixtureDir {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.path);
    }
}

fn bin_path() -> &'static str {
    env!("CARGO_BIN_EXE_counterproof")
}

fn cp_extract_path() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("lean")
        .join("CpExtract.lean")
}

fn fixture_src(name: &str) -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("lean")
        .join("fixtures")
        .join(name)
}

fn stage_fixture(fixture_name: &str) -> TempFixtureDir {
    let ws = TempFixtureDir::new(fixture_name.trim_end_matches(".lean"));
    fs::write(ws.path().join("lean-toolchain"), "leanprover/lean4:v4.36.0\n")
        .expect("write lean-toolchain");
    let src = fixture_src(fixture_name);
    fs::copy(&src, ws.path().join(fixture_name)).expect("copy fixture");
    ws
}

#[derive(Debug, Deserialize)]
struct AuditJson {
    execution: ExecutionStatus,
    coverage: CoverageLevel,
    trust_tier: TrustTier,
    semantic: SemanticStatus,
    empty_target: bool,
    theorems_extracted: usize,
    checks_run: Vec<String>,
    checks_missing: Vec<String>,
    reasons: Vec<String>,
    declarations: Vec<DeclJson>,
}

#[derive(Debug, Deserialize)]
struct DeclJson {
    name: String,
    axioms: Vec<String>,
    junk_value_ops: Vec<String>,
    unused_hyps: Vec<String>,
    vacuity_status: VacuityStatus,
}

fn run_audit_on(dir: &Path) -> (bool, AuditJson) {
    let lean_bin = lean_4_36_bin();
    assert!(
        lean_bin.is_file(),
        "Lean 4.36 binary not found at {}",
        lean_bin.display()
    );
    let out = Command::new(bin_path())
        .args([
            "audit",
            dir.to_str().unwrap(),
            "--trusted-local",
            "--lean-bin",
            lean_bin.to_str().unwrap(),
            "--cp-extract",
            cp_extract_path().to_str().unwrap(),
        ])
        .output()
        .expect("spawn counterproof audit");

    let stdout = String::from_utf8_lossy(&out.stdout);
    let stderr = String::from_utf8_lossy(&out.stderr);
    let parsed: AuditJson = serde_json::from_str(&stdout).unwrap_or_else(|e| {
        panic!("failed to parse audit JSON: {e}\nstdout:\n{stdout}\nstderr:\n{stderr}");
    });
    (out.status.success(), parsed)
}

#[test]
fn audit_refuses_without_trusted_local_or_sandbox_bwrap() {
    let ws = stage_fixture("01_faithful.lean");

    let lean_bin = lean_4_36_bin();
    // 1. CLI refusal (Astra C3 fail-closed).
    let out = Command::new(bin_path())
        .args([
            "audit",
            ws.path().to_str().unwrap(),
            "--lean-bin",
            lean_bin.to_str().unwrap(),
            "--cp-extract",
            cp_extract_path().to_str().unwrap(),
        ])
        .output()
        .expect("spawn audit without mode");
    assert!(
        !out.status.success(),
        "audit without --trusted-local or --sandbox-bwrap MUST fail closed"
    );
    let stderr = String::from_utf8_lossy(&out.stderr);
    assert!(
        stderr.contains("Astra C3") || stderr.contains("--trusted-local"),
        "expected Astra C3 refusal message, got: {stderr}"
    );

    // 2. Library-level refusal.
    let cfg = ExtractConfig {
        mode: ExecutionMode::Refused,
        lean_bin,
        cp_extract_path: cp_extract_path(),
        timeout_per_file: DEFAULT_EXTRACT_TIMEOUT,
    };
    let err = run_cp_extract(ws.path(), &cfg).unwrap_err();
    assert!(matches!(err, ExtractError::RefusedWithoutMode));
}

#[test]
fn audit_e2e_fixture_01_faithful() {
    let ws = stage_fixture("01_faithful.lean");
    let (ok, res) = run_audit_on(ws.path());
    assert!(ok, "01_faithful should exit 0: {res:?}");
    assert_eq!(res.execution, ExecutionStatus::Complete);
    assert_eq!(res.coverage, CoverageLevel::Extracted);
    assert_eq!(res.semantic, SemanticStatus::NonVacuous);
    assert_eq!(res.trust_tier, TrustTier::Indeterminate);
    assert!(!res.empty_target);
    assert_eq!(res.theorems_extracted, 1);
    assert!(res.checks_run.contains(&"cp_extract_lean4_ast".to_string()));
    assert!(
        res.checks_missing
            .contains(&"independent_kernel_replay:nanoda_bin".to_string())
    );
    assert!(
        res.checks_missing
            .contains(&"semantic_alignment_paper_to_lean".to_string())
    );
    assert!(res.reasons.is_empty(), "faithful fixture should have 0 reasons: {:?}", res.reasons);
    assert!(res.declarations.iter().any(|d| d.name == "add_comm_nat"));
}

#[test]
fn audit_e2e_fixture_02_guillemet_sorry() {
    let ws = stage_fixture("02_guillemet_sorry.lean");
    let (ok, res) = run_audit_on(ws.path());
    assert!(!ok, "02_guillemet_sorry must exit non-zero (T4)");
    assert_eq!(res.coverage, CoverageLevel::Extracted);
    assert_eq!(res.trust_tier, TrustTier::T4IncompleteOrVacuous);
    assert!(
        res.declarations
            .iter()
            .any(|d| d.axioms.iter().any(|a| a == "sorryAx")),
        "expected sorryAx extracted by CpExtract: {:?}",
        res.declarations
    );
}

#[test]
fn audit_e2e_fixture_03_native_decide() {
    let ws = stage_fixture("03_native_decide.lean");
    let (ok, res) = run_audit_on(ws.path());
    assert!(ok, "T3 native_decide is not T4 so audit completes with T3: {res:?}");
    assert_eq!(res.execution, ExecutionStatus::Complete);
    assert_eq!(res.coverage, CoverageLevel::Extracted);
    assert_eq!(res.trust_tier, TrustTier::T3ExtendedTcbNative);
    assert!(
        res.declarations.iter().any(|d| {
            d.axioms
                .iter()
                .any(|a| a.contains("_native.native_decide.ax_1"))
        }),
        "expected _native.native_decide.ax_1 in extracted axioms: {:?}",
        res.declarations
    );
}

#[test]
fn audit_e2e_fixture_04_junk_nat_sub() {
    let ws = stage_fixture("04_junk_nat_sub.lean");
    let (ok, res) = run_audit_on(ws.path());
    assert!(ok, "04_junk_nat_sub should exit 0 with Suspect semantic: {res:?}");
    assert_eq!(res.coverage, CoverageLevel::Extracted);
    assert_eq!(res.semantic, SemanticStatus::Suspect);
    assert_eq!(res.trust_tier, TrustTier::Indeterminate);
    assert!(
        res.declarations
            .iter()
            .any(|d| d.junk_value_ops.iter().any(|op| op == "HSub.hSub")),
        "expected HSub.hSub in junk_value_ops: {:?}",
        res.declarations
    );
}

#[test]
fn audit_e2e_fixture_05_vacuous_and_unused() {
    let ws = stage_fixture("05_vacuous_and_unused.lean");
    let (ok, res) = run_audit_on(ws.path());
    assert!(!ok, "05_vacuous_and_unused must exit non-zero (T4 + Vacuous)");
    assert_eq!(res.coverage, CoverageLevel::Extracted);
    assert_eq!(res.trust_tier, TrustTier::T4IncompleteOrVacuous);
    assert_eq!(res.semantic, SemanticStatus::Vacuous);
    assert!(
        res.declarations
            .iter()
            .any(|d| d.name == "vacuous_from_false" && d.vacuity_status == VacuityStatus::ProvenVacuous),
        "expected PROVEN_VACUOUS: {:?}",
        res.declarations
    );
    assert!(
        res.declarations
            .iter()
            .any(|d| d.unused_hyps.iter().any(|h| h == "h_unused")),
        "expected unused_hyps containing h_unused: {:?}",
        res.declarations
    );
}

#[test]
fn audit_e2e_fixture_06_empty() {
    let ws = stage_fixture("06_empty.lean");
    let (ok, res) = run_audit_on(ws.path());
    assert!(!ok, "06_empty must exit non-zero (T4 empty_target)");
    assert_eq!(res.coverage, CoverageLevel::Extracted);
    assert_eq!(res.trust_tier, TrustTier::T4IncompleteOrVacuous);
    assert!(res.empty_target);
    assert_eq!(res.theorems_extracted, 0);
}

#[test]
fn audit_e2e_keygen_audit_receipt_verify_chain() {
    let ws = stage_fixture("01_faithful.lean");
    let artifacts = TempFixtureDir::new("chain_out");
    let priv_key = artifacts.path().join("keys/audit.priv");
    let pub_key = artifacts.path().join("keys/audit.pub");
    let sarif_out = artifacts.path().join("audit.sarif.json");
    let receipt_out = artifacts.path().join("audit.receipt.json");

    // 1. keygen
    let kg = Command::new(bin_path())
        .args([
            "keygen",
            "--out-priv",
            priv_key.to_str().unwrap(),
            "--out-pub",
            pub_key.to_str().unwrap(),
        ])
        .output()
        .expect("run keygen");
    assert!(kg.status.success(), "keygen failed: {:?}", kg);

    let lean_bin = lean_4_36_bin();
    // 2. audit --trusted-local --sarif --receipt --sign-key
    let au = Command::new(bin_path())
        .args([
            "audit",
            ws.path().to_str().unwrap(),
            "--trusted-local",
            "--lean-bin",
            lean_bin.to_str().unwrap(),
            "--cp-extract",
            cp_extract_path().to_str().unwrap(),
            "--sarif",
            sarif_out.to_str().unwrap(),
            "--receipt",
            receipt_out.to_str().unwrap(),
            "--sign-key",
            priv_key.to_str().unwrap(),
        ])
        .output()
        .expect("run audit with receipt");
    assert!(
        au.status.success(),
        "audit failed: stderr={}",
        String::from_utf8_lossy(&au.stderr)
    );
    assert!(sarif_out.is_file());
    assert!(receipt_out.is_file());

    // 3. verify --pub-key --require-coverage extracted
    let vf = Command::new(bin_path())
        .args([
            "verify",
            receipt_out.to_str().unwrap(),
            "--pub-key",
            pub_key.to_str().unwrap(),
            "--require-coverage",
            "extracted",
        ])
        .output()
        .expect("run verify");
    assert!(
        vf.status.success(),
        "verify failed: stdout={} stderr={}",
        String::from_utf8_lossy(&vf.stdout),
        String::from_utf8_lossy(&vf.stderr)
    );
    let vr: VerificationReport =
        serde_json::from_slice(&vf.stdout).expect("parse VerificationReport");
    assert!(vr.signature_valid);
    assert!(vr.signer_trusted);
    assert!(vr.policy_compliant);
    assert!(vr.verified);
    assert_eq!(vr.coverage, Some(CoverageLevel::Extracted));
    assert_eq!(vr.semantic, Some(SemanticStatus::NonVacuous));
    assert_eq!(vr.trust_tier, Some(TrustTier::Indeterminate));

    // Requiring `kernel` coverage on an `Extracted` receipt MUST fail policy_compliant!
    let vf_kernel = Command::new(bin_path())
        .args([
            "verify",
            receipt_out.to_str().unwrap(),
            "--pub-key",
            pub_key.to_str().unwrap(),
            "--require-coverage",
            "kernel",
        ])
        .output()
        .expect("run verify requiring kernel");
    assert!(!vf_kernel.status.success());
    let vr_k: VerificationReport =
        serde_json::from_slice(&vf_kernel.stdout).expect("parse VerificationReport kernel");
    assert!(vr_k.signature_valid);
    assert!(vr_k.signer_trusted);
    assert!(!vr_k.policy_compliant);
    assert!(!vr_k.verified);
}
