//! Fail-closed multi-kernel runner (`nanoda_bin` + `leanchecker`) and reconciliation.
//!
//! Inspired by `refinement-gate/src/nanoda_runner.rs`:
//! - Strict `AxiomZero` JSON config for `nanoda_bin` (`unpermitted_axiom_hard_error: true`,
//!   `unknown_pp_declar_hard_error: true`, verified `pp_output_path` so only `theorem` passes).
//! - Bounded timeout execution with zero error leak.
//! - Multi-kernel reconciliation enforcing Astra S5 (`KernelDisagreement` -> `T4`).

use crate::extract::STANDARD_AXIOMS;
use crate::policy::{CoverageLevel, ExecutionStatus, TrustTier};
use crate::scan::MIN_SAFE_LEAN_VERSION;
use serde::{Deserialize, Serialize};
use serde_json::json;
use std::collections::{BTreeSet, VecDeque};
use std::fs;
use std::io::Read;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::sync::atomic::{AtomicU64, Ordering};
use std::thread;
use std::time::{Duration, Instant};

/// Default timeout per external kernel invocation.
pub const DEFAULT_KERNEL_TIMEOUT: Duration = Duration::from_secs(120);

const BANNED_AXIOMS: &[&str] = &[
    "sorryAx",
    "Lean.ofReduceBool",
    "Lean.ofReduceNat",
    "Lean.trustCompiler",
];

static KERNEL_TMP_SEQ: AtomicU64 = AtomicU64::new(0);

/// Outcome of a single independent kernel check.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "status", content = "detail", rename_all = "snake_case")]
pub enum KernelVerdict {
    Pass,
    Fail(String),
    Inconclusive(String),
    Timeout,
}

/// Result of reconciling `leanchecker` + `nanoda_bin` with extractor & toolchain state.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct KernelReconciliation {
    pub execution: ExecutionStatus,
    pub coverage: CoverageLevel,
    pub trust_tier: TrustTier,
    pub revalidated_on_patched_kernel: bool,
    pub reasons: Vec<String>,
    pub checks_run: Vec<String>,
    pub checks_missing: Vec<String>,
}

fn excerpt(s: &str, max_chars: usize) -> String {
    let trimmed = s.trim();
    if trimmed.chars().count() <= max_chars {
        trimmed.to_string()
    } else {
        let mut out: String = trimmed.chars().take(max_chars).collect();
        out.push_str("...");
        out
    }
}

struct ScopedTempDir {
    path: PathBuf,
}

impl ScopedTempDir {
    fn new(prefix: &str) -> Result<Self, String> {
        let seq = KERNEL_TMP_SEQ.fetch_add(1, Ordering::Relaxed);
        let pid = std::process::id();
        let path = std::env::temp_dir().join(format!("counterproof_{prefix}_{pid}_{seq}"));
        let _ = fs::remove_dir_all(&path);
        fs::create_dir_all(&path)
            .map_err(|e| format!("failed to create temp dir {}: {e}", path.display()))?;
        Ok(Self { path })
    }

    fn path(&self) -> &Path {
        &self.path
    }
}

impl Drop for ScopedTempDir {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.path);
    }
}

enum ProcessOutcome {
    Finished {
        success: bool,
        stdout: String,
        stderr: String,
    },
    TimedOut,
}

fn run_bounded(cmd: &mut Command, timeout: Duration) -> Result<ProcessOutcome, String> {
    cmd.stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped());
    let mut child = cmd
        .spawn()
        .map_err(|e| format!("failed to spawn process: {e}"))?;
    let mut stdout_pipe = child.stdout.take();
    let mut stderr_pipe = child.stderr.take();

    let out_handle = thread::spawn(move || {
        let mut buf = Vec::new();
        if let Some(ref mut p) = stdout_pipe {
            let _ = p.read_to_end(&mut buf);
        }
        String::from_utf8_lossy(&buf).into_owned()
    });
    let err_handle = thread::spawn(move || {
        let mut buf = Vec::new();
        if let Some(ref mut p) = stderr_pipe {
            let _ = p.read_to_end(&mut buf);
        }
        String::from_utf8_lossy(&buf).into_owned()
    });

    let start = Instant::now();
    let status = loop {
        match child.try_wait() {
            Ok(Some(s)) => break Some(s),
            Ok(None) => {
                if start.elapsed() >= timeout {
                    let _ = child.kill();
                    let _ = child.wait();
                    break None;
                }
                thread::sleep(Duration::from_millis(15));
            }
            Err(e) => {
                let _ = child.kill();
                return Err(format!("wait error: {e}"));
            }
        }
    };

    let stdout = out_handle.join().unwrap_or_default();
    let stderr = err_handle.join().unwrap_or_default();

    match status {
        Some(s) => Ok(ProcessOutcome::Finished {
            success: s.success(),
            stdout,
            stderr,
        }),
        None => Ok(ProcessOutcome::TimedOut),
    }
}

/// Build the strict `nanoda_bin` JSON configuration requiring `expected_theorems`.
pub fn build_nanoda_config(
    export_file_path: &str,
    expected_theorems: &[String],
    pp_output_path: Option<&str>,
) -> serde_json::Value {
    let mut cfg = json!({
        "export_file_path": export_file_path,
        "use_stdin": false,
        "permitted_axioms": STANDARD_AXIOMS,
        "unpermitted_axiom_hard_error": true,
        "nat_extension": true,
        "string_extension": true,
        "pp_declars": expected_theorems,
        "unknown_pp_declar_hard_error": true,
        "pp_to_stdout": false,
        "print_axioms": false,
        "print_success_message": true
    });
    if let Some(pp_out) = pp_output_path {
        cfg["pp_output_path"] = json!(pp_out);
    }
    cfg
}

/// Validate that `expected_theorems` is non-empty and names unique non-axiom declarations.
pub fn validate_expected_theorems(expected_theorems: &[String]) -> Result<(), String> {
    if expected_theorems.is_empty() {
        return Err("empty expected_theorems list refused (fail-closed)".to_string());
    }
    let mut seen = BTreeSet::new();
    for name in expected_theorems {
        if name.trim().is_empty() || name.trim() != name || name.chars().any(char::is_control) {
            return Err(format!(
                "invalid expected theorem name `{}` refused (fail-closed)",
                excerpt(name, 120)
            ));
        }
        if STANDARD_AXIOMS.contains(&name.as_str()) || BANNED_AXIOMS.contains(&name.as_str()) {
            return Err(format!(
                "axiom `{name}` cannot be used as an expected theorem (fail-closed)"
            ));
        }
        if !seen.insert(name.as_str()) {
            return Err(format!(
                "duplicate expected theorem `{name}` refused (fail-closed)"
            ));
        }
    }
    Ok(())
}

fn is_export_parse_error(stderr: &str) -> bool {
    let Some(first) = stderr.lines().map(str::trim).find(|l| !l.is_empty()) else {
        return false;
    };
    let Some((_, position)) = first.rsplit_once(" at line ") else {
        return false;
    };
    let is_number = |s: &str| !s.is_empty() && s.bytes().all(|b| b.is_ascii_digit());
    first.starts_with("Error: ")
        && position
            .split_once(" column ")
            .is_some_and(|(line, column)| is_number(line) && is_number(column))
}

fn fully_checked_declarations(stdout: &str) -> Option<u64> {
    stdout
        .trim()
        .strip_prefix("Checked ")?
        .strip_suffix(" declarations with no errors")?
        .parse()
        .ok()
}

/// Verify that `nanoda_bin` pretty-printed exactly `expected_count` `theorem` declarations.
pub fn verify_nanoda_pp_theorems(pp_output: &str, expected_count: usize) -> KernelVerdict {
    const NON_THEOREM_PREFIXES: &[&str] = &[
        "def ",
        "axiom ",
        "opaque ",
        "inductive ",
        "constructor ",
        "recursor ",
        "Quotient primitive ",
    ];
    let normalized = pp_output.replace("\r\n", "\n");
    let blocks: Vec<&str> = normalized
        .split("\n\n")
        .map(str::trim)
        .filter(|b| !b.is_empty())
        .collect();
    if blocks.is_empty() {
        return KernelVerdict::Inconclusive(
            "nanoda_bin produced no pretty-printed theorem output (fail-closed)".to_string(),
        );
    }
    let mut theorem_count = 0usize;
    for block in blocks {
        if block.starts_with("theorem ") {
            theorem_count += 1;
        } else if NON_THEOREM_PREFIXES.iter().any(|p| block.starts_with(p)) {
            return KernelVerdict::Fail(format!(
                "expected theorem was not exported as a theorem: {}",
                excerpt(block, 200)
            ));
        } else {
            return KernelVerdict::Inconclusive(format!(
                "unexpected nanoda_bin pretty-printer output (fail-closed): {}",
                excerpt(block, 200)
            ));
        }
    }
    if theorem_count != expected_count {
        return KernelVerdict::Inconclusive(format!(
            "nanoda_bin pretty-printed {theorem_count} theorem(s), expected {expected_count} (fail-closed)"
        ));
    }
    KernelVerdict::Pass
}

/// Classify raw `nanoda_bin` stdout/stderr into a fail-closed `KernelVerdict`.
pub fn classify_nanoda_output(exit_success: bool, stdout: &str, stderr: &str) -> KernelVerdict {
    const REJECTIONS: &[&str] = &[
        "unpermitted axiom",
        "unknown axiom",
        "sorryax",
        "trustcompiler",
        "type error",
        "typecheck",
    ];
    let combined = format!("{stdout}\n{stderr}");
    let first_line = combined
        .lines()
        .map(str::trim)
        .find(|l| !l.is_empty())
        .unwrap_or("nanoda_bin printed nothing");
    let summary = excerpt(first_line, 240);

    let checked_nothing = stdout.trim().starts_with("Checked 0 declarations");
    if checked_nothing || (!exit_success && is_export_parse_error(stderr)) {
        return KernelVerdict::Inconclusive(format!(
            "nanoda_bin inconclusive (fail-closed): {summary}"
        ));
    }

    if exit_success && fully_checked_declarations(stdout).is_some_and(|n| n > 0) {
        return KernelVerdict::Pass;
    }

    if !exit_success
        && first_line
            .starts_with("Error: these pp_declars were not found in the exported environment:")
    {
        return KernelVerdict::Fail(format!("expected theorem missing in Lean 4 export: {summary}"));
    }

    let lower = combined
        .to_ascii_lowercase()
        .replace("no typechecker errors", "");
    if REJECTIONS.iter().any(|r| lower.contains(r)) {
        return KernelVerdict::Fail(format!("nanoda_bin rejected export: {summary}"));
    }

    KernelVerdict::Inconclusive(format!("nanoda_bin inconclusive (fail-closed): {summary}"))
}

fn export_is_blank(path: &Path) -> Result<bool, String> {
    let mut file = fs::File::open(path)
        .map_err(|e| format!("failed opening export file {}: {e}", path.display()))?;
    let mut buf = [0u8; 4096];
    loop {
        let n = file
            .read(&mut buf)
            .map_err(|e| format!("failed reading export file {}: {e}", path.display()))?;
        if n == 0 {
            return Ok(true);
        }
        if buf[..n].iter().any(|b| !b.is_ascii_whitespace()) {
            return Ok(false);
        }
    }
}

/// Run `nanoda_bin` on a Lean 4 `.export` file with strict config and bounded timeout.
pub fn run_nanoda(
    nanoda_bin: &Path,
    export_path: &Path,
    expected_theorems: &[String],
    timeout: Duration,
) -> KernelVerdict {
    if let Err(reason) = validate_expected_theorems(expected_theorems) {
        return KernelVerdict::Inconclusive(reason);
    }
    if !export_path.is_file() {
        return KernelVerdict::Inconclusive(format!(
            "export file does not exist: {}",
            export_path.display()
        ));
    }
    match export_is_blank(export_path) {
        Ok(true) => {
            return KernelVerdict::Inconclusive(
                "empty Lean 4 export file refused (fail-closed)".to_string(),
            );
        }
        Ok(false) => {}
        Err(e) => return KernelVerdict::Inconclusive(e),
    }

    let Some(export_str) = export_path.to_str() else {
        return KernelVerdict::Inconclusive("export path is not valid UTF-8".to_string());
    };
    let work = match ScopedTempDir::new("nanoda") {
        Ok(w) => w,
        Err(e) => return KernelVerdict::Inconclusive(e),
    };
    let pp_out_path = work.path().join("pp_out.txt");
    if let Err(e) = fs::write(&pp_out_path, "") {
        return KernelVerdict::Inconclusive(format!("failed creating pp_out.txt: {e}"));
    }
    let Some(pp_out_str) = pp_out_path.to_str() else {
        return KernelVerdict::Inconclusive("pp_out path is not valid UTF-8".to_string());
    };
    let cfg_path = work.path().join("config.json");
    let cfg = build_nanoda_config(export_str, expected_theorems, Some(pp_out_str));
    if let Err(e) = fs::write(&cfg_path, cfg.to_string()) {
        return KernelVerdict::Inconclusive(format!("failed writing nanoda config: {e}"));
    }

    let mut cmd = Command::new(nanoda_bin);
    cmd.arg(&cfg_path);
    match run_bounded(&mut cmd, timeout) {
        Ok(ProcessOutcome::TimedOut) => KernelVerdict::Timeout,
        Ok(ProcessOutcome::Finished {
            success,
            stdout,
            stderr,
        }) => {
            let verdict = classify_nanoda_output(success, &stdout, &stderr);
            if verdict != KernelVerdict::Pass {
                return verdict;
            }
            match fs::read_to_string(&pp_out_path) {
                Ok(pp_out) => verify_nanoda_pp_theorems(&pp_out, expected_theorems.len()),
                Err(_) => KernelVerdict::Inconclusive(
                    "failed reading nanoda_bin pretty-printer output (fail-closed)".to_string(),
                ),
            }
        }
        Err(e) => KernelVerdict::Inconclusive(format!("nanoda_bin launch error: {e}")),
    }
}

/// Run `leanchecker` on a target directory/module with bounded timeout.
pub fn run_leanchecker(
    leanchecker_bin: &Path,
    target_dir: &Path,
    module_names: &[String],
    timeout: Duration,
) -> KernelVerdict {
    if module_names.is_empty() {
        return KernelVerdict::Inconclusive(
            "leanchecker refused: zero modules to check (fail-closed)".to_string(),
        );
    }
    let mut cmd = Command::new(leanchecker_bin);
    cmd.current_dir(target_dir);
    let lake_paths = crate::extract::discover_lake_lean_paths(target_dir, None);
    if !lake_paths.is_empty() {
        let sep = if cfg!(windows) { ";" } else { ":" };
        let mut combined = lake_paths.join(sep);
        if let Ok(existing) = std::env::var("LEAN_PATH")
            && !existing.is_empty()
        {
            combined.push_str(sep);
            combined.push_str(&existing);
        }
        cmd.env("LEAN_PATH", combined);
    }
    for m in module_names {
        cmd.arg(m);
    }
    match run_bounded(&mut cmd, timeout) {
        Ok(ProcessOutcome::TimedOut) => KernelVerdict::Timeout,
        Ok(ProcessOutcome::Finished {
            success,
            stdout,
            stderr,
        }) => classify_leanchecker_output(success, &stdout, &stderr),
        Err(e) => KernelVerdict::Inconclusive(format!("leanchecker launch error: {e}")),
    }
}

/// Classify raw `leanchecker` stdout/stderr into a fail-closed `KernelVerdict`.
pub fn classify_leanchecker_output(exit_success: bool, stdout: &str, stderr: &str) -> KernelVerdict {
    let combined = format!("{stdout}\n{stderr}");
    let first_line = combined
        .lines()
        .map(str::trim)
        .find(|l| !l.is_empty())
        .unwrap_or("");
    let lower = combined.to_ascii_lowercase();

    if exit_success && !lower.contains("error:") && !lower.contains("kernel exception") {
        return KernelVerdict::Pass;
    }

    const KERNEL_FAIL_MARKERS: &[&str] = &[
        "found a problem in",
        "kernel",
        "type mismatch",
        "declaration",
        "environment",
        "unknown constant",
        "invalid",
        "sorry",
    ];
    if !exit_success && KERNEL_FAIL_MARKERS.iter().any(|m| lower.contains(m)) {
        return KernelVerdict::Fail(format!(
            "leanchecker rejected environment: {}",
            excerpt(first_line, 240)
        ));
    }

    KernelVerdict::Inconclusive(format!(
        "leanchecker inconclusive (fail-closed): {}",
        excerpt(
            if first_line.is_empty() {
                "empty output"
            } else {
                first_line
            },
            240
        )
    ))
}

/// Reconcile `leanchecker` and `nanoda_bin` verdicts with extractor signals and toolchain version.
///
/// Rules:
/// - **Astra S5**: if `leanchecker` and `nanoda_bin` disagree (`Pass` vs `Fail`), emit
///   `ExecutionStatus::KernelDisagreement` + `TrustTier::T4IncompleteOrVacuous`.
/// - If any invoked kernel times out -> `ExecutionStatus::Timeout` (fail-closed).
/// - If both kernels `Pass` + 0 extractor defects + toolchain `>= 4.32.2` ->
///   `CoverageLevel::MultiKernel` + `TrustTier::T0ParanoidMultiKernel`.
/// - If toolchain `< 4.32.2` and both patched kernels `Pass` -> explicit note
///   `"revalidated_on_patched_kernel"` (`revalidated_on_patched_kernel = true`).
/// - If a single kernel `Pass` + 0 extractor defects + safe toolchain ->
///   `CoverageLevel::SingleKernel` + `TrustTier::T1PureKernel`.
pub fn reconcile_kernels(
    leanchecker: Option<&KernelVerdict>,
    nanoda: Option<&KernelVerdict>,
    extractor_has_t4: bool,
    extractor_has_t3: bool,
    extractor_has_t2: bool,
    toolchain_version: Option<(u32, u32, u32)>,
    patched_kernels_used: bool,
) -> KernelReconciliation {
    let mut reasons = Vec::new();
    let mut checks_run = Vec::new();
    let mut checks_missing = Vec::new();

    if leanchecker.is_some() {
        checks_run.push("independent_kernel_replay:leanchecker".to_string());
    } else {
        checks_missing.push("independent_kernel_replay:leanchecker".to_string());
    }
    if nanoda.is_some() {
        checks_run.push("independent_kernel_replay:nanoda_bin".to_string());
    } else {
        checks_missing.push("independent_kernel_replay:nanoda_bin".to_string());
    }

    let toolchain_vulnerable = toolchain_version.is_some_and(|v| v < MIN_SAFE_LEAN_VERSION);

    // 1. Check for explicit kernel disagreement (Astra S5).
    match (leanchecker, nanoda) {
        (Some(KernelVerdict::Pass), Some(KernelVerdict::Fail(msg))) => {
            reasons.push(format!(
                "kernel_disagreement:leanchecker=pass,nanoda_bin=fail:{msg}"
            ));
            return KernelReconciliation {
                execution: ExecutionStatus::KernelDisagreement,
                coverage: CoverageLevel::MultiKernel,
                trust_tier: TrustTier::T4IncompleteOrVacuous,
                revalidated_on_patched_kernel: false,
                reasons,
                checks_run,
                checks_missing,
            };
        }
        (Some(KernelVerdict::Fail(msg)), Some(KernelVerdict::Pass)) => {
            reasons.push(format!(
                "kernel_disagreement:leanchecker=fail,nanoda_bin=pass:{msg}"
            ));
            return KernelReconciliation {
                execution: ExecutionStatus::KernelDisagreement,
                coverage: CoverageLevel::MultiKernel,
                trust_tier: TrustTier::T4IncompleteOrVacuous,
                revalidated_on_patched_kernel: false,
                reasons,
                checks_run,
                checks_missing,
            };
        }
        _ => {}
    }

    // 2. Check for kernel timeout (Astra S1: NEVER let a Timeout mask a Fail!).
    let mut timeouts = VecDeque::new();
    if matches!(leanchecker, Some(KernelVerdict::Timeout)) {
        timeouts.push_back("leanchecker");
    }
    if matches!(nanoda, Some(KernelVerdict::Timeout)) {
        timeouts.push_back("nanoda_bin");
    }
    if !timeouts.is_empty() {
        for k in timeouts {
            reasons.push(format!("kernel_timeout:{k}"));
        }
        let mut any_fail_with_timeout = false;
        if let Some(KernelVerdict::Fail(msg)) = leanchecker {
            any_fail_with_timeout = true;
            reasons.push(format!("kernel_fail:leanchecker:{msg}"));
        }
        if let Some(KernelVerdict::Fail(msg)) = nanoda {
            any_fail_with_timeout = true;
            reasons.push(format!("kernel_fail:nanoda_bin:{msg}"));
        }
        if any_fail_with_timeout {
            reasons.push("KERNEL_TIMEOUT_WITH_REJECT".to_string());
        }
        if let Some(KernelVerdict::Inconclusive(msg)) = leanchecker {
            reasons.push(format!("kernel_inconclusive:leanchecker:{msg}"));
        }
        if let Some(KernelVerdict::Inconclusive(msg)) = nanoda {
            reasons.push(format!("kernel_inconclusive:nanoda_bin:{msg}"));
        }

        let coverage = match (leanchecker, nanoda) {
            (Some(KernelVerdict::Pass | KernelVerdict::Fail(_)), _)
            | (_, Some(KernelVerdict::Pass | KernelVerdict::Fail(_))) => {
                CoverageLevel::SingleKernel
            }
            _ => CoverageLevel::Extracted,
        };
        let trust_tier = if any_fail_with_timeout
            || extractor_has_t4
            || (toolchain_vulnerable && !patched_kernels_used)
        {
            TrustTier::T4IncompleteOrVacuous
        } else {
            TrustTier::Indeterminate
        };
        return KernelReconciliation {
            execution: ExecutionStatus::Timeout,
            coverage,
            trust_tier,
            revalidated_on_patched_kernel: false,
            reasons,
            checks_run,
            checks_missing,
        };
    }

    // 3. Check for kernel rejections (Fail).
    let mut any_fail = false;
    if let Some(KernelVerdict::Fail(msg)) = leanchecker {
        any_fail = true;
        reasons.push(format!("kernel_fail:leanchecker:{msg}"));
    }
    if let Some(KernelVerdict::Fail(msg)) = nanoda {
        any_fail = true;
        reasons.push(format!("kernel_fail:nanoda_bin:{msg}"));
    }
    if let Some(KernelVerdict::Inconclusive(msg)) = leanchecker {
        reasons.push(format!("kernel_inconclusive:leanchecker:{msg}"));
    }
    if let Some(KernelVerdict::Inconclusive(msg)) = nanoda {
        reasons.push(format!("kernel_inconclusive:nanoda_bin:{msg}"));
    }

    let pass_count = usize::from(matches!(leanchecker, Some(KernelVerdict::Pass)))
        + usize::from(matches!(nanoda, Some(KernelVerdict::Pass)));

    if any_fail {
        // Astra S2: MultiKernel + Complete ONLY if BOTH kernels rendered a conclusion (Pass or Fail).
        let conclusive_count = usize::from(matches!(
            leanchecker,
            Some(KernelVerdict::Pass | KernelVerdict::Fail(_))
        )) + usize::from(matches!(
            nanoda,
            Some(KernelVerdict::Pass | KernelVerdict::Fail(_))
        ));
        let any_inconclusive = matches!(leanchecker, Some(KernelVerdict::Inconclusive(_)))
            || matches!(nanoda, Some(KernelVerdict::Inconclusive(_)));

        let (coverage, execution) = if conclusive_count == 2 {
            (CoverageLevel::MultiKernel, ExecutionStatus::Complete)
        } else if any_inconclusive {
            (
                CoverageLevel::SingleKernel,
                ExecutionStatus::PartialExtraction,
            )
        } else {
            (CoverageLevel::SingleKernel, ExecutionStatus::Complete)
        };
        return KernelReconciliation {
            execution,
            coverage,
            trust_tier: TrustTier::T4IncompleteOrVacuous,
            revalidated_on_patched_kernel: false,
            reasons,
            checks_run,
            checks_missing,
        };
    }

    // 4. Both kernels passed -> MultiKernel consensus!
    if pass_count == 2 {
        let revalidated = toolchain_vulnerable && patched_kernels_used;
        if revalidated {
            reasons.push("revalidated_on_patched_kernel".to_string());
        } else if toolchain_vulnerable {
            reasons.push("CP001:VULNERABLE_KERNEL".to_string());
        }

        let effective_t4 = extractor_has_t4 || (toolchain_vulnerable && !patched_kernels_used);
        let trust_tier = if effective_t4 {
            TrustTier::T4IncompleteOrVacuous
        } else if extractor_has_t3 {
            TrustTier::T3ExtendedTcbNative
        } else if extractor_has_t2 {
            TrustTier::T2ConditionalAxioms
        } else {
            TrustTier::T0ParanoidMultiKernel
        };

        return KernelReconciliation {
            execution: ExecutionStatus::Complete,
            coverage: CoverageLevel::MultiKernel,
            trust_tier,
            revalidated_on_patched_kernel: revalidated,
            reasons,
            checks_run,
            checks_missing,
        };
    }

    // 5. Single kernel passed -> SingleKernel!
    if pass_count == 1 {
        let revalidated = toolchain_vulnerable && patched_kernels_used;
        if revalidated {
            reasons.push("revalidated_on_patched_kernel".to_string());
        } else if toolchain_vulnerable {
            reasons.push("CP001:VULNERABLE_KERNEL".to_string());
        }

        let effective_t4 = extractor_has_t4 || (toolchain_vulnerable && !patched_kernels_used);
        let trust_tier = if effective_t4 {
            TrustTier::T4IncompleteOrVacuous
        } else if extractor_has_t3 {
            TrustTier::T3ExtendedTcbNative
        } else if extractor_has_t2 {
            TrustTier::T2ConditionalAxioms
        } else {
            TrustTier::T1PureKernel
        };

        return KernelReconciliation {
            execution: ExecutionStatus::Complete,
            coverage: CoverageLevel::SingleKernel,
            trust_tier,
            revalidated_on_patched_kernel: revalidated,
            reasons,
            checks_run,
            checks_missing,
        };
    }

    // 6. Zero kernels passed (none run or all inconclusive) -> Extracted.
    let trust_tier = if extractor_has_t4 || toolchain_vulnerable {
        TrustTier::T4IncompleteOrVacuous
    } else if extractor_has_t3 {
        TrustTier::T3ExtendedTcbNative
    } else {
        TrustTier::Indeterminate
    };

    KernelReconciliation {
        execution: ExecutionStatus::Complete,
        coverage: CoverageLevel::Extracted,
        trust_tier,
        revalidated_on_patched_kernel: false,
        reasons,
        checks_run,
        checks_missing,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reconcile_multi_kernel_consensus_pass_yields_t0() {
        let res = reconcile_kernels(
            Some(&KernelVerdict::Pass),
            Some(&KernelVerdict::Pass),
            false,
            false,
            false,
            Some((4, 36, 0)),
            false,
        );
        assert_eq!(res.execution, ExecutionStatus::Complete);
        assert_eq!(res.coverage, CoverageLevel::MultiKernel);
        assert_eq!(res.trust_tier, TrustTier::T0ParanoidMultiKernel);
        assert!(!res.revalidated_on_patched_kernel);
        assert!(res.checks_missing.is_empty());
    }

    #[test]
    fn reconcile_single_kernel_pass_yields_t1() {
        let res_lc = reconcile_kernels(
            Some(&KernelVerdict::Pass),
            None,
            false,
            false,
            false,
            Some((4, 32, 2)),
            false,
        );
        assert_eq!(res_lc.execution, ExecutionStatus::Complete);
        assert_eq!(res_lc.coverage, CoverageLevel::SingleKernel);
        assert_eq!(res_lc.trust_tier, TrustTier::T1PureKernel);
        assert!(
            res_lc
                .checks_missing
                .contains(&"independent_kernel_replay:nanoda_bin".to_string())
        );

        let res_na = reconcile_kernels(
            None,
            Some(&KernelVerdict::Pass),
            false,
            false,
            false,
            Some((4, 32, 2)),
            false,
        );
        assert_eq!(res_na.coverage, CoverageLevel::SingleKernel);
        assert_eq!(res_na.trust_tier, TrustTier::T1PureKernel);
    }

    #[test]
    fn reconcile_kernel_disagreement_yields_t4_and_disagreement_status() {
        let fail = KernelVerdict::Fail("unpermitted axiom sorryAx".to_string());
        let res1 = reconcile_kernels(
            Some(&KernelVerdict::Pass),
            Some(&fail),
            false,
            false,
            false,
            Some((4, 36, 0)),
            false,
        );
        assert_eq!(res1.execution, ExecutionStatus::KernelDisagreement);
        assert_eq!(res1.trust_tier, TrustTier::T4IncompleteOrVacuous);
        assert!(
            res1.reasons
                .iter()
                .any(|r| r.starts_with("kernel_disagreement:"))
        );

        let res2 = reconcile_kernels(
            Some(&fail),
            Some(&KernelVerdict::Pass),
            false,
            false,
            false,
            Some((4, 36, 0)),
            false,
        );
        assert_eq!(res2.execution, ExecutionStatus::KernelDisagreement);
        assert_eq!(res2.trust_tier, TrustTier::T4IncompleteOrVacuous);
    }

    #[test]
    fn reconcile_timeout_yields_timeout_status() {
        let res = reconcile_kernels(
            Some(&KernelVerdict::Pass),
            Some(&KernelVerdict::Timeout),
            false,
            false,
            false,
            Some((4, 36, 0)),
            false,
        );
        assert_eq!(res.execution, ExecutionStatus::Timeout);
        assert_eq!(res.trust_tier, TrustTier::Indeterminate);
        assert!(res.reasons.contains(&"kernel_timeout:nanoda_bin".to_string()));
    }

    #[test]
    fn fail_plus_timeout_preserves_t4_reject() {
        let fail = KernelVerdict::Fail("kernel rejected declaration".to_string());

        let res1 = reconcile_kernels(
            Some(&fail),
            Some(&KernelVerdict::Timeout),
            false,
            false,
            false,
            Some((4, 36, 0)),
            false,
        );
        assert_eq!(res1.execution, ExecutionStatus::Timeout);
        assert_eq!(res1.coverage, CoverageLevel::SingleKernel);
        assert_eq!(res1.trust_tier, TrustTier::T4IncompleteOrVacuous);
        assert!(
            res1.reasons
                .contains(&"KERNEL_TIMEOUT_WITH_REJECT".to_string())
        );
        assert!(
            res1.reasons
                .iter()
                .any(|r| r.starts_with("kernel_fail:leanchecker:"))
        );

        let res2 = reconcile_kernels(
            Some(&KernelVerdict::Timeout),
            Some(&fail),
            false,
            false,
            false,
            Some((4, 36, 0)),
            false,
        );
        assert_eq!(res2.execution, ExecutionStatus::Timeout);
        assert_eq!(res2.coverage, CoverageLevel::SingleKernel);
        assert_eq!(res2.trust_tier, TrustTier::T4IncompleteOrVacuous);
        assert!(
            res2.reasons
                .contains(&"KERNEL_TIMEOUT_WITH_REJECT".to_string())
        );
    }

    #[test]
    fn fail_plus_inconclusive_is_single_kernel() {
        let fail = KernelVerdict::Fail("unpermitted axiom".to_string());
        let incon = KernelVerdict::Inconclusive("export parse error".to_string());

        let res1 = reconcile_kernels(
            Some(&fail),
            Some(&incon),
            false,
            false,
            false,
            Some((4, 36, 0)),
            false,
        );
        assert_eq!(res1.coverage, CoverageLevel::SingleKernel);
        assert_eq!(res1.execution, ExecutionStatus::PartialExtraction);
        assert_eq!(res1.trust_tier, TrustTier::T4IncompleteOrVacuous);

        let res2 = reconcile_kernels(
            Some(&incon),
            Some(&fail),
            false,
            false,
            false,
            Some((4, 36, 0)),
            false,
        );
        assert_eq!(res2.coverage, CoverageLevel::SingleKernel);
        assert_eq!(res2.execution, ExecutionStatus::PartialExtraction);
        assert_eq!(res2.trust_tier, TrustTier::T4IncompleteOrVacuous);

        // Both kernels conclusively failed -> MultiKernel + Complete + T4.
        let res_both = reconcile_kernels(
            Some(&fail),
            Some(&fail),
            false,
            false,
            false,
            Some((4, 36, 0)),
            false,
        );
        assert_eq!(res_both.coverage, CoverageLevel::MultiKernel);
        assert_eq!(res_both.execution, ExecutionStatus::Complete);
        assert_eq!(res_both.trust_tier, TrustTier::T4IncompleteOrVacuous);
    }

    #[test]
    fn reconcile_vulnerable_toolchain_with_patched_multi_kernel_emits_explicit_note() {
        let res = reconcile_kernels(
            Some(&KernelVerdict::Pass),
            Some(&KernelVerdict::Pass),
            false,
            false,
            false,
            Some((4, 31, 0)),
            true,
        );
        assert_eq!(res.execution, ExecutionStatus::Complete);
        assert_eq!(res.coverage, CoverageLevel::MultiKernel);
        assert_eq!(res.trust_tier, TrustTier::T0ParanoidMultiKernel);
        assert!(res.revalidated_on_patched_kernel);
        assert!(
            res.reasons
                .contains(&"revalidated_on_patched_kernel".to_string())
        );

        // Without patched kernels, vulnerable toolchain MUST stay T4.
        let res_unpatched = reconcile_kernels(
            Some(&KernelVerdict::Pass),
            Some(&KernelVerdict::Pass),
            false,
            false,
            false,
            Some((4, 31, 0)),
            false,
        );
        assert_eq!(res_unpatched.trust_tier, TrustTier::T4IncompleteOrVacuous);
        assert!(!res_unpatched.revalidated_on_patched_kernel);
    }

    #[test]
    fn nanoda_config_and_fail_closed_helpers() {
        let cfg = build_nanoda_config(
            "/tmp/test.export",
            &["add_comm_nat".to_string()],
            Some("/tmp/pp.txt"),
        );
        assert_eq!(cfg["unpermitted_axiom_hard_error"], json!(true));
        assert_eq!(cfg["unknown_pp_declar_hard_error"], json!(true));
        assert_eq!(cfg["print_axioms"], json!(false));

        assert!(validate_expected_theorems(&[]).is_err());
        assert!(validate_expected_theorems(&["sorryAx".to_string()]).is_err());
        assert!(validate_expected_theorems(&["propext".to_string()]).is_err());
        assert!(validate_expected_theorems(&["a".to_string(), "a".to_string()]).is_err());
        assert!(validate_expected_theorems(&["add_comm_nat".to_string()]).is_ok());

        assert_eq!(
            classify_nanoda_output(true, "Checked 42 declarations with no errors\n", ""),
            KernelVerdict::Pass
        );
        assert!(matches!(
            classify_nanoda_output(true, "Checked 0 declarations with no errors\n", ""),
            KernelVerdict::Inconclusive(_)
        ));
        assert!(matches!(
            classify_nanoda_output(false, "", "Error: unpermitted axiom sorryAx"),
            KernelVerdict::Fail(_)
        ));

        assert_eq!(
            verify_nanoda_pp_theorems("theorem add_comm_nat : True", 1),
            KernelVerdict::Pass
        );
        assert!(matches!(
            verify_nanoda_pp_theorems("def add_comm_nat : Nat := 0", 1),
            KernelVerdict::Fail(_)
        ));
    }

    #[test]
    fn leanchecker_found_a_problem_fails_closed() {
        assert!(matches!(
            classify_leanchecker_output(false, "", "found a problem in Foo.bar\n"),
            KernelVerdict::Fail(_)
        ));
        assert!(matches!(
            classify_leanchecker_output(false, "found a problem in Main.thm", ""),
            KernelVerdict::Fail(_)
        ));
        assert_eq!(
            classify_leanchecker_output(true, "", ""),
            KernelVerdict::Pass
        );
    }
}
