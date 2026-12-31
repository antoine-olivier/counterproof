"""Look for cues that give the label away without comparing claim and statement.

Standard library only. Two kinds of cues are measured:

* leftovers: declarations, universes or namespaces that the final theorem never
  uses. In 2-A they pointed at 9 of the 16 mutants. None may remain in the
  ``openai/math`` samples, the only ones this project edits.
* surface features: lengths, counts and layout. For each one, the AUC is the
  probability that a random DEFECTIVE sample has a larger value than a random
  FAITHFUL one. 0.5 means no signal; 0.0 and 1.0 mean perfect separation.

    python tools/cue_audit.py                    # current dataset
    python tools/cue_audit.py --data other.jsonl # any file with the same fields
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

DATA_PATH = (
    Path(__file__).resolve().parents[1]
    / "src"
    / "formal_spec_integrity"
    / "data"
    / "samples.jsonl"
)
EDITED_ECOSYSTEM = "openai/math"
IDENTIFIER = r"[^\W\d][\w'!?]*(?:\.[^\W\d][\w'!?]*)*"
DECLARATION = re.compile(
    rf"^(?:@\[[^\]]*\]\s*)?(?:(?:private|protected|noncomputable|partial)\s+)*"
    rf"(?:def|abbrev|structure|class|inductive|lemma|theorem)\s+({IDENTIFIER})",
    flags=re.MULTILINE,
)
COMMENT = re.compile(r"/-.*?-/|--[^\n]*", flags=re.DOTALL)

Record = dict[str, str]


def _words(text: str) -> list[str]:
    return re.findall(r"[\w'!?]+", text)


def unused_declarations(lean: str) -> list[str]:
    """Name the declarations that the last theorem does not need, by name lookup.

    A name counts as used when its last component appears in a needed block, so this
    check can miss a leftover. The Lean receipt is the strict version of it.
    """
    code = COMMENT.sub(" ", lean)
    starts = list(DECLARATION.finditer(code))
    if not starts:
        return []
    ends = [m.start() for m in starts[1:]] + [len(code)]
    blocks = {m[1]: code[m.start() : end] for m, end in zip(starts, ends)}
    words = {name: set(_words(block)) for name, block in blocks.items()}
    target = starts[-1][1]
    needed, todo = {target}, [target]
    while todo:
        current = todo.pop()
        for name in blocks:
            if name not in needed and name.split(".")[-1] in words[current]:
                needed.add(name)
                todo.append(name)
    return [name for name in blocks if name not in needed]


def unused_universes(lean: str) -> list[str]:
    """Name the declared universes that appear nowhere else."""
    code = COMMENT.sub(" ", lean)
    declared = [
        name
        for line in re.findall(r"^universe\s+(.+)$", code, flags=re.MULTILINE)
        for name in line.split()
    ]
    return [name for name in declared if _words(code).count(name) < 2]


def leftovers(record: Record) -> list[str]:
    """List every unused item of one sample."""
    lean = record["lean_statement"]
    return unused_declarations(lean) + unused_universes(lean)


def _theorem(record: Record) -> str:
    lean = record["lean_statement"]
    starts = [m.start() for m in DECLARATION.finditer(lean)]
    return lean[starts[-1] :] if starts else lean


FEATURES: dict[str, Callable[[Record], float]] = {
    "statement length": lambda r: len(r["lean_statement"]),
    "context length": lambda r: len(r["lean_statement"]) - len(_theorem(r)),
    "theorem length": lambda r: len(_theorem(r)),
    "declarations": lambda r: len(DECLARATION.findall(r["lean_statement"])),
    "imports": lambda r: r["lean_statement"].count("import "),
    "longest line": lambda r: max(map(len, r["lean_statement"].splitlines())),
    "comments": lambda r: len(COMMENT.findall(r["lean_statement"])),
    "numerals in theorem": lambda r: len(re.findall(r"\b\d+\b", _theorem(r))),
    "claim length": lambda r: len(r["nl_claim"]),
    "capitals in claim": lambda r: len(re.findall(r"\b[A-Z]{3,}\b", r["nl_claim"])),
}


def auc(defective: Sequence[float], faithful: Sequence[float]) -> float:
    """Return P(defective > faithful), ties counted as one half."""
    wins = sum((d > f) + 0.5 * (d == f) for d in defective for f in faithful)
    return wins / (len(defective) * len(faithful))


def feature_aucs(records: Sequence[Record]) -> dict[str, float]:
    """Measure every surface feature on one set of samples."""
    defective = [r for r in records if r["target"] == "DEFECTIVE"]
    faithful = [r for r in records if r["target"] == "FAITHFUL"]
    return {
        name: auc([value(r) for r in defective], [value(r) for r in faithful])
        for name, value in FEATURES.items()
    }


def main() -> int:
    """Print the audit; exit with 1 when an edited sample keeps a leftover."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DATA_PATH)
    args = parser.parse_args()
    lines = args.data.read_text(encoding="utf-8").splitlines()
    records: list[Record] = [json.loads(line) for line in lines if line.strip()]
    found = {r["id"]: leftovers(r) for r in records if leftovers(r)}
    edited = {r["id"] for r in records if r["ecosystem"] == EDITED_ECOSYSTEM}
    for sample_id, names in found.items():
        origin = "leftover" if sample_id in edited else "upstream leftover"
        print(f"{origin} {sample_id}: {', '.join(names)}")
    kept = sorted(edited & set(found))
    print(f"{len(kept)} edited samples with leftovers out of {len(edited)}\n")
    ecosystems = sorted({r["ecosystem"] for r in records})
    groups = {"all": records} | {
        name: [r for r in records if r["ecosystem"] == name] for name in ecosystems
    }
    table = {name: feature_aucs(group) for name, group in groups.items()}
    print("| Surface feature (AUC) | " + " | ".join(table) + " |")
    print("| --- |" + " ---: |" * len(table))
    for feature in FEATURES:
        cells = [f"{table[name][feature]:.2f}" for name in table]
        print(f"| {feature} | " + " | ".join(cells) + " |")
    return 1 if kept else 0


if __name__ == "__main__":
    sys.exit(main())
