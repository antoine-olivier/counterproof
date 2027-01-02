//! 4-dimension strict trust policy model (Astra C1, C2, S4, S5).
//!
//! Hard invariant (C2):
//! When `coverage == CoverageLevel::StaticOnly`, `trust_tier` MUST NEVER be `T0..T3` —
//! only `T4IncompleteOrVacuous` (when a blocking defect is detected) or `Indeterminate`
//! (when statically clean, awaiting kernel verification).

use serde::{Deserialize, Serialize};
use std::collections::BTreeSet;
use std::fmt;
use std::str::FromStr;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ExecutionStatus {
    Complete,
    PartialExtraction,
    Timeout,
    IncompatibleFormat,
    KernelDisagreement,
    ObstructedPinDrift,
    Error,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum CoverageLevel {
    StaticOnly,
    Extracted,
    SingleKernel,
    MultiKernel,
}

impl CoverageLevel {
    pub fn satisfies(self, required: CoverageLevel) -> bool {
        self >= required
    }
}

impl FromStr for CoverageLevel {
    type Err = String;

    fn from_str(s: &str) -> Result<Self, Self::Err> {
        match s.to_ascii_lowercase().as_str() {
            "static" | "static_only" => Ok(Self::StaticOnly),
            "extracted" => Ok(Self::Extracted),
            "kernel" | "single_kernel" => Ok(Self::SingleKernel),
            "multi" | "multi_kernel" => Ok(Self::MultiKernel),
            other => Err(format!(
                "invalid coverage level `{other}` (expected static|extracted|kernel|multi)"
            )),
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum TrustTier {
    Indeterminate,
    T0ParanoidMultiKernel,
    T1PureKernel,
    T2ConditionalAxioms,
    T3ExtendedTcbNative,
    T4IncompleteOrVacuous,
}

impl TrustTier {
    /// Numeric severity rank for verified tiers (`T0 = 0` cleanest, `T4 = 4` worst).
    /// `Indeterminate` has no verified rank (`None`).
    pub fn verified_rank(self) -> Option<u8> {
        match self {
            Self::Indeterminate => None,
            Self::T0ParanoidMultiKernel => Some(0),
            Self::T1PureKernel => Some(1),
            Self::T2ConditionalAxioms => Some(2),
            Self::T3ExtendedTcbNative => Some(3),
            Self::T4IncompleteOrVacuous => Some(4),
        }
    }

    /// Returns `true` iff `self` is a verified tier at least as trustworthy as `max_allowed`
    /// (i.e. `rank(self) <= rank(max_allowed)`). `Indeterminate` is fail-closed (`false`).
    pub fn within_max_tier(self, max_allowed: TrustTier) -> bool {
        match (self.verified_rank(), max_allowed.verified_rank()) {
            (Some(actual), Some(max)) => actual <= max,
            _ => false,
        }
    }

    pub fn is_verified_t0_to_t3(self) -> bool {
        matches!(
            self,
            Self::T0ParanoidMultiKernel
                | Self::T1PureKernel
                | Self::T2ConditionalAxioms
                | Self::T3ExtendedTcbNative
        )
    }
}

impl FromStr for TrustTier {
    type Err = String;

    fn from_str(s: &str) -> Result<Self, Self::Err> {
        match s.to_ascii_uppercase().as_str() {
            "T0" | "T0_PARANOID_MULTI_KERNEL" => Ok(Self::T0ParanoidMultiKernel),
            "T1" | "T1_PURE_KERNEL" => Ok(Self::T1PureKernel),
            "T2" | "T2_CONDITIONAL_AXIOMS" => Ok(Self::T2ConditionalAxioms),
            "T3" | "T3_EXTENDED_TCB_NATIVE" => Ok(Self::T3ExtendedTcbNative),
            "T4" | "T4_INCOMPLETE_OR_VACUOUS" => Ok(Self::T4IncompleteOrVacuous),
            "INDETERMINATE" => Ok(Self::Indeterminate),
            other => Err(format!(
                "invalid trust tier `{other}` (expected T0|T1|T2|T3|T4)"
            )),
        }
    }
}

impl fmt::Display for TrustTier {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        let s = match self {
            Self::Indeterminate => "Indeterminate",
            Self::T0ParanoidMultiKernel => "T0",
            Self::T1PureKernel => "T1",
            Self::T2ConditionalAxioms => "T2",
            Self::T3ExtendedTcbNative => "T3",
            Self::T4IncompleteOrVacuous => "T4",
        };
        f.write_str(s)
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum SemanticStatus {
    Unknown,
    NonVacuous,
    Suspect,
    Vacuous,
    Refuted,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum PolicyProfile {
    Strict,
    Standard,
}

impl FromStr for PolicyProfile {
    type Err = String;

    fn from_str(s: &str) -> Result<Self, Self::Err> {
        match s.to_ascii_lowercase().as_str() {
            "strict" => Ok(Self::Strict),
            "standard" => Ok(Self::Standard),
            other => Err(format!(
                "invalid policy profile `{other}` (expected strict|standard)"
            )),
        }
    }
}

/// Classification of an individual finding into the trust tier precedence ladder (`T4 > T3 > T2`).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum SignalClass {
    /// Incomplete, vacuous, vulnerable kernel, kernel bypass, ambiguous syntax, cycle.
    T4Blocking,
    /// Extended TCB / native execution / unsafe / partial / compiler trust / pre-build RCE.
    T3ExtendedTcb,
    /// Conditional axioms (non-standard `axiom`).
    T2ConditionalAxiom,
    /// Informational or warning-only in standard mode.
    Advisory,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct PolicyVerdict {
    pub execution: ExecutionStatus,
    pub coverage: CoverageLevel,
    pub trust_tier: TrustTier,
    pub semantic: SemanticStatus,
    pub reasons: Vec<String>,
    pub checks_run: Vec<String>,
    pub checks_missing: Vec<String>,
}

/// Classify a finding code (`CP001..CP005`) into its precedence tier under the chosen policy.
pub fn classify_signal(rule_id: &str, code: &str, profile: PolicyProfile) -> SignalClass {
    match rule_id {
        "CP001" => match code {
            "VULNERABLE_KERNEL" | "UNPARSEABLE_TOOLCHAIN" => SignalClass::T4Blocking,
            _ => SignalClass::Advisory,
        },
        "CP002" => match code {
            "sorry"
            | "admit"
            | "sorryAx"
            | "byAsSorry"
            | "skipKernelTC"
            | "debug.skipKernelTC"
            | "addDeclWithoutChecking"
            | "lcProof"
            | "AMBIGUOUS_SYNTAX"
            | "UNCLOSED_SYNTAX" => SignalClass::T4Blocking,
            "unsafe"
            | "partial"
            | "native_decide"
            | "ofReduceBool"
            | "Lean.ofReduceBool"
            | "ofReduceNat"
            | "Lean.ofReduceNat"
            | "trustCompiler"
            | "Lean.trustCompiler"
            | "unsafeCast"
            | "unsafeIO"
            | "initialize"
            | "builtin_initialize"
            | "attr:implemented_by"
            | "attr:extern"
            | "attr:csimp"
            | "attr:init"
            | "NATIVE_COMPUTED_AXIOM" => SignalClass::T3ExtendedTcb,
            "axiom" => match profile {
                PolicyProfile::Strict => SignalClass::T4Blocking,
                PolicyProfile::Standard => SignalClass::T2ConditionalAxiom,
            },
            _ => SignalClass::T4Blocking,
        },
        "CP003" => match code {
            "IMPORT_CYCLE" | "UNAUTHORIZED_IMPORT" | "TRANSITIVE_IMPORT_VIOLATION" => {
                SignalClass::T4Blocking
            }
            _ => SignalClass::Advisory,
        },
        "CP004" => match code {
            "EMPTY_TARGET" | "NO_DECLARATIONS" | "NO_THEOREMS" => SignalClass::T4Blocking,
            _ => SignalClass::Advisory,
        },
        "CP005" => match (code, profile) {
            ("EXECUTABLE_LAKEFILE" | "EXTERN_LIB" | "IO_PROCESS", PolicyProfile::Strict) => {
                SignalClass::T4Blocking
            }
            ("EXECUTABLE_LAKEFILE" | "EXTERN_LIB" | "IO_PROCESS", PolicyProfile::Standard) => {
                SignalClass::T3ExtendedTcb
            }
            _ => SignalClass::Advisory,
        },
        "CP006" => match code {
            "PROVEN_VACUOUS" | "EXTRACTION_ERROR" | "AXIOM_COLLECT_ERROR" => {
                SignalClass::T4Blocking
            }
            "CUSTOM_AXIOM" => match profile {
                PolicyProfile::Strict => SignalClass::T4Blocking,
                PolicyProfile::Standard => SignalClass::T2ConditionalAxiom,
            },
            "JUNK_VALUE_OP" | "UNUSED_HYP" => SignalClass::Advisory,
            _ => SignalClass::Advisory,
        },
        "CP007" => match code {
            "KERNEL_DISAGREEMENT" | "KERNEL_REJECT" => SignalClass::T4Blocking,
            _ => SignalClass::Advisory,
        },
        "CP008" => match code {
            "STAT_DECISION_ERROR"
            | "GRIM_INCONSISTENT"
            | "GRIMMER_SD_INCONSISTENT"
            | "TABLE_SUM_ERROR" => SignalClass::T4Blocking,
            _ => SignalClass::Advisory,
        },
        _ => SignalClass::Advisory,
    }
}

/// Evaluate the 4-dimension policy verdict using the exhaustive precedence table
/// (`T4 > T3 > T2 > T1 > T0`) while preserving the full list of `reasons` independently.
///
/// Enforces Astra C2 hard invariant: `StaticOnly` can ONLY yield `T4IncompleteOrVacuous`
/// or `Indeterminate` — NEVER `T0..T3`.
pub fn evaluate_policy(
    execution: ExecutionStatus,
    coverage: CoverageLevel,
    semantic: SemanticStatus,
    profile: PolicyProfile,
    signals: &[(SignalClass, String)],
    checks_run: Vec<String>,
    checks_missing: Vec<String>,
) -> PolicyVerdict {
    let mut has_t4 = false;
    let mut has_t3 = false;
    let mut has_t2 = false;
    let mut reasons_set = BTreeSet::new();

    for (class, reason) in signals {
        reasons_set.insert(reason.clone());
        match class {
            SignalClass::T4Blocking => has_t4 = true,
            SignalClass::T3ExtendedTcb => has_t3 = true,
            SignalClass::T2ConditionalAxiom => has_t2 = true,
            SignalClass::Advisory => {}
        }
    }

    if semantic == SemanticStatus::Refuted {
        has_t4 = true;
        reasons_set.insert("semantic_status:refuted".to_string());
    } else if semantic == SemanticStatus::Vacuous {
        has_t4 = true;
        reasons_set.insert("semantic_status:vacuous".to_string());
    }

    let trust_tier = match coverage {
        // Hard invariant (C2): StaticOnly NEVER emits T0, T1, T2, or T3.
        CoverageLevel::StaticOnly => {
            if has_t4 || (profile == PolicyProfile::Strict && has_t3) {
                TrustTier::T4IncompleteOrVacuous
            } else if has_t3 {
                // Even in standard mode, T3 static defects cannot be promoted to T3 without kernel;
                // a static blocker downgrades to T4 or remains Indeterminate with reasons preserved.
                TrustTier::T4IncompleteOrVacuous
            } else {
                TrustTier::Indeterminate
            }
        }
        CoverageLevel::Extracted => {
            if execution != ExecutionStatus::Complete {
                if has_t4 {
                    TrustTier::T4IncompleteOrVacuous
                } else {
                    TrustTier::Indeterminate
                }
            } else if has_t4 {
                TrustTier::T4IncompleteOrVacuous
            } else if has_t3 {
                TrustTier::T3ExtendedTcbNative
            } else {
                TrustTier::Indeterminate
            }
        }
        CoverageLevel::SingleKernel | CoverageLevel::MultiKernel => {
            if execution != ExecutionStatus::Complete {
                if has_t4 {
                    TrustTier::T4IncompleteOrVacuous
                } else {
                    TrustTier::Indeterminate
                }
            } else if has_t4 {
                TrustTier::T4IncompleteOrVacuous
            } else if has_t3 {
                TrustTier::T3ExtendedTcbNative
            } else if has_t2 {
                TrustTier::T2ConditionalAxioms
            } else if coverage == CoverageLevel::MultiKernel {
                TrustTier::T0ParanoidMultiKernel
            } else {
                TrustTier::T1PureKernel
            }
        }
    };

    // Runtime assertion of C2 invariant.
    debug_assert!(
        !(coverage == CoverageLevel::StaticOnly && trust_tier.is_verified_t0_to_t3()),
        "C2 invariant violated: StaticOnly emitted {trust_tier:?}"
    );

    PolicyVerdict {
        execution,
        coverage,
        trust_tier,
        semantic,
        reasons: reasons_set.into_iter().collect(),
        checks_run,
        checks_missing,
    }
}
