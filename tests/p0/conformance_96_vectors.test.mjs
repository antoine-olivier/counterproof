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
  for (const id of expectedIds) {
    assert.equal(byId.has(id), true, `Missing expected vector id: ${id}`);
  }
  for (const id of byId.keys()) {
    assert.equal(expectedIds.has(id), true, `Unexpected extra vector id: ${id}`);
  }
  return byId;
}

function assertMatchesExpectation(implName, v, r) {
  assert.equal(r.ok, v.expected_ok, `${implName} [${v.id}] ok mismatch: got ${r.ok}, expected ${v.expected_ok}`);
  if (v.expected_ok) {
    if (v.expected_output !== undefined) {
      assert.equal(r.output, v.expected_output, `${implName} [${v.id}] expected_output mismatch`);
    }
    if (v.expected_root !== undefined) {
      assert.equal(r.root, v.expected_root, `${implName} [${v.id}] expected_root mismatch`);
    }
    if (v.expected_trust_level !== undefined) {
      assert.equal(r.trust_level, v.expected_trust_level, `${implName} [${v.id}] expected_trust_level mismatch`);
    }
    if (v.kind === "bridge_v1") {
      assert.ok(
        typeof r.canonical_statement === "string" && r.canonical_statement.length > 0,
        `${implName} [${v.id}] missing canonical_statement`
      );
    }
  } else if (v.expected_error_code) {
    const codes = extractSortedErrorCodes(r);
    assert.equal(
      codes.includes(v.expected_error_code),
      true,
      `${implName} [${v.id}] error_code mismatch: expected ${v.expected_error_code}, got ${JSON.stringify(codes)}`
    );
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
    if (v.kind === "bridge_v1") {
      assert.equal(nr.canonical_statement, gr.canonical_statement, `Bridge V1 canonical_statement divergence on ${v.id}`);
    }
  } else {
    assert.deepEqual(
      extractSortedErrorCodes(nr),
      extractSortedErrorCodes(gr),
      `Cross-language error-code set divergence on ${v.id}`
    );
  }
}

test("P0 Condition 3 (S3): cross-language 96/96 typed parity Node == Go == vectors + persisted log", () => {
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
      ok: nr.ok,
      trust_level: nr.trust_level ?? null,
      root: nr.root ?? null,
      error_codes: nr.ok ? [] : extractSortedErrorCodes(nr),
    });
  }

  if (process.env.PARITY_LOG_PATH) {
    fs.writeFileSync(
      process.env.PARITY_LOG_PATH,
      JSON.stringify({ total: 96, node_go_exact_parity: true, records: parityRecords }, null, 2),
      "utf8"
    );
  }
});

test("P0 Condition 3 (S3 meta-test): all 11 Astra Tour 4 synthetic counterexamples are REJECTED", () => {
  const vectors = JSON.parse(fs.readFileSync(VECTORS_PATH, "utf8")).vectors;
  const byId = new Map(vectors.map((v) => [v.id, v]));

  // 1. V15-V17: same wrong Merkle root -> MUST FAIL
  for (const v of vectors.filter((x) => /^V1[567]_/.test(x.id))) {
    const bad = { ok: true, root: "0".repeat(64) };
    assert.throws(() => assertCrossLanguageParity(v, bad, bad), /expected_root mismatch/);
  }
  // 2. V39-V43, V81, V94: same wrong trust_level -> MUST FAIL
  for (const v of vectors.filter((x) => /^(V39|V40|V41|V42|V43|V81|V94)_/.test(x.id))) {
    const bad = { ok: true, trust_level: "BOGUS_LEVEL" };
    assert.throws(() => assertCrossLanguageParity(v, bad, bad), /expected_trust_level mismatch/);
  }
  // 3. V44: divergent canonical_statement A vs B -> MUST FAIL
  const v44 = [...byId.values()].find((x) => x.id.startsWith("V44_"));
  assert.throws(
    () => assertCrossLanguageParity(v44, { ok: true, canonical_statement: '{"a":1}' }, { ok: true, canonical_statement: '{"a":2}' }),
    /canonical_statement divergence/
  );
});
