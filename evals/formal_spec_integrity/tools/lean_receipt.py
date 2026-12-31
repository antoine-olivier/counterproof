"""Prove with Lean that the published statements keep their upstream meaning.

Standard library only. Lean runs outside this script, so that it can happen in any
environment that has Lean 4.34.1 and Mathlib:

    python tools/lean_receipt.py prepare WORK --sources DIR
    cd WORK && for j in minimize-*.sh terms-*.sh; do sh $j; done > results.jsonl
    python tools/lean_receipt.py edits WORK       # update context_edits in the spec
    python tools/build_samples.py --sources DIR   # rebuild the dataset, then prepare again
    python tools/lean_receipt.py collect WORK --mathlib COMMIT

``prepare`` writes, for each ``openai/math`` sample, the statement with its complete
upstream context (``full``) and the published one (``short``). ``collect`` accepts
the pair only when both give the same kernel terms, then writes
``tools/lean/receipt.json``. Every other sample is only checked to elaborate.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import build_samples as builder

TOOLS_DIR = Path(__file__).resolve().parent
CONTEXT_TOOL = TOOLS_DIR / "lean" / "ContextTool.lean"
RECEIPT_PATH = TOOLS_DIR / "lean" / "receipt.json"
OPENAI = "openai/math"


def sha256(data: str | bytes) -> str:
    """Hash UTF-8 text or raw bytes."""
    return hashlib.sha256(data.encode() if isinstance(data, str) else data).hexdigest()


def full_statements(sources: Path | None) -> dict[str, str]:
    """Return each ``openai/math`` statement before its context is reduced."""
    spec = json.loads(builder.SPEC_PATH.read_text(encoding="utf-8"))
    files = builder.load_sources(spec, sources)[OPENAI]
    return {
        entry["id"]: builder.render_openai(
            files[entry["source_file"]], entry.get("mutant_theorem")
        )
        for entry in spec["samples"]
        if entry["ecosystem"] == OPENAI
    }


def published_statements() -> dict[str, dict[str, str]]:
    """Return the records of the current dataset by id."""
    text = (builder.DATA_DIR / "samples.jsonl").read_text(encoding="utf-8")
    return {row["id"]: row for row in map(json.loads, text.splitlines())}


def imports_of(lean: str) -> str:
    """Return the import lines: a Lean process accepts one set of imports."""
    return "\n".join(x for x in lean.splitlines() if x.startswith("import "))


def last_theorem(lean: str) -> str:
    """Name the statement to inspect: the last theorem of the file."""
    names = [
        line.split()[1]
        for line in lean.splitlines()
        if line.startswith(("theorem ", "lemma "))
    ]
    if not names:
        raise ValueError("no theorem in statement")
    return names[-1].split("(")[0].split("{")[0].rstrip(":").split(".")[-1]


def prepare(work: Path, sources: Path | None) -> None:
    """Write Lean files, job lists and the shell commands that run them."""
    work.mkdir(parents=True, exist_ok=True)
    (work / "ContextTool.lean").write_bytes(CONTEXT_TOOL.read_bytes())
    full = full_statements(sources)
    texts = {f"full/{i}": text for i, text in full.items()}
    texts |= {f"short/{i}": r["lean_statement"] for i, r in published_statements().items()}
    groups: dict[str, list[dict[str, str]]] = {}
    for name, text in texts.items():
        path = work / f"{name}.lean"
        path.parent.mkdir(exist_ok=True)
        path.write_bytes((text + "\n").encode())
        job = {"id": name, "file": f"{name}.lean", "target": last_theorem(text)}
        groups.setdefault(imports_of(text), []).append(job)
    for number, jobs in enumerate(groups.values()):
        (work / f"terms-{number}.json").write_text(json.dumps(jobs), encoding="utf-8")
        run = f"lean --run ContextTool.lean terms terms-{number}.json\n"
        (work / f"terms-{number}.sh").write_bytes(run.encode())
        wanted = " ".join(j["file"] for j in jobs if j["id"].startswith("full/"))
        if wanted:
            run = f"lean --run ContextTool.lean minimize {builder.NEUTRAL_NAME} {wanted}\n"
            (work / f"minimize-{number}.sh").write_bytes(run.encode())
    print(f"{len(texts)} files, {len(groups)} sets of imports")


def read_results(work: Path) -> list[dict[str, Any]]:
    """Read the JSON lines printed by the Lean tool."""
    lines = (work / "results.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(x) for x in lines if x.startswith("{")]


def to_edits(full: str, found: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Turn the commands found by ``minimize`` into builder edits.

    The tool reports a command together with the blank lines that follow it. Those
    lines stay when the command is only shortened.
    """
    lines = full.split("\n")
    edits = []
    for command in found:
        first, last = command["first_line"], min(command["last_line"], len(lines))
        if command["text"]:
            while last > first and not lines[last - 1].strip():
                last -= 1
        edits.append(
            {"lines": [first, last], "was": lines[first - 1], "now": command["text"]}
        )
    return edits


def update_edits(work: Path) -> None:
    """Write the edits found by ``minimize`` into the build specification."""
    spec = json.loads(builder.SPEC_PATH.read_text(encoding="utf-8"))
    found = {Path(r["file"]).stem: r for r in read_results(work) if "commands" in r}
    for entry in spec["samples"]:
        if entry["ecosystem"] != OPENAI:
            continue
        row = found[entry["id"]]
        if not row["ok"]:
            raise ValueError(f"{entry['id']}: minimisation failed")
        full = (work / "full" / f"{entry['id']}.lean").read_text(encoding="utf-8")
        entry["context_edits"] = to_edits(full.rstrip("\n"), row["edits"])
    text = json.dumps(spec, ensure_ascii=False, indent=1) + "\n"
    builder.SPEC_PATH.write_bytes(text.encode("utf-8"))
    print(f"context edits updated for {len(found)} statements")


def make_receipt(work: Path, mathlib: str) -> dict[str, Any]:
    """Compare the canonical terms of every pair; raise on the first difference."""
    results = {r["id"]: r for r in read_results(work) if "commands" not in r}
    records = published_statements()
    samples = {}
    for sample_id, record in records.items():
        short = results[f"short/{sample_id}"]
        if not short["ok"]:
            raise ValueError(f"{sample_id}: {short['errors'][0]}")
        row = {
            "statement_sha256": sha256(record["lean_statement"]),
            "theorem": short["target"],
            "terms_sha256": sha256(short["terms"]),
        }
        if record["ecosystem"] == OPENAI:
            full = results[f"full/{sample_id}"]
            if not full["ok"] or full["terms"] != short["terms"]:
                raise ValueError(f"{sample_id}: meaning differs from the full context")
            text = (work / "full" / f"{sample_id}.lean").read_text(encoding="utf-8")
            row["full_statement_sha256"] = sha256(text.rstrip("\n"))
            row["full_terms_sha256"] = sha256(full["terms"])
        samples[sample_id] = row
    return {
        "lean": sorted({r["lean"] for r in results.values() if r["ok"]}),
        "mathlib": mathlib,
        "tool_sha256": sha256(CONTEXT_TOOL.read_bytes()),
        "dataset_sha256": sha256((builder.DATA_DIR / "samples.jsonl").read_bytes()),
        "samples": samples,
    }


def main() -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("prepare", "edits", "collect"))
    parser.add_argument("work", type=Path)
    parser.add_argument("--sources", type=Path, help="local copy of upstream files")
    parser.add_argument("--mathlib", help="Mathlib commit used by Lean")
    args = parser.parse_args()
    if args.step == "prepare":
        prepare(args.work, args.sources)
    elif args.step == "edits":
        update_edits(args.work)
    else:
        if not args.mathlib:
            parser.error("collect needs --mathlib")
        receipt = make_receipt(args.work, args.mathlib)
        text = json.dumps(receipt, ensure_ascii=False, indent=1) + "\n"
        RECEIPT_PATH.write_bytes(text.encode("utf-8"))
        print(f"receipt written for {len(receipt['samples'])} statements")
    return 0


if __name__ == "__main__":
    sys.exit(main())
