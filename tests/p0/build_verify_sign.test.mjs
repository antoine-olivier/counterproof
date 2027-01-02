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
const NATIVE_LEAN = path.join(REPO_ROOT, "lean", "fixtures", "03_native_decide.lean");

const SIGNER_SEED_HEX = "9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60";

/**
 * Independent sources_sha256 computation matching counterproof/src/scan.rs:
 * For each sorted .lean file, then lean-toolchain:
 *   sha256.update(rel_path_utf8 + 0x00 + raw_file_sha256_32bytes + 0x00)
 * Never trusts auditDoc.sources_sha256 as input — recomputes from frozen workspace bytes.
 */
function independentlyComputeSourcesSha256(wsDir) {
  const entries = fs.readdirSync(wsDir).sort();
  const leanFiles = entries.filter((f) => f.endsWith(".lean"));
  const extraFiles = entries.filter((f) => f === "lean-toolchain");

  const treeHasher = crypto.createHash("sha256");
  const subjectHashes = [];
  for (const rel of [...leanFiles, ...extraFiles]) {
    const raw = fs.readFileSync(path.join(wsDir, rel));
    const fileSha256Buf = crypto.createHash("sha256").update(raw).digest();
    const fileSha3Hex = crypto.createHash("sha3-256").update(raw).digest("hex");
    treeHasher.update(Buffer.from(rel, "utf8"));
    treeHasher.update(Buffer.from([0]));
    treeHasher.update(fileSha256Buf);
    treeHasher.update(Buffer.from([0]));
    if (rel.endsWith(".lean")) {
      subjectHashes.push({ name: `lean:${rel}`, sha256: fileSha256Buf.toString("hex"), sha3_256: fileSha3Hex });
    }
  }
  return { sourcesSha256: treeHasher.digest("hex"), subjectHashes };
}

/**
 * External signer gate (C2): independently recomputes sources_sha256 from frozen workspace
 * bytes, derives subject digests from those exact frozen bytes, and refuses signing on:
 * - empty/invalid report
 * - unfavorable audit
 * - mismatch between auditDoc.sources_sha256 and independently recomputed frozen bytes (e.g. report A on bytes B)
 */
function signVerifiedAuditFromFrozenDir({ auditDoc, frozenWsDir, keyid, seedHex }) {
  if (!auditDoc || typeof auditDoc !== "object" || Object.keys(auditDoc).length === 0) {
    return { signed: false, refusal_code: "SIGN_REFUSED_EMPTY_OR_INVALID_REPORT" };
  }
  const { sourcesSha256, subjectHashes } = independentlyComputeSourcesSha256(frozenWsDir);
  if (typeof auditDoc.sources_sha256 !== "string" || auditDoc.sources_sha256 !== sourcesSha256) {
    return {
      signed: false,
      refusal_code: "SIGN_REFUSED_ARTIFACT_HASH_MISMATCH",
      expected_sources_sha256: sourcesSha256,
      report_sources_sha256: auditDoc.sources_sha256 ?? null,
    };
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
    subject: subjectHashes.map((s) => ({ name: s.name, digest: { sha256: s.sha256, sha3_256: s.sha3_256 } })),
    predicateType: "https://verify-receipts.org/predicates/mechanical-audit/v2",
    predicate: {
      spec_version: "verify-receipts/2",
      receipt_id: "vr2:2027-01-02:discoveria-p0:bvs-003",
      domain: "mathematics",
      created_at: "2027-01-02T05:52:00Z",
      claim_ref: {
        id: "discoveria-p0-01_faithful",
        category: "lean4_audit",
        check_type: "separated_build_verify_sign",
        verdict_code: String(auditDoc.trust_tier).toUpperCase(),
      },
      witness: {
        kind: "lean4_counterproof_audit",
        inputs: {
          sources_sha256: sourcesSha256,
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

test("P0 Condition 2 (C2): independent sources_sha256 recomputation on frozen bytes + report(A) on bytes(B) refused", () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "discoveria-bvs-"));
  const wsA = path.join(root, "ws_A_faithful");
  const wsB = path.join(root, "ws_B_other");
  const wsSorry = path.join(root, "ws_sorry");
  try {
    fs.mkdirSync(wsA, { recursive: true });
    fs.mkdirSync(wsB, { recursive: true });
    fs.mkdirSync(wsSorry, { recursive: true });

    // Prepare workspace A (faithful), B (different Lean artifact), and Sorry (unfavorable)
    fs.writeFileSync(path.join(wsA, "lean-toolchain"), "leanprover/lean4:v4.36.0\n", "utf8");
    fs.copyFileSync(FAITHFUL_LEAN, path.join(wsA, "01_faithful.lean"));
    fs.chmodSync(path.join(wsA, "01_faithful.lean"), 0o444);

    fs.writeFileSync(path.join(wsB, "lean-toolchain"), "leanprover/lean4:v4.36.0\n", "utf8");
    fs.copyFileSync(NATIVE_LEAN, path.join(wsB, "01_faithful.lean"));
    fs.chmodSync(path.join(wsB, "01_faithful.lean"), 0o444);

    fs.writeFileSync(path.join(wsSorry, "lean-toolchain"), "leanprover/lean4:v4.36.0\n", "utf8");
    fs.copyFileSync(SORRY_LEAN, path.join(wsSorry, "02_guillemet_sorry.lean"));

    const cleanEnv = { ...process.env };
    for (const k of Object.keys(cleanEnv)) {
      if (/KEY|SIGN|SECRET|TOKEN/i.test(k)) delete cleanEnv[k];
    }

    // Stage 2: Audit A (no signing key)
    const auditA = JSON.parse(
      execFileSync(
        COUNTERPROOF_BIN,
        ["audit", wsA, "--trusted-local", "--lean-bin", LEAN_BIN, "--cp-extract", CP_EXTRACT],
        { env: cleanEnv, encoding: "utf8" }
      )
    );
    assert.equal(auditA.execution, "complete");
    assert.equal(auditA.findings_count, 0);

    // Stage 2: Audit Sorry (unfavorable)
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

    const pubHex = ed25519PublicKeyHexFromSeedHex(SIGNER_SEED_HEX);
    const keyring = { "discoveria-p0-witness-1": { alg: "ed25519", role: "signer", public_key_hex: pubHex } };

    // Negative 1: empty report {} -> REFUSED
    assert.equal(
      signVerifiedAuditFromFrozenDir({ auditDoc: {}, frozenWsDir: wsA, keyid: "discoveria-p0-witness-1", seedHex: SIGNER_SEED_HEX }).refusal_code,
      "SIGN_REFUSED_EMPTY_OR_INVALID_REPORT"
    );

    // Negative 2: unfavorable audit -> REFUSED
    assert.equal(
      signVerifiedAuditFromFrozenDir({ auditDoc: auditSorry, frozenWsDir: wsSorry, keyid: "discoveria-p0-witness-1", seedHex: SIGNER_SEED_HEX }).refusal_code,
      "SIGN_REFUSED_UNFAVORABLE_AUDIT"
    );

    // Negative 3 (Astra C2 counterexample): valid report of A applied to frozen bytes of B -> REFUSED
    const rAonB = signVerifiedAuditFromFrozenDir({
      auditDoc: auditA,
      frozenWsDir: wsB,
      keyid: "discoveria-p0-witness-1",
      seedHex: SIGNER_SEED_HEX,
    });
    assert.equal(rAonB.signed, false);
    assert.equal(rAonB.refusal_code, "SIGN_REFUSED_ARTIFACT_HASH_MISMATCH");

    // Positive: valid report of A applied to frozen bytes of A -> SIGNED & VERIFIED OFFLINE
    const rOk = signVerifiedAuditFromFrozenDir({
      auditDoc: auditA,
      frozenWsDir: wsA,
      keyid: "discoveria-p0-witness-1",
      seedHex: SIGNER_SEED_HEX,
    });
    assert.equal(rOk.signed, true);
    const verified = verifyBundleJson(JSON.stringify(rOk.bundle), { integrityOnly: true, keyring });
    assert.equal(verified.ok, true);
    assert.equal(verified.trust_level, "SIGNED_UNANCHORED");
    assert.deepEqual(verified.errors, []);
  } finally {
    try { fs.chmodSync(path.join(wsA, "01_faithful.lean"), 0o666); } catch {}
    try { fs.chmodSync(path.join(wsB, "01_faithful.lean"), 0o666); } catch {}
    fs.rmSync(root, { recursive: true, force: true });
  }
});
