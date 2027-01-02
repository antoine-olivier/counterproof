//! in-toto Statement v1 wrapped in a DSSE envelope, signed with Ed25519 over canonical JCS.
//!
//! Verification strictly separates three independent dimensions (Astra C2):
//! - `signature_valid`: cryptographic Ed25519 verification over DSSE PAE(JCS(statement)).
//! - `signer_trusted`: signing key matches the caller's trusted `--pub-key` and `predicate.key_id`.
//! - `policy_compliant`: coverage, execution, and trust tier satisfy policy requirements.

use crate::jcs::{self, JcsError};
use crate::policy::{
    CoverageLevel, ExecutionStatus, PolicyProfile, SemanticStatus, TrustTier,
};
use crate::scan::ScanReport;
use crate::sha3::sha3_256_hex;
use ring::signature::{ED25519, Ed25519KeyPair, KeyPair, UnparsedPublicKey};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;
use std::fs::{self, OpenOptions};
use std::io::Write;
use std::path::Path;
use thiserror::Error;

fn verify_ed25519_sig(pub_key: &[u8], msg: &[u8], sig: &[u8]) -> bool {
    UnparsedPublicKey::new(&ED25519, pub_key)
        .verify(msg, sig)
        .is_ok()
}

pub const IN_TOTO_STATEMENT_TYPE: &str = "https://in-toto.io/Statement/v1";
pub const PROOF_AUDIT_PREDICATE_TYPE: &str = "https://counterproof.dev/attestation/proof-audit/v1";
pub const VERIFY_RECEIPTS_PREDICATE_V2: &str =
    "https://verify-receipts.org/predicates/mechanical-audit/v2";
pub const VERIFY_RECEIPTS_BUNDLE_FORMAT_V2: &str = "verify-receipts.bundle/2";
pub const DSSE_PAYLOAD_TYPE: &str = "application/vnd.in-toto+json";

#[derive(Debug, Error)]
pub enum ReceiptError {
    #[error("I/O error: {0}")]
    Io(#[from] std::io::Error),
    #[error("refusing to overwrite existing key file: {0}")]
    FileExists(String),
    #[error("JCS canonicalization failed: {0}")]
    Jcs(#[from] JcsError),
    #[error("JSON error: {0}")]
    Json(#[from] serde_json::Error),
    #[error("hex decode error: {0}")]
    Hex(#[from] hex::FromHexError),
    #[error("base64 decode error: {0}")]
    Base64(String),
    #[error("invalid Ed25519 key material")]
    InvalidKey,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Subject {
    pub name: String,
    pub digest: BTreeMap<String, String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ProofAuditPredicate {
    pub sources_sha256: String,
    pub lean_toolchain: Option<String>,
    pub lean_toolchain_sha256: Option<String>,
    pub sarif_sha256: String,
    pub coverage: CoverageLevel,
    pub execution: ExecutionStatus,
    pub trust_tier: TrustTier,
    pub semantic: SemanticStatus,
    pub reasons: Vec<String>,
    pub checks_run: Vec<String>,
    pub checks_missing: Vec<String>,
    pub key_id: String,
    pub policy_profile: PolicyProfile,
    pub tool_name: String,
    pub tool_version: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct InTotoStatement {
    #[serde(rename = "_type")]
    pub statement_type: String,
    pub subject: Vec<Subject>,
    #[serde(rename = "predicateType")]
    pub predicate_type: String,
    pub predicate: ProofAuditPredicate,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct DsseSignature {
    pub keyid: String,
    pub sig: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub pub_key_hex: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct DsseEnvelope {
    #[serde(rename = "payloadType")]
    pub payload_type: String,
    pub payload: String,
    pub signatures: Vec<DsseSignature>,
}

#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct VerifyRequirements {
    pub require_coverage: Option<CoverageLevel>,
    pub require_max_tier: Option<TrustTier>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct VerificationReport {
    pub signature_valid: bool,
    pub signer_trusted: bool,
    pub policy_compliant: bool,
    pub verified: bool,
    pub key_id: Option<String>,
    pub trusted_key_id: String,
    pub coverage: Option<CoverageLevel>,
    pub execution: Option<ExecutionStatus>,
    pub trust_tier: Option<TrustTier>,
    pub semantic: Option<SemanticStatus>,
    pub errors: Vec<String>,
}

/// Derive a stable 16-hex-char `key_id` from a raw 32-byte Ed25519 public key.
pub fn key_id_for_public_key(pub_bytes: &[u8]) -> String {
    let mut hasher = Sha256::new();
    hasher.update(pub_bytes);
    hex::encode(hasher.finalize())[..16].to_string()
}

/// Generate a fresh Ed25519 key pair `(pkcs8_bytes, raw_pub_bytes, key_id)`.
#[cfg(not(target_arch = "wasm32"))]
pub fn generate_keypair() -> Result<(Vec<u8>, Vec<u8>, String), ReceiptError> {
    let rng = ring::rand::SystemRandom::new();
    let pkcs8 = Ed25519KeyPair::generate_pkcs8(&rng).map_err(|_| ReceiptError::InvalidKey)?;
    let kp = Ed25519KeyPair::from_pkcs8(pkcs8.as_ref()).map_err(|_| ReceiptError::InvalidKey)?;
    let pub_bytes = kp.public_key().as_ref().to_vec();
    let key_id = key_id_for_public_key(&pub_bytes);
    Ok((pkcs8.as_ref().to_vec(), pub_bytes, key_id))
}

/// Generate and write an Ed25519 key pair as hex files. NEVER overwrites existing files.
#[cfg(not(target_arch = "wasm32"))]
pub fn keygen_to_files(out_priv: &Path, out_pub: &Path) -> Result<String, ReceiptError> {
    if out_priv.exists() {
        return Err(ReceiptError::FileExists(out_priv.display().to_string()));
    }
    if out_pub.exists() {
        return Err(ReceiptError::FileExists(out_pub.display().to_string()));
    }
    let (pkcs8, pub_bytes, key_id) = generate_keypair()?;

    if let Some(parent) = out_priv.parent()
        && !parent.as_os_str().is_empty()
    {
        fs::create_dir_all(parent)?;
    }
    if let Some(parent) = out_pub.parent()
        && !parent.as_os_str().is_empty()
    {
        fs::create_dir_all(parent)?;
    }

    let mut priv_file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(out_priv)?;
    priv_file.write_all(hex::encode(&pkcs8).as_bytes())?;
    priv_file.write_all(b"\n")?;

    let mut pub_file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(out_pub)?;
    pub_file.write_all(hex::encode(&pub_bytes).as_bytes())?;
    pub_file.write_all(b"\n")?;

    Ok(key_id)
}

#[cfg(not(target_arch = "wasm32"))]
pub fn read_hex_key_file(path: &Path) -> Result<Vec<u8>, ReceiptError> {
    let raw = fs::read_to_string(path)?;
    Ok(hex::decode(raw.trim())?)
}

/// DSSE v1 Pre-Authentication Encoding (PAE):
/// `DSSEv1 <len(type)> <type> <len(body)> <body>`
pub fn dsse_pae(payload_type: &str, payload_bytes: &[u8]) -> Vec<u8> {
    let header = format!(
        "DSSEv1 {} {} {} ",
        payload_type.len(),
        payload_type,
        payload_bytes.len()
    );
    let mut out = Vec::with_capacity(header.len() + payload_bytes.len());
    out.extend_from_slice(header.as_bytes());
    out.extend_from_slice(payload_bytes);
    out
}

/// Build an in-toto Statement v1 from a `ScanReport` and `sarif_sha256`.
pub fn build_statement(
    report: &ScanReport,
    sarif_sha256: String,
    key_id: String,
) -> InTotoStatement {
    let mut source_digest = BTreeMap::new();
    source_digest.insert("sha256".to_string(), report.sources_sha256.clone());

    let mut sarif_digest = BTreeMap::new();
    sarif_digest.insert("sha256".to_string(), sarif_sha256.clone());

    let mut subjects = vec![
        Subject {
            name: "lean-sources".to_string(),
            digest: source_digest,
        },
        Subject {
            name: "sarif-2.1.0".to_string(),
            digest: sarif_digest,
        },
    ];
    if let Some(tc_sha) = &report.lean_toolchain_sha256 {
        let mut tc_digest = BTreeMap::new();
        tc_digest.insert("sha256".to_string(), tc_sha.clone());
        subjects.push(Subject {
            name: "lean-toolchain".to_string(),
            digest: tc_digest,
        });
    }

    InTotoStatement {
        statement_type: IN_TOTO_STATEMENT_TYPE.to_string(),
        subject: subjects,
        predicate_type: PROOF_AUDIT_PREDICATE_TYPE.to_string(),
        predicate: ProofAuditPredicate {
            sources_sha256: report.sources_sha256.clone(),
            lean_toolchain: report.lean_toolchain.clone(),
            lean_toolchain_sha256: report.lean_toolchain_sha256.clone(),
            sarif_sha256,
            coverage: report.verdict.coverage,
            execution: report.verdict.execution,
            trust_tier: report.verdict.trust_tier,
            semantic: report.verdict.semantic,
            reasons: report.verdict.reasons.clone(),
            checks_run: report.verdict.checks_run.clone(),
            checks_missing: report.verdict.checks_missing.clone(),
            key_id,
            policy_profile: report.policy_profile,
            tool_name: "counterproof".to_string(),
            tool_version: env!("CARGO_PKG_VERSION").to_string(),
        },
    }
}

/// Sign an `InTotoStatement` as a canonical JCS DSSE envelope using PKCS#8 Ed25519 key bytes.
#[cfg(not(target_arch = "wasm32"))]
pub fn sign_statement(
    statement: &InTotoStatement,
    pkcs8_private_key: &[u8],
) -> Result<DsseEnvelope, ReceiptError> {
    let kp = Ed25519KeyPair::from_pkcs8(pkcs8_private_key).map_err(|_| ReceiptError::InvalidKey)?;
    let pub_bytes = kp.public_key().as_ref();
    let derived_key_id = key_id_for_public_key(pub_bytes);

    let val = serde_json::to_value(statement)?;
    let canonical = jcs::to_canonical_string(&val)?;
    let payload_bytes = canonical.as_bytes();
    let pae = dsse_pae(DSSE_PAYLOAD_TYPE, payload_bytes);
    let sig = kp.sign(&pae);

    Ok(DsseEnvelope {
        payload_type: DSSE_PAYLOAD_TYPE.to_string(),
        payload: base64_encode(payload_bytes),
        signatures: vec![DsseSignature {
            keyid: derived_key_id,
            sig: base64_encode(sig.as_ref()),
            pub_key_hex: Some(hex::encode(pub_bytes)),
        }],
    })
}

/// Verify a DSSE receipt, separating `signature_valid`, `signer_trusted`, and `policy_compliant`.
pub fn verify_receipt(
    envelope: &DsseEnvelope,
    trusted_pub_key: &[u8],
    requirements: &VerifyRequirements,
) -> VerificationReport {
    let trusted_key_id = key_id_for_public_key(trusted_pub_key);
    let mut errors = Vec::new();

    if envelope.payload_type != DSSE_PAYLOAD_TYPE {
        errors.push(format!(
            "unexpected DSSE payloadType `{}` (expected `{DSSE_PAYLOAD_TYPE}`)",
            envelope.payload_type
        ));
    }

    let payload_bytes = match base64_decode(&envelope.payload) {
        Ok(b) => b,
        Err(e) => {
            errors.push(format!("invalid base64 payload: {e}"));
            return VerificationReport {
                signature_valid: false,
                signer_trusted: false,
                policy_compliant: false,
                verified: false,
                key_id: None,
                trusted_key_id,
                coverage: None,
                execution: None,
                trust_tier: None,
                semantic: None,
                errors,
            };
        }
    };

    let statement: InTotoStatement = match serde_json::from_slice(&payload_bytes) {
        Ok(s) => s,
        Err(e) => {
            errors.push(format!("invalid in-toto statement JSON: {e}"));
            return VerificationReport {
                signature_valid: false,
                signer_trusted: false,
                policy_compliant: false,
                verified: false,
                key_id: None,
                trusted_key_id,
                coverage: None,
                execution: None,
                trust_tier: None,
                semantic: None,
                errors,
            };
        }
    };

    // Enforce strict JCS canonicalization of the signed bytes.
    let canonical_ok = serde_json::to_value(&statement)
        .ok()
        .and_then(|v| jcs::to_canonical_string(&v).ok())
        .is_some_and(|c| c.as_bytes() == payload_bytes.as_slice());
    if !canonical_ok {
        errors.push("payload is not canonical RFC 8785 JCS".to_string());
    }

    if statement.statement_type != IN_TOTO_STATEMENT_TYPE {
        errors.push(format!(
            "unexpected in-toto _type `{}`",
            statement.statement_type
        ));
    }
    if statement.predicate_type != PROOF_AUDIT_PREDICATE_TYPE {
        errors.push(format!(
            "unexpected predicateType `{}`",
            statement.predicate_type
        ));
    }

    // 1. Cryptographic signature verification (`signature_valid`) & 2. Signer trust (`signer_trusted`).
    let mut signature_valid = false;
    let mut signer_trusted = false;
    let mut sig_key_id: Option<String> = None;

    if let Some(first_sig) = envelope.signatures.first() {
        sig_key_id = Some(first_sig.keyid.clone());
        let pae = dsse_pae(&envelope.payload_type, &payload_bytes);
        match base64_decode(&first_sig.sig) {
            Ok(sig_bytes) => {
                // First try verifying with the caller's trusted public key.
                if verify_ed25519_sig(trusted_pub_key, &pae, &sig_bytes) {
                    signature_valid = canonical_ok && envelope.payload_type == DSSE_PAYLOAD_TYPE;
                    if signature_valid
                        && first_sig.keyid == trusted_key_id
                        && statement.predicate.key_id == trusted_key_id
                    {
                        signer_trusted = true;
                    } else if signature_valid {
                        errors.push(format!(
                            "key_id mismatch: sig=`{}`, predicate=`{}`, trusted=`{}`",
                            first_sig.keyid, statement.predicate.key_id, trusted_key_id
                        ));
                    }
                } else if let Some(embedded_hex) = &first_sig.pub_key_hex
                    && let Ok(embedded_pub) = hex::decode(embedded_hex)
                    && key_id_for_public_key(&embedded_pub) == first_sig.keyid
                {
                    // Check whether the signature is cryptographically valid under the signer's own key,
                    // while keeping `signer_trusted = false` because it is not the trusted key.
                    if verify_ed25519_sig(&embedded_pub, &pae, &sig_bytes) {
                        signature_valid =
                            canonical_ok && envelope.payload_type == DSSE_PAYLOAD_TYPE;
                        signer_trusted = false;
                        errors.push(format!(
                            "signer key `{}` is not trusted (expected `{trusted_key_id}`)",
                            first_sig.keyid
                        ));
                    } else {
                        errors.push("Ed25519 signature verification failed".to_string());
                    }
                } else {
                    errors.push("Ed25519 signature verification failed".to_string());
                }
            }
            Err(e) => errors.push(format!("invalid base64 signature: {e}")),
        }
    } else {
        errors.push("DSSE envelope contains no signatures".to_string());
    }

    // 3. Policy compliance (`policy_compliant`) — evaluated independently of signature/trust!
    let pred = &statement.predicate;
    let mut policy_compliant = true;

    // Enforce C2 invariant even on externally crafted receipts!
    if pred.coverage == CoverageLevel::StaticOnly && pred.trust_tier.is_verified_t0_to_t3() {
        policy_compliant = false;
        errors.push(format!(
            "policy invariant C2 violated: static_only receipt claims {:?}",
            pred.trust_tier
        ));
    }
    if pred.coverage == CoverageLevel::Extracted
        && matches!(
            pred.trust_tier,
            TrustTier::T0ParanoidMultiKernel | TrustTier::T1PureKernel
        )
    {
        policy_compliant = false;
        errors.push(format!(
            "policy invariant C2 violated: extracted receipt cannot claim {:?}",
            pred.trust_tier
        ));
    }

    if pred.execution != ExecutionStatus::Complete {
        policy_compliant = false;
        errors.push(format!(
            "execution status is {:?}, expected complete",
            pred.execution
        ));
    }

    if let Some(req_cov) = requirements.require_coverage
        && !pred.coverage.satisfies(req_cov)
    {
        policy_compliant = false;
        errors.push(format!(
            "coverage {:?} does not satisfy required {:?}",
            pred.coverage, req_cov
        ));
    }

    if let Some(max_tier) = requirements.require_max_tier
        && !pred.trust_tier.within_max_tier(max_tier)
    {
        policy_compliant = false;
        errors.push(format!(
            "trust_tier {:?} does not satisfy max allowed tier {:?}",
            pred.trust_tier, max_tier
        ));
    }

    if pred.trust_tier == TrustTier::T4IncompleteOrVacuous
        && requirements.require_max_tier != Some(TrustTier::T4IncompleteOrVacuous)
    {
        policy_compliant = false;
        errors.push("trust_tier is t4_incomplete_or_vacuous".to_string());
    }

    let verified = signature_valid && signer_trusted && policy_compliant;

    VerificationReport {
        signature_valid,
        signer_trusted,
        policy_compliant,
        verified,
        key_id: sig_key_id,
        trusted_key_id,
        coverage: Some(pred.coverage),
        execution: Some(pred.execution),
        trust_tier: Some(pred.trust_tier),
        semantic: Some(pred.semantic),
        errors,
    }
}

// ---------------------------------------------------------------------------
// Minimal pure-Rust RFC 4648 Base64 (zero extra crate dependencies)
// ---------------------------------------------------------------------------

const B64_TABLE: &[u8; 64] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

pub fn base64_encode(input: &[u8]) -> String {
    let mut out = String::with_capacity(input.len().div_ceil(3) * 4);
    for chunk in input.chunks(3) {
        let b0 = chunk[0] as u32;
        let b1 = if chunk.len() > 1 { chunk[1] as u32 } else { 0 };
        let b2 = if chunk.len() > 2 { chunk[2] as u32 } else { 0 };
        let triple = (b0 << 16) | (b1 << 8) | b2;

        out.push(B64_TABLE[((triple >> 18) & 0x3F) as usize] as char);
        out.push(B64_TABLE[((triple >> 12) & 0x3F) as usize] as char);
        if chunk.len() > 1 {
            out.push(B64_TABLE[((triple >> 6) & 0x3F) as usize] as char);
        } else {
            out.push('=');
        }
        if chunk.len() > 2 {
            out.push(B64_TABLE[(triple & 0x3F) as usize] as char);
        } else {
            out.push('=');
        }
    }
    out
}

pub fn base64_decode(input: &str) -> Result<Vec<u8>, ReceiptError> {
    let bytes = input.as_bytes();
    if !bytes.len().is_multiple_of(4) {
        return Err(ReceiptError::Base64("length not multiple of 4".to_string()));
    }
    let val = |b: u8| -> Result<u8, ReceiptError> {
        match b {
            b'A'..=b'Z' => Ok(b - b'A'),
            b'a'..=b'z' => Ok(b - b'a' + 26),
            b'0'..=b'9' => Ok(b - b'0' + 52),
            b'+' => Ok(62),
            b'/' => Ok(63),
            _ => Err(ReceiptError::Base64(format!("invalid byte {b}"))),
        }
    };
    let mut out = Vec::with_capacity((bytes.len() / 4) * 3);
    for (idx, chunk) in bytes.chunks_exact(4).enumerate() {
        let is_last = (idx + 1) * 4 == bytes.len();
        let a = val(chunk[0])? as u32;
        let b = val(chunk[1])? as u32;
        if chunk[2] == b'=' {
            if !is_last || chunk[3] != b'=' {
                return Err(ReceiptError::Base64("invalid padding".to_string()));
            }
            out.push(((a << 2) | (b >> 4)) as u8);
        } else if chunk[3] == b'=' {
            if !is_last {
                return Err(ReceiptError::Base64("invalid padding".to_string()));
            }
            let c = val(chunk[2])? as u32;
            out.push(((a << 2) | (b >> 4)) as u8);
            out.push((((b & 0x0F) << 4) | (c >> 2)) as u8);
        } else {
            let c = val(chunk[2])? as u32;
            let d = val(chunk[3])? as u32;
            out.push(((a << 2) | (b >> 4)) as u8);
            out.push((((b & 0x0F) << 4) | (c >> 2)) as u8);
            out.push((((c & 0x03) << 6) | d) as u8);
        }
    }
    Ok(out)
}

fn trust_tier_verdict_code(tier: TrustTier) -> &'static str {
    match tier {
        TrustTier::T0ParanoidMultiKernel => "T0_PARANOID_MULTI_KERNEL",
        TrustTier::T1PureKernel => "T1_PURE_KERNEL",
        TrustTier::T2ConditionalAxioms => "T2_CONDITIONAL_AXIOMS",
        TrustTier::T3ExtendedTcbNative => "T3_EXTENDED_TCB_NATIVE",
        TrustTier::T4IncompleteOrVacuous => "T4_INCOMPLETE_OR_VACUOUS",
        TrustTier::Indeterminate => "INDETERMINATE",
    }
}

/// Format current UTC timestamp as `YYYY-MM-DDTHH:MM:SSZ` using stdlib only.
pub fn utc_now_rfc3339() -> String {
    let secs = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map(|d| d.as_secs() as i64)
        .unwrap_or(0);
    let days = secs.div_euclid(86_400);
    let tod = secs.rem_euclid(86_400);
    let hour = tod / 3_600;
    let minute = (tod % 3_600) / 60;
    let second = tod % 60;

    // Howard Hinnant civil-from-days algorithm
    let z = days + 719_468;
    let era = if z >= 0 { z } else { z - 146_096 } / 146_097;
    let doe = (z - era * 146_097) as u64;
    let yoe = (doe - doe / 1_460 + doe / 36_524 - doe / 146_096) / 365;
    let y = yoe as i64 + era * 400;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let d = doy - (153 * mp + 2) / 5 + 1;
    let m = if mp < 10 { mp + 3 } else { mp - 9 };
    let year = if m <= 2 { y + 1 } else { y };
    format!("{year:04}-{m:02}-{d:02}T{hour:02}:{minute:02}:{second:02}Z")
}

/// Sign a native `verify-receipts.bundle/2` JSON object directly consumable offline
/// by `verify-receipts/impl-node` (JCS RFC 8785, dual sha256 + sha3_256, DSSE Ed25519).
pub fn sign_verify_receipts_bundle_v2(
    report: &ScanReport,
    sarif_sha256: &str,
    pkcs8_private_key: &[u8],
    created_at_utc: &str,
) -> Result<serde_json::Value, ReceiptError> {
    let kp = Ed25519KeyPair::from_pkcs8(pkcs8_private_key).map_err(|_| ReceiptError::InvalidKey)?;
    let pub_bytes = kp.public_key().as_ref();
    let key_id = key_id_for_public_key(pub_bytes);

    let subject_seed = format!("{}|{}", report.sources_sha256, sarif_sha256);
    let subject_sha256 = hex::encode(Sha256::digest(subject_seed.as_bytes()));
    let subject_sha3_256 = sha3_256_hex(subject_seed.as_bytes());
    let receipt_id = format!("counterproof:{}", &subject_sha256[..16]);

    let verdict_code = trust_tier_verdict_code(report.verdict.trust_tier);
    let statement = serde_json::json!({
        "_type": IN_TOTO_STATEMENT_TYPE,
        "subject": [
            {
                "name": "counterproof:lean-audit",
                "digest": {
                    "sha256": subject_sha256,
                    "sha3_256": subject_sha3_256
                }
            }
        ],
        "predicateType": VERIFY_RECEIPTS_PREDICATE_V2,
        "predicate": {
            "spec_version": "verify-receipts/2",
            "receipt_id": receipt_id,
            "domain": "formal-verification",
            "created_at": created_at_utc,
            "claim_ref": {
                "id": format!("sources/{}", &report.sources_sha256[..16]),
                "category": "lean4-audit",
                "check_type": "counterproof-v2",
                "verdict_code": verdict_code
            },
            "witness": {
                "kind": "counterproof_mechanical_audit",
                "inputs": {
                    "sources_sha256": report.sources_sha256,
                    "sarif_sha256": sarif_sha256,
                    "lean_toolchain": report.lean_toolchain,
                    "policy_profile": report.policy_profile
                },
                "expected_output": {
                    "coverage": report.verdict.coverage,
                    "execution": report.verdict.execution,
                    "trust_tier": report.verdict.trust_tier,
                    "semantic": report.verdict.semantic,
                    "findings_count": report.findings.len() as u64,
                    "files_scanned": report.files_scanned as u64,
                    "declarations_total": report.declarations.total as u64
                }
            },
            "actor": {
                "kind": "ci_runner",
                "id": "ci:counterproof-v2",
                "orcid": null,
                "agent_meta": null
            }
        }
    });

    let canonical = jcs::to_canonical_string(&statement)?;
    let payload_bytes = canonical.as_bytes();
    let payload_sha256 = hex::encode(Sha256::digest(payload_bytes));
    let payload_sha3_256 = sha3_256_hex(payload_bytes);
    let pae = dsse_pae(DSSE_PAYLOAD_TYPE, payload_bytes);
    let sig = kp.sign(&pae);

    Ok(serde_json::json!({
        "format": VERIFY_RECEIPTS_BUNDLE_FORMAT_V2,
        "digests": {
            "canonicalization": "rfc8785-jcs",
            "sha256": payload_sha256,
            "sha3_256": payload_sha3_256
        },
        "dsse": {
            "payloadType": DSSE_PAYLOAD_TYPE,
            "payload": base64_encode(payload_bytes),
            "signatures": [
                {
                    "keyid": key_id,
                    "alg": "ed25519",
                    "sig": base64_encode(sig.as_ref())
                }
            ]
        }
    }))
}
