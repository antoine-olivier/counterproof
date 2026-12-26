"""Checks on the google-deepmind/formal-papers-2026 census and audits."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

from .common import DATA_DIR, load_list, read_json, require_equal, sha256_file

SIX_STRATA_COUNTS = {
    "TRUE_MAJOR_ERRATUM": 71,
    "TRUE_MINOR_OR_TYPO": 62,
    "NO_REFUTATION_CENSUS_FP": 10,
    "VERSION_DRIFT": 5,
}
VERSION_STATUS_COUNTS = {
    "matches_latest_arxiv": 535,
    "version_drift_newer_on_arxiv": 31,
    "no_version_in_readme": 4,
}
VERIFIED_COUNTS = {
    "FAITHFUL_VERIFIED": 34,
    "MISSED_ERRATUM": 4,
    "SILENT_WEAKENING_OR_OMISSION": 2,
}


def verify_deepmind_corpus(data_dir: Path = DATA_DIR) -> dict[str, Any]:
    """Check the census, the six complete strata and the 40 blind Verified audits."""
    census_path = data_dir / "fp26-570-refuted-census.json"
    strata_path = data_dir / "deepmind-6strata-plus-pilot-complete-audit.json"
    clean_path = data_dir / "dm-verified-clean-20-opus.json"
    mega_path = data_dir / "dm-verified-megatheorem-20-opus.json"
    census = read_json(census_path)
    years = read_json(data_dir / "fp-2020-2026-year-counts.json")
    strata = read_json(strata_path)
    clean, mega = load_list(clean_path), load_list(mega_path)

    papers = census["papers"]
    require_equal(census["summary"]["total_fp26_arxiv_papers"], 4829, "2026 arXiv papers")
    require_equal(census["summary"]["strict_refute_papers"], 570, "strict-refute papers")
    require_equal(len({p["arxiv_id"] for p in papers}), 570, "distinct census papers")
    require_equal(len(papers), 570, "census rows")
    status = Counter(p["version_status"].lower() for p in papers)
    require_equal(
        {k: status[k] for k in VERSION_STATUS_COUNTS},
        VERSION_STATUS_COUNTS,
        "census version status",
    )
    total_papers = sum(year["arxiv"] for year in years.values())
    require_equal(total_papers, 23173, "2020-2026 arXiv papers")

    strata_ids = [p["arxiv_id"] for p in strata["papers"]]
    require_equal(strata["complete_strata_count"], 148, "papers in complete strata")
    require_equal(strata["total_unique_papers"], 155, "audited papers")
    require_equal(len(strata_ids), 155, "strata rows")
    require_equal(len(set(strata_ids)), 155, "distinct strata papers")
    counts = strata["six_strata_verdict_counts"]
    require_equal(
        {k: v for k, v in counts.items() if v}, SIX_STRATA_COUNTS, "six-strata verdicts"
    )

    require_equal((len(clean), len(mega)), (20, 20), "blind Verified audits")
    verified = Counter(row["verdict"] for row in (*clean, *mega))
    require_equal(dict(verified), VERIFIED_COUNTS, "blind Verified verdicts")

    print(
        "[PASS] DeepMind corpus: 570/4,829 strict-refute (23,173 total 2020-2026) | "
        "6 complete strata N=148 (71 major, 62 minor, 5 drift, 10 lexical FP, 0 false refutation) | "
        "40 Verified blind (34 faithful, 4 missed errata, 2 README errors vs Lean)"
    )
    return {
        "pinned_repo": "google-deepmind/formal-papers-2026",
        "pinned_sha": years["2026"]["sha"],
        "total_2026_arxiv_papers": 4829,
        "total_2020_2026_arxiv_papers": total_papers,
        "strict_refute_2026": 570,
        "six_complete_strata_n": 148,
        "total_unique_refuted_witnesses": 155,
        "six_strata_verdicts": counts,
        "verified_false_negative_audit_n": 40,
        "verified_false_negative_verdicts": dict(verified),
        "sha256_census": sha256_file(census_path),
        "sha256_strata": sha256_file(strata_path),
        "sha256_verified_clean": sha256_file(clean_path),
        "sha256_verified_mega": sha256_file(mega_path),
    }
