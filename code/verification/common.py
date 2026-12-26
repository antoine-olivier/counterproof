"""Shared paths, fail-closed checks, file readers and subprocess runner."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
CODE_DIR = ROOT / "code"
DATA_DIR = ROOT / "data"
FIGURES_DIR = ROOT / "figures"
COLD_DIR = ROOT / "cold_packets"
LEAN_DIR = ROOT / "lean_witnesses"
EVAL_DATA_DIR = (
    ROOT / "evals" / "formal_spec_integrity" / "src" / "formal_spec_integrity" / "data"
)

STANDARD_AXIOMS = ("propext", "Classical.choice", "Quot.sound")
LIST_KEYS = ("papers", "results", "cases", "challenges", "items", "audits")
SCRIPT_TIMEOUT_SECONDS = 1800.0
OUTPUT_TAIL = 1500


class VerificationError(AssertionError):
    """A published claim does not match the artifacts on disk."""


def require(condition: object, message: str) -> None:
    """Raise when ``condition`` is false.

    Unlike ``assert``, this check still runs under ``python -O``.
    """
    if not condition:
        raise VerificationError(message)


def require_equal(actual: object, expected: object, what: str) -> None:
    """Raise when a value read or recomputed from disk differs from the published one."""
    require(actual == expected, f"{what}: expected {expected!r}, got {actual!r}")


def sha256_file(path: Path) -> str:
    """Return the SHA-256 digest of a file."""
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_expected_sha256(path: Path) -> str:
    """Read the digest at the start of a ``sha256sum`` style file."""
    tokens = path.read_text(encoding="utf-8").split()
    require(tokens, f"{path.name}: empty checksum file")
    digest = tokens[0].lower()
    require(
        len(digest) == 64 and set(digest) <= set("0123456789abcdef"),
        f"{path.name}: malformed SHA-256 digest {digest!r}",
    )
    return digest


def read_json(path: Path) -> Any:
    """Read a JSON file, with or without a byte order mark."""
    return json.loads(path.read_text(encoding="utf-8-sig"))


def load_list(path: Path) -> list[dict[str, Any]]:
    """Read the list of rows stored in an audit file."""
    data = read_json(path)
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in LIST_KEYS:
            rows = data.get(key)
            if isinstance(rows, list):
                return rows
    raise ValueError(f"Unsupported JSON list format in {path}")


@dataclass(frozen=True)
class ScriptResult:
    """Outcome of one Python subprocess."""

    returncode: int
    stdout: str
    stderr: str
    elapsed_seconds: float

    def tail(self) -> str:
        """Return the end of both streams, for error messages."""
        return f"{self.stdout[-OUTPUT_TAIL:]}\n{self.stderr[-OUTPUT_TAIL:]}"


def run_python(
    script: Path,
    *flags: str,
    cwd: Path | None = None,
    timeout: float = SCRIPT_TIMEOUT_SECONDS,
) -> ScriptResult:
    """Run a script in a child interpreter, with UTF-8 streams and asserts enabled."""
    # An inherited PYTHONOPTIMIZE would silently remove the asserts of the witnesses.
    env = {k: v for k, v in os.environ.items() if k.upper() != "PYTHONOPTIMIZE"}
    start = time.perf_counter()
    try:
        process = subprocess.run(
            [sys.executable, "-X", "utf8", *flags, str(script)],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            check=False,
            cwd=cwd,
            env=env,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as error:
        raise VerificationError(f"{script.name}: no result after {timeout:g}s") from error
    elapsed = round(time.perf_counter() - start, 3)
    return ScriptResult(process.returncode, process.stdout, process.stderr, elapsed)
