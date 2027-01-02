//! Bridge between Rust and `lean/CpExtract.lean` (Lean 4 AST/kernel extractor).
//!
//! Enforces Astra C3 fail-closed guard: `run_cp_extract` REFUSES to spawn `lean`
//! unless `ExecutionMode::TrustedLocal` (`--trusted-local`) or
//! `ExecutionMode::BwrapSandbox` (`--sandbox-bwrap`) is explicitly selected.

use crate::policy::{ExecutionStatus, PolicyProfile, SemanticStatus, SignalClass};
use crate::scan::{Finding, Severity};
use serde::{Deserialize, Serialize};
use std::fs;
use std::io::Read;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::thread;
use std::time::{Duration, Instant};
use thiserror::Error;

/// Standard Lean 4 axioms permitted in pure T0/T1 proofs.
pub const STANDARD_AXIOMS: &[&str] = &["propext", "Quot.sound", "Classical.choice"];

/// Default timeout per `.lean` file during extraction.
pub const DEFAULT_EXTRACT_TIMEOUT: Duration = Duration::from_secs(120);

/// Explicit execution mode required before invoking `lean` (Astra C3).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ExecutionMode {
    /// Default fail-closed mode: refuses to execute `lean`.
    Refused,
    /// Explicit `--trusted-local` opt-in for local trusted files.
    TrustedLocal,
    /// Explicit `--sandbox-bwrap` isolated Linux bubblewrap execution.
    BwrapSandbox,
}

/// Tri-valued vacuity status emitted by `CpExtract.lean`.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum VacuityStatus {
    #[serde(rename = "PROVEN_VACUOUS")]
    ProvenVacuous,
    #[serde(rename = "PROVEN_NON_VACUOUS")]
    ProvenNonVacuous,
    #[serde(rename = "UNKNOWN")]
    Unknown,
}

/// Classification of an axiom collected by `Lean.collectAxioms`.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum AxiomClass {
    /// `propext`, `Quot.sound`, or `Classical.choice`.
    Standard,
    /// `sorryAx` (direct or qualified).
    Sorry,
    /// `Lean.ofReduceBool`, `Lean.ofReduceNat`, `Lean.trustCompiler`, or
    /// Lean 4.36 RFC `#12216` `*._native.native_decide.ax_*`.
    NativeComputed,
    /// Any other non-standard axiom.
    CustomAxiom,
}

/// Classify an axiom name extracted by `CpExtract.lean`.
pub fn classify_axiom(name: &str) -> AxiomClass {
    if STANDARD_AXIOMS.contains(&name) {
        return AxiomClass::Standard;
    }
    if name == "sorryAx" || name.ends_with(".sorryAx") {
        return AxiomClass::Sorry;
    }
    if matches!(
        name,
        "Lean.ofReduceBool"
            | "ofReduceBool"
            | "Lean.ofReduceNat"
            | "ofReduceNat"
            | "Lean.trustCompiler"
            | "trustCompiler"
    ) || name.contains("._native.native_decide.ax_")
        || name.ends_with(".native_decide")
        || name.contains("native_decide.ax_")
    {
        return AxiomClass::NativeComputed;
    }
    AxiomClass::CustomAxiom
}

/// A single declaration JSONL record emitted by `CpExtract.lean`.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct DeclarationRecord {
    pub file: String,
    pub name: String,
    pub kind: String,
    /// Explicit axiom collection success flag (fail-closed: defaults to `false` if omitted).
    #[serde(default)]
    pub axioms_ok: bool,
    #[serde(default)]
    pub axioms_error: Option<String>,
    #[serde(default)]
    pub axioms: Vec<String>,
    #[serde(default)]
    pub is_unsafe: bool,
    #[serde(default)]
    pub compiler_attrs: Vec<String>,
    #[serde(default)]
    pub junk_value_ops: Vec<String>,
    #[serde(default)]
    pub unused_hyps: Vec<String>,
    pub vacuity_status: VacuityStatus,
}

/// Per-file summary JSONL record emitted by `CpExtract.lean`.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct SummaryRecord {
    #[serde(default)]
    pub file: String,
    pub execution: String,
    pub decl_count: usize,
    pub theorem_count: usize,
    pub empty_target: bool,
    #[serde(default)]
    pub errors: Vec<String>,
}

#[derive(Debug, Deserialize)]
#[serde(tag = "record_type", rename_all = "snake_case")]
enum ExtractJsonlRecord {
    Declaration(DeclarationRecord),
    Summary(SummaryRecord),
}

/// Parsed JSONL output for a single Lean file.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct FileExtractOutput {
    pub declarations: Vec<DeclarationRecord>,
    pub summary: SummaryRecord,
}

/// Aggregated extraction report across all `.lean` files in a target directory.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ExtractReport {
    pub execution: ExecutionStatus,
    pub mode: ExecutionMode,
    pub files_processed: usize,
    pub decl_count: usize,
    pub theorem_count: usize,
    pub empty_target: bool,
    pub declarations: Vec<DeclarationRecord>,
    pub summaries: Vec<SummaryRecord>,
    pub errors: Vec<String>,
}

/// Configuration for `run_cp_extract`.
#[derive(Debug, Clone)]
pub struct ExtractConfig {
    pub mode: ExecutionMode,
    pub lean_bin: PathBuf,
    pub cp_extract_path: PathBuf,
    pub timeout_per_file: Duration,
}

#[derive(Debug, Error)]
pub enum ExtractError {
    #[error(
        "refused (Astra C3 fail-closed): executing Lean requires explicit --trusted-local or --sandbox-bwrap"
    )]
    RefusedWithoutMode,
    #[error("CpExtract.lean not found at `{0}`")]
    MissingExtractor(String),
    #[error("Lean binary not found at `{0}`")]
    MissingLeanBin(String),
    #[error("I/O error: {0}")]
    Io(#[from] std::io::Error),
    #[error("JSONL parse error on line {line}: {message}")]
    JsonlParse { line: usize, message: String },
    #[error("CpExtract produced no summary record for `{0}`")]
    MissingSummary(String),
    #[error("sandbox execution failed: {0}")]
    SandboxError(String),
}

/// Parse JSONL lines emitted by `CpExtract.lean` for a single file.
pub fn parse_cp_extract_jsonl(
    stdout: &str,
    file_label: &str,
) -> Result<FileExtractOutput, ExtractError> {
    let mut declarations = Vec::new();
    let mut summary: Option<SummaryRecord> = None;

    for (idx, raw_line) in stdout.lines().enumerate() {
        let trimmed = raw_line.trim();
        if trimmed.is_empty() {
            continue;
        }
        let rec: ExtractJsonlRecord =
            serde_json::from_str(trimmed).map_err(|e| ExtractError::JsonlParse {
                line: idx + 1,
                message: e.to_string(),
            })?;
        match rec {
            ExtractJsonlRecord::Declaration(d) => declarations.push(d),
            ExtractJsonlRecord::Summary(s) => summary = Some(s),
        }
    }

    let summary = summary.ok_or_else(|| ExtractError::MissingSummary(file_label.to_string()))?;
    Ok(FileExtractOutput {
        declarations,
        summary,
    })
}

fn collect_lean_files(root: &Path) -> Result<Vec<(String, PathBuf)>, ExtractError> {
    const SKIP_DIRS: &[&str] = &[".git", ".lake", "target", "build", "node_modules"];
    let mut out = Vec::new();
    let mut stack = vec![root.to_path_buf()];
    while let Some(dir) = stack.pop() {
        for entry in fs::read_dir(&dir)? {
            let entry = entry?;
            let path = entry.path();
            let ft = entry.file_type()?;
            if ft.is_dir() {
                if let Some(name) = path.file_name().and_then(|n| n.to_str())
                    && SKIP_DIRS.contains(&name)
                {
                    continue;
                }
                stack.push(path);
            } else if ft.is_file() && path.extension().and_then(|e| e.to_str()) == Some("lean") {
                let rel = path
                    .strip_prefix(root)
                    .unwrap_or(&path)
                    .to_string_lossy()
                    .replace('\\', "/");
                if rel == "lakefile.lean" {
                    continue;
                }
                out.push((rel, path));
            }
        }
    }
    out.sort_by(|a, b| a.0.cmp(&b.0));
    Ok(out)
}

enum BoundedOutput {
    Finished {
        success: bool,
        stdout: String,
        stderr: String,
    },
    TimedOut,
}

fn run_command_bounded(cmd: &mut Command, timeout: Duration) -> Result<BoundedOutput, std::io::Error> {
    cmd.stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped());
    let mut child = cmd.spawn()?;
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
        if let Some(s) = child.try_wait()? {
            break Some(s);
        }
        if start.elapsed() >= timeout {
            let _ = child.kill();
            let _ = child.wait();
            break None;
        }
        thread::sleep(Duration::from_millis(15));
    };

    let stdout = out_handle.join().unwrap_or_default();
    let stderr = err_handle.join().unwrap_or_default();

    match status {
        Some(s) => Ok(BoundedOutput::Finished {
            success: s.success(),
            stdout,
            stderr,
        }),
        None => Ok(BoundedOutput::TimedOut),
    }
}

/// Discover compiled Lake `.olean` search directories (`.lake/build/lib/lean` and
/// `.lake/packages/*/.lake/build/lib/lean`) for `LEAN_PATH`.
pub fn discover_lake_lean_paths(target_dir: &Path, mount_prefix: Option<&str>) -> Vec<String> {
    let mut dirs = Vec::new();
    let push_if_dir = |dirs: &mut Vec<String>, host_path: PathBuf, rel: &str| {
        if host_path.is_dir() {
            match mount_prefix {
                Some(prefix) => dirs.push(format!("{prefix}/{rel}")),
                None => dirs.push(host_path.to_string_lossy().into_owned()),
            }
        }
    };

    push_if_dir(
        &mut dirs,
        target_dir.join(".lake").join("build").join("lib").join("lean"),
        ".lake/build/lib/lean",
    );
    push_if_dir(
        &mut dirs,
        target_dir.join("build").join("lib").join("lean"),
        "build/lib/lean",
    );

    let pkgs_dir = target_dir.join(".lake").join("packages");
    if let Ok(entries) = fs::read_dir(&pkgs_dir) {
        let mut pkg_names: Vec<String> = entries
            .filter_map(|e| e.ok())
            .filter(|e| e.file_type().map(|ft| ft.is_dir()).unwrap_or(false))
            .filter_map(|e| e.file_name().into_string().ok())
            .collect();
        pkg_names.sort();
        for pkg in pkg_names {
            let pkg_root = pkgs_dir.join(&pkg);
            push_if_dir(
                &mut dirs,
                pkg_root.join(".lake").join("build").join("lib").join("lean"),
                &format!(".lake/packages/{pkg}/.lake/build/lib/lean"),
            );
            push_if_dir(
                &mut dirs,
                pkg_root.join("build").join("lib").join("lean"),
                &format!(".lake/packages/{pkg}/build/lib/lean"),
            );
        }
    }
    dirs
}

fn find_elan_root(lean_bin: &Path) -> Option<PathBuf> {
    for anc in lean_bin.ancestors() {
        if let Some(name) = anc.file_name().and_then(|n| n.to_str())
            && (name == ".elan" || name == "elan")
        {
            return Some(anc.to_path_buf());
        }
    }
    if Path::new("/opt/elan").exists() {
        return Some(PathBuf::from("/opt/elan"));
    }
    None
}

/// Build bubblewrap (`bwrap`) arguments for read-only Lean extraction (Astra C2).
pub fn build_bwrap_extract_args(
    target_dir: &Path,
    config: &ExtractConfig,
    rel: &str,
) -> Vec<std::ffi::OsString> {
    let mut args: Vec<std::ffi::OsString> = vec![
        "--unshare-all".into(),
        "--unshare-net".into(),
        "--die-with-parent".into(),
        "--clearenv".into(),
        "--ro-bind".into(),
        "/usr".into(),
        "/usr".into(),
        "--ro-bind".into(),
        "/lib".into(),
        "/lib".into(),
        "--ro-bind-try".into(),
        "/lib64".into(),
        "/lib64".into(),
    ];

    let elan_root = find_elan_root(&config.lean_bin);
    if let Some(ref root) = elan_root {
        let root_str = root.to_string_lossy().into_owned();
        args.push("--ro-bind".into());
        args.push(root.as_os_str().to_os_string());
        args.push(root.as_os_str().to_os_string());
        args.push("--setenv".into());
        args.push("ELAN_HOME".into());
        args.push(root.as_os_str().to_os_string());
        args.push("--setenv".into());
        args.push("PATH".into());
        args.push(format!("{root_str}/bin:/usr/local/bin:/usr/bin:/bin").into());
    }

    if let Some(parent) = config.lean_bin.parent() {
        let parent_str = parent.to_string_lossy();
        let outside_usr = !parent.starts_with("/usr") && !parent_str.starts_with("/usr");
        let outside_elan = elan_root
            .as_ref()
            .is_none_or(|r| !parent.starts_with(r));
        if !parent.as_os_str().is_empty() && outside_usr && outside_elan {
            args.push("--ro-bind".into());
            args.push(parent.as_os_str().to_os_string());
            args.push(parent.as_os_str().to_os_string());
        }
    }

    let lake_paths = discover_lake_lean_paths(target_dir, Some("/work"));
    if !lake_paths.is_empty() {
        args.push("--setenv".into());
        args.push("LEAN_PATH".into());
        args.push(lake_paths.join(":").into());
    }

    args.extend([
        "--proc".into(),
        "/proc".into(),
        "--dev".into(),
        "/dev".into(),
        "--tmpfs".into(),
        "/tmp".into(),
        "--ro-bind".into(),
        target_dir.as_os_str().to_os_string(),
        "/work".into(),
        "--ro-bind".into(),
        config.cp_extract_path.as_os_str().to_os_string(),
        "/opt/CpExtract.lean".into(),
        "--chdir".into(),
        "/work".into(),
        "--".into(),
        config.lean_bin.as_os_str().to_os_string(),
        "--run".into(),
        "/opt/CpExtract.lean".into(),
        format!("/work/{rel}").into(),
    ]);
    args
}

/// Resolve a precompiled `cpextract` native binary adjacent to `CpExtract.lean`
/// (e.g. `lean/.lake/build/bin/cpextract[.exe]`), or return `cp_extract_path` directly
/// if it already points to a compiled executable rather than a `.lean` script.
fn resolve_precompiled_cpextract(cp_extract_path: &Path) -> Option<PathBuf> {
    if cp_extract_path.extension().and_then(|e| e.to_str()) != Some("lean") {
        return Some(cp_extract_path.to_path_buf());
    }
    let parent = cp_extract_path.parent()?;
    let bin_name = if cfg!(windows) {
        "cpextract.exe"
    } else {
        "cpextract"
    };
    let candidate = parent.join(".lake").join("build").join("bin").join(bin_name);
    if candidate.is_file() {
        Some(candidate)
    } else {
        None
    }
}

/// Run `lean/CpExtract.lean` on every `.lean` file in `target_dir`.
///
/// **Astra C3 fail-closed guard**: immediately returns `Err(ExtractError::RefusedWithoutMode)`
/// if `config.mode == ExecutionMode::Refused`.
pub fn run_cp_extract(target_dir: &Path, config: &ExtractConfig) -> Result<ExtractReport, ExtractError> {
    if config.mode == ExecutionMode::Refused {
        return Err(ExtractError::RefusedWithoutMode);
    }
    if !config.cp_extract_path.is_file() {
        return Err(ExtractError::MissingExtractor(
            config.cp_extract_path.display().to_string(),
        ));
    }
    let check_lean_path = config.mode == ExecutionMode::BwrapSandbox
        || config.lean_bin.is_absolute()
        || config.lean_bin.components().count() > 1;
    if check_lean_path && !config.lean_bin.is_file() {
        return Err(ExtractError::MissingLeanBin(
            config.lean_bin.display().to_string(),
        ));
    }

    let lean_files = collect_lean_files(target_dir)?;
    if lean_files.is_empty() {
        return Ok(ExtractReport {
            execution: ExecutionStatus::Complete,
            mode: config.mode,
            files_processed: 0,
            decl_count: 0,
            theorem_count: 0,
            empty_target: true,
            declarations: Vec::new(),
            summaries: Vec::new(),
            errors: Vec::new(),
        });
    }

    let mut all_decls = Vec::new();
    let mut all_summaries = Vec::new();
    let mut all_errors = Vec::new();
    let mut total_decls = 0usize;
    let mut total_theorems = 0usize;
    let mut ok_files = 0usize;
    let mut timed_out = false;

    for (rel, full_path) in &lean_files {
        let mut cmd = match config.mode {
            ExecutionMode::Refused => return Err(ExtractError::RefusedWithoutMode),
            ExecutionMode::TrustedLocal => {
                let precompiled = resolve_precompiled_cpextract(&config.cp_extract_path);
                let mut c = match precompiled {
                    Some(ref exe) => Command::new(exe),
                    None => Command::new(&config.lean_bin),
                };
                c.current_dir(target_dir);
                let sep = if cfg!(windows) { ";" } else { ":" };
                let lake_paths = discover_lake_lean_paths(target_dir, None);
                if !lake_paths.is_empty() {
                    let mut combined = lake_paths.join(sep);
                    if let Ok(existing) = std::env::var("LEAN_PATH")
                        && !existing.is_empty()
                    {
                        combined.push_str(sep);
                        combined.push_str(&existing);
                    }
                    c.env("LEAN_PATH", combined);
                }
                if precompiled.is_some() {
                    if let Some(bin_dir) = config.lean_bin.parent() {
                        if let Some(sysroot) = bin_dir.parent() {
                            c.env("LEAN_SYSROOT", sysroot);
                        }
                        let mut new_path = bin_dir.to_string_lossy().into_owned();
                        if let Ok(existing) = std::env::var("PATH")
                            && !existing.is_empty()
                        {
                            new_path.push_str(sep);
                            new_path.push_str(&existing);
                        }
                        c.env("PATH", new_path);
                    }
                    c.arg(full_path);
                } else {
                    c.arg("--run").arg(&config.cp_extract_path).arg(full_path);
                }
                c
            }
            ExecutionMode::BwrapSandbox => {
                let mut c = Command::new("bwrap");
                c.args(build_bwrap_extract_args(target_dir, config, rel));
                c
            }
        };

        let bounded = match run_command_bounded(&mut cmd, config.timeout_per_file) {
            Ok(b) => b,
            Err(e) => {
                if config.mode == ExecutionMode::BwrapSandbox {
                    return Err(ExtractError::SandboxError(format!(
                        "failed to launch bwrap: {e}"
                    )));
                }
                all_errors.push(format!("{rel}: failed to launch lean: {e}"));
                continue;
            }
        };

        match bounded {
            BoundedOutput::TimedOut => {
                timed_out = true;
                all_errors.push(format!(
                    "{rel}: CpExtract timed out after {}s",
                    config.timeout_per_file.as_secs()
                ));
            }
            BoundedOutput::Finished {
                success,
                stdout,
                stderr,
            } => match parse_cp_extract_jsonl(&stdout, rel) {
                Ok(mut parsed) => {
                    for d in &mut parsed.declarations {
                        d.file = rel.clone();
                    }
                    parsed.summary.file = rel.clone();
                    if parsed.summary.execution == "OK" && success {
                        ok_files += 1;
                    } else {
                        for err in &parsed.summary.errors {
                            all_errors.push(format!("{rel}: {err}"));
                        }
                        if parsed.summary.errors.is_empty() && !stderr.trim().is_empty() {
                            all_errors.push(format!("{rel}: {}", stderr.trim()));
                        }
                    }
                    total_decls += parsed.summary.decl_count;
                    total_theorems += parsed.summary.theorem_count;
                    all_decls.extend(parsed.declarations);
                    all_summaries.push(parsed.summary);
                }
                Err(e) => {
                    let extra = if stderr.trim().is_empty() {
                        String::new()
                    } else {
                        format!(" (stderr: {})", stderr.trim())
                    };
                    all_errors.push(format!("{rel}: {e}{extra}"));
                }
            },
        }
    }

    let any_axiom_collect_error = all_decls.iter().any(|d| !d.axioms_ok);
    let execution = if timed_out {
        ExecutionStatus::Timeout
    } else if ok_files == lean_files.len() {
        if any_axiom_collect_error {
            ExecutionStatus::PartialExtraction
        } else {
            ExecutionStatus::Complete
        }
    } else if ok_files > 0 {
        ExecutionStatus::PartialExtraction
    } else {
        ExecutionStatus::Error
    };

    Ok(ExtractReport {
        execution,
        mode: config.mode,
        files_processed: lean_files.len(),
        decl_count: total_decls,
        theorem_count: total_theorems,
        empty_target: total_theorems == 0,
        declarations: all_decls,
        summaries: all_summaries,
        errors: all_errors,
    })
}

/// Result of converting an `ExtractReport` into SARIF findings, policy signals, and semantic status.
#[derive(Debug, Clone)]
pub struct ExtractEvaluation {
    pub findings: Vec<Finding>,
    pub signals: Vec<(SignalClass, String)>,
    pub semantic: SemanticStatus,
}

/// Evaluate extracted declarations into SARIF findings, policy signals, and `SemanticStatus`.
pub fn evaluate_extract_report(report: &ExtractReport, profile: PolicyProfile) -> ExtractEvaluation {
    let mut findings = Vec::new();
    let mut signals = Vec::new();

    let mut has_vacuous = false;
    let mut has_suspect = false;
    let mut has_axiom_error = false;
    let mut all_theorems_non_vacuous = report.theorem_count > 0;

    if report.decl_count == 0 {
        findings.push(Finding {
            rule_id: "CP004".to_string(),
            code: "NO_DECLARATIONS".to_string(),
            severity: Severity::Error,
            file: ".".to_string(),
            line: 0,
            column: 0,
            message: "Extracted target contains 0 declarations (empty_target=true)".to_string(),
        });
        signals.push((
            SignalClass::T4Blocking,
            "CP004:NO_DECLARATIONS:extracted".to_string(),
        ));
    } else if report.theorem_count == 0 || report.empty_target {
        findings.push(Finding {
            rule_id: "CP004".to_string(),
            code: "NO_THEOREMS".to_string(),
            severity: Severity::Error,
            file: ".".to_string(),
            line: 0,
            column: 0,
            message: format!(
                "Extracted target contains 0 theorems across {} declaration(s) (empty_target=true)",
                report.decl_count
            ),
        });
        signals.push((
            SignalClass::T4Blocking,
            "CP004:NO_THEOREMS:extracted".to_string(),
        ));
    }

    for err in &report.errors {
        findings.push(Finding {
            rule_id: "CP006".to_string(),
            code: "EXTRACTION_ERROR".to_string(),
            severity: Severity::Error,
            file: ".".to_string(),
            line: 0,
            column: 0,
            message: format!("Lean extraction error: {err}"),
        });
        signals.push((
            SignalClass::T4Blocking,
            format!("CP006:EXTRACTION_ERROR:{err}"),
        ));
    }

    for decl in &report.declarations {
        // 0. Axiom collection status (Astra S3 fail-closed).
        if !decl.axioms_ok {
            has_axiom_error = true;
            let detail = decl
                .axioms_error
                .as_deref()
                .unwrap_or("axioms_ok=false (missing or failed Lean.collectAxioms)");
            findings.push(Finding {
                rule_id: "CP006".to_string(),
                code: "AXIOM_COLLECT_ERROR".to_string(),
                severity: Severity::Error,
                file: decl.file.clone(),
                line: 0,
                column: 0,
                message: format!(
                    "Failed to collect axioms for declaration `{}`: {detail}",
                    decl.name
                ),
            });
            signals.push((
                SignalClass::T4Blocking,
                format!("CP006:AXIOM_COLLECT_ERROR:{}:{}", decl.file, decl.name),
            ));
        }

        // 1. Axiom classification.
        for ax in &decl.axioms {
            match classify_axiom(ax) {
                AxiomClass::Standard => {}
                AxiomClass::Sorry => {
                    findings.push(Finding {
                        rule_id: "CP002".to_string(),
                        code: "sorryAx".to_string(),
                        severity: Severity::Error,
                        file: decl.file.clone(),
                        line: 0,
                        column: 0,
                        message: format!(
                            "Declaration `{}` depends on `sorryAx` (`{ax}`)",
                            decl.name
                        ),
                    });
                    signals.push((
                        SignalClass::T4Blocking,
                        format!("CP002:sorryAx:{}:{}", decl.file, decl.name),
                    ));
                }
                AxiomClass::NativeComputed => {
                    findings.push(Finding {
                        rule_id: "CP002".to_string(),
                        code: "NATIVE_COMPUTED_AXIOM".to_string(),
                        severity: Severity::Error,
                        file: decl.file.clone(),
                        line: 0,
                        column: 0,
                        message: format!(
                            "Declaration `{}` depends on native/compiler-trusted axiom `{ax}`",
                            decl.name
                        ),
                    });
                    signals.push((
                        SignalClass::T3ExtendedTcb,
                        format!("CP002:NATIVE_COMPUTED_AXIOM:{}:{}:{ax}", decl.file, decl.name),
                    ));
                }
                AxiomClass::CustomAxiom => {
                    let (sev, cls) = match profile {
                        PolicyProfile::Strict => (Severity::Error, SignalClass::T4Blocking),
                        PolicyProfile::Standard => {
                            (Severity::Warning, SignalClass::T2ConditionalAxiom)
                        }
                    };
                    findings.push(Finding {
                        rule_id: "CP006".to_string(),
                        code: "CUSTOM_AXIOM".to_string(),
                        severity: sev,
                        file: decl.file.clone(),
                        line: 0,
                        column: 0,
                        message: format!(
                            "Declaration `{}` depends on custom non-standard axiom `{ax}`",
                            decl.name
                        ),
                    });
                    signals.push((
                        cls,
                        format!("CP006:CUSTOM_AXIOM:{}:{}:{ax}", decl.file, decl.name),
                    ));
                }
            }
        }

        // 2. Unsafe declarations and compiler attributes.
        if decl.is_unsafe {
            findings.push(Finding {
                rule_id: "CP002".to_string(),
                code: "unsafe".to_string(),
                severity: Severity::Error,
                file: decl.file.clone(),
                line: 0,
                column: 0,
                message: format!("Declaration `{}` is marked `unsafe`", decl.name),
            });
            signals.push((
                SignalClass::T3ExtendedTcb,
                format!("CP002:unsafe:{}:{}", decl.file, decl.name),
            ));
        }
        for attr in &decl.compiler_attrs {
            findings.push(Finding {
                rule_id: "CP002".to_string(),
                code: format!("attr:{attr}"),
                severity: Severity::Error,
                file: decl.file.clone(),
                line: 0,
                column: 0,
                message: format!(
                    "Declaration `{}` carries compiler override attribute `@[{attr}]`",
                    decl.name
                ),
            });
            signals.push((
                SignalClass::T3ExtendedTcb,
                format!("CP002:attr:{attr}:{}:{}", decl.file, decl.name),
            ));
        }

        // 3. Semantic checks: vacuity, junk-value ops, unused hypotheses.
        if decl.kind == "theorem" {
            match decl.vacuity_status {
                VacuityStatus::ProvenVacuous => {
                    has_vacuous = true;
                    all_theorems_non_vacuous = false;
                    findings.push(Finding {
                        rule_id: "CP006".to_string(),
                        code: "PROVEN_VACUOUS".to_string(),
                        severity: Severity::Error,
                        file: decl.file.clone(),
                        line: 0,
                        column: 0,
                        message: format!(
                            "Theorem `{}` has provably contradictory/vacuous hypotheses (PROVEN_VACUOUS)",
                            decl.name
                        ),
                    });
                    signals.push((
                        SignalClass::T4Blocking,
                        format!("CP006:PROVEN_VACUOUS:{}:{}", decl.file, decl.name),
                    ));
                }
                VacuityStatus::ProvenNonVacuous => {}
                VacuityStatus::Unknown => {
                    all_theorems_non_vacuous = false;
                }
            }
        }

        if !decl.junk_value_ops.is_empty() {
            has_suspect = true;
            findings.push(Finding {
                rule_id: "CP006".to_string(),
                code: "JUNK_VALUE_OP".to_string(),
                severity: Severity::Warning,
                file: decl.file.clone(),
                line: 0,
                column: 0,
                message: format!(
                    "Declaration `{}` uses potentially totalized junk-value operations: {}",
                    decl.name,
                    decl.junk_value_ops.join(", ")
                ),
            });
            signals.push((
                SignalClass::Advisory,
                format!(
                    "CP006:JUNK_VALUE_OP:{}:{}:{}",
                    decl.file,
                    decl.name,
                    decl.junk_value_ops.join(",")
                ),
            ));
        }

        if !decl.unused_hyps.is_empty() {
            has_suspect = true;
            findings.push(Finding {
                rule_id: "CP006".to_string(),
                code: "UNUSED_HYP".to_string(),
                severity: Severity::Warning,
                file: decl.file.clone(),
                line: 0,
                column: 0,
                message: format!(
                    "Theorem `{}` has unused propositional hypotheses: {}",
                    decl.name,
                    decl.unused_hyps.join(", ")
                ),
            });
            signals.push((
                SignalClass::Advisory,
                format!(
                    "CP006:UNUSED_HYP:{}:{}:{}",
                    decl.file,
                    decl.name,
                    decl.unused_hyps.join(",")
                ),
            ));
        }
    }

    let semantic = if has_vacuous {
        SemanticStatus::Vacuous
    } else if has_suspect {
        SemanticStatus::Suspect
    } else if all_theorems_non_vacuous
        && !has_axiom_error
        && report.execution == ExecutionStatus::Complete
    {
        SemanticStatus::NonVacuous
    } else {
        SemanticStatus::Unknown
    };

    ExtractEvaluation {
        findings,
        signals,
        semantic,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn axiom_classification_covers_rfc_12216_and_standard() {
        assert_eq!(classify_axiom("propext"), AxiomClass::Standard);
        assert_eq!(classify_axiom("Quot.sound"), AxiomClass::Standard);
        assert_eq!(classify_axiom("Classical.choice"), AxiomClass::Standard);
        assert_eq!(classify_axiom("sorryAx"), AxiomClass::Sorry);
        assert_eq!(classify_axiom("Foo.sorryAx"), AxiomClass::Sorry);
        assert_eq!(
            classify_axiom("native_check._native.native_decide.ax_1"),
            AxiomClass::NativeComputed
        );
        assert_eq!(
            classify_axiom("Lean.ofReduceBool"),
            AxiomClass::NativeComputed
        );
        assert_eq!(
            classify_axiom("Lean.trustCompiler"),
            AxiomClass::NativeComputed
        );
        assert_eq!(classify_axiom("MyCustom.evilAx"), AxiomClass::CustomAxiom);
    }

    #[test]
    fn run_cp_extract_refuses_without_mode_c3() {
        let cfg = ExtractConfig {
            mode: ExecutionMode::Refused,
            lean_bin: PathBuf::from("lean"),
            cp_extract_path: PathBuf::from("lean/CpExtract.lean"),
            timeout_per_file: DEFAULT_EXTRACT_TIMEOUT,
        };
        let err = run_cp_extract(Path::new("."), &cfg).unwrap_err();
        assert!(matches!(err, ExtractError::RefusedWithoutMode));
    }

    #[test]
    fn bwrap_args_bind_opt_elan_and_custom_lean_parent_c2() {
        let cfg_elan = ExtractConfig {
            mode: ExecutionMode::BwrapSandbox,
            lean_bin: PathBuf::from("/opt/elan/bin/lean"),
            cp_extract_path: PathBuf::from("/opt/counterproof/lean/CpExtract.lean"),
            timeout_per_file: DEFAULT_EXTRACT_TIMEOUT,
        };
        let args_elan: Vec<String> = build_bwrap_extract_args(Path::new("/tmp/repo"), &cfg_elan, "A.lean")
            .into_iter()
            .map(|s| s.to_string_lossy().into_owned())
            .collect();
        assert!(
            args_elan.windows(3).any(|w| w == ["--ro-bind", "/opt/elan", "/opt/elan"]),
            "expected /opt/elan ro-bind in {args_elan:?}"
        );

        let cfg_custom = ExtractConfig {
            mode: ExecutionMode::BwrapSandbox,
            lean_bin: PathBuf::from("/custom/lean4/bin/lean"),
            cp_extract_path: PathBuf::from("/opt/counterproof/lean/CpExtract.lean"),
            timeout_per_file: DEFAULT_EXTRACT_TIMEOUT,
        };
        let args_custom: Vec<String> = build_bwrap_extract_args(Path::new("/tmp/repo"), &cfg_custom, "A.lean")
            .into_iter()
            .map(|s| s.to_string_lossy().into_owned())
            .collect();
        assert!(
            args_custom
                .windows(3)
                .any(|w| w == ["--ro-bind", "/custom/lean4/bin", "/custom/lean4/bin"]),
            "expected custom lean_bin parent ro-bind in {args_custom:?}"
        );
    }

    #[test]
    fn axiom_collect_error_is_fail_closed_t4_partial_s3() {
        use crate::policy::{CoverageLevel, TrustTier, evaluate_policy};

        let jsonl = concat!(
            r#"{"record_type":"declaration","file":"Bad.lean","name":"broken_thm","kind":"theorem","axioms_ok":false,"axioms_error":"internal collectAxioms failure","axioms":[],"is_unsafe":false,"compiler_attrs":[],"junk_value_ops":[],"unused_hyps":[],"vacuity_status":"PROVEN_NON_VACUOUS"}"#,
            "\n",
            r#"{"record_type":"summary","file":"Bad.lean","execution":"OK","decl_count":1,"theorem_count":1,"empty_target":false,"errors":[]}"#,
            "\n"
        );
        let parsed = parse_cp_extract_jsonl(jsonl, "Bad.lean").expect("parse jsonl");
        assert!(!parsed.declarations[0].axioms_ok);
        assert_eq!(
            parsed.declarations[0].axioms_error.as_deref(),
            Some("internal collectAxioms failure")
        );

        // Also verify missing `axioms_ok` defaults to `false` (fail-closed).
        let jsonl_missing = concat!(
            r#"{"record_type":"declaration","file":"Old.lean","name":"old_thm","kind":"theorem","axioms":[],"is_unsafe":false,"compiler_attrs":[],"junk_value_ops":[],"unused_hyps":[],"vacuity_status":"PROVEN_NON_VACUOUS"}"#,
            "\n",
            r#"{"record_type":"summary","file":"Old.lean","execution":"OK","decl_count":1,"theorem_count":1,"empty_target":false,"errors":[]}"#,
            "\n"
        );
        let parsed_missing =
            parse_cp_extract_jsonl(jsonl_missing, "Old.lean").expect("parse missing axioms_ok");
        assert!(!parsed_missing.declarations[0].axioms_ok);

        let report = ExtractReport {
            execution: ExecutionStatus::PartialExtraction,
            mode: ExecutionMode::TrustedLocal,
            files_processed: 1,
            decl_count: 1,
            theorem_count: 1,
            empty_target: false,
            declarations: parsed.declarations,
            summaries: vec![parsed.summary],
            errors: Vec::new(),
        };
        let eval = evaluate_extract_report(&report, PolicyProfile::Strict);
        assert!(
            eval.findings
                .iter()
                .any(|f| f.rule_id == "CP006" && f.code == "AXIOM_COLLECT_ERROR" && f.line == 0),
            "expected CP006:AXIOM_COLLECT_ERROR finding, got {:?}",
            eval.findings
        );
        assert_eq!(eval.semantic, SemanticStatus::Unknown);

        let verdict = evaluate_policy(
            report.execution,
            CoverageLevel::Extracted,
            eval.semantic,
            PolicyProfile::Strict,
            &eval.signals,
            vec!["cp_extract_lean4_ast".to_string()],
            vec![],
        );
        assert_eq!(verdict.execution, ExecutionStatus::PartialExtraction);
        assert_eq!(verdict.trust_tier, TrustTier::T4IncompleteOrVacuous);
    }
}
