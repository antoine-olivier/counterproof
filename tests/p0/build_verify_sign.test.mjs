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

const SIGNER_SEED_HEX = "9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60";

test("P0 Condition 2: strict separation Build (no key) -> Independent Verify -> External Sign", () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "discoveria-bvs-"));
  try {
    const buildDir = path.join(root, "stage1_build");
    const verifyDir = path.join(root, "stage2_verify");
    const signerDir = path.join(root, "stage3_signer");
    fs.mkdirSync(buildDir, { recursive: true });
    fs.mkdirSync(verifyDir, { recursive: true });
    fs.mkdirSync(signerDir, { recursive: true });

    const keyFile = path.join(signerDir, "witness.key.hex");
    fs.writeFileSync(keyFile, SIGNER_SEED_HEX, "utf8");

    // STAGE 1: BUILD (zero access to signing key)
    const buildEnv = { ...process.env };
    for (const k of Object.keys(buildEnv)) {
      if (/KEY|SIGN|SECRET|TOKEN/i.test(k)) delete buildEnv[k];
    }
    assert.equal(buildEnv.COUNTERPROOF_SIGNING_KEY, undefined);
    assert.equal(fs.existsSync(path.join(buildDir, "witness.key.hex")), false);

    const srcCopy = path.join(buildDir, "01_faithful.lean");
    fs.copyFileSync(FAITHFUL_LEAN, srcCopy);
    const srcBytes = fs.readFileSync(srcCopy);
    const srcSha256 = crypto.createHash("sha256").update(srcBytes).digest("hex");
    const srcSha3 = crypto.createHash("sha3-256").update(srcBytes).digest("hex");

    // STAGE 2: INDEPENDENT VERIFY (read-only on artifact, zero signing key)
    const wsDir = path.join(verifyDir, "ws_readonly");
    fs.mkdirSync(wsDir, { recursive: true });
    fs.writeFileSync(path.join(wsDir, "lean-toolchain"), "leanprover/lean4:v4.36.0\n", "utf8");
    fs.copyFileSync(srcCopy, path.join(wsDir, "01_faithful.lean"));

    const auditStdout = execFileSync(
      COUNTERPROOF_BIN,
      ["audit", wsDir, "--trusted-local", "--lean-bin", LEAN_BIN, "--cp-extract", CP_EXTRACT],
      { env: buildEnv, encoding: "utf8" }
    );
    const auditDoc = JSON.parse(auditStdout);
    assert.ok(auditDoc && typeof auditDoc === "object");

    const verifiedBytes = fs.readFileSync(srcCopy);
    const verifiedSha256 = crypto.createHash("sha256").update(verifiedBytes).digest("hex");
    const verifiedSha3 = crypto.createHash("sha3-256").update(verifiedBytes).digest("hex");
    assert.equal(verifiedSha256, srcSha256);
    assert.equal(verifiedSha3, srcSha3);

    const statement = {
      _type: "https://in-toto.io/Statement/v1",
      subject: [{ name: "lean:01_faithful.lean", digest: { sha256: verifiedSha256, sha3_256: verifiedSha3 } }],
      predicateType: "https://verify-receipts.org/predicates/mechanical-audit/v2",
      predicate: {
        spec_version: "verify-receipts/2",
        receipt_id: "vr2:2027-01-02:discoveria-p0:bvs-001",
        domain: "mathematics",
        created_at: "2027-01-02T05:30:00Z",
        claim_ref: {
          id: "discoveria-p0-01_faithful",
          category: "lean4_audit",
          check_type: "separated_build_verify_sign",
          verdict_code: "VERIFIED_CLEAN",
        },
        witness: {
          kind: "lean4_counterproof_audit",
          inputs: { file: "01_faithful.lean", stage1_sha256: verifiedSha256 },
          expected_output: { build_has_key: false, verify_has_key: false, signed_externally: true },
        },
        actor: {
          kind: "human_orcid",
          id: "orcid:0009-0009-9710-3682",
          orcid: "0009-0009-9710-3682",
          agent_meta: null,
        },
      },
    };
    const stmtPath = path.join(verifyDir, "verified_statement.json");
    fs.writeFileSync(stmtPath, JSON.stringify(statement, null, 2), "utf8");

    // STAGE 3: EXTERNAL SIGNER (never runs Lean/build)
    const loadedSeed = fs.readFileSync(keyFile, "utf8").trim();
    const loadedPub = ed25519PublicKeyHexFromSeedHex(loadedSeed);
    const loadedStmt = JSON.parse(fs.readFileSync(stmtPath, "utf8"));
    const bundle = createSignedBundle(loadedStmt, [{ keyid: "discoveria-p0-witness-1", seed_hex: loadedSeed }]);
    const rawBundle = JSON.stringify(bundle, null, 2);

    const keyring = { "discoveria-p0-witness-1": { alg: "ed25519", role: "signer", public_key_hex: loadedPub } };
    const okRes = verifyBundleJson(rawBundle, { integrityOnly: true, keyring });
    assert.equal(okRes.ok, true);
    assert.equal(okRes.trust_level, "SIGNED_UNANCHORED");
    assert.deepEqual(okRes.errors, []);

    const tamperedObj = JSON.parse(rawBundle);
    const payloadObj = JSON.parse(Buffer.from(tamperedObj.dsse.payload, "base64").toString("utf8"));
    payloadObj.predicate.claim_ref.verdict_code = "TAMPERED_VERDICT";
    tamperedObj.dsse.payload = Buffer.from(JSON.stringify(payloadObj), "utf8").toString("base64");
    const badRes = verifyBundleJson(JSON.stringify(tamperedObj), { integrityOnly: true, keyring });
    assert.equal(badRes.ok, false);
    const errCodes = badRes.errors.map((e) => e.code);
    assert.ok(errCodes.includes("DIGEST_SHA256_MISMATCH"));
    assert.ok(errCodes.includes("SIGNATURE_INVALID"));
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
});
