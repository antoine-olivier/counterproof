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

function extractErrorCodes(r) {
  const codes = new Set();
  if (r.code) codes.add(r.code);
  if (r.error_code) codes.add(r.error_code);
  if (Array.isArray(r.error_codes)) r.error_codes.forEach((c) => codes.add(c));
  if (Array.isArray(r.errors)) r.errors.forEach((e) => e && e.code && codes.add(e.code));
  return codes;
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
  if (v.expected_ok && v.expected_output !== undefined) {
    assert.equal(r.output, v.expected_output, `${implName} [${v.id}] output mismatch`);
  }
  if (!v.expected_ok && v.expected_error_code) {
    const codes = extractErrorCodes(r);
    assert.equal(
      codes.has(v.expected_error_code),
      true,
      `${implName} [${v.id}] error_code mismatch: expected ${v.expected_error_code}, got ${JSON.stringify([...codes])}`
    );
  }
}

test("P0 Condition 3 (S3): cross-language 96/96 parity Node (impl-node) == Go (impl-go) == vectors", () => {
  const doc = JSON.parse(fs.readFileSync(VECTORS_PATH, "utf8"));
  const vectors = doc.vectors;
  assert.equal(vectors.length, 96, "Conformance corpus must contain exactly 96 vectors");

  const expectedIds = new Set();
  for (const v of vectors) {
    assert.equal(expectedIds.has(v.id), false, `Duplicate id in conformance_v2.json: ${v.id}`);
    expectedIds.add(v.id);
  }
  assert.equal(expectedIds.size, 96);

  const input = vectors.map((v) => JSON.stringify(v)).join("\n") + "\n";

  // 1. Run Node implementation (impl-node)
  const nodeOut = execFileSync(process.execPath, [NODE_CLI, "batch-eval"], {
    input,
    encoding: "utf8",
    maxBuffer: 50 * 1024 * 1024,
  });
  const nodeMap = parseNdjsonById(nodeOut, expectedIds);

  // 2. Run Go implementation (impl-go, with Ed25519 E[8] torsion rejection)
  const goOut = execFileSync("go", ["run", "./cmd/batch-eval"], {
    cwd: GO_DIR,
    input,
    encoding: "utf8",
    maxBuffer: 50 * 1024 * 1024,
  });
  const goMap = parseNdjsonById(goOut, expectedIds);

  // 3. Verify every single vector: Node == expected, Go == expected, Node == Go
  for (const v of vectors) {
    const nr = nodeMap.get(v.id);
    const gr = goMap.get(v.id);
    assertMatchesExpectation("impl-node", v, nr);
    assertMatchesExpectation("impl-go", v, gr);

    assert.equal(nr.ok, gr.ok, `Cross-language ok divergence on ${v.id}`);
    if (nr.ok) {
      if (nr.output !== undefined || gr.output !== undefined) {
        assert.equal(nr.output, gr.output, `Cross-language JCS output divergence on ${v.id}`);
      }
      if (nr.root !== undefined || gr.root !== undefined) {
        assert.equal(nr.root, gr.root, `Cross-language Merkle root divergence on ${v.id}`);
      }
      if (nr.trust_level !== undefined || gr.trust_level !== undefined) {
        assert.equal(nr.trust_level, gr.trust_level, `Cross-language trust_level divergence on ${v.id}`);
      }
    } else if (v.expected_error_code) {
      const nc = extractErrorCodes(nr);
      const gc = extractErrorCodes(gr);
      assert.equal(nc.has(v.expected_error_code) && gc.has(v.expected_error_code), true, `Cross-language error code divergence on ${v.id}`);
    }
  }
});
