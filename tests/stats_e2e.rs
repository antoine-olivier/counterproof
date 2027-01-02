use counterproof::policy::{CoverageLevel, ExecutionStatus, PolicyProfile, TrustTier};
use counterproof::receipt::{
    VerifyRequirements, build_statement, generate_keypair, sign_statement, verify_receipt,
};
use counterproof::sarif::{build_sarif, sarif_sha256};
use counterproof::stats::{
    GrimStatus, GrimmerStatus, SdFormula, audit_text, check_count_sum_consistent, check_grim,
    check_grimmer, check_percent_sum_consistent, find_duplicate_rows,
};

#[test]
fn stats_clean_paper_respects_c2_and_signs_dsse() {
    let text = "Clinical trial result: F(1, 53) = 0.15, p = 0.70. Secondary: $r = 0.31$ ($N = 190$, $p = 1.4 \\times 10^{-5}$).";
    let (summary, report) = audit_text("PMC10434400.txt", text, 0.05, PolicyProfile::Strict);

    assert_eq!(summary.tests_extracted, 2);
    assert_eq!(summary.consistent, 2);
    assert_eq!(summary.decision_errors, 0);

    // Hard C2 invariant: statistical check alone NEVER claims T0..T3.
    assert_eq!(report.verdict.execution, ExecutionStatus::Complete);
    assert_eq!(report.verdict.coverage, CoverageLevel::StaticOnly);
    assert_eq!(report.verdict.trust_tier, TrustTier::Indeterminate);

    let sarif = build_sarif(&report.findings);
    let sarif_hash = sarif_sha256(&sarif).unwrap();

    let (pkcs8, pub_key, key_id) = generate_keypair().unwrap();
    let stmt = build_statement(&report, sarif_hash, key_id);
    let env = sign_statement(&stmt, &pkcs8).unwrap();

    let vr = verify_receipt(&env, &pub_key, &VerifyRequirements::default());
    assert!(vr.signature_valid);
    assert!(vr.signer_trusted);
    assert!(vr.policy_compliant);
    assert!(vr.verified);
}

#[test]
fn stats_decision_error_yields_t4_and_cp008_sarif_and_dsse() {
    let text = "Claimed significant: F(2, 40) = 1.10, p < .05.";
    let (summary, report) = audit_text("bad_paper.txt", text, 0.05, PolicyProfile::Strict);

    assert_eq!(summary.tests_extracted, 1);
    assert_eq!(summary.decision_errors, 1);
    assert_eq!(report.verdict.trust_tier, TrustTier::T4IncompleteOrVacuous);
    assert_eq!(report.findings.len(), 1);
    assert_eq!(report.findings[0].rule_id, "CP008");
    assert_eq!(report.findings[0].code, "STAT_DECISION_ERROR");

    let sarif = build_sarif(&report.findings);
    assert_eq!(sarif.runs[0].results.len(), 1);
    assert_eq!(sarif.runs[0].results[0].rule_id, "CP008");
    let sarif_hash = sarif_sha256(&sarif).unwrap();

    let (pkcs8, pub_key, key_id) = generate_keypair().unwrap();
    let stmt = build_statement(&report, sarif_hash, key_id);
    let env = sign_statement(&stmt, &pkcs8).unwrap();

    // Signature is valid and trusted, but T4 fails default policy compliance!
    let vr = verify_receipt(&env, &pub_key, &VerifyRequirements::default());
    assert!(vr.signature_valid);
    assert!(vr.signer_trusted);
    assert!(!vr.policy_compliant);
    assert!(!vr.verified);
}

#[test]
fn grimmer_and_table_checks_work_in_counterproof_v2() {
    assert_eq!(check_grim(12, 3.45, 2), GrimStatus::Inconsistent);
    assert_eq!(check_grim(12, 3.42, 2), GrimStatus::Consistent);
    assert_eq!(
        check_grimmer(15, 2.00, 2, 0.50, 2, SdFormula::Sample),
        GrimmerStatus::SdInconsistent
    );
    assert_eq!(
        check_grimmer(15, 2.00, 2, 0.85, 2, SdFormula::Sample),
        GrimmerStatus::Consistent
    );
    assert!(check_percent_sum_consistent(&[(33.3, 1), (33.3, 1), (33.3, 1)], 100.0));
    assert!(!check_percent_sum_consistent(&[(45.2, 1), (32.1, 1), (18.4, 1)], 100.0));
    assert!(!check_count_sum_consistent(&[42, 39, 18], 100));
    assert_eq!(
        find_duplicate_rows(
            &[
                vec!["A".into(), "1".into(), "2".into()],
                vec!["A".into(), "1".into(), "2".into()],
            ],
            3
        )
        .len(),
        1
    );
}
