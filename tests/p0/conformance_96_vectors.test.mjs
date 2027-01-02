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

test("P0 Condition 3: 96/96 verify-receipts/2 conformance vectors PASS on impl-node (zero Python)", () => {
  const doc = JSON.parse(fs.readFileSync(VECTORS_PATH, "utf8"));
  const vectors = doc.vectors;
  assert.equal(vectors.length, 96);

  const input = vectors.map((v) => JSON.stringify(v)).join("\n") + "\n";
  const stdout = execFileSync(process.execPath, [NODE_CLI, "batch-eval"], {
    input,
    encoding: "utf8",
    maxBuffer: 50 * 1024 * 1024,
  });

  const lines = stdout.trim().split(/\r?\n/);
  assert.equal(lines.length, vectors.length);

  let pass = 0;
  const failures = [];
  for (let i = 0; i < vectors.length; i++) {
    const v = vectors[i];
    const r = JSON.parse(lines[i]).result;
    let ok = true;
    if (r.ok !== v.expected_ok) {
      ok = false;
    } else if (v.expected_ok && v.expected_output !== undefined && r.output !== v.expected_output) {
      ok = false;
    } else if (!v.expected_ok && v.expected_error_code) {
      const codes = new Set();
      if (r.code) codes.add(r.code);
      if (r.error_code) codes.add(r.error_code);
      if (Array.isArray(r.error_codes)) r.error_codes.forEach((c) => codes.add(c));
      if (Array.isArray(r.errors)) r.errors.forEach((e) => e && e.code && codes.add(e.code));
      if (!codes.has(v.expected_error_code)) ok = false;
    }
    if (ok) pass++;
    else failures.push({ id: v.id, expected_error_code: v.expected_error_code, got: r });
  }
  assert.equal(pass, 96, JSON.stringify(failures.slice(0, 5), null, 2));
});
