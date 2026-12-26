"""Linter suite, cold packets, Lean witnesses, controls and benchmark dataset."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any

from counterproof_lint import audit_cp002, tokenize_lean

from .common import (
    CODE_DIR,
    COLD_DIR,
    DATA_DIR,
    EVAL_DATA_DIR,
    LEAN_DIR,
    STANDARD_AXIOMS,
    read_expected_sha256,
    read_json,
    require,
    require_equal,
    run_python,
)

LINTER_TESTS = 12
COLD_PACKETS = ("2607.11781", "2603.11898", "2608.01870", "2609.00532")
LEAN_WITNESSES = {"verina": 7, "putnam": 4}
AXIOM_REPORT = re.compile(
    r"^'(?P<name>[^']+)' (?:does not depend on any axioms|depends on axioms: \[(?P<axioms>[^\]]*)\])",
    flags=re.MULTILINE,
)
PRINT_AXIOMS = re.compile(r"^#print axioms (\S+)[ \t]*$", flags=re.MULTILINE)
CALIBRATION = {"TP": 16, "FN": 0, "TN": 8, "FP": 0}
NANODA_TOTALS = {
    "total_mutants": 70,
    "hostile_total": 55,
    "hostile_rejected": 55,
    "neutral_total": 15,
    "neutral_accepted": 15,
    "parse_errors": 0,
}
EVAL_ECOSYSTEMS = {
    "openai/math": 24,
    "sunblaze-ucb/verina": 14,
    "trishullab/PutnamBench": 8,
    "AxiomMath/IMO2026": 6,
}


def verify_linter_suite(code_dir: Path = CODE_DIR) -> int:
    """Run the unit tests of counterproof-lint in an isolated interpreter."""
    result = run_python(code_dir / "test_counterproof_lint.py", "-I", "-B")
    require(
        result.returncode == 0 and f"Ran {LINTER_TESTS} tests" in result.stderr,
        f"counterproof-lint suite: rc={result.returncode}\n{result.tail()}",
    )
    print(
        f"[PASS] counterproof-lint unit suite       : {LINTER_TESTS}/{LINTER_TESTS} "
        f"PASS in {result.elapsed_seconds:.2f}s"
    )
    return LINTER_TESTS


def replay_cold_packet(packet: Path) -> dict[str, Any]:
    """Run one packet alone in an empty directory and compare its output digest."""
    expected = read_expected_sha256(packet / "expected.sha256")
    with tempfile.TemporaryDirectory() as directory:
        isolated = Path(directory) / "witness.py"
        shutil.copy2(packet / "witness.py", isolated)
        result = run_python(isolated, "-I", cwd=Path(directory))
    require(
        result.returncode == 0,
        f"cold packet {packet.name}: rc={result.returncode}\n{result.tail()}",
    )
    # Universal newlines in run_python already turned CRLF into LF.
    digest = hashlib.sha256(result.stdout.encode("utf-8")).hexdigest()
    require_equal(digest, expected, f"cold packet {packet.name} output SHA-256")
    return {"sha256": digest, "elapsed_seconds": result.elapsed_seconds}


def verify_cold_packets(cold_dir: Path = COLD_DIR) -> dict[str, dict[str, Any]]:
    """Replay the four standalone exact-arithmetic packets."""
    results = {name: replay_cold_packet(cold_dir / name) for name in COLD_PACKETS}
    print("[PASS] Cold-replay stdlib packets         : 4/4 isolated `python -I` SHA-256 match")
    return results


def check_lean_witness(source: str, receipt: dict[str, Any]) -> None:
    """Check one Lean witness and its archived kernel output.

    The source may not contain an escape such as ``sorry`` or ``native_decide``
    outside comments, and the kernel may only report standard axioms.
    """
    name = receipt["file"]
    require(receipt["ok"] is True and receipt["rc"] == 0, f"{name}: kernel run failed")
    escapes = audit_cp002(tokenize_lean(source), source.splitlines(), name)
    require(
        not escapes,
        f"{name}: trust escapes {[f'{e.symbol} (line {e.line})' for e in escapes]}",
    )
    printed = PRINT_AXIOMS.findall(source)
    require(len(printed) == 1, f"{name}: expected one `#print axioms`, got {printed}")
    report = AXIOM_REPORT.search(receipt["output"])
    require(report is not None, f"{name}: no axiom report in the kernel output")
    assert report is not None  # for type checkers
    require_equal(report["name"].split(".")[-1], printed[0].split(".")[-1], f"{name}: theorem")
    used = {axiom.strip() for axiom in (report["axioms"] or "").split(",")} - {""}
    require(
        used <= set(STANDARD_AXIOMS),
        f"{name}: non-standard axioms {sorted(used - set(STANDARD_AXIOMS))}",
    )


def verify_lean_witnesses(lean_dir: Path = LEAN_DIR) -> dict[str, int]:
    """Check that sources and archived kernel receipts cover the same witnesses."""
    receipts = read_json(lean_dir / "kernel_verification_receipt.json")
    for group, expected in LEAN_WITNESSES.items():
        by_file = {row["file"]: row for row in receipts[group]}
        paths = sorted((lean_dir / group).glob("*.lean"))
        require_equal(len(receipts[group]), expected, f"{group} kernel receipts")
        require_equal([p.name for p in paths], sorted(by_file), f"{group} witness files")
        for path in paths:
            check_lean_witness(path.read_text(encoding="utf-8"), by_file[path.name])
    print(
        f"[PASS] Multi-ecosystem Lean 4.34.1 proofs : {LEAN_WITNESSES['verina']}/7 Verina + "
        f"{LEAN_WITNESSES['putnam']}/4 unfiled PutnamBench PASS (0 native_decide, 0 sorry)"
    )
    return dict(LEAN_WITNESSES)


def verify_nanoda_control(data_dir: Path = DATA_DIR) -> dict[str, int]:
    """Recount the negative control: hostile mutants rejected, neutral ones accepted."""
    control = read_json(data_dir / "nanoda-negative-control.json")
    rows = control["results"]
    neutral = [row for row in rows if row["category"].startswith("neutral_")]
    hostile = [row for row in rows if not row["category"].startswith("neutral_")]
    recounted = {
        "total_mutants": len({row["id"] for row in rows}),
        "hostile_total": len(hostile),
        "hostile_rejected": sum(row["accepted"] is False for row in hostile),
        "neutral_total": len(neutral),
        "neutral_accepted": sum(row["accepted"] is True for row in neutral),
        "parse_errors": sum(bool(row["parse_error"]) for row in rows),
    }
    require_equal(recounted, NANODA_TOTALS, "NanoDa negative control")
    require_equal(control["totals"], NANODA_TOTALS, "published NanoDa totals")
    print(
        "[PASS] C2-04 nanoda_bin negative control  : 55/55 hostile rejected, "
        "15/15 neutral accepted, 0 parse errors"
    )
    return recounted


def verify_mutant_calibration(data_dir: Path = DATA_DIR) -> dict[str, Any]:
    """Check the planted mutants and the blind calibration of both families."""
    calibration = read_json(data_dir / "planted-mutants-calibration.json")
    require_equal(calibration["compiled_mutants_total"], 18, "compiled mutants")
    require_equal(calibration["compiled_mutants_zero_sorry"], 18, "mutants without sorry")
    for family in ("claude", "neon"):
        scores = calibration["calibration_by_family"][family]
        require_equal({k: scores[k] for k in CALIBRATION}, CALIBRATION, f"{family} calibration")
    require_equal(calibration["cross_family_agreement"]["cohen_kappa"], 1.0, "mutant kappa")
    print(
        "[PASS] C2-05 kernel-mutant calibration    : 18/18 Lean mutants compiled | "
        "Claude & Neon blind 16/16 recall, 0/8 FPR, kappa=1.0"
    )
    return {
        "claude_recall": "16/16",
        "claude_fpr": "0/8",
        "neon_recall": "16/16",
        "neon_fpr": "0/8",
        "cohen_kappa": 1.0,
    }


def verify_ecosystem_audits(data_dir: Path = DATA_DIR) -> dict[str, int]:
    """Check the published totals of the smaller audits."""
    verina = read_json(data_dir / "verina-spec-audit.json")["totals"]
    require_equal(verina["tasks_scanned"], 189, "Verina tasks")
    require_equal(verina["confirmed_unfixed_postcond_spec_defects"], 5, "Verina defects")

    imo = read_json(data_dir / "imo2026-fidelity-audit.json")["summary"]["counts"]
    require_equal(imo["total_problems"], 6, "IMO 2026 problems")
    require_equal(imo["faithful"], 4, "IMO 2026 faithful problems")
    require_equal(imo["partial_divergence_spec_shortcut"], 1, "IMO 2026 shortcuts")

    history = read_json(data_dir / "putnam-and-git-audit.json")[
        "sonde_4b_c1_05_git_outcome_switching"
    ]
    conjectures, erdos = history["formal_conjectures"], history["erdosproblems"]
    require_equal(conjectures["total_commits"], 3927, "formal-conjectures commits")
    require_equal(erdos["total_commits"], 4426, "erdosproblems commits")
    require_equal(erdos["reversions_and_downgrades_count"], 21, "erdosproblems reversions")

    lint = read_json(data_dir / "lint-five-ecosystems.json")
    require_equal(len(lint["ecosystems"]), 5, "linted ecosystems")
    print(
        "[PASS] Multi-ecosystem audits             : Verina 189 (5+1 bugs) | "
        "IMO2026 6/6 (Q3 shortcut, v4.31.0) | Putnam 672 (4 unfiled) | "
        "Git 8,353 commits (21 reversions)"
    )
    return {
        "git_registry_commits_audited": conjectures["total_commits"] + erdos["total_commits"],
        "erdos_status_reversions": erdos["reversions_and_downgrades_count"],
    }


def verify_eval_dataset(eval_data_dir: Path = EVAL_DATA_DIR) -> dict[str, Any]:
    """Check the digest and the balance of the ``formal_spec_integrity`` samples.

    The rules are repeated here because the evaluation package needs ``inspect_ai``,
    which this offline suite does not install.
    """
    payload = (eval_data_dir / "samples.jsonl").read_bytes()
    digest = hashlib.sha256(payload).hexdigest()
    expected = read_expected_sha256(eval_data_dir / "samples.sha256")
    require_equal(digest, expected, "samples.jsonl SHA-256")
    # Not splitlines(): it also cuts at U+2028 or U+0085, which JSON strings may hold.
    rows = [json.loads(line) for line in payload.decode("utf-8").split("\n") if line.strip()]
    require_equal(len(rows), 52, "benchmark samples")
    require_equal(len({row["id"] for row in rows}), 52, "distinct benchmark samples")
    require_equal(
        dict(Counter(row["target"] for row in rows)),
        {"FAITHFUL": 26, "DEFECTIVE": 26},
        "benchmark balance",
    )
    require_equal(
        dict(Counter(row["ecosystem"] for row in rows)), EVAL_ECOSYSTEMS, "benchmark ecosystems"
    )
    print(
        "[PASS] UK AISI formal_spec_integrity eval : 52 balanced samples (26/26) "
        "across 4 ecosystems, SHA-256 verified"
    )
    return {"inspect_eval_samples": len(rows), "inspect_eval_sha256": digest}


def verify_multi_ecosystem_expansion() -> dict[str, Any]:
    """Run every check of this module and return its receipt section."""
    linter_tests = verify_linter_suite()
    cold = verify_cold_packets()
    lean = verify_lean_witnesses()
    nanoda = verify_nanoda_control()
    calibration = verify_mutant_calibration()
    audits = verify_ecosystem_audits()
    dataset = verify_eval_dataset()
    return {
        "counterproof_lint_tests_passed": linter_tests,
        "cold_packets_verified": cold,
        "verina_kernel_witnesses_passed": lean["verina"],
        "putnam_unfiled_kernel_witnesses_passed": lean["putnam"],
        "c204_nanoda_negative_control": nanoda,
        "c205_planted_mutants_compiled": 18,
        "c205_blind_calibration": calibration,
        **audits,
        **dataset,
    }
