"""Blind inter-rater agreement between model families."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import Any

from .common import DATA_DIR, load_list, read_json, require, require_equal, sha256_file

Row = dict[str, Any]
Normalizer = Callable[[str, Row], str]
Cohort = tuple[str, str, list[Row], list[Row], str]

NEON = "Gemini-4-Neon"
OPUS = "Claude-Opus-5.5-Blind"
FABLE = "Claude-Fable-5.2-Blind"
CLAUDE = "Claude-Blind"
FAITHFUL = "FAITHFUL_STATEMENT"
CENSUS_FP = "NO_REFUTATION_CENSUS_FP"

CENSUS_FP_ALIASES = frozenset(
    {CENSUS_FP, "CENSUS_FALSE_POSITIVE", "NOT_REFUTED_CENSUS_FP", "CLEAN_PAPER_CENSUS_FP"}
)
CENSUS_FP_HINTS = (
    "CENSUS_FP",
    "CENSUS_FALSE_POSITIVE",
    "FAUX POSITIF",
    "0 ERRATUM",
    "ZERO ERRATUM",
    "NOT REFUTED",
    "LEXICAL",
)
RATIONALE_KEYS = ("summary", "verification_summary", "verdict_rationale", "notes", "evidence")

# Published (n, exact matches) of every cohort.
EXPECTED_AGREEMENT: dict[str, tuple[int, int]] = {
    "deepmind_pilot_12": (12, 10),
    "deepmind_cslg_23": (23, 21),
    "deepmind_quantph_22": (22, 21),
    "deepmind_4strata_24": (24, 21),
    "deepmind_all_blind": (80, 72),
    "openai_dec12_nt_12": (12, 10),
    "openai_heavy_15": (15, 10),
    "openai_top20_suspects": (20, 14),
    "openai_wave2_30_mixed": (30, 29),
    "openai_all_blind": (76, 62),
}


def cohen_kappa(left: Sequence[str], right: Sequence[str]) -> tuple[float, float]:
    """Return the observed agreement and Cohen's kappa of two raters."""
    require(len(left) == len(right) > 0, "kappa needs two non-empty lists of equal length")
    n = len(left)
    observed = sum(a == b for a, b in zip(left, right, strict=True)) / n
    left_counts, right_counts = Counter(left), Counter(right)
    # Sorted labels keep the floating-point sum independent of string hashing.
    labels = sorted(set(left_counts) | set(right_counts))
    chance = sum((left_counts[k] / n) * (right_counts[k] / n) for k in labels)
    if abs(1.0 - chance) < 1e-12:
        return observed, 1.0
    return observed, (observed - chance) / (1.0 - chance)


def normalize_deepmind_verdict(verdict: str, row: Row) -> str:
    """Merge the spellings of "the census flagged this paper by mistake"."""
    if verdict in CENSUS_FP_ALIASES:
        return CENSUS_FP
    if verdict == "AMBIGUOUS":
        text = next((str(row[key]) for key in RATIONALE_KEYS if row.get(key)), "").upper()
        if any(hint in text for hint in CENSUS_FP_HINTS):
            return CENSUS_FP
    return verdict


def row_id(row: Row, id_key: str) -> str:
    """Return the identifier of a row; audit files do not all use the same key."""
    for key in (id_key, "challenge", "name", "arxiv_id"):
        if row.get(key):
            return str(row[key])
    raise ValueError(f"audit row without identifier, keys: {sorted(row)}")


def index_rows(rows: Iterable[Row], id_key: str, what: str) -> dict[str, Row]:
    """Index rows by identifier; a duplicate would silently hide a verdict."""
    indexed: dict[str, Row] = {}
    for row in rows:
        key = row_id(row, id_key)
        require(key not in indexed, f"{what}: duplicate row {key!r}")
        indexed[key] = row
    return indexed


def merge_rows(rows: Iterable[Row], id_key: str) -> list[Row]:
    """Pool several files into one row per identifier; the last one wins."""
    return list({row_id(row, id_key): row for row in rows}.values())


def compute_pair_stats(
    name: str,
    left: Iterable[Row],
    right: Iterable[Row],
    id_key: str,
    left_label: str,
    right_label: str,
    normalize: Normalizer | None = None,
) -> dict[str, Any]:
    """Compare two raters on the items that both of them judged."""
    left_rows = index_rows(left, id_key, f"{name} ({left_label})")
    right_rows = index_rows(right, id_key, f"{name} ({right_label})")
    ids = sorted(left_rows.keys() & right_rows.keys())
    require(ids, f"no overlapping IDs for {name}")

    def verdicts(rows: dict[str, Row]) -> list[str]:
        if normalize is None:
            return [rows[i]["verdict"] for i in ids]
        return [normalize(rows[i]["verdict"], rows[i]) for i in ids]

    left_verdicts, right_verdicts = verdicts(left_rows), verdicts(right_rows)
    observed, kappa = cohen_kappa(left_verdicts, right_verdicts)
    disagreements = [
        {"id": i, left_label: a, right_label: b}
        for i, a, b in zip(ids, left_verdicts, right_verdicts, strict=True)
        if a != b
    ]
    return {
        "n": len(ids),
        "left_auditor": left_label,
        "right_auditor": right_label,
        "left_counts": dict(Counter(left_verdicts)),
        "right_counts": dict(Counter(right_verdicts)),
        "exact_matches": len(ids) - len(disagreements),
        "exact_rate": round(observed, 4),
        "cohen_kappa": round(kappa, 4),
        "disagreements": disagreements,
    }


def stratified_agreement(master: Iterable[Row], blind: Iterable[Row]) -> dict[str, int]:
    """Split binary agreement between flagged suspects and faithful controls."""
    first = index_rows(master, "challenge", "OpenAI master ledger")
    second = index_rows(blind, "name", "OpenAI wave 2")
    suspects = [i for i in second if first[i]["verdict"] != FAITHFUL]
    controls = [i for i in second if first[i]["verdict"] == FAITHFUL]
    confirmed = sum(second[i]["verdict"] != FAITHFUL for i in suspects)
    cleared = sum(second[i]["verdict"] == FAITHFUL for i in controls)
    return {
        "suspects_n": len(suspects),
        "suspects_confirmed_nonfaithful": confirmed,
        "controls_n": len(controls),
        "controls_confirmed_faithful": cleared,
        "binary_exact": confirmed + cleared,
        "binary_total": len(suspects) + len(controls),
    }


def _verify_cohort(
    cohort: Cohort, id_key: str, normalize: Normalizer | None = None
) -> dict[str, Any]:
    key, title, left, right, right_label = cohort
    stats = compute_pair_stats(title, left, right, id_key, NEON, right_label, normalize)
    n, exact = stats["n"], stats["exact_matches"]
    require_equal((n, exact), EXPECTED_AGREEMENT[key], f"{key} (n, exact matches)")
    print(
        f"[PASS] Cross-family {title:<28}: n={n:>2}, exact={exact:>2}/{n:<2} "
        f"({exact / n:.1%}), kappa={stats['cohen_kappa']:.3f}, diffs={n - exact}"
    )
    return stats


def _load(data_dir: Path, *names: str) -> list[Row]:
    return [row for name in names for row in load_list(data_dir / name)]


def _verify_deepmind_cohorts(data_dir: Path) -> dict[str, Any]:
    pilot = _load(data_dir, "probe-deepmind-12.json")
    pilot_blind = _load(data_dir, "audit-deepmind-12-fable-blind.json")
    cslg = _load(data_dir, "audit-cslg-part1-neon.json", "audit-cslg-part2-neon.json")
    cslg_blind = _load(
        data_dir, "audit-cslg-part1-claude-blind.json", "audit-cslg-part2-claude-blind.json"
    )
    quantph = _load(data_dir, "dm-quantph-part1-neon.json", "dm-quantph-part2-neon.json")
    quantph_blind = _load(data_dir, "dm-quantph-22-opus-blind.json")
    master = _load(data_dir, "deepmind-6strata-plus-pilot-complete-audit.json")
    strata_blind = _load(data_dir, "dm-4strata-24-opus-blind.json")

    # The master ledger comes last: it has priority over the first-pass files.
    all_neon = merge_rows([*pilot, *cslg, *quantph, *master], "arxiv_id")
    all_blind = merge_rows(
        [*pilot_blind, *cslg_blind, *quantph_blind, *strata_blind], "arxiv_id"
    )
    cohorts: tuple[Cohort, ...] = (
        ("deepmind_pilot_12", "DeepMind Pilot 12", pilot, pilot_blind, FABLE),
        ("deepmind_cslg_23", "DeepMind cs.LG 23/23", cslg, cslg_blind, OPUS),
        ("deepmind_quantph_22", "DeepMind quant-ph 22/22", quantph, quantph_blind, OPUS),
        ("deepmind_4strata_24", "DeepMind 4-Strata 24", master, strata_blind, OPUS),
        ("deepmind_all_blind", "DeepMind ALL Blind Unique", all_neon, all_blind, CLAUDE),
    )
    return {
        cohort[0]: _verify_cohort(cohort, "arxiv_id", normalize_deepmind_verdict)
        for cohort in cohorts
    }


def _verify_openai_cohorts(data_dir: Path) -> dict[str, Any]:
    master = _load(data_dir, "openai-math-456-complete-audit.json")
    theory = _load(data_dir, "audit-oai-dec12-nt-neon.json")
    theory_blind = _load(data_dir, "audit-oai-dec12-nt-fable.json")
    heavy = _load(data_dir, "probe-openai-12.json", "audit-oai-heavy12-neon.json")
    heavy_blind = _load(data_dir, "audit-oai-heavy15-claude-blind.json")
    top20_blind = _load(data_dir, "oai-top20-suspects-opus-blind.json")
    wave2_blind = _load(data_dir, "oai-wave2-30-mixed-opus-blind.json")
    all_blind = merge_rows(
        [*theory_blind, *heavy_blind, *top20_blind, *wave2_blind], "name"
    )

    out: dict[str, Any] = {}
    cohorts: tuple[Cohort, ...] = (
        ("openai_dec12_nt_12", "OpenAI Dec-12 NT 12", theory, theory_blind, FABLE),
        ("openai_heavy_15", "OpenAI Heavy 15", heavy, heavy_blind, OPUS),
        ("openai_top20_suspects", "OpenAI Top-20 Suspects", master, top20_blind, OPUS),
        ("openai_wave2_30_mixed", "OpenAI Wave2 Mixed 30", master, wave2_blind, OPUS),
    )
    for cohort in cohorts:
        id_key = "challenge" if cohort[2] is master else "name"
        out[cohort[0]] = _verify_cohort(cohort, id_key)

    split = stratified_agreement(master, wave2_blind)
    out["openai_wave2_30_stratified"] = split
    print(
        f"[PASS] Cross-family OAI Wave2 Split : "
        f"suspects={split['suspects_confirmed_nonfaithful']}/{split['suspects_n']} non-faithful, "
        f"random controls={split['controls_confirmed_faithful']}/{split['controls_n']} faithful "
        f"(binary {split['binary_exact']}/{split['binary_total']})"
    )
    pooled = ("openai_all_blind", "OpenAI ALL Blind Unique", master, all_blind, CLAUDE)
    out[pooled[0]] = _verify_cohort(pooled, "challenge")
    return out


def verify_cross_family(data_dir: Path = DATA_DIR) -> dict[str, Any]:
    """Recompute the agreement of every cohort and record the third-family files."""
    out = _verify_deepmind_cohorts(data_dir) | _verify_openai_cohorts(data_dir)
    for key, name in (
        ("tiebreaker_v1_astra", "tiebreaker-3rd-family.json"),
        ("adjudication_v2_astra", "adjudication-astra-monument.json"),
    ):
        path = data_dir / name
        out[key] = {"file": name, "sha256": sha256_file(path), "keys": sorted(read_json(path))}
        print(f"[PASS] 3rd-family adjudication loaded: {name}")
    return out
