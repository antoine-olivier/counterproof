import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { execFileSync } from "node:child_process";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(HERE, "..", "..");
const VERIFY_RECEIPTS_DIR = process.env.VERIFY_RECEIPTS_DIR || path.resolve(REPO_ROOT, "..", "verify-receipts");
const { verifyBundleJson } = await import(pathToFileURL(path.join(VERIFY_RECEIPTS_DIR, "impl-node", "src", "receipt.mjs")).href);

const BIN =
  process.env.COUNTERPROOF_BIN ||
  (fs.existsSync(path.join(REPO_ROOT, "target", "release", "counterproof.exe"))
    ? path.join(REPO_ROOT, "target", "release", "counterproof.exe")
    : "d:\\Kerval\\state\\scratch\\cp-stats-target\\release\\counterproof.exe");
const LEAN_BIN =
  process.env.LEAN_BIN ||
  path.join(os.homedir(), ".elan", "toolchains", "leanprover--lean4---v4.36.0", "bin", "lean.exe");
const CP_EXTRACT = path.join(REPO_ROOT, "lean", "CpExtract.lean");
const FIXTURES = path.join(REPO_ROOT, "lean", "fixtures");

test("P0 Condition 3: native Rust --bundle-v2 -> offline Node verify + valid-JSON tampering rejected", () => {
  const work = fs.mkdtempSync(path.join(os.tmpdir(), "cp-native-v2-"));
  try {
    const keygenOut = JSON.parse(
      execFileSync(
        BIN,
        ["keygen", "--out-priv", path.join(work, "priv.hex"), "--out-pub", path.join(work, "pub.hex")],
        { encoding: "utf8" }
      )
    );
    const keyId = keygenOut.key_id;
    const pubHex = fs.readFileSync(path.join(work, "pub.hex"), "utf8").trim();
    const keyring = {
      [keyId]: { alg: "ed25519", role: "signer", public_key_hex: pubHex },
    };

    function runAuditBundle(label, fixtureFile) {
      const dir = path.join(work, `ws_${label}`);
      fs.mkdirSync(dir, { recursive: true });
      fs.writeFileSync(path.join(dir, "lean-toolchain"), "leanprover/lean4:v4.36.0\n", "utf8");
      fs.copyFileSync(path.join(FIXTURES, fixtureFile), path.join(dir, fixtureFile));
      const bundlePath = path.join(work, `${label}.bundle.v2.json`);
      let exitCode = 0;
      try {
        execFileSync(
          BIN,
          [
            "audit",
            dir,
            "--trusted-local",
            "--lean-bin",
            LEAN_BIN,
            "--cp-extract",
            CP_EXTRACT,
            "--bundle-v2",
            bundlePath,
            "--sign-key",
            path.join(work, "priv.hex"),
          ],
          { stdio: "pipe" }
        );
      } catch (e) {
        exitCode = e.status ?? 1;
      }
      const raw = fs.readFileSync(bundlePath, "utf8");
      const verification = verifyBundleJson(raw, { keyring, integrityOnly: true });
      return { exitCode, bundlePath, raw, verification };
    }

    // 1. Faithful witness
    const faithful = runAuditBundle("faithful", "01_faithful.lean");
    assert.equal(faithful.verification.ok, true);
    assert.equal(faithful.verification.trust_level, "SIGNED_UNANCHORED");
    assert.deepEqual(faithful.verification.errors, []);

    // 2. Valid-JSON tampering MUST fail on integrity/signature (never JSON_SYNTAX_ERROR)
    const tamperedObj = JSON.parse(faithful.raw);
    const decodedStmt = JSON.parse(Buffer.from(tamperedObj.dsse.payload, "base64").toString("utf8"));
    const verdictBefore = decodedStmt.predicate.claim_ref.verdict_code;
    const verdictAfter = "T0_PARANOID_MULTI_KERNEL";
    assert.notEqual(verdictBefore, verdictAfter, "Tampering must actually mutate verdict_code");
    decodedStmt.predicate.claim_ref.verdict_code = verdictAfter;
    tamperedObj.dsse.payload = Buffer.from(JSON.stringify(decodedStmt), "utf8").toString("base64");
    const tamperedCheck = verifyBundleJson(JSON.stringify(tamperedObj), { keyring, integrityOnly: true });
    assert.equal(tamperedCheck.ok, false);
    const codes = (tamperedCheck.errors || []).map((e) => e.code);
    assert.ok(codes.includes("DIGEST_SHA256_MISMATCH"));
    assert.ok(codes.includes("DIGEST_SHA3_256_MISMATCH"));
    assert.ok(codes.includes("SIGNATURE_INVALID"));
    assert.equal(codes.includes("JSON_SYNTAX_ERROR"), false);

    // 3. Trap fixtures (sorry & native_decide)
    const sorryRes = runAuditBundle("sorry", "02_guillemet_sorry.lean");
    assert.equal(sorryRes.verification.ok, true);
    assert.equal(sorryRes.verification.statement?.predicate?.claim_ref?.verdict_code, "T4_INCOMPLETE_OR_VACUOUS");
    assert.notEqual(sorryRes.exitCode, 0);

    const nativeRes = runAuditBundle("native", "03_native_decide.lean");
    assert.equal(nativeRes.verification.ok, true);
    assert.equal(nativeRes.verification.statement?.predicate?.claim_ref?.verdict_code, "T3_EXTENDED_TCB_NATIVE");
  } finally {
    fs.rmSync(work, { recursive: true, force: true });
  }
});
