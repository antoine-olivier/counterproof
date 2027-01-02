use counterproof::policy::{
    CoverageLevel, ExecutionStatus, PolicyProfile, SemanticStatus, SignalClass, TrustTier,
    evaluate_policy,
};
use counterproof::receipt::{
    DsseEnvelope, InTotoStatement, ProofAuditPredicate, VerificationReport, VerifyRequirements,
    base64_decode, base64_encode, build_statement, generate_keypair, sign_statement,
    verify_receipt,
};
use counterproof::sarif::{SARIF_VERSION, build_sarif, sarif_sha256};
use counterproof::scan::{ScanConfig, scan_directory, scan_single_lean_source};
use std::fs;
use std::path::{Path, PathBuf};
use std::process::Command;
use std::sync::atomic::{AtomicU64, Ordering};

static COUNTER: AtomicU64 = AtomicU64::new(0);

struct TempDir {
    path: PathBuf,
}

impl TempDir {
    fn new(label: &str) -> Self {
        let id = COUNTER.fetch_add(1, Ordering::Relaxed);
        let pid = std::process::id();
        let path = std::env::temp_dir().join(format!("counterproof_v2_test_{label}_{pid}_{id}"));
        let _ = fs::remove_dir_all(&path);
        fs::create_dir_all(&path).expect("create temp dir");
        Self { path }
    }

    fn write(&self, rel: &str, content: &str) -> PathBuf {
        let p = self.path.join(rel);
        if let Some(parent) = p.parent() {
            fs::create_dir_all(parent).expect("create parent");
        }
        fs::write(&p, content).expect("write file");
        p
    }

    fn path(&self) -> &Path {
        &self.path
    }
}

impl Drop for TempDir {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.path);
    }
}

fn bin_path() -> &'static str {
    env!("CARGO_BIN_EXE_counterproof")
}

// ============================================================================
// 1. 100% RECALL ON ALL 8 BYPASS FAMILIES + PRE-BUILD RCE + TOOLCHAIN + EMPTY
// ============================================================================

#[test]
fn recall_guillemets_escape_hatches() {
    let cases = [
        ("theorem t : False := by «sorry»", "sorry"),
        ("theorem t : True := by «native_decide»", "native_decide"),
        ("@[«extern» \"c_fn\"] def f : Nat := 0", "attr:extern"),
        ("@[«implemented_by» evil] def f : Nat := 0", "attr:implemented_by"),
    ];
    for (src, expected_code) in cases {
        let (findings, _, _) = scan_single_lean_source("Test.lean", src, PolicyProfile::Strict);
        assert!(
            findings.iter().any(|f| f.rule_id == "CP002" && f.code == expected_code),
            "expected `{expected_code}` in {src}, got {findings:?}"
        );
    }
}

#[test]
fn recall_qualified_and_kernel_bypass_names() {
    let cases = [
        ("theorem t : True := Lean.ofReduceBool true", "ofReduceBool"),
        ("theorem t : True := Lean.ofReduceNat 0", "ofReduceNat"),
        ("theorem t : True := Lean.trustCompiler", "trustCompiler"),
        ("theorem t : False := .sorryAx False false", "sorryAx"),
        ("set_option debug.skipKernelTC true\ntheorem t : True := trivial", "skipKernelTC"),
        ("def f := unsafeCast 0", "unsafeCast"),
        ("def f := unsafeIO (pure 0)", "unsafeIO"),
        ("def f := lcProof", "lcProof"),
        ("def f := addDeclWithoutChecking", "addDeclWithoutChecking"),
        ("def f := byAsSorry", "byAsSorry"),
        ("initialize x : IO.Ref Nat ← IO.mkRef 0", "initialize"),
        ("builtin_initialize x : IO.Ref Nat ← IO.mkRef 0", "builtin_initialize"),
        ("@[csimp] theorem t : 1 = 1 := rfl", "attr:csimp"),
        ("@[init] def f : IO Unit := pure ()", "attr:init"),
    ];
    for (src, expected_code) in cases {
        let (findings, _, _) = scan_single_lean_source("Bypass.lean", src, PolicyProfile::Strict);
        assert!(
            findings.iter().any(|f| f.rule_id == "CP002" && f.code == expected_code),
            "expected `{expected_code}` in `{src}`, got {findings:?}"
        );
    }
}

#[test]
fn recall_open_classical_in_axiom() {
    let src = "open Classical in axiom bad_choice : False\n";
    let (findings, _, _) = scan_single_lean_source("Axiom.lean", src, PolicyProfile::Strict);
    assert!(
        findings.iter().any(|f| f.rule_id == "CP002" && f.code == "axiom"),
        "expected `axiom` finding, got {findings:?}"
    );
}

#[test]
fn recall_interpolated_string_bypass_and_ambiguous_syntax() {
    // Direct interpolated expression hiding `native_decide`.
    let src1 = "def s : String := s!\"{by native_decide}\"\n";
    let (f1, _, _) = scan_single_lean_source("Interp.lean", src1, PolicyProfile::Strict);
    assert!(
        f1.iter().any(|f| f.rule_id == "CP002" && f.code == "native_decide"),
        "expected `native_decide` inside s! interpolation, got {f1:?}"
    );

    // Nested string inside interpolation trying to smuggle a block comment opener.
    let src2 = "def x := s!\"{\"/-\"}\"\nunsafe def evil : Nat := 1\n-- -/\n";
    let (f2, _, _) = scan_single_lean_source("Ambig.lean", src2, PolicyProfile::Strict);
    assert!(
        f2.iter().any(|f| f.code == "AMBIGUOUS_SYNTAX"),
        "expected AMBIGUOUS_SYNTAX, got {f2:?}"
    );
    assert!(
        f2.iter().any(|f| f.code == "unsafe"),
        "expected `unsafe` after ambiguous interpolation, got {f2:?}"
    );
}

#[test]
fn recall_transitive_multiline_imports_and_cycles() {
    let dir = TempDir::new("imports");
    dir.write("lean-toolchain", "leanprover/lean4:v4.32.2\n");
    dir.write(
        "A.lean",
        "import\n  B\n  Init\ntheorem a_ok : True := trivial\n",
    );
    dir.write("B.lean", "import\n  C\ndef b_val : Nat := 1\n");
    dir.write("C.lean", "theorem c_bad : False := by sorry\n");

    let report = scan_directory(dir.path(), &ScanConfig::default()).expect("scan");
    let trans_a = report.imports.transitive.get("A").expect("A transitive");
    assert!(trans_a.contains(&"B".to_string()), "A->B missing: {trans_a:?}");
    assert!(trans_a.contains(&"C".to_string()), "A->C transitive missing: {trans_a:?}");
    assert!(
        report
            .findings
            .iter()
            .any(|f| f.rule_id == "CP003" && f.code == "TRANSITIVE_IMPORT_VIOLATION" && f.file == "A.lean"),
        "expected CP003 transitive taint on A.lean, got {:?}",
        report.findings
    );

    // Cycle detection test.
    let cdir = TempDir::new("cycle");
    cdir.write("lean-toolchain", "leanprover/lean4:v4.32.2\n");
    cdir.write("X.lean", "import Y\ndef x := 1\n");
    cdir.write("Y.lean", "import X\ndef y := 2\n");
    let creport = scan_directory(cdir.path(), &ScanConfig::default()).expect("scan cycle");
    assert!(!creport.imports.cycles.is_empty(), "expected cycle");
    assert!(
        creport
            .findings
            .iter()
            .any(|f| f.rule_id == "CP003" && f.code == "IMPORT_CYCLE"),
        "expected CP003 IMPORT_CYCLE, got {:?}",
        creport.findings
    );
}

#[test]
fn recall_vulnerable_kernel_toolchain() {
    let dir = TempDir::new("vuln_tc");
    dir.write("lean-toolchain", "leanprover/lean4:v4.31.0\n");
    dir.write("Main.lean", "theorem ok : True := trivial\n");

    let report = scan_directory(dir.path(), &ScanConfig::default()).expect("scan");
    assert!(
        report
            .findings
            .iter()
            .any(|f| f.rule_id == "CP001" && f.code == "VULNERABLE_KERNEL"),
        "expected CP001 VULNERABLE_KERNEL for 4.31.0, got {:?}",
        report.findings
    );
    assert_eq!(report.verdict.trust_tier, TrustTier::T4IncompleteOrVacuous);
}

#[test]
fn recall_nested_lean_toolchain_depth_3() {
    // Nested vulnerable toolchain (lean/lean-toolchain = v4.24.0) must trigger CP001:VULNERABLE_KERNEL.
    let dir_vuln = TempDir::new("nested_tc_vuln");
    dir_vuln.write("lean/lean-toolchain", "leanprover/lean4:v4.24.0\n");
    dir_vuln.write("lean/Main.lean", "theorem ok : True := trivial\n");

    let rep_vuln =
        scan_directory(dir_vuln.path(), &ScanConfig::default()).expect("scan nested vuln");
    assert_eq!(
        rep_vuln.lean_toolchain.as_deref(),
        Some("leanprover/lean4:v4.24.0")
    );
    assert!(
        rep_vuln.findings.iter().any(|f| {
            f.rule_id == "CP001"
                && f.code == "VULNERABLE_KERNEL"
                && f.file == "lean/lean-toolchain"
        }),
        "expected CP001:VULNERABLE_KERNEL on lean/lean-toolchain, got {:?}",
        rep_vuln.findings
    );
    assert_eq!(rep_vuln.verdict.trust_tier, TrustTier::T4IncompleteOrVacuous);

    // Nested patched toolchain (lean4/lean-toolchain = v4.37.1) must NOT trigger CP001.
    let dir_safe = TempDir::new("nested_tc_safe");
    dir_safe.write("lean4/lean-toolchain", "leanprover/lean4:v4.37.1\n");
    dir_safe.write("lean4/Main.lean", "theorem ok : True := trivial\n");

    let rep_safe =
        scan_directory(dir_safe.path(), &ScanConfig::default()).expect("scan nested safe");
    assert_eq!(
        rep_safe.lean_toolchain.as_deref(),
        Some("leanprover/lean4:v4.37.1")
    );
    assert!(
        !rep_safe.findings.iter().any(|f| f.rule_id == "CP001"),
        "expected 0 CP001 findings for v4.37.1, got {:?}",
        rep_safe.findings
    );
    assert_eq!(rep_safe.verdict.trust_tier, TrustTier::Indeterminate);

    // Depth > 3 must be ignored, while multiple distinct nested toolchains <= depth 3 are all checked.
    let dir_multi = TempDir::new("nested_tc_multi");
    dir_multi.write("a/b/c/lean-toolchain", "leanprover/lean4:v4.24.0\n");
    dir_multi.write("a/b/c/d/lean-toolchain", "leanprover/lean4:v4.10.0\n");
    dir_multi.write("lean4/lean-toolchain", "leanprover/lean4:v4.37.1\n");
    dir_multi.write("Main.lean", "theorem ok : True := trivial\n");

    let rep_multi =
        scan_directory(dir_multi.path(), &ScanConfig::default()).expect("scan nested multi");
    assert_eq!(
        rep_multi.lean_toolchain.as_deref(),
        Some("leanprover/lean4:v4.24.0, leanprover/lean4:v4.37.1")
    );
    let cp001_files: Vec<&str> = rep_multi
        .findings
        .iter()
        .filter(|f| f.rule_id == "CP001" && f.code == "VULNERABLE_KERNEL")
        .map(|f| f.file.as_str())
        .collect();
    assert_eq!(cp001_files, vec!["a/b/c/lean-toolchain"]);
}

#[test]
fn recall_empty_target() {
    let dir = TempDir::new("empty_target");
    dir.write("lean-toolchain", "leanprover/lean4:v4.32.2\n");
    dir.write("Empty.lean", "-- Just a comment, zero theorems or declarations.\n");

    let report = scan_directory(dir.path(), &ScanConfig::default()).expect("scan");
    assert_eq!(report.declarations.total, 0);
    assert!(
        report
            .findings
            .iter()
            .any(|f| f.rule_id == "CP004" && f.code == "NO_DECLARATIONS"),
        "expected CP004 NO_DECLARATIONS, got {:?}",
        report.findings
    );
    assert_eq!(report.verdict.trust_tier, TrustTier::T4IncompleteOrVacuous);

    // File with a `def` but zero theorems/lemmas -> CP004 NO_THEOREMS (Astra M1).
    let dir_defs = TempDir::new("defs_only_target");
    dir_defs.write("lean-toolchain", "leanprover/lean4:v4.32.2\n");
    dir_defs.write("DefsOnly.lean", "def helper (n : Nat) : Nat := n + 1\n");

    let rep_defs = scan_directory(dir_defs.path(), &ScanConfig::default()).expect("scan defs");
    assert_eq!(rep_defs.declarations.total, 1);
    assert_eq!(rep_defs.declarations.total_theorems_and_lemmas, 0);
    assert!(
        rep_defs
            .findings
            .iter()
            .any(|f| f.rule_id == "CP004" && f.code == "NO_THEOREMS"),
        "expected CP004 NO_THEOREMS, got {:?}",
        rep_defs.findings
    );
    assert_eq!(rep_defs.verdict.trust_tier, TrustTier::T4IncompleteOrVacuous);
}

#[test]
fn lakefile_toml_comment_io_process_zero_findings() {
    let dir = TempDir::new("toml_comment_s6");
    dir.write("lean-toolchain", "leanprover/lean4:v4.36.0\n");
    dir.write(
        "lakefile.toml",
        "# Documentation relative à IO.Process\n# Mention de extern_lib dans un commentaire\nname = \"clean_toml\"\nversion = \"0.1.0\"\n",
    );
    dir.write("Main.lean", "theorem ok : True := trivial\n");

    let report = scan_directory(dir.path(), &ScanConfig::default()).expect("scan");
    assert!(
        report.findings.is_empty(),
        "expected 0 findings for IO.Process in lakefile.toml comment, got {:?}",
        report.findings
    );
}

#[test]
fn recall_prebuild_rce_lakefile_and_io_process() {
    let dir = TempDir::new("rce");
    dir.write("lean-toolchain", "leanprover/lean4:v4.32.2\n");
    dir.write(
        "lakefile.lean",
        "import Lake\nopen Lake DSL\npackage foo\nextern_lib native_hook pkg := sorry\n",
    );
    dir.write(
        "Main.lean",
        "def runCmd := IO.Process.output { cmd := \"sh\" }\n",
    );

    let report = scan_directory(dir.path(), &ScanConfig::default()).expect("scan");
    assert!(
        report
            .findings
            .iter()
            .any(|f| f.rule_id == "CP005" && f.code == "EXECUTABLE_LAKEFILE"),
        "expected CP005 EXECUTABLE_LAKEFILE, got {:?}",
        report.findings
    );
    assert!(
        report
            .findings
            .iter()
            .any(|f| f.rule_id == "CP005" && f.code == "EXTERN_LIB"),
        "expected CP005 EXTERN_LIB, got {:?}",
        report.findings
    );
    assert!(
        report
            .findings
            .iter()
            .any(|f| f.rule_id == "CP005" && f.code == "IO_PROCESS"),
        "expected CP005 IO_PROCESS, got {:?}",
        report.findings
    );
}

// ============================================================================
// 2. 0% FALSE POSITIVES ON FAITHFUL LEAN 4 SOURCES
// ============================================================================

#[test]
fn zero_false_positives_on_clean_lean4_repo() {
    let dir = TempDir::new("clean_repo");
    dir.write("lean-toolchain", "leanprover/lean4:v4.32.2\n");
    dir.write("lakefile.toml", "name = \"clean_proof\"\nversion = \"0.1.0\"\n");
    dir.write(
        "Clean.lean",
        r##"/-!
  A faithful Lean 4 proof module.
  Mentions sorry, admit, native_decide, unsafe, partial, and IO.Process in block comments.
-/
-- Line comment mentioning sorry, axiom, and @[implemented_by]
/-- Doc comment: uses no sorry and no native_decide. -/
def sorry_count : Nat := 0
def init_ok : String := "This string mentions sorry, native_decide, axiom, and IO.Process"
def raw_msg : String := r#"Raw string with sorry and unsafeCast"#
def fmt_msg (n : Nat) : String := s!"sorry count is {n} and {n + 1}"

theorem clean_add_zero (n : Nat) : n + 0 = n := by
  rfl

lemma clean_refl (x : Nat) : x = x := rfl
"##,
    );

    let report = scan_directory(dir.path(), &ScanConfig::default()).expect("scan");
    assert!(
        report.findings.is_empty(),
        "expected 0 findings on clean repo, got {:?}",
        report.findings
    );
    assert_eq!(report.declarations.total, 6);
    assert_eq!(report.declarations.total_theorems_and_lemmas, 2);
    // Astra C2: clean static scan MUST be Indeterminate, NEVER T0..T3!
    assert_eq!(report.verdict.coverage, CoverageLevel::StaticOnly);
    assert_eq!(report.verdict.trust_tier, TrustTier::Indeterminate);
}

// ============================================================================
// 3. ASTRA C2 INVARIANT: StaticOnly NEVER EMITS T0..T3
// ============================================================================

#[test]
fn static_only_never_emits_t0_to_t3() {
    let clean_verdict = evaluate_policy(
        ExecutionStatus::Complete,
        CoverageLevel::StaticOnly,
        SemanticStatus::NonVacuous,
        PolicyProfile::Standard,
        &[],
        vec!["CP002".to_string()],
        vec!["lean4_kernel_replay".to_string()],
    );
    assert_eq!(clean_verdict.trust_tier, TrustTier::Indeterminate);
    assert!(!clean_verdict.trust_tier.is_verified_t0_to_t3());

    let t2_only_static = evaluate_policy(
        ExecutionStatus::Complete,
        CoverageLevel::StaticOnly,
        SemanticStatus::Unknown,
        PolicyProfile::Standard,
        &[(SignalClass::T2ConditionalAxiom, "CP002:axiom:A.lean".to_string())],
        vec!["CP002".to_string()],
        vec!["lean4_kernel_replay".to_string()],
    );
    assert!(!t2_only_static.trust_tier.is_verified_t0_to_t3());

    // Precedence check under MultiKernel: T4 > T3 > T2 > T1 > T0, all reasons preserved.
    let multi_clean = evaluate_policy(
        ExecutionStatus::Complete,
        CoverageLevel::MultiKernel,
        SemanticStatus::NonVacuous,
        PolicyProfile::Standard,
        &[],
        vec![],
        vec![],
    );
    assert_eq!(multi_clean.trust_tier, TrustTier::T0ParanoidMultiKernel);

    let multi_mixed = evaluate_policy(
        ExecutionStatus::Complete,
        CoverageLevel::MultiKernel,
        SemanticStatus::NonVacuous,
        PolicyProfile::Standard,
        &[
            (SignalClass::T2ConditionalAxiom, "reason_t2".to_string()),
            (SignalClass::T3ExtendedTcb, "reason_t3".to_string()),
        ],
        vec![],
        vec![],
    );
    assert_eq!(multi_mixed.trust_tier, TrustTier::T3ExtendedTcbNative);
    assert!(multi_mixed.reasons.contains(&"reason_t2".to_string()));
    assert!(multi_mixed.reasons.contains(&"reason_t3".to_string()));

    // Even a forged StaticOnly receipt claiming T1PureKernel must be rejected by verify_receipt.
    let (pkcs8, pub_bytes, key_id) = generate_keypair().expect("keygen");
    let forged = InTotoStatement {
        statement_type: "https://in-toto.io/Statement/v1".to_string(),
        subject: vec![],
        predicate_type: "https://counterproof.dev/attestation/proof-audit/v1".to_string(),
        predicate: ProofAuditPredicate {
            sources_sha256: "00".repeat(32),
            lean_toolchain: Some("leanprover/lean4:v4.32.2".to_string()),
            lean_toolchain_sha256: None,
            sarif_sha256: "11".repeat(32),
            coverage: CoverageLevel::StaticOnly,
            execution: ExecutionStatus::Complete,
            trust_tier: TrustTier::T1PureKernel, // ILLEGAL under StaticOnly!
            semantic: SemanticStatus::Unknown,
            reasons: vec![],
            checks_run: vec![],
            checks_missing: vec![],
            key_id,
            policy_profile: PolicyProfile::Strict,
            tool_name: "counterproof".to_string(),
            tool_version: "2.0.0".to_string(),
        },
    };
    let env = sign_statement(&forged, &pkcs8).expect("sign");
    let vr = verify_receipt(&env, &pub_bytes, &VerifyRequirements::default());
    assert!(vr.signature_valid);
    assert!(vr.signer_trusted);
    assert!(!vr.policy_compliant, "forged StaticOnly+T1 must fail policy");
    assert!(!vr.verified);
}

// ============================================================================
// 4. SARIF 2.1.0 + END-TO-END CLI: keygen -> scan --receipt -> verify
// ============================================================================

#[test]
fn sarif_2_1_0_valid_structure() {
    let dir = TempDir::new("sarif");
    dir.write("lean-toolchain", "leanprover/lean4:v4.31.0\n");
    dir.write("Bad.lean", "theorem t : False := by sorry\n");

    let report = scan_directory(dir.path(), &ScanConfig::default()).expect("scan");
    let sarif = build_sarif(&report.findings);
    assert_eq!(sarif.version, SARIF_VERSION);
    assert!(sarif.schema.contains("sarif-2.1.0"));
    assert_eq!(sarif.runs.len(), 1);
    assert_eq!(sarif.runs[0].tool.driver.name, "counterproof");
    assert!(sarif.runs[0].results.len() >= 2);
    assert!(sarif.runs[0].results.iter().all(|r| !r.locations.is_empty()));
    let digest = sarif_sha256(&sarif).expect("sarif_sha256");
    assert_eq!(digest.len(), 64);
}

#[test]
fn end_to_end_cli_keygen_scan_verify_all_cases() {
    let ws = TempDir::new("e2e_cli");
    let repo = ws.path().join("repo");
    fs::create_dir_all(&repo).unwrap();
    fs::write(repo.join("lean-toolchain"), "leanprover/lean4:v4.32.2\n").unwrap();
    fs::write(repo.join("lakefile.toml"), "name = \"demo\"\n").unwrap();
    fs::write(
        repo.join("Main.lean"),
        "theorem demo_ok : 1 + 1 = 2 := rfl\n",
    )
    .unwrap();

    let priv_a = ws.path().join("keys/a.priv");
    let pub_a = ws.path().join("keys/a.pub");
    let priv_b = ws.path().join("keys/b.priv");
    let pub_b = ws.path().join("keys/b.pub");
    let sarif_out = ws.path().join("out/report.sarif.json");
    let receipt_out = ws.path().join("out/receipt.json");

    // 1. keygen A succeeds, and repeating it refuses to overwrite!
    let kg1 = Command::new(bin_path())
        .args([
            "keygen",
            "--out-priv",
            priv_a.to_str().unwrap(),
            "--out-pub",
            pub_a.to_str().unwrap(),
        ])
        .output()
        .expect("run keygen A");
    assert!(kg1.status.success(), "keygen A failed: {:?}", kg1);

    let kg_dup = Command::new(bin_path())
        .args([
            "keygen",
            "--out-priv",
            priv_a.to_str().unwrap(),
            "--out-pub",
            pub_a.to_str().unwrap(),
        ])
        .output()
        .expect("run keygen dup");
    assert!(
        !kg_dup.status.success(),
        "keygen must refuse to overwrite existing key files"
    );

    // Generate key B (untrusted key for negative test).
    let kg2 = Command::new(bin_path())
        .args([
            "keygen",
            "--out-priv",
            priv_b.to_str().unwrap(),
            "--out-pub",
            pub_b.to_str().unwrap(),
        ])
        .output()
        .expect("run keygen B");
    assert!(kg2.status.success());

    // 2. scan --sarif --receipt --sign-key
    let scan = Command::new(bin_path())
        .args([
            "scan",
            repo.to_str().unwrap(),
            "--sarif",
            sarif_out.to_str().unwrap(),
            "--receipt",
            receipt_out.to_str().unwrap(),
            "--sign-key",
            priv_a.to_str().unwrap(),
            "--policy",
            "strict",
        ])
        .output()
        .expect("run scan");
    assert!(
        scan.status.success(),
        "clean scan failed: stderr={}",
        String::from_utf8_lossy(&scan.stderr)
    );
    assert!(sarif_out.exists());
    assert!(receipt_out.exists());

    // 3a. verify VALID receipt with trusted pub_a
    let v_ok = Command::new(bin_path())
        .args([
            "verify",
            receipt_out.to_str().unwrap(),
            "--pub-key",
            pub_a.to_str().unwrap(),
            "--require-coverage",
            "static",
        ])
        .output()
        .expect("run verify ok");
    assert!(v_ok.status.success(), "verify ok failed: {:?}", v_ok);
    let rep_ok: VerificationReport =
        serde_json::from_slice(&v_ok.stdout).expect("parse verify ok JSON");
    assert!(rep_ok.signature_valid);
    assert!(rep_ok.signer_trusted);
    assert!(rep_ok.policy_compliant);
    assert!(rep_ok.verified);
    assert_eq!(rep_ok.coverage, Some(CoverageLevel::StaticOnly));
    assert_eq!(rep_ok.trust_tier, Some(TrustTier::Indeterminate));

    // 3b. verify with UNTRUSTED key pub_b -> signature_valid=true, signer_trusted=false
    let v_untrusted = Command::new(bin_path())
        .args([
            "verify",
            receipt_out.to_str().unwrap(),
            "--pub-key",
            pub_b.to_str().unwrap(),
        ])
        .output()
        .expect("run verify untrusted");
    assert!(!v_untrusted.status.success());
    let rep_untrusted: VerificationReport =
        serde_json::from_slice(&v_untrusted.stdout).expect("parse verify untrusted JSON");
    assert!(rep_untrusted.signature_valid);
    assert!(!rep_untrusted.signer_trusted);
    assert!(rep_untrusted.policy_compliant);
    assert!(!rep_untrusted.verified);

    // 3c. verify with --require-coverage kernel -> signature_valid=true, signer_trusted=true, policy_compliant=false
    let v_cov = Command::new(bin_path())
        .args([
            "verify",
            receipt_out.to_str().unwrap(),
            "--pub-key",
            pub_a.to_str().unwrap(),
            "--require-coverage",
            "kernel",
        ])
        .output()
        .expect("run verify kernel coverage");
    assert!(!v_cov.status.success());
    let rep_cov: VerificationReport =
        serde_json::from_slice(&v_cov.stdout).expect("parse verify kernel JSON");
    assert!(rep_cov.signature_valid);
    assert!(rep_cov.signer_trusted);
    assert!(!rep_cov.policy_compliant);
    assert!(!rep_cov.verified);

    // 3d. verify TAMPERED signature -> signature_valid=false, signer_trusted=false
    let mut tampered: DsseEnvelope =
        serde_json::from_str(&fs::read_to_string(&receipt_out).unwrap()).unwrap();
    let mut sig_bytes = base64_decode(&tampered.signatures[0].sig).unwrap();
    sig_bytes[0] ^= 0xFF;
    tampered.signatures[0].sig = base64_encode(&sig_bytes);
    let tampered_path = ws.path().join("out/tampered.json");
    fs::write(&tampered_path, serde_json::to_string_pretty(&tampered).unwrap()).unwrap();

    let v_tamp = Command::new(bin_path())
        .args([
            "verify",
            tampered_path.to_str().unwrap(),
            "--pub-key",
            pub_a.to_str().unwrap(),
        ])
        .output()
        .expect("run verify tampered");
    assert!(!v_tamp.status.success());
    let rep_tamp: VerificationReport =
        serde_json::from_slice(&v_tamp.stdout).expect("parse verify tampered JSON");
    assert!(!rep_tamp.signature_valid);
    assert!(!rep_tamp.signer_trusted);
    assert!(!rep_tamp.verified);

    // Also verify build_statement helper directly keeps expected fields.
    let scan_rep = scan_directory(&repo, &ScanConfig::default()).unwrap();
    let stmt = build_statement(&scan_rep, "aa".repeat(32), "1234567890abcdef".to_string());
    assert_eq!(stmt.statement_type, "https://in-toto.io/Statement/v1");
    assert_eq!(
        stmt.predicate_type,
        "https://counterproof.dev/attestation/proof-audit/v1"
    );
}


#[test]
fn zero_false_positives_on_primed_idents_getelem_ticks_and_init_var() {
    let src = r#"
@[simp]
theorem primed_and_getelem (xs : List Nat) (k' : Nat) (h' : k' < xs.length) :
    ∃ (init : List Nat), init.length = xs.length := by
  have hu'v'_eq : xs[k']'h' = xs[k']'(by exact h') := rfl
  have hK'U' : True := trivial
  let init := xs
  exact ⟨init, rfl⟩
"#;
    let (findings, decls, _) =
        scan_single_lean_source("Primed.lean", src, PolicyProfile::Strict);
    assert!(
        findings.is_empty(),
        "expected 0 findings on valid primed idents + GetElem ticks + local `init`, got {findings:?}"
    );
    assert_eq!(decls.total_theorems_and_lemmas, 1);

    // Adversarial quote-smuggling char literal after an identifier must still fail closed.
    let adv = "def x := f'\"'sorry\n";
    let (adv_findings, _, _) =
        scan_single_lean_source("AdvQuote.lean", adv, PolicyProfile::Strict);
    assert!(
        adv_findings.iter().any(|f| matches!(
            f.code.as_str(),
            "AMBIGUOUS_SYNTAX" | "UNCLOSED_SYNTAX" | "sorry"
        )),
        "expected fail-closed detection on quote smuggling, got {adv_findings:?}"
    );
    let adv_balanced = "def x := f'\"'sorry\"\"\n";
    let (adv2_findings, _, _) =
        scan_single_lean_source("AdvQuote2.lean", adv_balanced, PolicyProfile::Strict);
    assert!(
        adv2_findings.iter().any(|f| matches!(
            f.code.as_str(),
            "AMBIGUOUS_SYNTAX" | "UNCLOSED_SYNTAX" | "sorry"
        )),
        "expected fail-closed detection on balanced quote smuggling, got {adv2_findings:?}"
    );
}
