import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(HERE, "..", "..");
const VERIFY_RECEIPTS_DIR = process.env.VERIFY_RECEIPTS_DIR || path.resolve(REPO_ROOT, "..", "verify-receipts");
const { createSignedBundle, verifyBundleJson } = await import(
  pathToFileURL(path.join(VERIFY_RECEIPTS_DIR, "impl-node", "src", "receipt.mjs")).href
);
const { ed25519PublicKeyHexFromSeedHex } = await import(
  pathToFileURL(path.join(VERIFY_RECEIPTS_DIR, "impl-node", "src", "crypto.mjs")).href
);

const SIGNER_SEED_HEX = "9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60";
const WSL_LOG_PATH = process.env.COMPARATOR_WSL_LOG_PATH || "d:\\Kerval\\inbox\\2027-01-02-discoveria-v2\\comparator-wsl-log.txt";
const BUNDLE_OUT_PATH = process.env.COMPARATOR_BUNDLE_OUT_PATH || "d:\\Kerval\\inbox\\2027-01-02-discoveria-v2\\comparator-a-on-a.bundle.v2.json";

function signComparatorVerdictOrRefuse({ verdict, presentedSha256, presentedSha3, keyid, seedHex }) {
  if (!verdict || verdict.faithful_rc !== 0 || verdict.six_kernels_ok !== 1) {
    return { signed: false, refusal_code: "SIGN_REFUSED_UNFAVORABLE_COMPARATOR" };
  }
  if (presentedSha256 !== verdict.audited_sha256_a) {
    return { signed: false, refusal_code: "SIGN_REFUSED_ARTIFACT_HASH_MISMATCH" };
  }
  const statement = {
    _type: "https://in-toto.io/Statement/v1",
    subject: [{ name: "lean:SolutionOk.lean", digest: { sha256: presentedSha256, sha3_256: presentedSha3 } }],
    predicateType: "https://verify-receipts.org/predicates/mechanical-audit/v2",
    predicate: {
      spec_version: "verify-receipts/2",
      receipt_id: "vr2:2027-01-02:discoveria-p0:comparator-a-on-a",
      domain: "mathematics",
      created_at: "2027-01-02T05:59:00Z",
      claim_ref: {
        id: "discoveria-p0-comparator-target",
        category: "lean4_comparator_paranoid",
        check_type: "multi_kernel_6_bwrap",
        verdict_code: "T0_PARANOID_6_KERNELS_ACCEPTED",
      },
      witness: {
        kind: "lake_comparator_paranoid_v4_35_0",
        inputs: {
          toolchain: verdict.toolchain,
          audited_sha256: verdict.audited_sha256_a,
          faithful_rc: verdict.faithful_rc,
          weakened_rc: verdict.weakened_rc,
          sorry_rc: verdict.sorry_rc,
        },
        expected_output: { six_kernels_accepted: true, weakened_rejected: true, sorry_rejected: true },
      },
      actor: { kind: "human_orcid", id: "orcid:0009-0009-9710-3682", orcid: "0009-0009-9710-3682", agent_meta: null },
    },
  };
  return { signed: true, bundle: createSignedBundle(statement, [{ keyid, seed_hex: seedHex }]) };
}

test("P0 Condition 2 (C2 unified): sign Comparator A-on-A bundle & refuse Comparator A-on-B", () => {
  // Read UTF-8 or UTF-16LE WSL log
  const buf = fs.readFileSync(WSL_LOG_PATH);
  const text = (buf[0] === 0xff && buf[1] === 0xfe) ? buf.toString("utf16le") : buf.toString("utf8");
  const match = text.match(/COMPARATOR_VERDICT_JSON=(\{[^\r\n]+\})/);
  assert.ok(match, "COMPARATOR_VERDICT_JSON not found in comparator-wsl-log.txt");
  const verdict = JSON.parse(match[1]);

  const pubHex = ed25519PublicKeyHexFromSeedHex(SIGNER_SEED_HEX);
  const keyring = { "discoveria-p0-comparator-witness": { alg: "ed25519", role: "signer", public_key_hex: pubHex } };

  // Negative 1: Comparator verdict of A presented with bytes of B -> REFUSED (0 signature produced)
  const rAonB = signComparatorVerdictOrRefuse({
    verdict,
    presentedSha256: verdict.rehash_sha256_b,
    presentedSha3: verdict.sha3_b,
    keyid: "discoveria-p0-comparator-witness",
    seedHex: SIGNER_SEED_HEX,
  });
  assert.equal(rAonB.signed, false);
  assert.equal(rAonB.refusal_code, "SIGN_REFUSED_ARTIFACT_HASH_MISMATCH");

  // Negative 2: Unfavorable Comparator verdict -> REFUSED
  const rUnfav = signComparatorVerdictOrRefuse({
    verdict: { ...verdict, faithful_rc: 1 },
    presentedSha256: verdict.rehash_sha256_a,
    presentedSha3: verdict.sha3_a,
    keyid: "discoveria-p0-comparator-witness",
    seedHex: SIGNER_SEED_HEX,
  });
  assert.equal(rUnfav.signed, false);
  assert.equal(rUnfav.refusal_code, "SIGN_REFUSED_UNFAVORABLE_COMPARATOR");

  // Positive: Comparator verdict of A presented with frozen bytes of A -> SIGNED & PERSISTED & VERIFIED OFFLINE
  const rAonA = signComparatorVerdictOrRefuse({
    verdict,
    presentedSha256: verdict.rehash_sha256_a,
    presentedSha3: verdict.sha3_a,
    keyid: "discoveria-p0-comparator-witness",
    seedHex: SIGNER_SEED_HEX,
  });
  assert.equal(rAonA.signed, true);
  const rawBundle = JSON.stringify(rAonA.bundle, null, 2);
  fs.writeFileSync(BUNDLE_OUT_PATH, rawBundle, "utf8");

  const verified = verifyBundleJson(fs.readFileSync(BUNDLE_OUT_PATH, "utf8"), { integrityOnly: true, keyring });
  assert.equal(verified.ok, true);
  assert.equal(verified.trust_level, "SIGNED_UNANCHORED");
  assert.equal(verified.statement.predicate.claim_ref.verdict_code, "T0_PARANOID_6_KERNELS_ACCEPTED");
  assert.deepEqual(verified.errors, []);
});
