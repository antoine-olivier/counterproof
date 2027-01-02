"""Replay of the deterministic witness scripts."""

from __future__ import annotations

import os
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from .common import CODE_DIR, require, require_equal, run_python, sha256_file

PASS_PREFIX = "[PASS] "
TOTAL_WITNESSES = 168
MAX_WORKERS = 4

WITNESS_SCRIPTS: tuple[tuple[str, int], ...] = (
    ("verify_pilot_12.py", 12),
    ("verify_cslg_part1.py", 12),
    ("verify_cslg_part2.py", 11),
    ("verify_quantph_part1.py", 11),
    ("verify_quantph_part2.py", 11),
    ("verify_csds_15.py", 15),
    ("verify_csit_19.py", 19),
    ("verify_cslo_19.py", 19),
    ("verify_mathoc_part1.py", 13),
    ("verify_mathoc_part2.py", 13),
    ("verify_mathoc_part3.py", 12),
    ("verify_mathoc_part4.py", 12),
    ("verify_verified_false_negatives.py", 8),
)


def passed_ids(stdout: str) -> list[str]:
    """Return the paper named on each ``[PASS] <id>: ...`` line."""
    return [
        line.removeprefix(PASS_PREFIX).split(":", 1)[0].strip()
        for line in stdout.splitlines()
        if line.startswith(PASS_PREFIX)
    ]


def run_witness_script(
    name: str, expected_passes: int, code_dir: Path = CODE_DIR
) -> dict[str, Any]:
    """Run one script; it must exit with 0 and pass on the expected number of papers."""
    path = code_dir / name
    require(path.is_file(), f"missing witness script: {path}")
    result = run_python(path)
    ids = passed_ids(result.stdout)
    require(
        result.returncode == 0 and len(ids) == expected_passes,
        f"{name}: rc={result.returncode}, passes={len(ids)}/{expected_passes}\n{result.tail()}",
    )
    require_equal(len(set(ids)), len(ids), f"{name}: distinct papers")
    return {
        "script": name,
        "sha256": sha256_file(path),
        "verified_papers": len(ids),
        "elapsed_seconds": result.elapsed_seconds,
        "exit_code": result.returncode,
    }


def verify_witnesses(
    scripts: Sequence[tuple[str, int]] = WITNESS_SCRIPTS,
    code_dir: Path = CODE_DIR,
    expected_total: int = TOTAL_WITNESSES,
) -> list[dict[str, Any]]:
    """Run the scripts in parallel; results and output keep the declared order."""
    rows = []
    with ThreadPoolExecutor(max_workers=min(MAX_WORKERS, os.cpu_count() or 1)) as pool:
        futures = [
            pool.submit(run_witness_script, name, passes, code_dir)
            for name, passes in scripts
        ]
        try:
            for (name, passes), future in zip(scripts, futures, strict=True):
                row = future.result()
                rows.append(row)
                print(
                    f"[PASS] {name:<38}: {row['verified_papers']:>2}/{passes:<2} "
                    f"witnesses verified in {row['elapsed_seconds']:.2f}s"
                )
        except BaseException:
            pool.shutdown(wait=False, cancel_futures=True)
            raise
    require_equal(sum(row["verified_papers"] for row in rows), expected_total, "witness total")
    return rows
