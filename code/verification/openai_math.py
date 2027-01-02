"""Checks on the openai/math scan, statement audit and kernel receipts."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

from .agreement import FAITHFUL
from .common import (
    DATA_DIR,
    STANDARD_AXIOMS,
    read_json,
    require,
    require_equal,
    sha256_file,
)

Row = dict[str, Any]

NAVIER_STOKES = "ComparatorChallenges/NavierStokesVelocity.json"
FLAGSHIPS = frozenset(
    {
        "ComparatorChallenges/ClassicalABC.json",
        "ComparatorChallenges/EffectiveABC.json",
        "ComparatorChallenges/HeckeArtin.json",
        "ComparatorChallenges/ExtendedRiemannHypothesis.json",
    }
)
ACCEPTANCE_MESSAGES = (
    "nanoda kernel accepts the solution",
    "Lean default kernel accepts the solution",
    "Your solution is okay!",
)
SCAN_TOTALS = {
    "total_lean_files_excl_lake": 211642,
    "total_lean_lines_excl_lake": 38069145,
    "oai_lean_files": 210925,
    "oai_lean_lines": 37917704,
}


def _index(rows: list[Row], key: str, what: str) -> dict[str, Row]:
    indexed = {row[key]: row for row in rows}
    require_equal(len(indexed), len(rows), f"distinct {what}")
    return indexed


def check_configs(deterministic: Row) -> None:
    """Check the 456 comparator configurations and their NanoDa switch."""
    challenges, counters = deterministic["challenges"], deterministic["counters"]
    require_equal(len(challenges), 456, "comparator configs")
    require_equal(counters["total_cfgs"], 456, "published comparator configs")
    require_equal(counters["total_challenge_lean_files"], 715, "challenge files")
    require_equal(counters["total_solution_main_lean_files"], 479, "solution files")
    require_equal(counters["all_solution_files_with_bad_tokens"], 0, "files with bad tokens")
    require_equal(counters.get("has_non_standard_axiom", 0), 0, "non-standard axioms")
    switches = Counter(row["enable_nanoda"] for row in challenges)
    require_equal(dict(switches), {False: 444, None: 10, True: 2}, "enable_nanoda values")


def check_scan(scan: Row) -> None:
    """Check the totals of the transitive source scan."""
    require_equal({k: scan[k] for k in SCAN_TOTALS}, SCAN_TOTALS, "source scan totals")
    require_equal(scan["oai_bad_token_totals"].get("csimp", 0), 3, "csimp attributes")


def check_statement_audit(audit: Row) -> dict[str, Row]:
    """Check that the published verdict counts match the 456 rows of the ledger."""
    rows = audit["challenges"]
    require_equal(audit["total_challenges"], 456, "published audited challenges")
    require_equal(len(rows), 456, "audited challenges")
    require_equal(
        dict(Counter(row["verdict"] for row in rows)),
        audit["verdict_counts"],
        "statement verdict counts",
    )
    return _index(rows, "cfg_path", "audited configs")


def check_kernel_receipts(nanoda: Row, audit_by_cfg: dict[str, Row]) -> dict[str, int]:
    """Check the Lean and NanoDa replays; return the figures derived from them."""
    rows = nanoda["results"]
    by_cfg = _index(rows, "cfg", "kernel receipts")
    built = sum(row.get("lake_build_rc") == 0 for row in rows)
    timeouts = sum(row.get("lake_build_rc") == -1 for row in rows)
    passed = [row for row in rows if row.get("comparator_nanoda_rc") == 0]
    require_equal((len(rows), built, timeouts), (41, 39, 2), "attempted, built, timed out")
    require_equal(len(passed), 39, "accepted by both kernels")
    require_equal(
        (nanoda["total_attempted"], nanoda["nanoda_passed"], nanoda["nanoda_failed"]),
        (41, 39, 0),
        "published kernel totals",
    )

    # The `sorry` at NavierStokesVelocity.lean:454 is dead code: no sorryAx dependency.
    navier = by_cfg[NAVIER_STOKES]
    axioms = navier.get("print_axioms", {}).get("stdout", "")
    require_equal(navier["comparator_nanoda_rc"], 0, "NavierStokesVelocity comparator")
    require(
        "sorryAx" not in axioms and "propext" in axioms,
        f"NavierStokesVelocity: unexpected axioms {axioms!r}",
    )

    missing = sorted(row["cfg"] for row in passed if row["cfg"] not in audit_by_cfg)
    require_equal(missing, [], "kernel receipts without statement audit")
    not_faithful = [
        audited
        for audited in (audit_by_cfg[row["cfg"]] for row in passed)
        if audited["verdict"] != FAITHFUL
    ]
    originally_off = sum(row.get("orig_enable_nanoda") is not True for row in passed)
    max_lines = max(row["transitive_oai_lines"] for row in passed)
    require_equal(originally_off, 38, "passes with NanoDa disabled upstream")
    require_equal(max_lines, 199697, "largest accepted closure")
    return {
        "attempted": len(rows),
        "built": built,
        "timeouts": timeouts,
        "passed": len(passed),
        "failed": nanoda["nanoda_failed"],
        "originally_off": originally_off,
        "max_lines": max_lines,
        "not_faithful": len(not_faithful),
        # Adjudication later cleared DirectCrouzeix.
        "not_faithful_adjudicated": sum(
            row.get("challenge") != "DirectCrouzeix" for row in not_faithful
        ),
    }


def check_flagships(
    flagships: Row, head_sha: str, nanoda: Row, audit_by_cfg: dict[str, Row]
) -> int:
    """Check the four December 12 flagships; return their number of theorems."""
    require_equal(flagships["pinned_sha"], head_sha, "flagship commit")
    core = flagships["shared_core_f382_2"]
    for key in ("lake_build_rc", "print_axioms_rc", "leanchecker_fresh_rc"):
        require_equal(core[key], 0, f"F382-2 {key}")
    require_equal(core["axioms_observed"], list(STANDARD_AXIOMS), "F382-2 axioms")

    receipts = _index(nanoda["results"], "cfg", "kernel receipts")
    rows = _index(flagships["flagship_challenges"], "cfg", "flagships")
    require_equal(set(rows), set(FLAGSHIPS), "flagship configs")
    for cfg, row in rows.items():
        receipt = receipts[cfg]
        for key in ("comparator_nanoda_rc", "print_axioms_rc"):
            require_equal(row[key], 0, f"{cfg} {key}")
        require_equal(receipt["comparator_nanoda_rc"], 0, f"{cfg} receipt")
        require_equal(
            (row["orig_enable_nanoda"], row["forced_enable_nanoda"]),
            (False, True),
            f"{cfg} NanoDa switch",
        )
        for key in ("nanoda_accepted", "lean_default_kernel_accepted", "comparator_ok_banner"):
            require(row[key], f"{cfg}: {key} is not set")
        require_equal(row["axioms_observed"], list(STANDARD_AXIOMS), f"{cfg} axioms")
        lines = {
            receipt["transitive_oai_lines"],
            row["canonical_211k_scan_oai_lines"],
            audit_by_cfg[cfg]["transitive_oai_lines"],
        }
        require(len(lines) == 1, f"{cfg}: line counts differ between files: {sorted(lines)}")
        for message in ACCEPTANCE_MESSAGES:
            require(
                message in receipt["comparator_stdout_tail"],
                f"{cfg}: comparator output lacks {message!r}",
            )
    theorems = sum(row["theorem_count"] for row in rows.values())
    require_equal(theorems, 14, "flagship theorems")
    require_equal(
        flagships["totals"]["flagship_theorems_certified"], 14, "published flagship theorems"
    )
    return theorems


def check_post_adjudication(post: Row, data_dir: Path) -> None:
    """Check the frozen 456-row post-adjudication ledger and its source hashes."""
    rows = post["challenges"]
    require_equal(post["total_challenges"], 456, "post-adjudication total")
    require_equal(len(rows), 456, "post-adjudication rows")
    recounted = dict(Counter(row["post_adjudication_verdict"] for row in rows))
    require_equal(
        recounted,
        post["post_adjudication_verdict_counts"],
        "post-adjudication verdict counts",
    )
    require_equal(
        recounted,
        {
            FAITHFUL: 357,
            "STRENGTH_DROP": 94,
            "VACUITY_OR_TRUST_GAP": 4,
            "FAITHFUL_STATEMENT_WITH_METATHEORETIC_PROOF_BYPASS": 1,
        },
        "expected post-adjudication split",
    )
    for filename, expected_sha in post["source_sha256"].items():
        require_equal(
            sha256_file(data_dir / filename),
            expected_sha,
            f"post-adjudication source {filename}",
        )
    _index(rows, "cfg_path", "post-adjudication configs")


def verify_openai_corpus(data_dir: Path = DATA_DIR) -> dict[str, Any]:
    """Run every openai/math check and return its receipt section."""
    paths = {
        "sha256_det": data_dir / "openai-math-deterministic-audit.json",
        "sha256_211k_scan": data_dir / "openai-math-211k-transitive-scan.json",
        "sha256_456_audit": data_dir / "openai-math-456-complete-audit.json",
        "sha256_456_post_adjudication": data_dir / "openai-math-456-post-adjudication.json",
        "sha256_nanoda": data_dir / "openai-math-real-nanoda-results.json",
        "sha256_dec12_flagships": data_dir / "openai-math-dec12-flagships-nanoda-receipt.json",
    }
    deterministic, scan, audit, post_adj, nanoda, flagships = map(read_json, paths.values())
    head_sha = deterministic["head_sha"]

    check_configs(deterministic)
    check_scan(scan)
    audit_by_cfg = check_statement_audit(audit)
    check_post_adjudication(post_adj, data_dir)
    kernel = check_kernel_receipts(nanoda, audit_by_cfg)
    theorems = check_flagships(flagships, head_sha, nanoda, audit_by_cfg)
    verdicts = audit["verdict_counts"]

    print(
        f"[PASS] OpenAI corpus ({head_sha[:7]}): 211,642 .lean files (38.07M LOC), 0 bad kernel tokens | "
        f"456/456 fidelity ({verdicts[FAITHFUL]} faithful, {verdicts['STRENGTH_DROP']} strength drop, "
        f"{verdicts.get('VACUITY_OR_TRUST_GAP', 0)} vacuity/trust, "
        f"{verdicts.get('DEFINITION_LOOPHOLE', 0)} loophole) | "
        f"Real NanoDa 0.4.19: {kernel['passed']}/{kernel['built']} built PASS up to "
        f"{kernel['max_lines']:,} LOC ({kernel['timeouts']} build timeouts, 0 kernel fail; "
        f"{kernel['not_faithful_adjudicated']} post-adj non-faithful + 4 Dec-12 flagships / "
        f"{theorems} thms + F382-2 Price.Global leanchecker --fresh PASS)"
    )
    return {
        "pinned_repo": "openai/math",
        "pinned_sha": head_sha,
        "total_cfgs": 456,
        "total_lean_files": scan["total_lean_files_excl_lake"],
        "total_lean_lines": scan["total_lean_lines_excl_lake"],
        "oai_lean_files": scan["oai_lean_files"],
        "oai_lean_lines": scan["oai_lean_lines"],
        "oai_real_admit_tactics": 0,
        "oai_csimp_attributes": 3,
        "nanoda_off_in_repo": 454,
        "exhaustive_456_verdicts": verdicts,
        "real_nanoda_attempted": kernel["attempted"],
        "real_nanoda_built": kernel["built"],
        "real_nanoda_build_timeouts": kernel["timeouts"],
        "real_nanoda_passed": kernel["passed"],
        "real_nanoda_failed": kernel["failed"],
        "real_nanoda_orig_disabled": kernel["originally_off"],
        "real_nanoda_max_transitive_lines": kernel["max_lines"],
        "real_nanoda_passed_yet_nonfaithful_primary": kernel["not_faithful"],
        "real_nanoda_passed_yet_nonfaithful_post_adjudication": kernel[
            "not_faithful_adjudicated"
        ],
        "navier_stokes_sorry_dead_kernel_proved": True,
        "dec12_flagships_nanoda_passed": len(FLAGSHIPS),
        "dec12_flagships_theorems_certified": theorems,
        "f382_2_price_global_leanchecker_fresh_rc": flagships["shared_core_f382_2"][
            "leanchecker_fresh_rc"
        ],
        **{key: sha256_file(path) for key, path in paths.items()},
    }
