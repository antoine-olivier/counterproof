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
const LEAN_BIN =
  process.env.LEAN_BIN ||
  path.join(os.homedir(), ".elan", "toolchains", "leanprover--lean4---v4.36.0", "bin", "lean.exe");
const CP_EXTRACT = path.join(REPO_ROOT, "lean", "CpExtract.lean");
const FAITHFUL_LEAN = path.join(REPO_ROOT, "lean", "fixtures", "01_faithful.lean");
const SORRY_LEAN = path.join(REPO_ROOT, "lean", "fixtures", "02_guillemet_sorry.lean");

const SIGNER_SEED_HEX = "9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60";

/**
 * External signer gate (C2): derives verdict strictly from verified audit report
 * bound to actual audited artifact bytes. Refuses to sign positive verdict on
 * empty report, unfavorable audit, or artifact hash mismatch.
 */
function signVerifiedAuditOrRefuse({ auditDoc, auditedSourcesSha256, auditedFileSha256, auditedFileSha3, keyid, seedHex }) {
  if (!auditDoc || typeof auditDoc !== "object" || Object.keys(auditDoc).length === 0) {
    return { signed: false, refusal_code: "SIGN_REFUSED_EMPTY_OR_INVALID_REPORT" };
  }
  if (typeof auditDoc.sources_sha256 !== "string" || auditDoc.sources_sha256 !== auditedSourcesSha256) {
    return { signed: false, refusal_code: "SIGN_REFUSED_ARTIFACT_HASH_MISMATCH" };
  }
  const clean =
    auditDoc.execution === "complete" &&
    auditDoc.empty_target === false &&
    Number.isInteger(auditDoc.declarations_extracted) &&
    auditDoc.declarations_extracted > 0 &&
    auditDoc.findings_count === 0 &&
    auditDoc.trust_tier !== "t4_incomplete_or_vacuous" &&
    auditDoc.trust_tier !== "t3_extended_tcb_native";

  if (!clean) {
    return { signed: false, refusal_code: "SIGN_REFUSED_UNFAVORABLE_AUDIT", trust_tier: auditDoc.trust_tier ?? null };
  }

  const statement = {
    _type: "https://in-toto.io/Statement/v1",
    subject: [{ name: "lean:01_faithful.lean", digest: { sha256: auditedFileSha256, sha3_256: auditedFileSha3 } }],
    predicateType: "https://verify-receipts.org/predicates/mechanical-audit/v2",
    predicate: {
      spec_version: "verify-receipts/2",
      receipt_id: "vr2:2027-01-02:discoveria-p0:bvs-002",
      domain: "mathematics",
      created_at: "2027-01-02T05:45:00Z",
      claim_ref: {
        id: "discoveria-p0-01_faithful",
        category: "lean4_audit",
        check_type: "separated_build_verify_sign",
        verdict_code: String(auditDoc.trust_tier).toUpperCase(),
      },
      witness: {
        kind: "lean4_counterproof_audit",
        inputs: {
          sources_sha256: auditDoc.sources_sha256,
          sarif_sha256: auditDoc.sarif_sha256,
          declarations_extracted: auditDoc.declarations_extracted,
        },
        expected_output: {
          execution: auditDoc.execution,
          findings_count: auditDoc.findings_count,
          trust_tier: auditDoc.trust_tier,
        },
      },
      actor: {
        kind: "human_orcid",
        id: "orcid:0009-0009-9710-3682",
        orcid: "0009-0009-9710-3682",
        agent_meta: null,
      },
    },
  };

  const bundle = createSignedBundle(statement, [{ keyid, seed_hex: seedHex }]);
  return { signed: true, bundle };
}

test("P0 Condition 2 (C1+C2): separated processes, verdict bound to audit bytes, negative signing refusals", () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "discoveria-bvs-"));
  try {
    const buildDir = path.join(root, "stage1_build");
    const verifyDir = path.join(root, "stage2_verify");
    const signerDir = path.join(root, "stage3_signer");
    fs.mkdirSync(buildDir, { recursive: true });
    fs.mkdirSync(verifyDir, { recursive: true });
    fs.mkdirSync(signerDir, { recursive: true });

    const cleanEnv = { ...process.env };
    for (const k of Object.keys(cleanEnv)) {
      if (/KEY|SIGN|SECRET|TOKEN/i.test(k)) delete cleanEnv[k];
    }

    // STAGE 1 (separate OS child process, zero signing key in env/fs)
    const wsOk = path.join(buildDir, "ws_ok");
    fs.mkdirSync(wsOk, { recursive: true });
    execFileSync(
      process.execPath,
      [
        "-e",
        `const fs=require('fs'),path=require('path');
         fs.writeFileSync(path.join(process.argv[1],'lean-toolchain'),'leanprover/lean4:v4.36.0\\n');
         fs.copyFileSync(process.argv[2],path.join(process.argv[1],'01_faithful.lean'));`,
        wsOk,
        FAITHFUL_LEAN,
      ],
      { env: cleanEnv }
    );

    // STAGE 2 (separate OS verifier process, no --sign-key, writes audit JSON to verifyDir)
    const auditOkRaw = execFileSync(
      COUNTERPROOF_BIN,
      ["audit", wsOk, "--trusted-local", "--lean-bin", LEAN_BIN, "--cp-extract", CP_EXTRACT],
      { env: cleanEnv, encoding: "utf8" }
    );
    const auditOk = JSON.parse(auditOkRaw);
    assert.equal(auditOk.execution, "complete");
    assert.equal(auditOk.findings_count, 0);
    assert.ok(auditOk.declarations_extracted > 0);

    // Also run Stage 2 on unfavorable fixture (sorry) -> must produce non-zero exit + unfavorable report
    const wsSorry = path.join(buildDir, "ws_sorry");
    fs.mkdirSync(wsSorry, { recursive: true });
    fs.writeFileSync(path.join(wsSorry, "lean-toolchain"), "leanprover/lean4:v4.36.0\n", "utf8");
    fs.copyFileSync(SORRY_LEAN, path.join(wsSorry, "02_guillemet_sorry.lean"));
    let auditSorryRaw = "";
    try {
      auditSorryRaw = execFileSync(
        COUNTERPROOF_BIN,
        ["audit", wsSorry, "--trusted-local", "--lean-bin", LEAN_BIN, "--cp-extract", CP_EXTRACT],
        { env: cleanEnv, encoding: "utf8" }
      );
    } catch (e) {
      auditSorryRaw = String(e.stdout || "");
    }
    const auditSorry = JSON.parse(auditSorryRaw);
    assert.equal(auditSorry.trust_tier, "t4_incomplete_or_vacuous");

    // STAGE 3 (external signer ONLY): compute file hashes of audited file & test positive + 3 negative refusals
    const keyFile = path.join(signerDir, "witness.key.hex");
    fs.writeFileSync(keyFile, SIGNER_SEED_HEX, "utf8");
    const seedHex = fs.readFileSync(keyFile, "utf8").trim();
    const pubHex = ed25519PublicKeyHexFromSeedHex(seedHex);
    const auditedBytes = fs.readFileSync(path.join(wsOk, "01_faithful.lean"));
    const auditedFileSha256 = crypto.createHash("sha256").update(auditedBytes).digest("hex");
    const auditedFileSha3 = crypto.createHash("sha3-256").update(auditedBytes).digest("hex");

    // Negative 1: empty report {} -> REFUSED
    const rEmpty = signVerifiedAuditOrRefuse({
      auditDoc: {},
      auditedSourcesSha256: auditOk.sources_sha256,
      auditedFileSha256,
      auditedFileSha3,
      keyid: "discoveria-p0-witness-1",
      seedHex,
    });
    assert.equal(rEmpty.signed, false);
    assert.equal(rEmpty.refusal_code, "SIGN_REFUSED_EMPTY_OR_INVALID_REPORT");

    // Negative 2: unfavorable audit (sorry) -> REFUSED
    const rUnfav = signVerifiedAuditOrRefuse({
      auditDoc: auditSorry,
      auditedSourcesSha256: auditSorry.sources_sha256,
      auditedFileSha256,
      auditedFileSha3,
      keyid: "discoveria-p0-witness-1",
      seedHex,
    });
    assert.equal(rUnfav.signed, false);
    assert.equal(rUnfav.refusal_code, "SIGN_REFUSED_UNFAVORABLE_AUDIT");

    // Negative 3: artifact hash mismatch -> REFUSED
    const rMismatch = signVerifiedAuditOrRefuse({
      auditDoc: auditOk,
      auditedSourcesSha256: "0".repeat(64),
      auditedFileSha256,
      auditedFileSha3,
      keyid: "discoveria-p0-witness-1",
      seedHex,
    });
    assert.equal(rMismatch.signed, false);
    assert.equal(rMismatch.refusal_code, "SIGN_REFUSED_ARTIFACT_HASH_MISMATCH");

    // Positive: genuine clean audit bound to real sources_sha256 -> SIGNED & VERIFIED OFFLINE
    const rOk = signVerifiedAuditOrRefuse({
      auditDoc: auditOk,
      auditedSourcesSha256: auditOk.sources_sha256,
      auditedFileSha256,
      auditedFileSha3,
      keyid: "discoveria-p0-witness-1",
      seedHex,
    });
    assert.equal(rOk.signed, true);
    const rawBundle = JSON.stringify(rOk.bundle, null, 2);
    const keyring = { "discoveria-p0-witness-1": { alg: "ed25519", role: "signer", public_key_hex: pubHex } };
    const verified = verifyBundleJson(rawBundle, { integrityOnly: true, keyring });
    assert.equal(verified.ok, true);
    assert.equal(verified.trust_level, "SIGNED_UNANCHORED");
    assert.deepEqual(verified.errors, []);
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
});
