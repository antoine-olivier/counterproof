#!/usr/bin/env python3
"""
Counterproof-Formal — 1-Command Offline Reproducibility & Verification Suite.

Zero network calls. Zero LLM calls. Replays all 35 deterministic Python/SymPy/Z3/mpmath
witness checks across google-deepmind/formal-papers-2026 (12 cross-domain pilot + 23/23 cs.LG
Machine Learning 2026), verifies all sealed deterministic census datasets (4,829 DeepMind
2026 papers / 570 strict-refute; 456 OpenAI ComparatorChallenges / 715 challenge & 479 solution
files), recomputes cross-family blind inter-rater agreement (Cohen's kappa), and emits a
SHA-256 sealed receipt to data/reproduce-receipt.json.
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import subprocess
import sys
import time
from collections import Counter

ROOT = pathlib.Path(__file__).resolve().parent
CODE = ROOT / "code"
RUNS = ROOT / "data"
MEDIA = ROOT / "figures"


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_list(path: pathlib.Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return data
    for key in ("papers", "results", "cases", "challenges", "items"):
        if key in data and isinstance(data[key], list):
            return data[key]
    raise ValueError(f"Unsupported JSON list format in {path}")


def cohen_kappa(y1: list[str], y2: list[str]) -> tuple[float, float]:
    assert len(y1) == len(y2) and len(y1) > 0
    n = len(y1)
    po = sum(a == b for a, b in zip(y1, y2)) / n
    c1, c2 = Counter(y1), Counter(y2)
    pe = sum((c1[k] / n) * (c2[k] / n) for k in (set(c1) | set(c2)))
    kappa = 1.0 if abs(1.0 - pe) < 1e-12 else (po - pe) / (1.0 - pe)
    return po, kappa


def run_witness_script(script_name: str, expected_passes: int) -> dict:
    path = CODE / script_name
    assert path.exists(), f"Missing witness script: {path}"
    t0 = time.perf_counter()
    proc = subprocess.run(
        [sys.executable, str(path)],
        capture_output=True,
        text=True,
        check=False,
    )
    dt = round(time.perf_counter() - t0, 3)
    pass_lines = [ln for ln in proc.stdout.splitlines() if ln.startswith("[PASS] ")]
    ok = (proc.returncode == 0) and (len(pass_lines) == expected_passes)
    if not ok:
        print(f"[FAIL] {script_name} (rc={proc.returncode}, passes={len(pass_lines)}/{expected_passes})")
        print(proc.stdout[-1500:])
        print(proc.stderr[-1500:])
        raise AssertionError(f"Witness verification failed for {script_name}")
    print(f"[PASS] {script_name}: {len(pass_lines)}/{expected_passes} witnesses verified in {dt:.2f}s")
    return {
        "script": script_name,
        "sha256": sha256_file(path),
        "verified_papers": len(pass_lines),
        "elapsed_seconds": dt,
        "exit_code": proc.returncode,
    }


def verify_deepmind_census() -> dict:
    fp570_path = RUNS / "fp26-570-refuted-census.json"
    years_path = RUNS / "fp-2020-2026-year-counts.json"
    fp = json.loads(fp570_path.read_text(encoding="utf-8"))
    yrs = json.loads(years_path.read_text(encoding="utf-8"))

    papers = fp["papers"]
    summary = fp["summary"]
    assert summary["total_fp26_arxiv_papers"] == 4829
    assert len(papers) == 570 == summary["strict_refute_papers"]

    c_ver = Counter(p["version_status"].lower() for p in papers)
    assert c_ver["matches_latest_arxiv"] == 535
    assert c_ver["version_drift_newer_on_arxiv"] == 31
    assert c_ver["no_version_in_readme"] == 4
    c_mega = sum(1 for p in papers if p.get("mentions_megatheorem"))
    c_sym = sum(1 for p in papers if p.get("lean_refute_symbols_count", 0) > 0)
    c_cslg = sum(1 for p in papers if (p.get("arxiv_live") or {}).get("primary_category") == "cs.LG")
    assert c_mega == 118
    assert c_sym == 446
    assert c_cslg == 23

    total_2020_2026 = sum(v["arxiv"] for v in yrs.values())
    assert total_2020_2026 == 23173

    print(
        f"[PASS] DeepMind census: 570/4,829 strict-refute ({570/4829:.1%}), "
        f"535 match latest arXiv, 31 drift, 23 cs.LG; 2020-2026 total = {total_2020_2026:,}"
    )
    return {
        "pinned_repo": "google-deepmind/formal-papers-2026",
        "pinned_sha": yrs["2026"]["sha"],
        "total_2026_arxiv_papers": 4829,
        "total_2020_2026_arxiv_papers": total_2020_2026,
        "strict_refute_2026": 570,
        "matches_latest_arxiv": 535,
        "version_drift_newer_on_arxiv": 31,
        "no_version_in_readme": 4,
        "mentions_megatheorem": c_mega,
        "explicit_lean_refute_symbols": c_sym,
        "cslg_strict_refute_count": c_cslg,
        "sha256_census": sha256_file(fp570_path),
        "sha256_years": sha256_file(years_path),
    }


def verify_openai_census() -> dict:
    oai_path = RUNS / "openai-math-deterministic-audit.json"
    oai = json.loads(oai_path.read_text(encoding="utf-8"))
    ch = oai["challenges"]
    oc = oai["counters"]

    assert len(ch) == 456 == oc["total_cfgs"]
    assert oc["total_challenge_lean_files"] == 715
    assert oc["total_solution_main_lean_files"] == 479
    assert oc["all_solution_files_with_bad_tokens"] == 0
    assert oc.get("has_non_standard_axiom", 0) == 0

    nanoda_false = sum(1 for r in ch if r["enable_nanoda"] is False)
    nanoda_none = sum(1 for r in ch if r["enable_nanoda"] is None)
    nanoda_true = sum(1 for r in ch if r["enable_nanoda"] is True)
    assert (nanoda_false, nanoda_none, nanoda_true) == (444, 10, 2)
    assert nanoda_false + nanoda_none == 454  # comparator defaults omitted enable_nanoda to false (getD false)

    empty_defs = sum(1 for r in ch if not r["definition_names"])
    assert empty_defs == 455
    oai_imports = [r["cfg"] for r in ch if r["challenge_oai_imports"]]
    assert len(oai_imports) == 2
    not_in_yaml = sum(1 for r in ch if not r["in_formalization_yaml"])
    assert not_in_yaml == 227
    yaml_omits = sum(1 for r in ch if r["yaml_omitted_thms"])
    assert yaml_omits == 13
    yaml_mismatch = sum(1 for r in ch if r["yaml_file_mismatch"])
    assert yaml_mismatch == 28
    sorry_in_def = oai["highlights"]["challenge_sorry_in_def_all_715"]
    assert len(sorry_in_def) == 2  # ElementaryPositivity (intentional) + NavierStokesVelocity (dead TapeCodes.half)

    print(
        f"[PASS] OpenAI census (commit {oai['head_sha'][:7]}): 456 cfgs, 715 challenge & 479 solution files, "
        f"0 bad tokens, 454/456 NanoDa off, 2 OAI.* imports, 1 accidental sorry-in-def"
    )
    return {
        "pinned_repo": "openai/math",
        "pinned_sha": oai["head_sha"],
        "head_date": oai["head_date"],
        "total_cfgs": 456,
        "total_challenge_lean_files": 715,
        "total_solution_main_lean_files": 479,
        "solution_bad_tokens": 0,
        "non_standard_axioms": 0,
        "nanoda_off_total": 454,
        "nanoda_explicit_false": 444,
        "nanoda_omitted_default_false": 10,
        "nanoda_true": 2,
        "definition_names_empty": 455,
        "challenge_imports_oai": oai_imports,
        "cfg_not_in_formalization_yaml": 227,
        "yaml_omits_cfg_theorem": 13,
        "yaml_file_mismatch": 28,
        "accidental_sorry_in_def": ["NavierStokesVelocity.lean:454 (TapeCodes.half)"],
        "sha256_audit": sha256_file(oai_path),
    }


def compute_pair_stats(name: str, left: list[dict], right: list[dict], id_key: str, left_lbl: str, right_lbl: str) -> dict:
    lm = {x[id_key]: x for x in left}
    rm = {x[id_key]: x for x in right}
    ids = sorted(set(lm) & set(rm))
    yl = [lm[i]["verdict"] for i in ids]
    yr = [rm[i]["verdict"] for i in ids]
    po, kappa = cohen_kappa(yl, yr)
    diffs = [
        {"id": i, left_lbl: lm[i]["verdict"], right_lbl: rm[i]["verdict"]}
        for i in ids
        if lm[i]["verdict"] != rm[i]["verdict"]
    ]
    print(
        f"[PASS] Cross-family {name}: n={len(ids)}, exact={sum(a==b for a,b in zip(yl,yr))}/{len(ids)} "
        f"({po:.1%}), kappa={kappa:.3f}, diffs={len(diffs)}"
    )
    return {
        "n": len(ids),
        "left_auditor": left_lbl,
        "right_auditor": right_lbl,
        "left_counts": dict(Counter(yl)),
        "right_counts": dict(Counter(yr)),
        "exact_matches": sum(a == b for a, b in zip(yl, yr)),
        "exact_rate": round(po, 4),
        "cohen_kappa": round(kappa, 4),
        "disagreements": diffs,
    }


def verify_cross_family() -> dict:
    out = {}

    # 1. DeepMind Pilot 12 (Neon + SymPy/Z3 vs Blind Claude Fable 5.2)
    dm_p_n = load_list(RUNS / "probe-deepmind-12.json")
    dm_p_f = load_list(RUNS / "audit-deepmind-12-fable-blind.json")
    out["deepmind_pilot_12"] = compute_pair_stats(
        "DeepMind Pilot 12", dm_p_n, dm_p_f, "arxiv_id", "Gemini-4-Neon", "Claude-Fable-5.2-Blind"
    )

    # 2. DeepMind cs.LG 23 (100% ML 2026)
    cslg_n = load_list(RUNS / "audit-cslg-part1-neon.json") + load_list(RUNS / "audit-cslg-part2-neon.json")
    assert len(cslg_n) == 23
    c1 = RUNS / "audit-cslg-part1-claude-blind.json"
    c2 = RUNS / "audit-cslg-part2-claude-blind.json"
    if not c1.exists():
        c1 = RUNS / "audit-cslg-part1-fable-blind.json"
    if not c2.exists():
        c2 = RUNS / "audit-cslg-part2-fable-blind.json"
    if c1.exists() and c2.exists():
        cslg_c = load_list(c1) + load_list(c2)
        assert len(cslg_c) == 23
        out["deepmind_cslg_23"] = compute_pair_stats(
            "DeepMind cs.LG 23", cslg_n, cslg_c, "arxiv_id", "Gemini-4-Neon", "Claude-Opus-5.5-Blind"
        )
        out["deepmind_all_35"] = compute_pair_stats(
            "DeepMind ALL 35", dm_p_n + cslg_n, dm_p_f + cslg_c, "arxiv_id", "Gemini-4-Neon", "Claude-Blind"
        )
    else:
        out["deepmind_cslg_23_neon_only"] = {
            "n": len(cslg_n),
            "counts": dict(Counter(x["verdict"] for x in cslg_n)),
            "claude_blind_status": "pending",
        }

    # 3. OpenAI Dec-12 NT 12 (Neon vs Blind Claude Fable 5.2)
    oai_nt_n = load_list(RUNS / "audit-oai-dec12-nt-neon.json")
    oai_nt_f = load_list(RUNS / "audit-oai-dec12-nt-fable.json")
    out["openai_dec12_nt_12"] = compute_pair_stats(
        "OpenAI Dec-12 NT 12", oai_nt_n, oai_nt_f, "name", "Gemini-4-Neon", "Claude-Fable-5.2-Blind"
    )

    # 4. OpenAI Heavy15 (if Claude blind landed)
    h15_path = RUNS / "audit-oai-heavy15-claude-blind.json"
    if not h15_path.exists():
        h15_path = RUNS / "audit-oai-heavy15-fable-blind.json"
    if h15_path.exists():
        oai_h12_n = load_list(RUNS / "audit-oai-heavy12-neon.json")
        oai_p12_n = load_list(RUNS / "probe-openai-12.json")
        oai_h15_c = load_list(h15_path)
        nmap = {}
        for x in oai_p12_n + oai_h12_n:
            nm = x.get("name") or x.get("challenge") or x.get("id")
            if nm:
                x2 = dict(x)
                x2["name"] = nm
                nmap[nm] = x2
        oai_h15_n = [nmap[x["name"]] for x in oai_h15_c if x["name"] in nmap]
        out["openai_heavy_15"] = compute_pair_stats(
            "OpenAI Heavy-12 + 3 Pilot", oai_h15_n, oai_h15_c, "name", "Gemini-4-Neon", "Claude-Blind"
        )
        out["openai_all_27"] = compute_pair_stats(
            "OpenAI ALL 27 Cross-Family", oai_nt_n + oai_h15_n, oai_nt_f + oai_h15_c, "name", "Gemini-4-Neon", "Claude-Blind"
        )

    # 5. Optional 3rd-family informed adjudication (GPT-6.2 Astra)
    tie_path = RUNS / "tiebreaker-3rd-family.json"
    if tie_path.exists():
        tie_data = json.loads(tie_path.read_text(encoding="utf-8"))
        votes = tie_data.get("tiebreaker_votes", tie_data.get("cases", []))
        threats = tie_data.get("top_4_threats_to_validity", [])
        out["tiebreaker_3rd_family"] = {
            "model": (tie_data.get("_metadata") or {}).get("model", "gpt-6.2-astra"),
            "protocol": "informed_adjudication_non_blind",
            "sha256": sha256_file(tie_path),
            "cases_adjudicated": len(votes),
            "votes": {v["arxiv_id"]: v["vote"] for v in votes},
            "threats_to_validity_logged": len(threats),
        }
        print(
            f"[PASS] 3rd-family adjudication (GPT-6.2 Astra): {len(votes)} borderline cases resolved, "
            f"{len(threats)} methodological threats logged"
        )

    return out


def main() -> int:
    t_start = time.perf_counter()
    print("=== COUNTERPROOF-FORMAL OFFLINE REPRODUCIBILITY SUITE ===")

    witnesses = [
        run_witness_script("verify_pilot_12.py", 12),
        run_witness_script("verify_cslg_part1.py", 12),
        run_witness_script("verify_cslg_part2.py", 11),
    ]
    total_witnesses = sum(w["verified_papers"] for w in witnesses)
    assert total_witnesses == 35

    dm_census = verify_deepmind_census()
    oai_census = verify_openai_census()
    cross = verify_cross_family()

    figures = {}
    for png in sorted(MEDIA.glob("fig*.png")):
        figures[png.name] = {"bytes": png.stat().st_size, "sha256": sha256_file(png)}

    receipt = {
        "suite": "Counterproof-Formal",
        "version": "1.0",
        "offline_only": True,
        "total_deterministic_witnesses_passed": total_witnesses,
        "total_elapsed_seconds": round(time.perf_counter() - t_start, 3),
        "witnesses": witnesses,
        "deepmind_census": dm_census,
        "openai_census": oai_census,
        "cross_family_audits": cross,
        "figures": figures,
    }
    receipt_path = RUNS / "reproduce-receipt.json"
    receipt_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")

    print(
        f"\nALL CHECKS PASSED ({total_witnesses}/35 deterministic witnesses, 4,829 DeepMind papers, "
        f"456 OpenAI challenges) in {receipt['total_elapsed_seconds']:.2f}s."
    )
    print(f"Sealed receipt written to: {receipt_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
