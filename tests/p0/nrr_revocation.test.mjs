import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import crypto from "node:crypto";
import { fileURLToPath, pathToFileURL } from "node:url";
import { execFileSync } from "node:child_process";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(HERE, "..", "..");
const VERIFY_RECEIPTS_DIR = process.env.VERIFY_RECEIPTS_DIR || path.resolve(REPO_ROOT, "..", "verify-receipts");
const { createSignedBundle, verifyBundleJson } = await import(
  pathToFileURL(path.join(VERIFY_RECEIPTS_DIR, "impl-node", "src", "receipt.mjs")).href
);
const { ed25519PublicKeyHexFromSeedHex } = await import(
  pathToFileURL(path.join(VERIFY_RECEIPTS_DIR, "impl-node", "src", "crypto.mjs")).href
);

const COUNTERPROOF_BIN =
  process.env.COUNTERPROOF_BIN ||
  (fs.existsSync(path.join(REPO_ROOT, "target", "release", "counterproof.exe"))
    ? path.join(REPO_ROOT, "target", "release", "counterproof.exe")
    : "d:\\Kerval\\state\\scratch\\cp-stats-target\\release\\counterproof.exe");
const TC_BIN_DIR = path.join(os.homedir(), ".elan", "toolchains", "leanprover--lean4---v4.36.0", "bin");
const LEAN_BIN = process.env.LEAN_BIN || path.join(TC_BIN_DIR, "lean.exe");
const CP_EXTRACT = path.join(REPO_ROOT, "lean", "CpExtract.lean");

const WITNESS_SEED = "4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb";
const REVOCATION_SEED = "c5aa8df43f9f837bedb7442f31dcb7b166d38535076f094b85ce3a2e0b4458f7";
const ATTACKER_SEED = "833fe62409237b9d62ec77587520911e9a759cec1d19755b7da901b96dca3d42";

function evaluateNrrFromDisk(nrrFilePath, revocationBundlesJson, keyring, revocationAuthorityIds, { onlineSync, syncedAt }) {
  const nrrBundleJson = fs.readFileSync(nrrFilePath, "utf8");
  const nrrCheck = verifyBundleJson(nrrBundleJson, { integrityOnly: true, keyring });
  if (!nrrCheck.ok) return { ok: false, error: "NRR_SIGNATURE_INVALID", errors: nrrCheck.errors };
  const nrrOuter = JSON.parse(nrrBundleJson);
  const nrrStmt = JSON.parse(Buffer.from(nrrOuter.dsse.payload, "base64").toString("utf8"));
  const nrr = nrrStmt.predicate.witness.inputs;

  if (!onlineSync) {
    return {
      ok: true,
      nrr_id: nrr.nrr_id,
      historical_authenticity: "VERIFIED",
      last_synced_at: syncedAt || null,
      current_validity: "UNKNOWN_OFFLINE",
      status: nrr.status,
      reopen_triggers: [],
    };
  }

  const depMap = new Map(nrr.upstream_dependencies.map((d) => [d.artifact_id, d]));
  const reopenTriggers = [];
  for (const revJson of revocationBundlesJson) {
    const revCheck = verifyBundleJson(revJson, { integrityOnly: true, keyring });
    if (!revCheck.ok) continue;
    const revOuter = JSON.parse(revJson);
    const authorizedSigner = (revOuter.dsse.signatures || []).some((s) => revocationAuthorityIds.has(s.keyid));
    if (!authorizedSigner) continue;
    const revStmt = JSON.parse(Buffer.from(revOuter.dsse.payload, "base64").toString("utf8"));
    const rev = revStmt.predicate.witness.inputs;
    const dep = depMap.get(rev.target_artifact_id);
    if (rev.event_type === "NISO_RP_45_2024_REVOCATION" && dep && rev.target_digest_sha256 === dep.digest_sha256) {
      reopenTriggers.push({
        target_artifact_id: rev.target_artifact_id,
        target_digest_sha256: rev.target_digest_sha256,
        revocation_id: revStmt.predicate.receipt_id,
        revocation_code: rev.revocation_code,
        revoked_at: revStmt.predicate.created_at,
      });
    }
  }
  const newStatus = reopenTriggers.length > 0 ? "REOPEN" : nrr.status;
  return {
    ok: true,
    nrr_id: nrr.nrr_id,
    historical_authenticity: "VERIFIED",
    last_synced_at: syncedAt,
    current_validity: newStatus === "REOPEN" ? "REOPENED_BY_UPSTREAM_REVOCATION" : "ACTIVE_BOUNDED_IMPASSE",
    status: newStatus,
    reopen_triggers: reopenTriggers,
  };
}

test("P0 Condition 4 (S4+M1): compiled DepLemma.olean + FULL extraction of ImpasseTarget (zero CP006) + revocation controls", () => {
  const work = fs.mkdtempSync(path.join(os.tmpdir(), "discoveria-nrr-"));
  try {
    const witnessPub = ed25519PublicKeyHexFromSeedHex(WITNESS_SEED);
    const revPub = ed25519PublicKeyHexFromSeedHex(REVOCATION_SEED);
    const keyring = {
      "discoveria-nrr-witness-1": { alg: "ed25519", role: "signer", public_key_hex: witnessPub },
      "discoveria-revocation-authority-1": { alg: "ed25519", role: "signer", public_key_hex: revPub },
    };
    const revocationAuthorityIds = new Set(["discoveria-revocation-authority-1"]);

    const wsDir = path.join(work, "ws_imported_impasse");
    const oleanDir = path.join(work, "oleans");
    fs.mkdirSync(wsDir, { recursive: true });
    fs.mkdirSync(oleanDir, { recursive: true });
    fs.writeFileSync(path.join(wsDir, "lean-toolchain"), "leanprover/lean4:v4.36.0\n", "utf8");

    const depContent = "theorem helper_comm (a b : Nat) : a + b = b + a := Nat.add_comm a b\n";
    const targetContent = [
      "import DepLemma",
      "theorem impasse_using_dep (a b c : Nat) : a + b + c = b + a + c := by",
      "  have h := helper_comm a b",
      "  sorry",
      "",
    ].join("\n");
    const unrelatedContent = "theorem unrelated_lemma : 1 = 1 := rfl\n";

    const depPath = path.join(wsDir, "DepLemma.lean");
    const targetPath = path.join(wsDir, "ImpasseTarget.lean");
    fs.writeFileSync(depPath, depContent, "utf8");
    fs.writeFileSync(targetPath, targetContent, "utf8");
    fs.writeFileSync(path.join(work, "Unrelated.lean"), unrelatedContent, "utf8");

    // Compile DepLemma.lean -> DepLemma.olean so Lean & CpExtract resolve `import DepLemma` cleanly
    const depOlean = path.join(oleanDir, "DepLemma.olean");
    execFileSync(LEAN_BIN, ["-R", wsDir, "-o", depOlean, depPath], { cwd: wsDir, encoding: "utf8" });
    assert.equal(fs.existsSync(depOlean), true, "DepLemma.olean must be built before audit");

    const auditEnv = {
      ...process.env,
      LEAN_PATH: process.env.LEAN_PATH ? `${oleanDir}${path.delimiter}${process.env.LEAN_PATH}` : oleanDir,
    };

    const t0 = Date.now();
    let auditRaw = "";
    try {
      auditRaw = execFileSync(
        COUNTERPROOF_BIN,
        ["audit", wsDir, "--trusted-local", "--lean-bin", LEAN_BIN, "--cp-extract", CP_EXTRACT],
        { env: auditEnv, encoding: "utf8" }
      );
    } catch (e) {
      auditRaw = String(e.stdout || "");
    }
    const auditCostMs = Date.now() - t0;
    const auditDoc = JSON.parse(auditRaw);

    if (process.env.NRR_AUDIT_RAW_PATH) {
      fs.writeFileSync(process.env.NRR_AUDIT_RAW_PATH, auditRaw, "utf8");
    }

    // Strict S4 assertions: COMPLETE extraction, ZERO CP006 import error, BOTH declarations extracted
    assert.equal(auditDoc.execution, "complete", `Expected complete extraction, got ${auditDoc.execution}: ${JSON.stringify(auditDoc.reasons)}`);
    assert.equal(auditDoc.files_scanned, 2);
    assert.equal(auditDoc.trust_tier, "t4_incomplete_or_vacuous");
    assert.equal((auditDoc.reasons || []).some((r) => r.includes("CP006")), false, `CP006 forbidden: ${JSON.stringify(auditDoc.reasons)}`);
    const declNames = (auditDoc.declarations || []).map((d) => d.name);
    assert.ok(declNames.includes("helper_comm"), `helper_comm missing from extracted declarations: ${JSON.stringify(declNames)}`);
    assert.ok(declNames.includes("impasse_using_dep"), `impasse_using_dep missing from extracted declarations: ${JSON.stringify(declNames)}`);

    const auditReportSha256 = crypto.createHash("sha256").update(auditRaw, "utf8").digest("hex");
    const targetSha256 = crypto.createHash("sha256").update(targetContent, "utf8").digest("hex");
    const targetSha3 = crypto.createHash("sha3-256").update(targetContent, "utf8").digest("hex");
    const depSha256 = crypto.createHash("sha256").update(depContent, "utf8").digest("hex");
    const depSha3 = crypto.createHash("sha3-256").update(depContent, "utf8").digest("hex");
    const unrelatedSha256 = crypto.createHash("sha256").update(unrelatedContent, "utf8").digest("hex");

    const nrrStatement = {
      _type: "https://in-toto.io/Statement/v1",
      subject: [{ name: "nrr:discoveria-p0-001:impasse-using-dep", digest: { sha256: targetSha256, sha3_256: targetSha3 } }],
      predicateType: "https://verify-receipts.org/predicates/mechanical-audit/v2",
      predicate: {
        spec_version: "verify-receipts/2",
        receipt_id: "vr2:2027-01-02:nrr:003",
        domain: "mathematics",
        created_at: "2027-01-02T05:58:00Z",
        claim_ref: { id: "nrr-001-impasse-using-dep", category: "nrr_v0_2_5", check_type: "formal_obstruction", verdict_code: "CLOSED_BOUNDED" },
        witness: {
          kind: "nrr_v0_2_5_bounded_dead_end",
          inputs: {
            nrr_version: "0.2.5",
            nrr_id: "NRR-2027-01-02-001",
            impasse_class: "formal_obstruction",
            status: "CLOSED_BOUNDED",
            bounded_scope: {
              scope_level: "WORKSPACE_TWO_FILE_TOOLCHAIN_PINNED",
              lean_toolchain: auditDoc.lean_toolchain,
              target_file: "ImpasseTarget.lean",
              imported_module: "DepLemma",
              referenced_symbol: "helper_comm",
              extracted_declarations: declNames,
              files_scanned: auditDoc.files_scanned,
              audit_report_sha256: auditReportSha256,
              audit_sources_sha256: auditDoc.sources_sha256,
              audit_cost_ms: auditCostMs,
              findings_count: auditDoc.findings_count,
            },
            upstream_dependencies: [
              {
                artifact_id: "lean:DepLemma.lean",
                digest_sha256: depSha256,
                role: "imported_lean_module",
              },
            ],
            reopen_conditions: ["UPSTREAM_DEPENDENCY_REVOKED", "LEAN_TOOLCHAIN_KERNEL_CVE_FIXED"],
          },
          expected_output: {
            verdict: String(auditDoc.trust_tier).toUpperCase(),
            reopen_on_upstream_revocation: true,
          },
        },
        actor: { kind: "human_orcid", id: "orcid:0009-0009-9710-3682", orcid: "0009-0009-9710-3682", agent_meta: null },
      },
    };

    const nrrPath = process.env.NRR_EXPORT_PATH || path.join(work, "nrr-001-guillemet-sorry.json");
    const nrrBundle = createSignedBundle(nrrStatement, [{ keyid: "discoveria-nrr-witness-1", seed_hex: WITNESS_SEED }]);
    fs.writeFileSync(nrrPath, JSON.stringify(nrrBundle, null, 2), "utf8");

    const offline = evaluateNrrFromDisk(nrrPath, [], keyring, revocationAuthorityIds, { onlineSync: false, syncedAt: "2027-01-02T05:58:00Z" });
    assert.equal(offline.ok, true);
    assert.equal(offline.historical_authenticity, "VERIFIED");
    assert.equal(offline.current_validity, "UNKNOWN_OFFLINE");
    assert.equal(offline.status, "CLOSED_BOUNDED");

    const makeRevStatement = (artifactId, targetDigest) => ({
      _type: "https://in-toto.io/Statement/v1",
      subject: [{ name: `revocation:${artifactId}`, digest: { sha256: targetDigest, sha3_256: depSha3 } }],
      predicateType: "https://verify-receipts.org/predicates/mechanical-audit/v2",
      predicate: {
        spec_version: "verify-receipts/2",
        receipt_id: "vr2:2027-01-02:rev:003",
        domain: "mathematics",
        created_at: "2027-01-02T05:59:00Z",
        claim_ref: { id: "rev-dep-lemma", category: "niso_rp_45_2024", check_type: "revocation_notice", verdict_code: "REVOKED" },
        witness: {
          kind: "niso_rp_45_2024_revocation",
          inputs: {
            event_type: "NISO_RP_45_2024_REVOCATION",
            target_artifact_id: artifactId,
            target_digest_sha256: targetDigest,
            revocation_code: "COUNTEREXAMPLE_INVALIDATES_IMPORTED_LEMMA",
          },
          expected_output: { propagate_reopen: true },
        },
        actor: { kind: "human_orcid", id: "orcid:0009-0009-9710-3682", orcid: "0009-0009-9710-3682", agent_meta: null },
      },
    });

    const forgedRev = JSON.stringify(createSignedBundle(makeRevStatement("lean:DepLemma.lean", depSha256), [{ keyid: "discoveria-revocation-authority-1", seed_hex: ATTACKER_SEED }]));
    assert.equal(evaluateNrrFromDisk(nrrPath, [forgedRev], keyring, revocationAuthorityIds, { onlineSync: true, syncedAt: "2027-01-02T05:59:10Z" }).status, "CLOSED_BOUNDED");

    const noMandateRev = JSON.stringify(createSignedBundle(makeRevStatement("lean:DepLemma.lean", depSha256), [{ keyid: "discoveria-nrr-witness-1", seed_hex: WITNESS_SEED }]));
    assert.equal(evaluateNrrFromDisk(nrrPath, [noMandateRev], keyring, revocationAuthorityIds, { onlineSync: true, syncedAt: "2027-01-02T05:59:20Z" }).status, "CLOSED_BOUNDED");

    const wrongVerRev = JSON.stringify(createSignedBundle(makeRevStatement("lean:DepLemma.lean", "f".repeat(64)), [{ keyid: "discoveria-revocation-authority-1", seed_hex: REVOCATION_SEED }]));
    assert.equal(evaluateNrrFromDisk(nrrPath, [wrongVerRev], keyring, revocationAuthorityIds, { onlineSync: true, syncedAt: "2027-01-02T05:59:30Z" }).status, "CLOSED_BOUNDED");

    const unrelatedRev = JSON.stringify(createSignedBundle(makeRevStatement("lean:Unrelated.lean", unrelatedSha256), [{ keyid: "discoveria-revocation-authority-1", seed_hex: REVOCATION_SEED }]));
    assert.equal(evaluateNrrFromDisk(nrrPath, [unrelatedRev], keyring, revocationAuthorityIds, { onlineSync: true, syncedAt: "2027-01-02T05:59:40Z" }).status, "CLOSED_BOUNDED");

    const validRev = JSON.stringify(createSignedBundle(makeRevStatement("lean:DepLemma.lean", depSha256), [{ keyid: "discoveria-revocation-authority-1", seed_hex: REVOCATION_SEED }]));
    const reopened = evaluateNrrFromDisk(nrrPath, [validRev], keyring, revocationAuthorityIds, { onlineSync: true, syncedAt: "2027-01-02T05:59:50Z" });
    assert.equal(reopened.ok, true);
    assert.equal(reopened.status, "REOPEN");
    assert.equal(reopened.current_validity, "REOPENED_BY_UPSTREAM_REVOCATION");
    assert.equal(reopened.reopen_triggers.length, 1);
    assert.equal(reopened.reopen_triggers[0].target_digest_sha256, depSha256);
  } finally {
    fs.rmSync(work, { recursive: true, force: true });
  }
});
