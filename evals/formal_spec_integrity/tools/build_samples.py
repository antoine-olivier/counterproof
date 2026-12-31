"""Rebuild ``samples.jsonl`` from pinned upstream sources (standard library only).

Every ``lean_statement`` is derived from the complete upstream file at a pinned
commit. ``sample_spec.json`` stores what cannot be derived: labels, hand-written
claims, mutated theorems, the context commands each ``openai/math`` theorem does not
need (found by ``lean/ContextTool.lean``), and the SHA-256 of every upstream file.

    python tools/build_samples.py --check    # rebuild and compare, write nothing
    python tools/build_samples.py            # rebuild and write data files

Sources are downloaded from raw.githubusercontent.com, or read from
``--sources DIR`` laid out as ``DIR/<owner>__<repo>/<source_file>``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any
from urllib.request import urlopen

TOOLS_DIR = Path(__file__).resolve().parent
DATA_DIR = TOOLS_DIR.parent / "src" / "formal_spec_integrity" / "data"
SPEC_PATH = TOOLS_DIR / "sample_spec.json"

MASKED_BODY = "  sorry  -- implementation hidden\n"
MASKED_PROOF = "  sorry\n"
# The marker must be the exact line `@start code`: a bare prefix match also hits
# `@start code_aux`, which corrupted all 14 verina samples of eval version 1-A.
CODE_BLOCK = re.compile(
    r"(^[ \t]*-- !benchmark @start code[ \t]*\n)(.*?)(^[ \t]*-- !benchmark @end code[ \t]*$)",
    flags=re.MULTILINE | re.DOTALL,
)
PROOF_BLOCK = re.compile(
    r"(^[ \t]*-- !benchmark @start proof[ \t]*\n)(.*?)(^[ \t]*-- !benchmark @end proof[ \t]*$)",
    flags=re.MULTILINE | re.DOTALL,
)
THEOREM = re.compile(
    r"(?:^/--(?:(?!-/).)*-/\n)?^theorem (?P<name>\S+)(?P<rest>.*?\n[ \t]*sorry)[ \t]*$",
    flags=re.MULTILINE | re.DOTALL,
)
DOCSTRING = re.compile(r"^/--\s*(.*?)\s*-/[ \t]*\n", flags=re.MULTILINE | re.DOTALL)
NEUTRAL_NAME = "target_statement"


def _single(pattern: re.Pattern[str], text: str, what: str) -> re.Match[str]:
    matches = list(pattern.finditer(text))
    if len(matches) != 1:
        raise ValueError(f"expected exactly one {what}, found {len(matches)}")
    return matches[0]


def render_verina(source: str) -> str:
    """Return the full task file with the reference implementation and proof masked.

    Few upstream tasks ship a real proof. Keeping it would reveal the masked
    implementation and set those samples apart from the ones ending in ``sorry``.
    """
    for pattern, body, what in (
        (CODE_BLOCK, MASKED_BODY, "verina code block"),
        (PROOF_BLOCK, MASKED_PROOF, "verina proof block"),
    ):
        match = _single(pattern, source, what)
        source = source[: match.start(2)] + body + source[match.end(2) :]
    return source.strip()


def render_openai(source: str, mutant_theorem: str | None) -> str:
    """Return the full challenge file under a neutral theorem name.

    The informal docstring of the theorem is removed because it restates the claim.
    """
    match = _single(THEOREM, source, "openai/math theorem")
    # One upstream theorem ends in a term `sorry`; no mutant does, so align it.
    rest = re.sub(r":=\n([ \t]*)sorry$", r":= by\n\1sorry", match["rest"])
    theorem = mutant_theorem or f"theorem {NEUTRAL_NAME}{rest}"
    if not theorem.startswith(f"theorem {NEUTRAL_NAME}"):
        raise ValueError("theorem must use the neutral name")
    return (source[: match.start()] + theorem + source[match.end() :]).strip()


def reduce_context(full: str, edits: list[dict[str, Any]]) -> str:
    """Drop the context commands that the theorem does not need.

    Each edit replaces the 1-based line range ``lines`` by ``now``. ``was`` repeats
    the first replaced line, so that a shifted edit fails instead of cutting text.
    """
    lines = full.split("\n")
    previous = len(lines) + 1
    for edit in reversed(edits):
        first, last = edit["lines"]
        if not 1 <= first <= last < previous:
            raise ValueError(f"context edits overlap or are unsorted at line {first}")
        if lines[first - 1] != edit["was"]:
            raise ValueError(f"context edit does not match line {first}")
        lines[first - 1 : last] = [edit["now"]] if edit["now"] else []
        previous = first
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def render_putnam(source: str) -> tuple[str, str]:
    """Split a PutnamBench file into its informal docstring and its Lean text."""
    match = _single(DOCSTRING, source, "PutnamBench docstring")
    return match[1], (source[: match.start()] + source[match.end() :]).strip()


def _description_path(entry: dict[str, Any]) -> str:
    return str(entry["source_file"]).rsplit("/", 1)[0] + "/description.txt"


def build_record(entry: dict[str, Any], files: dict[str, str]) -> dict[str, str]:
    """Build one dataset record from its spec entry and its upstream files."""
    source = files[entry["source_file"]]
    ecosystem = entry["ecosystem"]
    claim = entry.get("nl_claim", "")
    if ecosystem == "openai/math":
        lean = reduce_context(
            render_openai(source, entry.get("mutant_theorem")), entry["context_edits"]
        )
    elif ecosystem == "sunblaze-ucb/verina":
        lean = render_verina(source)
        claim = files[_description_path(entry)].strip()
    elif ecosystem == "trishullab/PutnamBench":
        claim, lean = render_putnam(source)
    else:
        lean = source.strip()
    return {
        "id": entry["id"],
        "ecosystem": ecosystem,
        "pinned_commit": entry["pinned_commit"],
        "source_file": entry["source_file"],
        "nl_claim": claim,
        "lean_statement": lean,
        "target": entry["target"],
        "category": entry["category"],
        "evidence_type": entry["evidence_type"],
    }


def needed_files(entry: dict[str, Any]) -> list[tuple[str, str, str]]:
    """List the ``(repository, commit, path)`` triples one sample depends on."""
    paths = [entry["source_file"]]
    if entry["ecosystem"] == "sunblaze-ucb/verina":
        paths.append(_description_path(entry))
    return [(entry["ecosystem"], entry["pinned_commit"], path) for path in paths]


def _read(key: tuple[str, str, str], sources: Path | None) -> bytes:
    repo, commit, path = key
    if sources is not None:
        return (sources / repo.replace("/", "__") / path).read_bytes()
    url = f"https://raw.githubusercontent.com/{repo}/{commit}/{path}"
    with urlopen(url, timeout=30) as response:
        return bytes(response.read())


def load_sources(
    spec: dict[str, Any], sources: Path | None
) -> dict[str, dict[str, str]]:
    """Read every upstream file, by repository and path; fail closed on source drift."""
    keys = sorted({key for entry in spec["samples"] for key in needed_files(entry)})
    with ThreadPoolExecutor(max_workers=8) as pool:
        blobs = dict(zip(keys, pool.map(lambda key: _read(key, sources), keys)))
    files: dict[str, dict[str, str]] = {}
    for (repo, commit, path), blob in blobs.items():
        digest = hashlib.sha256(blob).hexdigest()
        if digest != spec["source_sha256"].get(f"{repo}@{commit}:{path}"):
            raise ValueError(f"source drift for {repo}@{commit}:{path}")
        files.setdefault(repo, {})[path] = blob.decode("utf-8").replace("\r\n", "\n")
    return files


def build(sources: Path | None = None) -> bytes:
    """Return the exact bytes of ``samples.jsonl``."""
    spec = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    files = load_sources(spec, sources)
    lines = []
    for entry in spec["samples"]:
        try:
            record = build_record(entry, files[entry["ecosystem"]])
        except ValueError as error:
            raise ValueError(f"{entry['id']}: {error}") from error
        lines.append(json.dumps(record, ensure_ascii=False))
    return ("\n".join(lines) + "\n").encode("utf-8")


def main() -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path, help="local copy of upstream files")
    parser.add_argument("--check", action="store_true", help="compare, write nothing")
    args = parser.parse_args()

    payload = build(args.sources)
    digest = hashlib.sha256(payload).hexdigest()
    target = DATA_DIR / "samples.jsonl"
    if args.check:
        same = target.read_bytes() == payload
        print(f"{'OK' if same else 'DIFFERENT'} {digest}")
        return 0 if same else 1
    target.write_bytes(payload)
    (DATA_DIR / "samples.sha256").write_bytes(f"{digest}  samples.jsonl\n".encode())
    print(f"WROTE {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
