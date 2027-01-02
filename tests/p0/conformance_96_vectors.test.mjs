import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { execFileSync } from "node:child_process";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(HERE, "..", "..");
const VERIFY_RECEIPTS_DIR = process.env.VERIFY_RECEIPTS_DIR || path.resolve(REPO_ROOT, "..", "verify-receipts");
const VECTORS_PATH = path.join(VERIFY_RECEIPTS_DIR, "vectors", "conformance_v2.json");
const NODE_CLI = path.join(VERIFY_RECEIPTS_DIR, "impl-node", "src", "cli.mjs");
const GO_DIR = path.join(VERIFY_RECEIPTS_DIR, "impl-go");

function extractSortedErrorCodes(r) {
  const codes = new Set();
  if (r.code) codes.add(r.code);
  if (r.error_code) codes.add(r.error_code);
  if (Array.isArray(r.error_codes)) r.error_codes.forEach((c) => codes.add(c));
  if (Array.isArray(r.errors)) r.errors.forEach((e) => e && e.code && codes.add(e.code));
  return [...codes].sort();
}

function projectUseful(v, r) {
  const out = { ok: r.ok };
  if (r.ok) {
    if (v.kind === "jcs_canon") out.output = r.output;
    if (v.kind === "merkle_root") out.root = r.root;
    if (v.kind === "bundle_verify") out.trust_level = r.trust_level;
    if (v.kind === "bridge_v1") out.canonical_statement = r.canonical_statement;
  } else {
    out.error_codes = extractSortedErrorCodes(r);
  }
  return out;
}

function parseNdjsonById(stdout, expectedIds) {
  const lines = stdout.trim().split(/\r?\n/).filter(Boolean);
  const byId = new Map();
  for (const line of lines) {
    const obj = JSON.parse(line);
    assert.ok(typeof obj.id === "string" && obj.id.length > 0, "Missing vector id in output");
    assert.equal(byId.has(obj.id), false, `Duplicate vector id in output: ${obj.id}`);
    byId.set(obj.id, obj.result);
  }
  assert.equal(byId.size, expectedIds.size, `Cardinality mismatch: got ${byId.size}, expected ${expectedIds.size}`);
  for (const id of expectedIds) assert.equal(byId.has(id), true, `Missing expected vector id: ${id}`);
  for (const id of byId.keys()) assert.equal(expectedIds.has(id), true, `Unexpected extra vector id: ${id}`);
  return byId;
}

function assertMatchesExpectation(implName, v, r) {
  assert.equal(r.ok, v.expected_ok, `${implName} [${v.id}] ok mismatch`);
  if (v.expected_ok) {
    if (v.expected_output !== undefined) assert.equal(r.output, v.expected_output, `${implName} [${v.id}] expected_output mismatch`);
    if (v.expected_root !== undefined) assert.equal(r.root, v.expected_root, `${implName} [${v.id}] expected_root mismatch`);
    if (v.expected_trust_level !== undefined) assert.equal(r.trust_level, v.expected_trust_level, `${implName} [${v.id}] expected_trust_level mismatch`);
    if (v.kind === "bridge_v1") assert.ok(typeof r.canonical_statement === "string" && r.canonical_statement.length > 0, `${implName} [${v.id}] missing canonical_statement`);
  } else if (v.expected_error_code) {
    const codes = extractSortedErrorCodes(r);
    assert.equal(codes.includes(v.expected_error_code), true, `${implName} [${v.id}] error_code mismatch`);
  }
}

function assertCrossLanguageParity(v, nr, gr) {
  assertMatchesExpectation("impl-node", v, nr);
  assertMatchesExpectation("impl-go", v, gr);
  assert.equal(nr.ok, gr.ok, `Cross-language ok divergence on ${v.id}`);
  if (nr.ok) {
    if (v.kind === "jcs_canon") assert.equal(nr.output, gr.output, `JCS divergence on ${v.id}`);
    if (v.kind === "merkle_root") assert.equal(nr.root, gr.root, `Merkle root divergence on ${v.id}`);
    if (v.kind === "bundle_verify") assert.equal(nr.trust_level, gr.trust_level, `Trust level divergence on ${v.id}`);
    if (v.kind === "bridge_v1") assert.equal(nr.canonical_statement, gr.canonical_statement, `Bridge V1 canonical_statement divergence on ${v.id}`);
  } else {
    assert.deepEqual(extractSortedErrorCodes(nr), extractSortedErrorCodes(gr), `Cross-language error-code set divergence on ${v.id}`);
  }
}

test("P0 Condition 3 (S3): cross-language 96/96 typed parity + persisted dual Node/Go archive + 11-case meta-test", () => {
  const doc = JSON.parse(fs.readFileSync(VECTORS_PATH, "utf8"));
  const vectors = doc.vectors;
  assert.equal(vectors.length, 96);

  const expectedIds = new Set();
  for (const v of vectors) {
    assert.equal(expectedIds.has(v.id), false);
    expectedIds.add(v.id);
  }

  const input = vectors.map((v) => JSON.stringify(v)).join("\n") + "\n";

  const nodeOut = execFileSync(process.execPath, [NODE_CLI, "batch-eval"], {
    input,
    encoding: "utf8",
    maxBuffer: 50 * 1024 * 1024,
  });
  const nodeMap = parseNdjsonById(nodeOut, expectedIds);

  const goOut = execFileSync("go", ["run", "./cmd/batch-eval"], {
    cwd: GO_DIR,
    input,
    encoding: "utf8",
    maxBuffer: 50 * 1024 * 1024,
  });
  const goMap = parseNdjsonById(goOut, expectedIds);

  const parityRecords = [];
  for (const v of vectors) {
    const nr = nodeMap.get(v.id);
    const gr = goMap.get(v.id);
    assertCrossLanguageParity(v, nr, gr);
    parityRecords.push({
      id: v.id,
      kind: v.kind,
      node: projectUseful(v, nr),
      go: projectUseful(v, gr),
    });
  }

  // Meta-test: explicitly count and reject all 3 + 7 + 1 = 11 Astra Tour 4 synthetic counterexamples
  let rootRejected = 0;
  for (const v of vectors.filter((x) => /^V1[567]_/.test(x.id))) {
    assert.throws(() => assertCrossLanguageParity(v, { ok: true, root: "0".repeat(64) }, { ok: true, root: "0".repeat(64) }), /expected_root mismatch/);
    rootRejected++;
  }
  assert.equal(rootRejected, 3);

  let trustRejected = 0;
  for (const v of vectors.filter((x) => /^(V39|V40|V41|V42|V43|V81|V94)_/.test(x.id))) {
    assert.throws(() => assertCrossLanguageParity(v, { ok: true, trust_level: "BOGUS_LEVEL" }, { ok: true, trust_level: "BOGUS_LEVEL" }), /expected_trust_level mismatch/);
    trustRejected++;
  }
  assert.equal(trustRejected, 7);

  let bridgeRejected = 0;
  for (const v of vectors.filter((x) => /^V44_/.test(x.id))) {
    assert.throws(
      () => assertCrossLanguageParity(v, { ok: true, canonical_statement: '{"a":1}' }, { ok: true, canonical_statement: '{"a":2}' }),
      /canonical_statement divergence/
    );
    bridgeRejected++;
  }
  assert.equal(bridgeRejected, 1);
  assert.equal(rootRejected + trustRejected + bridgeRejected, 11);

  if (process.env.PARITY_LOG_PATH) {
    const archive = {
      total: 96,
      node_go_exact_parity: true,
      meta_negative_rejected: { root: rootRejected, trust_level: trustRejected, bridge_v1: bridgeRejected, total: 11 },
      records: parityRecords,
    };
    fs.writeFileSync(process.env.PARITY_LOG_PATH, JSON.stringify(archive, null, 2), "utf8");

    // Re-read persisted archive and verify exact Node == Go equality from disk
    const reread = JSON.parse(fs.readFileSync(process.env.PARITY_LOG_PATH, "utf8"));
    assert.equal(reread.records.length, 96);
    for (const rec of reread.records) {
      assert.deepEqual(rec.node, rec.go, `Persisted archive Node != Go on ${rec.id}`);
    }
  }
});
