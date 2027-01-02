//! SARIF 2.1.0 export for Counterproof V2 findings.

use crate::jcs;
use crate::scan::{Finding, Severity};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};

pub const SARIF_SCHEMA: &str = "https://json.schemastore.org/sarif-2.1.0.json";
pub const SARIF_VERSION: &str = "2.1.0";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct SarifLog {
    #[serde(rename = "$schema")]
    pub schema: String,
    pub version: String,
    pub runs: Vec<SarifRun>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct SarifRun {
    pub tool: SarifTool,
    pub results: Vec<SarifResult>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct SarifTool {
    pub driver: SarifDriver,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct SarifDriver {
    pub name: String,
    pub version: String,
    #[serde(rename = "informationUri")]
    pub information_uri: String,
    pub rules: Vec<SarifRule>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct SarifRule {
    pub id: String,
    pub name: String,
    #[serde(rename = "shortDescription")]
    pub short_description: SarifMessage,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct SarifResult {
    #[serde(rename = "ruleId")]
    pub rule_id: String,
    pub level: String,
    pub message: SarifMessage,
    pub locations: Vec<SarifLocation>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct SarifMessage {
    pub text: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct SarifLocation {
    #[serde(rename = "physicalLocation")]
    pub physical_location: SarifPhysicalLocation,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct SarifPhysicalLocation {
    #[serde(rename = "artifactLocation")]
    pub artifact_location: SarifArtifactLocation,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub region: Option<SarifRegion>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct SarifArtifactLocation {
    pub uri: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct SarifRegion {
    #[serde(rename = "startLine")]
    pub start_line: usize,
    #[serde(rename = "startColumn")]
    pub start_column: usize,
}

fn default_rules() -> Vec<SarifRule> {
    vec![
        SarifRule {
            id: "CP001".to_string(),
            name: "VulnerableLeanToolchain".to_string(),
            short_description: SarifMessage {
                text: "Lean toolchain version is below 4.32.2 (CVE-2026-72844 / CVE-2026-72711)."
                    .to_string(),
            },
        },
        SarifRule {
            id: "CP002".to_string(),
            name: "ForbiddenLeanEscapeHatch".to_string(),
            short_description: SarifMessage {
                text: "Forbidden Lean 4 escape hatch, axiom, attribute, or ambiguous syntax."
                    .to_string(),
            },
        },
        SarifRule {
            id: "CP003".to_string(),
            name: "ImportGraphViolation".to_string(),
            short_description: SarifMessage {
                text: "Transitive import cycle, unauthorized import, or tainted dependency."
                    .to_string(),
            },
        },
        SarifRule {
            id: "CP004".to_string(),
            name: "EmptyTarget".to_string(),
            short_description: SarifMessage {
                text: "Target contains zero Lean declarations (NO_DECLARATIONS) or zero theorems/lemmas (NO_THEOREMS) (arXiv:2612.19369)."
                    .to_string(),
            },
        },
        SarifRule {
            id: "CP005".to_string(),
            name: "PreBuildRceRisk".to_string(),
            short_description: SarifMessage {
                text: "Pre-build RCE surface (executable lakefile.lean, extern_lib, IO.Process)."
                    .to_string(),
            },
        },
        SarifRule {
            id: "CP006".to_string(),
            name: "ExtractedSemanticOrAxiomDefect".to_string(),
            short_description: SarifMessage {
                text: "Lean 4 AST/kernel extractor detected vacuity, junk-value ops, unused hypotheses, or custom axioms."
                    .to_string(),
            },
        },
        SarifRule {
            id: "CP007".to_string(),
            name: "IndependentKernelVerification".to_string(),
            short_description: SarifMessage {
                text: "Independent kernel replay (nanoda_bin / leanchecker) rejection or disagreement."
                    .to_string(),
            },
        },
        SarifRule {
            id: "CP008".to_string(),
            name: "StatisticalConsistencyCheck".to_string(),
            short_description: SarifMessage {
                text: "Deterministic statistical consistency check (Statcheck p-value recomputation, GRIM/GRIMMER, table sums)."
                    .to_string(),
            },
        },
    ]
}

pub fn build_sarif(findings: &[Finding]) -> SarifLog {
    let mut results: Vec<SarifResult> = findings
        .iter()
        .map(|f| SarifResult {
            rule_id: f.rule_id.clone(),
            level: match f.severity {
                Severity::Error => "error",
                Severity::Warning => "warning",
                Severity::Note => "note",
            }
            .to_string(),
            message: SarifMessage {
                text: format!("[{}] {}", f.code, f.message),
            },
            locations: vec![SarifLocation {
                physical_location: SarifPhysicalLocation {
                    artifact_location: SarifArtifactLocation {
                        uri: f.file.replace('\\', "/"),
                    },
                    region: if f.line == 0 {
                        None
                    } else {
                        Some(SarifRegion {
                            start_line: f.line,
                            start_column: f.column.max(1),
                        })
                    },
                },
            }],
        })
        .collect();

    results.sort_by(|a, b| {
        let la = &a.locations[0].physical_location;
        let lb = &b.locations[0].physical_location;
        let la_line = la.region.as_ref().map_or(0, |r| r.start_line);
        let lb_line = lb.region.as_ref().map_or(0, |r| r.start_line);
        let la_col = la.region.as_ref().map_or(0, |r| r.start_column);
        let lb_col = lb.region.as_ref().map_or(0, |r| r.start_column);
        la.artifact_location
            .uri
            .cmp(&lb.artifact_location.uri)
            .then_with(|| la_line.cmp(&lb_line))
            .then_with(|| la_col.cmp(&lb_col))
            .then_with(|| a.rule_id.cmp(&b.rule_id))
            .then_with(|| a.message.text.cmp(&b.message.text))
    });

    SarifLog {
        schema: SARIF_SCHEMA.to_string(),
        version: SARIF_VERSION.to_string(),
        runs: vec![SarifRun {
            tool: SarifTool {
                driver: SarifDriver {
                    name: "counterproof".to_string(),
                    version: env!("CARGO_PKG_VERSION").to_string(),
                    information_uri: "https://counterproof.dev".to_string(),
                    rules: default_rules(),
                },
            },
            results,
        }],
    }
}

/// Deterministic SHA-256 hex digest of the canonical JCS representation of a SARIF log.
pub fn sarif_sha256(sarif: &SarifLog) -> Result<String, String> {
    let val = serde_json::to_value(sarif).map_err(|e| e.to_string())?;
    let canonical = jcs::to_canonical_string(&val).map_err(|e| e.to_string())?;
    let mut hasher = Sha256::new();
    hasher.update(canonical.as_bytes());
    Ok(hex::encode(hasher.finalize()))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn sarif_omits_region_when_line_is_zero() {
        let findings = vec![
            Finding {
                rule_id: "CP006".to_string(),
                code: "PROVEN_VACUOUS".to_string(),
                severity: Severity::Error,
                file: "A.lean".to_string(),
                line: 0,
                column: 0,
                message: "unknown source position".to_string(),
            },
            Finding {
                rule_id: "CP002".to_string(),
                code: "sorry".to_string(),
                severity: Severity::Error,
                file: "B.lean".to_string(),
                line: 12,
                column: 5,
                message: "known source position".to_string(),
            },
        ];
        let sarif = build_sarif(&findings);
        let val = serde_json::to_value(&sarif).expect("serialize sarif");
        let results = val["runs"][0]["results"].as_array().expect("results array");
        assert_eq!(results.len(), 2);
        let loc_a = &results[0]["locations"][0]["physicalLocation"];
        assert!(loc_a.get("region").is_none(), "region must be omitted when line == 0: {loc_a}");
        let loc_b = &results[1]["locations"][0]["physicalLocation"];
        assert_eq!(loc_b["region"]["startLine"], 12);
        assert_eq!(loc_b["region"]["startColumn"], 5);
    }
}
