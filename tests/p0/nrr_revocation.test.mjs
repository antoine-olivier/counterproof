import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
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

const WITNESS_SEED = "4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb";
const REVOCATION_SEED = "c5aa8df43f9f837bedb7442f31dcb7b166d38535076f094b85ce3a2e0b4458f7";
const ATTACKER_SEED = "833fe62409237b9d62ec77587520911e9a759cec1d19755b7da901b96dca3d42";

function evaluateNrrLifecycle(nrrBundleJson, revocationBundlesJson, keyring, { onlineSync, syncedAt }) {
  const nrrCheck = verifyBundleJson(nrrBundleJson, { integrityOnly: true, keyring });
  if (!nrrCheck.ok) {
    return { ok: false, error: "NRR_SIGNATURE_INVALID", errors: nrrCheck.errors };
  }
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
    const revStmt = JSON.parse(Buffer.from(revOuter.dsse.payload, "base64").toString("utf8"));
    const rev = revStmt.predicate.witness.inputs;
    if (rev.event_type === "NISO_RP_45_2024_REVOCATION" && depMap.has(rev.target_artifact_id)) {
      reopenTriggers.push({
        target_artifact_id: rev.target_artifact_id,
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

test("P0 Condition 4: NRR v0.2.5 card + offline validity distinction + REOPEN on signed upstream revocation", () => {
  const witnessPub = ed25519PublicKeyHexFromSeedHex(WITNESS_SEED);
  const revPub = ed25519PublicKeyHexFromSeedHex(REVOCATION_SEED);
  const keyring = {
    "discoveria-nrr-witness-1": { alg: "ed25519", role: "signer", public_key_hex: witnessPub },
    "discoveria-revocation-authority-1": { alg: "ed25519", role: "signer", public_key_hex: revPub },
  };

  const leanFixture = path.join(REPO_ROOT, "lean", "fixtures", "02_guillemet_sorry.lean");
  const leanBytes = fs.readFileSync(leanFixture);
  const leanSha256 = crypto.createHash("sha256").update(leanBytes).digest("hex");
  const leanSha3 = crypto.createHash("sha3-256").update(leanBytes).digest("hex");

  const nrrStatement = {
    _type: "https://in-toto.io/Statement/v1",
    subject: [{ name: "nrr:discoveria-p0-001:guillemet-sorry-obstruction", digest: { sha256: leanSha256, sha3_256: leanSha3 } }],
    predicateType: "https://verify-receipts.org/predicates/mechanical-audit/v2",
    predicate: {
      spec_version: "verify-receipts/2",
      receipt_id: "vr2:2027-01-02:nrr:001",
      domain: "mathematics",
      created_at: "2027-01-02T05:35:00Z",
      claim_ref: { id: "nrr-001-guillemet-sorry", category: "nrr_v0_2_5", check_type: "formal_obstruction", verdict_code: "CLOSED_BOUNDED" },
      witness: {
        kind: "nrr_v0_2_5_bounded_dead_end",
        inputs: {
          nrr_version: "0.2.5",
          nrr_id: "NRR-2027-01-02-001",
          impasse_class: "formal_obstruction",
          status: "CLOSED_BOUNDED",
          bounded_scope: {
            lean_toolchain: "leanprover/lean4:v4.36.0",
            target_file: "lean/fixtures/02_guillemet_sorry.lean",
            detector: "counterproof-0.1+cpextract",
            finding: "CP002:sorryAx_via_french_guillemet_identifier",
          },
          upstream_dependencies: [{ artifact_id: "dep:lemma-upstream-42", digest_sha256: "1".repeat(64), role: "assumed_helper_lemma" }],
          reopen_conditions: ["UPSTREAM_DEPENDENCY_REVOKED", "LEAN_TOOLCHAIN_KERNEL_CVE_FIXED"],
        },
        expected_output: { verdict: "T4_INCOMPLETE_OR_VACUOUS", reopen_on_upstream_revocation: true },
      },
      actor: { kind: "human_orcid", id: "orcid:0009-0009-9710-3682", orcid: "0009-0009-9710-3682", agent_meta: null },
    },
  };

  const nrrBundleJson = JSON.stringify(
    createSignedBundle(nrrStatement, [{ keyid: "discoveria-nrr-witness-1", seed_hex: WITNESS_SEED }]),
    null,
    2
  );

  const offlineState = evaluateNrrLifecycle(nrrBundleJson, [], keyring, { onlineSync: false, syncedAt: "2027-01-02T05:35:00Z" });
  assert.equal(offlineState.ok, true);
  assert.equal(offlineState.historical_authenticity, "VERIFIED");
  assert.equal(offlineState.current_validity, "UNKNOWN_OFFLINE");
  assert.equal(offlineState.status, "CLOSED_BOUNDED");

  const cleanState = evaluateNrrLifecycle(nrrBundleJson, [], keyring, { onlineSync: true, syncedAt: "2027-01-02T05:36:00Z" });
  assert.equal(cleanState.status, "CLOSED_BOUNDED");

  const revStatement = {
    _type: "https://in-toto.io/Statement/v1",
    subject: [{ name: "revocation:dep:lemma-upstream-42", digest: { sha256: "1".repeat(64), sha3_256: "2".repeat(64) } }],
    predicateType: "https://verify-receipts.org/predicates/mechanical-audit/v2",
    predicate: {
      spec_version: "verify-receipts/2",
      receipt_id: "vr2:2027-01-02:rev:001",
      domain: "mathematics",
      created_at: "2027-01-02T05:37:00Z",
      claim_ref: { id: "rev-dep-lemma-upstream-42", category: "niso_rp_45_2024", check_type: "revocation_notice", verdict_code: "REVOKED" },
      witness: {
        kind: "niso_rp_45_2024_revocation",
        inputs: {
          event_type: "NISO_RP_45_2024_REVOCATION",
          target_artifact_id: "dep:lemma-upstream-42",
          revocation_code: "COUNTEREXAMPLE_INVALIDATES_HELPER_LEMMA",
        },
        expected_output: { propagate_reopen: true },
      },
      actor: { kind: "human_orcid", id: "orcid:0009-0009-9710-3682", orcid: "0009-0009-9710-3682", agent_meta: null },
    },
  };

  const forgedRev = JSON.stringify(createSignedBundle(revStatement, [{ keyid: "discoveria-revocation-authority-1", seed_hex: ATTACKER_SEED }]));
  assert.equal(
    evaluateNrrLifecycle(nrrBundleJson, [forgedRev], keyring, { onlineSync: true, syncedAt: "2027-01-02T05:37:30Z" }).status,
    "CLOSED_BOUNDED"
  );

  const validRev = JSON.stringify(createSignedBundle(revStatement, [{ keyid: "discoveria-revocation-authority-1", seed_hex: REVOCATION_SEED }]));
  const reopened = evaluateNrrLifecycle(nrrBundleJson, [validRev], keyring, { onlineSync: true, syncedAt: "2027-01-02T05:38:00Z" });
  assert.equal(reopened.ok, true);
  assert.equal(reopened.status, "REOPEN");
  assert.equal(reopened.current_validity, "REOPENED_BY_UPSTREAM_REVOCATION");
  assert.equal(reopened.reopen_triggers.length, 1);
});
