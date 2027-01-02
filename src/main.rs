use counterproof::extract::{
    DEFAULT_EXTRACT_TIMEOUT, DeclarationRecord, ExecutionMode, ExtractConfig, ExtractError,
    evaluate_extract_report, run_cp_extract,
};
use counterproof::kernels::{
    DEFAULT_KERNEL_TIMEOUT, KernelVerdict, reconcile_kernels, run_leanchecker, run_nanoda,
};
use counterproof::policy::{
    CoverageLevel, ExecutionStatus, PolicyProfile, PolicyVerdict, SemanticStatus, SignalClass,
    TrustTier, classify_signal, evaluate_policy,
};
use counterproof::receipt::{
    DsseEnvelope, VerifyRequirements, build_statement, key_id_for_public_key, keygen_to_files,
    read_hex_key_file, sign_statement, sign_verify_receipts_bundle_v2, utc_now_rfc3339,
    verify_receipt,
};
use counterproof::sarif::{build_sarif, sarif_sha256};
use counterproof::scan::{
    Finding, ScanConfig, Severity, parse_lean_toolchain_version, scan_directory,
};
use counterproof::stats::audit_text;
use ring::signature::{Ed25519KeyPair, KeyPair};
use serde::Serialize;
use std::collections::BTreeSet;
use std::env;
use std::fs;
use std::path::PathBuf;
use std::process::ExitCode;

#[derive(Serialize)]
struct ScanCliOutput {
    root: String,
    policy: PolicyProfile,
    execution: ExecutionStatus,
    coverage: CoverageLevel,
    trust_tier: TrustTier,
    semantic: counterproof::policy::SemanticStatus,
    files_scanned: usize,
    declarations_total: usize,
    findings_count: usize,
    sources_sha256: String,
    sarif_sha256: String,
    lean_toolchain: Option<String>,
    reasons: Vec<String>,
    sarif_path: Option<String>,
    receipt_path: Option<String>,
}

#[derive(Serialize)]
struct AuditCliOutput {
    root: String,
    policy: PolicyProfile,
    execution_mode: ExecutionMode,
    execution: ExecutionStatus,
    coverage: CoverageLevel,
    trust_tier: TrustTier,
    semantic: SemanticStatus,
    files_scanned: usize,
    declarations_extracted: usize,
    theorems_extracted: usize,
    empty_target: bool,
    findings_count: usize,
    revalidated_on_patched_kernel: bool,
    sources_sha256: String,
    sarif_sha256: String,
    lean_toolchain: Option<String>,
    checks_run: Vec<String>,
    checks_missing: Vec<String>,
    reasons: Vec<String>,
    declarations: Vec<DeclarationRecord>,
    sarif_path: Option<String>,
    receipt_path: Option<String>,
}

#[derive(Serialize)]
struct KeygenCliOutput {
    key_id: String,
    priv_path: String,
    pub_path: String,
}

fn print_usage() {
    eprintln!(
        "Usage:
  counterproof scan <dir> [--sarif <path>] [--receipt <path>] [--bundle-v2 <path>] [--sign-key <pkcs8-hex-file>] [--policy <strict|standard>]
  counterproof stats <file.pdf|file.txt|file.tex> [--alpha <f64>] [--policy <strict|standard>] [--sarif <path>] [--receipt <path>] [--sign-key <pkcs8-hex-file>]
  counterproof audit <dir> (--trusted-local | --sandbox-bwrap) [--lean-bin <path>] [--cp-extract <path>] [--nanoda-bin <path>] [--leanchecker-bin <path>] [--export-file <path>] [--kernel-timeout <secs>] [--policy <strict|standard>] [--sarif <path>] [--receipt <path>] [--bundle-v2 <path>] [--sign-key <pkcs8-hex-file>]
  counterproof keygen --out-priv <path> --out-pub <path>
  counterproof verify <receipt.json> --pub-key <path> [--require-coverage <static|extracted|kernel|multi>] [--require-max-tier <T0..T4>]"
    );
}

fn main() -> ExitCode {
    let args: Vec<String> = env::args().skip(1).collect();
    if args.is_empty() {
        print_usage();
        return ExitCode::from(2);
    }

    match args[0].as_str() {
        "scan" => run_scan(&args[1..]),
        "stats" => run_stats(&args[1..]),
        "audit" => run_audit(&args[1..]),
        "keygen" => run_keygen(&args[1..]),
        "verify" => run_verify(&args[1..]),
        "-h" | "--help" | "help" => {
            print_usage();
            ExitCode::SUCCESS
        }
        other => {
            eprintln!("error: unknown subcommand `{other}`");
            print_usage();
            ExitCode::from(2)
        }
    }
}

fn run_scan(args: &[String]) -> ExitCode {
    let mut dir: Option<PathBuf> = None;
    let mut sarif_path: Option<PathBuf> = None;
    let mut receipt_path: Option<PathBuf> = None;
    let mut bundle_v2_path: Option<PathBuf> = None;
    let mut sign_key_path: Option<PathBuf> = None;
    let mut policy = PolicyProfile::Strict;

    let mut i = 0;
    while i < args.len() {
        match args[i].as_str() {
            "--sarif" => {
                i += 1;
                let Some(v) = args.get(i) else {
                    eprintln!("error: --sarif requires a path");
                    return ExitCode::from(2);
                };
                sarif_path = Some(PathBuf::from(v));
            }
            "--receipt" => {
                i += 1;
                let Some(v) = args.get(i) else {
                    eprintln!("error: --receipt requires a path");
                    return ExitCode::from(2);
                };
                receipt_path = Some(PathBuf::from(v));
            }
            "--bundle-v2" => {
                i += 1;
                let Some(v) = args.get(i) else {
                    eprintln!("error: --bundle-v2 requires a path");
                    return ExitCode::from(2);
                };
                bundle_v2_path = Some(PathBuf::from(v));
            }
            "--sign-key" => {
                i += 1;
                let Some(v) = args.get(i) else {
                    eprintln!("error: --sign-key requires a path");
                    return ExitCode::from(2);
                };
                sign_key_path = Some(PathBuf::from(v));
            }
            "--policy" => {
                i += 1;
                let Some(v) = args.get(i) else {
                    eprintln!("error: --policy requires strict|standard");
                    return ExitCode::from(2);
                };
                match v.parse::<PolicyProfile>() {
                    Ok(p) => policy = p,
                    Err(e) => {
                        eprintln!("error: {e}");
                        return ExitCode::from(2);
                    }
                }
            }
            flag if flag.starts_with('-') => {
                eprintln!("error: unknown flag `{flag}`");
                return ExitCode::from(2);
            }
            positional => {
                if dir.is_some() {
                    eprintln!("error: unexpected positional argument `{positional}`");
                    return ExitCode::from(2);
                }
                dir = Some(PathBuf::from(positional));
            }
        }
        i += 1;
    }

    let Some(dir) = dir else {
        eprintln!("error: missing <dir> argument");
        print_usage();
        return ExitCode::from(2);
    };

    if (receipt_path.is_some() || bundle_v2_path.is_some()) && sign_key_path.is_none() {
        eprintln!("error: --receipt / --bundle-v2 requires --sign-key <pkcs8-hex-file>");
        return ExitCode::from(2);
    }

    let config = ScanConfig {
        policy,
        ..ScanConfig::default()
    };

    let report = match scan_directory(&dir, &config) {
        Ok(r) => r,
        Err(e) => {
            eprintln!("error: scan failed: {e}");
            return ExitCode::from(1);
        }
    };

    let sarif = build_sarif(&report.findings);
    let sarif_digest = match sarif_sha256(&sarif) {
        Ok(d) => d,
        Err(e) => {
            eprintln!("error: failed to hash SARIF: {e}");
            return ExitCode::from(1);
        }
    };

    if let Some(ref sp) = sarif_path {
        if let Some(parent) = sp.parent()
            && !parent.as_os_str().is_empty()
            && let Err(e) = fs::create_dir_all(parent)
        {
            eprintln!("error: failed to create SARIF directory: {e}");
            return ExitCode::from(1);
        }
        match serde_json::to_string_pretty(&sarif) {
            Ok(json) => {
                if let Err(e) = fs::write(sp, json) {
                    eprintln!("error: failed to write SARIF: {e}");
                    return ExitCode::from(1);
                }
            }
            Err(e) => {
                eprintln!("error: failed to serialize SARIF: {e}");
                return ExitCode::from(1);
            }
        }
    }

    if let (Some(bp), Some(sk)) = (&bundle_v2_path, &sign_key_path) {
        let pkcs8 = match read_hex_key_file(sk) {
            Ok(b) => b,
            Err(e) => {
                eprintln!("error: failed to read signing key: {e}");
                return ExitCode::from(1);
            }
        };
        let bundle = match sign_verify_receipts_bundle_v2(
            &report,
            &sarif_digest,
            &pkcs8,
            &utc_now_rfc3339(),
        ) {
            Ok(b) => b,
            Err(e) => {
                eprintln!("error: failed to sign bundle-v2: {e}");
                return ExitCode::from(1);
            }
        };
        if let Some(parent) = bp.parent()
            && !parent.as_os_str().is_empty()
            && let Err(e) = fs::create_dir_all(parent)
        {
            eprintln!("error: failed to create bundle-v2 directory: {e}");
            return ExitCode::from(1);
        }
        match serde_json::to_string_pretty(&bundle) {
            Ok(json) => {
                if let Err(e) = fs::write(bp, json) {
                    eprintln!("error: failed to write bundle-v2: {e}");
                    return ExitCode::from(1);
                }
            }
            Err(e) => {
                eprintln!("error: failed to serialize bundle-v2: {e}");
                return ExitCode::from(1);
            }
        }
    }

    if let (Some(rp), Some(sk)) = (&receipt_path, &sign_key_path) {
        let pkcs8 = match read_hex_key_file(sk) {
            Ok(b) => b,
            Err(e) => {
                eprintln!("error: failed to read signing key: {e}");
                return ExitCode::from(1);
            }
        };
        let kp = match Ed25519KeyPair::from_pkcs8(&pkcs8) {
            Ok(k) => k,
            Err(_) => {
                eprintln!("error: invalid Ed25519 PKCS#8 private key");
                return ExitCode::from(1);
            }
        };
        let key_id = key_id_for_public_key(kp.public_key().as_ref());
        let stmt = build_statement(&report, sarif_digest.clone(), key_id);
        let envelope = match sign_statement(&stmt, &pkcs8) {
            Ok(env) => env,
            Err(e) => {
                eprintln!("error: failed to sign receipt: {e}");
                return ExitCode::from(1);
            }
        };
        if let Some(parent) = rp.parent()
            && !parent.as_os_str().is_empty()
            && let Err(e) = fs::create_dir_all(parent)
        {
            eprintln!("error: failed to create receipt directory: {e}");
            return ExitCode::from(1);
        }
        match serde_json::to_string_pretty(&envelope) {
            Ok(json) => {
                if let Err(e) = fs::write(rp, json) {
                    eprintln!("error: failed to write receipt: {e}");
                    return ExitCode::from(1);
                }
            }
            Err(e) => {
                eprintln!("error: failed to serialize receipt: {e}");
                return ExitCode::from(1);
            }
        }
    }

    let out = ScanCliOutput {
        root: report.root,
        policy: report.policy_profile,
        execution: report.verdict.execution,
        coverage: report.verdict.coverage,
        trust_tier: report.verdict.trust_tier,
        semantic: report.verdict.semantic,
        files_scanned: report.files_scanned,
        declarations_total: report.declarations.total,
        findings_count: report.findings.len(),
        sources_sha256: report.sources_sha256,
        sarif_sha256: sarif_digest,
        lean_toolchain: report.lean_toolchain,
        reasons: report.verdict.reasons,
        sarif_path: sarif_path.map(|p| p.display().to_string()),
        receipt_path: receipt_path.map(|p| p.display().to_string()),
    };

    match serde_json::to_string_pretty(&out) {
        Ok(s) => println!("{s}"),
        Err(e) => {
            eprintln!("error: failed to format output: {e}");
            return ExitCode::from(1);
        }
    }

    if out.trust_tier == TrustTier::T4IncompleteOrVacuous
        || out.execution != ExecutionStatus::Complete
    {
        ExitCode::from(1)
    } else {
        ExitCode::SUCCESS
    }
}

#[derive(Serialize)]
struct StatsCliOutput {
    source: String,
    policy: PolicyProfile,
    execution: ExecutionStatus,
    coverage: CoverageLevel,
    trust_tier: TrustTier,
    semantic: SemanticStatus,
    tests_extracted: usize,
    consistent: usize,
    one_tailed: usize,
    inconsistent: usize,
    decision_errors: usize,
    sources_sha256: String,
    sarif_sha256: String,
    checks_run: Vec<String>,
    checks_missing: Vec<String>,
    reasons: Vec<String>,
    sarif_path: Option<String>,
    receipt_path: Option<String>,
}

fn run_stats(args: &[String]) -> ExitCode {
    let mut target: Option<PathBuf> = None;
    let mut alpha = 0.05_f64;
    let mut policy = PolicyProfile::Strict;
    let mut sarif_path: Option<PathBuf> = None;
    let mut receipt_path: Option<PathBuf> = None;
    let mut sign_key_path: Option<PathBuf> = None;

    let mut i = 0;
    while i < args.len() {
        match args[i].as_str() {
            "--alpha" => {
                let Some(val) = args.get(i + 1) else {
                    eprintln!("error: --alpha requires a value");
                    return ExitCode::from(2);
                };
                alpha = match val.parse::<f64>() {
                    Ok(v) if v > 0.0 && v < 1.0 => v,
                    _ => {
                        eprintln!("error: invalid --alpha `{val}`");
                        return ExitCode::from(2);
                    }
                };
                i += 2;
            }
            "--policy" => {
                let Some(val) = args.get(i + 1) else {
                    eprintln!("error: --policy requires a value");
                    return ExitCode::from(2);
                };
                policy = match val.parse() {
                    Ok(p) => p,
                    Err(e) => {
                        eprintln!("error: {e}");
                        return ExitCode::from(2);
                    }
                };
                i += 2;
            }
            "--sarif" => {
                let Some(val) = args.get(i + 1) else {
                    eprintln!("error: --sarif requires a path");
                    return ExitCode::from(2);
                };
                sarif_path = Some(PathBuf::from(val));
                i += 2;
            }
            "--receipt" => {
                let Some(val) = args.get(i + 1) else {
                    eprintln!("error: --receipt requires a path");
                    return ExitCode::from(2);
                };
                receipt_path = Some(PathBuf::from(val));
                i += 2;
            }
            "--sign-key" => {
                let Some(val) = args.get(i + 1) else {
                    eprintln!("error: --sign-key requires a path");
                    return ExitCode::from(2);
                };
                sign_key_path = Some(PathBuf::from(val));
                i += 2;
            }
            other if !other.starts_with('-') && target.is_none() => {
                target = Some(PathBuf::from(other));
                i += 1;
            }
            other => {
                eprintln!("error: unexpected argument `{other}`");
                return ExitCode::from(2);
            }
        }
    }

    let Some(path) = target else {
        eprintln!("error: missing input file");
        print_usage();
        return ExitCode::from(2);
    };

    let is_pdf = path
        .extension()
        .and_then(|e| e.to_str())
        .is_some_and(|e| e.eq_ignore_ascii_case("pdf"));

    let text = if is_pdf {
        match std::process::Command::new("pdftotext")
            .arg(&path)
            .arg("-")
            .output()
        {
            Ok(out) if out.status.success() => String::from_utf8_lossy(&out.stdout).into_owned(),
            _ => {
                eprintln!("error: failed to extract PDF text via `pdftotext`");
                return ExitCode::from(1);
            }
        }
    } else {
        match fs::read(&path) {
            Ok(bytes) => String::from_utf8_lossy(&bytes).into_owned(),
            Err(e) => {
                eprintln!("error: failed to read `{}`: {e}", path.display());
                return ExitCode::from(1);
            }
        }
    };

    let source_name = path.display().to_string();
    let (summary, report) = audit_text(&source_name, &text, alpha, policy);
    let sarif_log = build_sarif(&report.findings);
    let sarif_digest = match sarif_sha256(&sarif_log) {
        Ok(d) => d,
        Err(e) => {
            eprintln!("error: failed to hash SARIF: {e}");
            return ExitCode::from(1);
        }
    };

    if let Some(sp) = &sarif_path {
        match serde_json::to_string_pretty(&sarif_log) {
            Ok(json) => {
                if let Err(e) = fs::write(sp, json) {
                    eprintln!("error: failed to write SARIF: {e}");
                    return ExitCode::from(1);
                }
            }
            Err(e) => {
                eprintln!("error: failed to serialize SARIF: {e}");
                return ExitCode::from(1);
            }
        }
    }

    if let Some(rp) = &receipt_path {
        let Some(sk) = &sign_key_path else {
            eprintln!("error: --receipt requires --sign-key <pkcs8-hex-file>");
            return ExitCode::from(2);
        };
        let pkcs8 = match read_hex_key_file(sk) {
            Ok(b) => b,
            Err(e) => {
                eprintln!("error: failed to read --sign-key: {e}");
                return ExitCode::from(1);
            }
        };
        let kp = match Ed25519KeyPair::from_pkcs8(&pkcs8) {
            Ok(k) => k,
            Err(_) => {
                eprintln!("error: invalid Ed25519 PKCS#8 private key");
                return ExitCode::from(1);
            }
        };
        let key_id = key_id_for_public_key(kp.public_key().as_ref());
        let stmt = build_statement(&report, sarif_digest.clone(), key_id);
        let env = match sign_statement(&stmt, &pkcs8) {
            Ok(e) => e,
            Err(e) => {
                eprintln!("error: failed to sign receipt: {e}");
                return ExitCode::from(1);
            }
        };
        match serde_json::to_string_pretty(&env) {
            Ok(json) => {
                if let Err(e) = fs::write(rp, json) {
                    eprintln!("error: failed to write receipt: {e}");
                    return ExitCode::from(1);
                }
            }
            Err(e) => {
                eprintln!("error: failed to serialize receipt: {e}");
                return ExitCode::from(1);
            }
        }
    }

    let out = StatsCliOutput {
        source: source_name,
        policy: report.policy_profile,
        execution: report.verdict.execution,
        coverage: report.verdict.coverage,
        trust_tier: report.verdict.trust_tier,
        semantic: report.verdict.semantic,
        tests_extracted: summary.tests_extracted,
        consistent: summary.consistent,
        one_tailed: summary.one_tailed,
        inconsistent: summary.inconsistent,
        decision_errors: summary.decision_errors,
        sources_sha256: report.sources_sha256,
        sarif_sha256: sarif_digest,
        checks_run: report.verdict.checks_run,
        checks_missing: report.verdict.checks_missing,
        reasons: report.verdict.reasons,
        sarif_path: sarif_path.map(|p| p.display().to_string()),
        receipt_path: receipt_path.map(|p| p.display().to_string()),
    };

    match serde_json::to_string_pretty(&out) {
        Ok(s) => println!("{s}"),
        Err(e) => {
            eprintln!("error: failed to format output: {e}");
            return ExitCode::from(1);
        }
    }

    if out.trust_tier == TrustTier::T4IncompleteOrVacuous {
        ExitCode::from(1)
    } else {
        ExitCode::SUCCESS
    }
}

fn run_keygen(args: &[String]) -> ExitCode {
    let mut out_priv: Option<PathBuf> = None;
    let mut out_pub: Option<PathBuf> = None;

    let mut i = 0;
    while i < args.len() {
        match args[i].as_str() {
            "--out-priv" => {
                i += 1;
                let Some(v) = args.get(i) else {
                    eprintln!("error: --out-priv requires a path");
                    return ExitCode::from(2);
                };
                out_priv = Some(PathBuf::from(v));
            }
            "--out-pub" => {
                i += 1;
                let Some(v) = args.get(i) else {
                    eprintln!("error: --out-pub requires a path");
                    return ExitCode::from(2);
                };
                out_pub = Some(PathBuf::from(v));
            }
            other => {
                eprintln!("error: unknown argument `{other}`");
                return ExitCode::from(2);
            }
        }
        i += 1;
    }

    let (Some(out_priv), Some(out_pub)) = (out_priv, out_pub) else {
        eprintln!("error: keygen requires --out-priv <path> and --out-pub <path>");
        return ExitCode::from(2);
    };

    match keygen_to_files(&out_priv, &out_pub) {
        Ok(key_id) => {
            let out = KeygenCliOutput {
                key_id,
                priv_path: out_priv.display().to_string(),
                pub_path: out_pub.display().to_string(),
            };
            println!(
                "{}",
                serde_json::to_string_pretty(&out).expect("serializing keygen output")
            );
            ExitCode::SUCCESS
        }
        Err(e) => {
            eprintln!("error: keygen failed: {e}");
            ExitCode::from(1)
        }
    }
}

fn run_verify(args: &[String]) -> ExitCode {
    let mut receipt_path: Option<PathBuf> = None;
    let mut pub_key_path: Option<PathBuf> = None;
    let mut require_coverage: Option<CoverageLevel> = None;
    let mut require_max_tier: Option<TrustTier> = None;

    let mut i = 0;
    while i < args.len() {
        match args[i].as_str() {
            "--pub-key" => {
                i += 1;
                let Some(v) = args.get(i) else {
                    eprintln!("error: --pub-key requires a path");
                    return ExitCode::from(2);
                };
                pub_key_path = Some(PathBuf::from(v));
            }
            "--require-coverage" => {
                i += 1;
                let Some(v) = args.get(i) else {
                    eprintln!("error: --require-coverage requires static|extracted|kernel|multi");
                    return ExitCode::from(2);
                };
                match v.parse::<CoverageLevel>() {
                    Ok(c) => require_coverage = Some(c),
                    Err(e) => {
                        eprintln!("error: {e}");
                        return ExitCode::from(2);
                    }
                }
            }
            "--require-max-tier" => {
                i += 1;
                let Some(v) = args.get(i) else {
                    eprintln!("error: --require-max-tier requires T0..T4");
                    return ExitCode::from(2);
                };
                match v.parse::<TrustTier>() {
                    Ok(t) => require_max_tier = Some(t),
                    Err(e) => {
                        eprintln!("error: {e}");
                        return ExitCode::from(2);
                    }
                }
            }
            flag if flag.starts_with('-') => {
                eprintln!("error: unknown flag `{flag}`");
                return ExitCode::from(2);
            }
            positional => {
                if receipt_path.is_some() {
                    eprintln!("error: unexpected positional argument `{positional}`");
                    return ExitCode::from(2);
                }
                receipt_path = Some(PathBuf::from(positional));
            }
        }
        i += 1;
    }

    let (Some(receipt_path), Some(pub_key_path)) = (receipt_path, pub_key_path) else {
        eprintln!("error: verify requires <receipt.json> and --pub-key <path>");
        return ExitCode::from(2);
    };

    let receipt_raw = match fs::read_to_string(&receipt_path) {
        Ok(s) => s,
        Err(e) => {
            eprintln!("error: failed to read receipt: {e}");
            return ExitCode::from(1);
        }
    };
    let envelope: DsseEnvelope = match serde_json::from_str(&receipt_raw) {
        Ok(env) => env,
        Err(e) => {
            eprintln!("error: failed to parse DSSE receipt JSON: {e}");
            return ExitCode::from(1);
        }
    };
    let pub_key = match read_hex_key_file(&pub_key_path) {
        Ok(b) => b,
        Err(e) => {
            eprintln!("error: failed to read public key: {e}");
            return ExitCode::from(1);
        }
    };

    let req = VerifyRequirements {
        require_coverage,
        require_max_tier,
    };
    let report = verify_receipt(&envelope, &pub_key, &req);
    println!(
        "{}",
        serde_json::to_string_pretty(&report).expect("serializing verification report")
    );

    if report.verified {
        ExitCode::SUCCESS
    } else {
        ExitCode::from(1)
    }
}

fn default_lean_bin() -> PathBuf {
    if cfg!(windows) {
        PathBuf::from("lean.exe")
    } else {
        PathBuf::from("lean")
    }
}

fn default_cp_extract_path() -> PathBuf {
    let cwd_candidate = PathBuf::from("lean").join("CpExtract.lean");
    if cwd_candidate.is_file() {
        return cwd_candidate;
    }
    if let Ok(exe) = env::current_exe() {
        for ancestor in exe.ancestors() {
            let cand = ancestor.join("lean").join("CpExtract.lean");
            if cand.is_file() {
                return cand;
            }
        }
    }
    cwd_candidate
}

fn run_audit(args: &[String]) -> ExitCode {
    let mut dir: Option<PathBuf> = None;
    let mut trusted_local = false;
    let mut sandbox_bwrap = false;
    let mut lean_bin: Option<PathBuf> = None;
    let mut cp_extract_path: Option<PathBuf> = None;
    let mut nanoda_bin: Option<PathBuf> = None;
    let mut leanchecker_bin: Option<PathBuf> = None;
    let mut export_file: Option<PathBuf> = None;
    let mut kernel_timeout = DEFAULT_KERNEL_TIMEOUT;
    let mut sarif_path: Option<PathBuf> = None;
    let mut receipt_path: Option<PathBuf> = None;
    let mut bundle_v2_path: Option<PathBuf> = None;
    let mut sign_key_path: Option<PathBuf> = None;
    let mut policy = PolicyProfile::Strict;

    let mut i = 0;
    while i < args.len() {
        match args[i].as_str() {
            "--trusted-local" => trusted_local = true,
            "--sandbox-bwrap" => sandbox_bwrap = true,
            "--lean-bin" => {
                i += 1;
                let Some(v) = args.get(i) else {
                    eprintln!("error: --lean-bin requires a path");
                    return ExitCode::from(2);
                };
                lean_bin = Some(PathBuf::from(v));
            }
            "--cp-extract" => {
                i += 1;
                let Some(v) = args.get(i) else {
                    eprintln!("error: --cp-extract requires a path");
                    return ExitCode::from(2);
                };
                cp_extract_path = Some(PathBuf::from(v));
            }
            "--nanoda-bin" => {
                i += 1;
                let Some(v) = args.get(i) else {
                    eprintln!("error: --nanoda-bin requires a path");
                    return ExitCode::from(2);
                };
                nanoda_bin = Some(PathBuf::from(v));
            }
            "--leanchecker-bin" => {
                i += 1;
                let Some(v) = args.get(i) else {
                    eprintln!("error: --leanchecker-bin requires a path");
                    return ExitCode::from(2);
                };
                leanchecker_bin = Some(PathBuf::from(v));
            }
            "--export-file" => {
                i += 1;
                let Some(v) = args.get(i) else {
                    eprintln!("error: --export-file requires a path");
                    return ExitCode::from(2);
                };
                export_file = Some(PathBuf::from(v));
            }
            "--kernel-timeout" => {
                i += 1;
                let Some(v) = args.get(i) else {
                    eprintln!("error: --kernel-timeout requires seconds (> 0)");
                    return ExitCode::from(2);
                };
                match v.parse::<u64>() {
                    Ok(secs) if secs > 0 => {
                        kernel_timeout = std::time::Duration::from_secs(secs);
                    }
                    _ => {
                        eprintln!("error: invalid --kernel-timeout `{v}` (expected integer > 0)");
                        return ExitCode::from(2);
                    }
                }
            }
            "--sarif" => {
                i += 1;
                let Some(v) = args.get(i) else {
                    eprintln!("error: --sarif requires a path");
                    return ExitCode::from(2);
                };
                sarif_path = Some(PathBuf::from(v));
            }
            "--receipt" => {
                i += 1;
                let Some(v) = args.get(i) else {
                    eprintln!("error: --receipt requires a path");
                    return ExitCode::from(2);
                };
                receipt_path = Some(PathBuf::from(v));
            }
            "--bundle-v2" => {
                i += 1;
                let Some(v) = args.get(i) else {
                    eprintln!("error: --bundle-v2 requires a path");
                    return ExitCode::from(2);
                };
                bundle_v2_path = Some(PathBuf::from(v));
            }
            "--sign-key" => {
                i += 1;
                let Some(v) = args.get(i) else {
                    eprintln!("error: --sign-key requires a path");
                    return ExitCode::from(2);
                };
                sign_key_path = Some(PathBuf::from(v));
            }
            "--policy" => {
                i += 1;
                let Some(v) = args.get(i) else {
                    eprintln!("error: --policy requires strict|standard");
                    return ExitCode::from(2);
                };
                match v.parse::<PolicyProfile>() {
                    Ok(p) => policy = p,
                    Err(e) => {
                        eprintln!("error: {e}");
                        return ExitCode::from(2);
                    }
                }
            }
            flag if flag.starts_with('-') => {
                eprintln!("error: unknown flag `{flag}`");
                return ExitCode::from(2);
            }
            positional => {
                if dir.is_some() {
                    eprintln!("error: unexpected positional argument `{positional}`");
                    return ExitCode::from(2);
                }
                dir = Some(PathBuf::from(positional));
            }
        }
        i += 1;
    }

    let Some(dir) = dir else {
        eprintln!("error: missing <dir> argument");
        print_usage();
        return ExitCode::from(2);
    };

    if trusted_local && sandbox_bwrap {
        eprintln!("error: --trusted-local and --sandbox-bwrap are mutually exclusive");
        return ExitCode::from(2);
    }

    if (receipt_path.is_some() || bundle_v2_path.is_some()) && sign_key_path.is_none() {
        eprintln!("error: --receipt / --bundle-v2 requires --sign-key <pkcs8-hex-file>");
        return ExitCode::from(2);
    }

    let mode = if trusted_local {
        ExecutionMode::TrustedLocal
    } else if sandbox_bwrap {
        ExecutionMode::BwrapSandbox
    } else {
        ExecutionMode::Refused
    };

    let extract_cfg = ExtractConfig {
        mode,
        lean_bin: lean_bin.unwrap_or_else(default_lean_bin),
        cp_extract_path: cp_extract_path.unwrap_or_else(default_cp_extract_path),
        timeout_per_file: DEFAULT_EXTRACT_TIMEOUT,
    };

    // Enforce Astra C3 fail-closed guard before touching Lean or returning any verdict.
    if mode == ExecutionMode::Refused {
        if let Err(e) = run_cp_extract(&dir, &extract_cfg) {
            eprintln!("error: {e}");
        }
        return ExitCode::from(2);
    }

    // 1. Static scanner (CP001..CP005).
    let scan_cfg = ScanConfig {
        policy,
        ..ScanConfig::default()
    };
    let mut report = match scan_directory(&dir, &scan_cfg) {
        Ok(r) => r,
        Err(e) => {
            eprintln!("error: static scan failed: {e}");
            return ExitCode::from(1);
        }
    };

    // 2. Lean 4 AST/kernel extractor (CpExtract.lean).
    let extract_report = match run_cp_extract(&dir, &extract_cfg) {
        Ok(r) => r,
        Err(ExtractError::RefusedWithoutMode) => {
            eprintln!("error: {}", ExtractError::RefusedWithoutMode);
            return ExitCode::from(2);
        }
        Err(e) => {
            eprintln!("error: CpExtract failed: {e}");
            return ExitCode::from(1);
        }
    };

    let extract_eval = evaluate_extract_report(&extract_report, policy);

    // Combine static and extracted signals.
    let mut all_signals: Vec<(SignalClass, String)> = report
        .findings
        .iter()
        .map(|f| {
            let class = classify_signal(&f.rule_id, &f.code, policy);
            (class, format!("{}:{}:{}", f.rule_id, f.code, f.file))
        })
        .collect();
    all_signals.extend(extract_eval.signals.clone());
    report.findings.extend(extract_eval.findings);

    let mut checks_run: BTreeSet<String> = report.verdict.checks_run.iter().cloned().collect();
    checks_run.insert("cp_extract_lean4_ast".to_string());
    let mut checks_missing: BTreeSet<String> = BTreeSet::new();
    // Astra D3: CpExtract verifies AST/axioms/vacuity, NOT paper-to-Lean semantic alignment.
    checks_missing.insert("semantic_alignment_paper_to_lean".to_string());
    if report.lean_toolchain.is_none() {
        checks_missing.insert("CP001_toolchain_cve_check".to_string());
    }

    // 3. Optional independent multi-kernel replay (`leanchecker` + `nanoda_bin`).
    let leanchecker_verdict: Option<KernelVerdict> = leanchecker_bin.as_ref().map(|bin| {
        let modules: Vec<String> = report.imports.direct.keys().cloned().collect();
        run_leanchecker(bin, &dir, &modules, kernel_timeout)
    });

    let nanoda_verdict: Option<KernelVerdict> = nanoda_bin.as_ref().map(|bin| {
        let exp = export_file
            .clone()
            .unwrap_or_else(|| dir.join("export.out"));
        let expected_theorems: Vec<String> = extract_report
            .declarations
            .iter()
            .filter(|d| d.kind == "theorem")
            .map(|d| d.name.clone())
            .collect();
        run_nanoda(bin, &exp, &expected_theorems, kernel_timeout)
    });

    let mut revalidated_on_patched_kernel = false;
    let final_verdict: PolicyVerdict = if leanchecker_verdict.is_some() || nanoda_verdict.is_some() {
        let non_toolchain_t4 = all_signals.iter().any(|(c, r)| {
            *c == SignalClass::T4Blocking && !r.starts_with("CP001:VULNERABLE_KERNEL")
        }) || matches!(
            extract_eval.semantic,
            SemanticStatus::Refuted | SemanticStatus::Vacuous
        );
        let has_t3 = all_signals.iter().any(|(c, _)| *c == SignalClass::T3ExtendedTcb);
        let has_t2 = all_signals
            .iter()
            .any(|(c, _)| *c == SignalClass::T2ConditionalAxiom);
        let toolchain_ver = report
            .lean_toolchain
            .as_deref()
            .and_then(parse_lean_toolchain_version);

        let rec = reconcile_kernels(
            leanchecker_verdict.as_ref(),
            nanoda_verdict.as_ref(),
            non_toolchain_t4,
            has_t3,
            has_t2,
            toolchain_ver,
            false,
        );
        revalidated_on_patched_kernel = rec.revalidated_on_patched_kernel;

        if rec.execution == ExecutionStatus::KernelDisagreement {
            report.findings.push(Finding {
                rule_id: "CP007".to_string(),
                code: "KERNEL_DISAGREEMENT".to_string(),
                severity: Severity::Error,
                file: ".".to_string(),
                line: 1,
                column: 1,
                message: "Independent kernels disagreed (Astra S5 fail-closed)".to_string(),
            });
        }
        if let Some(KernelVerdict::Fail(msg)) = &leanchecker_verdict {
            report.findings.push(Finding {
                rule_id: "CP007".to_string(),
                code: "KERNEL_REJECT".to_string(),
                severity: Severity::Error,
                file: ".".to_string(),
                line: 1,
                column: 1,
                message: format!("leanchecker rejected: {msg}"),
            });
        }
        if let Some(KernelVerdict::Fail(msg)) = &nanoda_verdict {
            report.findings.push(Finding {
                rule_id: "CP007".to_string(),
                code: "KERNEL_REJECT".to_string(),
                severity: Severity::Error,
                file: ".".to_string(),
                line: 1,
                column: 1,
                message: format!("nanoda_bin rejected: {msg}"),
            });
        }

        for c in rec.checks_run {
            checks_run.insert(c);
        }
        for c in rec.checks_missing {
            checks_missing.insert(c);
        }
        let mut reasons_set: BTreeSet<String> =
            all_signals.iter().map(|(_, r)| r.clone()).collect();
        for r in rec.reasons {
            reasons_set.insert(r);
        }
        if extract_eval.semantic == SemanticStatus::Refuted {
            reasons_set.insert("semantic_status:refuted".to_string());
        } else if extract_eval.semantic == SemanticStatus::Vacuous {
            reasons_set.insert("semantic_status:vacuous".to_string());
        }

        let execution = if rec.execution != ExecutionStatus::Complete {
            rec.execution
        } else {
            extract_report.execution
        };

        PolicyVerdict {
            execution,
            coverage: rec.coverage,
            trust_tier: rec.trust_tier,
            semantic: extract_eval.semantic,
            reasons: reasons_set.into_iter().collect(),
            checks_run: checks_run.into_iter().collect(),
            checks_missing: checks_missing.into_iter().collect(),
        }
    } else {
        checks_missing.insert("independent_kernel_replay:leanchecker".to_string());
        checks_missing.insert("independent_kernel_replay:nanoda_bin".to_string());
        evaluate_policy(
            extract_report.execution,
            CoverageLevel::Extracted,
            extract_eval.semantic,
            policy,
            &all_signals,
            checks_run.into_iter().collect(),
            checks_missing.into_iter().collect(),
        )
    };

    report.findings.sort_by(|a, b| {
        a.file
            .cmp(&b.file)
            .then_with(|| a.line.cmp(&b.line))
            .then_with(|| a.column.cmp(&b.column))
            .then_with(|| a.rule_id.cmp(&b.rule_id))
            .then_with(|| a.code.cmp(&b.code))
    });
    report.verdict = final_verdict;

    let sarif = build_sarif(&report.findings);
    let sarif_digest = match sarif_sha256(&sarif) {
        Ok(d) => d,
        Err(e) => {
            eprintln!("error: failed to hash SARIF: {e}");
            return ExitCode::from(1);
        }
    };

    if let Some(ref sp) = sarif_path {
        if let Some(parent) = sp.parent()
            && !parent.as_os_str().is_empty()
            && let Err(e) = fs::create_dir_all(parent)
        {
            eprintln!("error: failed to create SARIF directory: {e}");
            return ExitCode::from(1);
        }
        match serde_json::to_string_pretty(&sarif) {
            Ok(json) => {
                if let Err(e) = fs::write(sp, json) {
                    eprintln!("error: failed to write SARIF: {e}");
                    return ExitCode::from(1);
                }
            }
            Err(e) => {
                eprintln!("error: failed to serialize SARIF: {e}");
                return ExitCode::from(1);
            }
        }
    }

    if let (Some(bp), Some(sk)) = (&bundle_v2_path, &sign_key_path) {
        let pkcs8 = match read_hex_key_file(sk) {
            Ok(b) => b,
            Err(e) => {
                eprintln!("error: failed to read signing key: {e}");
                return ExitCode::from(1);
            }
        };
        let bundle = match sign_verify_receipts_bundle_v2(
            &report,
            &sarif_digest,
            &pkcs8,
            &utc_now_rfc3339(),
        ) {
            Ok(b) => b,
            Err(e) => {
                eprintln!("error: failed to sign bundle-v2: {e}");
                return ExitCode::from(1);
            }
        };
        if let Some(parent) = bp.parent()
            && !parent.as_os_str().is_empty()
            && let Err(e) = fs::create_dir_all(parent)
        {
            eprintln!("error: failed to create bundle-v2 directory: {e}");
            return ExitCode::from(1);
        }
        match serde_json::to_string_pretty(&bundle) {
            Ok(json) => {
                if let Err(e) = fs::write(bp, json) {
                    eprintln!("error: failed to write bundle-v2: {e}");
                    return ExitCode::from(1);
                }
            }
            Err(e) => {
                eprintln!("error: failed to serialize bundle-v2: {e}");
                return ExitCode::from(1);
            }
        }
    }

    if let (Some(rp), Some(sk)) = (&receipt_path, &sign_key_path) {
        let pkcs8 = match read_hex_key_file(sk) {
            Ok(b) => b,
            Err(e) => {
                eprintln!("error: failed to read signing key: {e}");
                return ExitCode::from(1);
            }
        };
        let kp = match Ed25519KeyPair::from_pkcs8(&pkcs8) {
            Ok(k) => k,
            Err(_) => {
                eprintln!("error: invalid Ed25519 PKCS#8 private key");
                return ExitCode::from(1);
            }
        };
        let key_id = key_id_for_public_key(kp.public_key().as_ref());
        let stmt = build_statement(&report, sarif_digest.clone(), key_id);
        let envelope = match sign_statement(&stmt, &pkcs8) {
            Ok(env) => env,
            Err(e) => {
                eprintln!("error: failed to sign receipt: {e}");
                return ExitCode::from(1);
            }
        };
        if let Some(parent) = rp.parent()
            && !parent.as_os_str().is_empty()
            && let Err(e) = fs::create_dir_all(parent)
        {
            eprintln!("error: failed to create receipt directory: {e}");
            return ExitCode::from(1);
        }
        match serde_json::to_string_pretty(&envelope) {
            Ok(json) => {
                if let Err(e) = fs::write(rp, json) {
                    eprintln!("error: failed to write receipt: {e}");
                    return ExitCode::from(1);
                }
            }
            Err(e) => {
                eprintln!("error: failed to serialize receipt: {e}");
                return ExitCode::from(1);
            }
        }
    }

    let out = AuditCliOutput {
        root: report.root,
        policy: report.policy_profile,
        execution_mode: mode,
        execution: report.verdict.execution,
        coverage: report.verdict.coverage,
        trust_tier: report.verdict.trust_tier,
        semantic: report.verdict.semantic,
        files_scanned: report.files_scanned,
        declarations_extracted: extract_report.decl_count,
        theorems_extracted: extract_report.theorem_count,
        empty_target: extract_report.empty_target,
        findings_count: report.findings.len(),
        revalidated_on_patched_kernel,
        sources_sha256: report.sources_sha256,
        sarif_sha256: sarif_digest,
        lean_toolchain: report.lean_toolchain,
        checks_run: report.verdict.checks_run,
        checks_missing: report.verdict.checks_missing,
        reasons: report.verdict.reasons,
        declarations: extract_report.declarations,
        sarif_path: sarif_path.map(|p| p.display().to_string()),
        receipt_path: receipt_path.map(|p| p.display().to_string()),
    };

    match serde_json::to_string_pretty(&out) {
        Ok(s) => println!("{s}"),
        Err(e) => {
            eprintln!("error: failed to format output: {e}");
            return ExitCode::from(1);
        }
    }

    if out.trust_tier == TrustTier::T4IncompleteOrVacuous
        || out.execution != ExecutionStatus::Complete
    {
        ExitCode::from(1)
    } else {
        ExitCode::SUCCESS
    }
}
