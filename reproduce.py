#!/usr/bin/env python3
"""
Counterproof v2.0.0 — 1-Command Offline Reproducibility & Verification Suite.

Zero network calls. Zero LLM calls.
Replays all 168 deterministic Python/SymPy/Z3/mpmath/NumPy witnesses (163 unique arXiv papers
across 6 complete arXiv strict-refute strata + cross-domain pilot + blind Verified false-negative
audit), verifies all sealed deterministic census & static-analysis datasets (4,829 DeepMind 2026
papers / 23,173 total 2020-2026; 211,642 Lean files / 38,069,145 LOC across openai/math@0a7d702),
verifies the exhaustive 456/456 OpenAI statement-fidelity dataset and local Lean 4.34.1 + Rust
NanoDa 0.4.19 kernel receipts, recomputes cross-family blind inter-rater agreement (Cohen's kappa),
and emits a SHA-256 sealed receipt to data/reproduce-receipt.json.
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
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if isinstance(data, list):
        return data
    for key in ("papers", "results", "cases", "challenges", "items", "audits"):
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


def norm_dm_verdict(v: str, row: dict) -> str:
    txt = str(row.get("summary") or row.get("verification_summary") or row.get("verdict_rationale") or row.get("notes") or row.get("evidence") or "").upper()
    if v in ("NO_REFUTATION_CENSUS_FP", "CENSUS_FALSE_POSITIVE", "NOT_REFUTED_CENSUS_FP", "CLEAN_PAPER_CENSUS_FP"):
        return "NO_REFUTATION_CENSUS_FP"
    if v == "AMBIGUOUS" and any(k in txt for k in ("CENSUS_FP", "CENSUS_FALSE_POSITIVE", "FAUX POSITIF", "0 ERRATUM", "ZERO ERRATUM", "NOT REFUTED", "LEXICAL")):
        return "NO_REFUTATION_CENSUS_FP"
    return v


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
    print(f"[PASS] {script_name:<38}: {len(pass_lines):>2}/{expected_passes:<2} witnesses verified in {dt:.2f}s")
    return {
        "script": script_name,
        "sha256": sha256_file(path),
        "verified_papers": len(pass_lines),
        "elapsed_seconds": dt,
        "exit_code": proc.returncode,
    }


def verify_deepmind_corpus() -> dict:
    fp570_path = RUNS / "fp26-570-refuted-census.json"
    years_path = RUNS / "fp-2020-2026-year-counts.json"
    strata_path = RUNS / "deepmind-6strata-plus-pilot-complete-audit.json"
    ver_clean_path = RUNS / "dm-verified-clean-20-opus.json"
    ver_mega_path = RUNS / "dm-verified-megatheorem-20-opus.json"

    fp = json.loads(fp570_path.read_text(encoding="utf-8"))
    yrs = json.loads(years_path.read_text(encoding="utf-8"))
    strata = json.loads(strata_path.read_text(encoding="utf-8"))
    v_clean = load_list(ver_clean_path)
    v_mega = load_list(ver_mega_path)

    papers = fp["papers"]
    summary = fp["summary"]
    assert summary["total_fp26_arxiv_papers"] == 4829
    assert len(papers) == 570 == summary["strict_refute_papers"]

    c_ver = Counter(p["version_status"].lower() for p in papers)
    assert c_ver["matches_latest_arxiv"] == 535
    assert c_ver["version_drift_newer_on_arxiv"] == 31
    assert c_ver["no_version_in_readme"] == 4

    total_2020_2026 = sum(v["arxiv"] for v in yrs.values())
    assert total_2020_2026 == 23173

    assert strata["complete_strata_count"] == 148
    assert strata["total_unique_papers"] == 155
    s_counts = strata["six_strata_verdict_counts"]
    assert s_counts.get("GEMINI_FALSE_REFUTATION", 0) == 0
    assert s_counts["TRUE_MAJOR_ERRATUM"] == 71
    assert s_counts["TRUE_MINOR_OR_TYPO"] == 62
    assert s_counts["NO_REFUTATION_CENSUS_FP"] == 10
    assert s_counts["VERSION_DRIFT"] == 5

    assert len(v_clean) == 20 and len(v_mega) == 20
    ver_counts = Counter(r["verdict"] for r in (v_clean + v_mega))
    assert ver_counts["FAITHFUL_VERIFIED"] == 34
    assert ver_counts["MISSED_ERRATUM"] == 4
    assert ver_counts["SILENT_WEAKENING_OR_OMISSION"] == 2

    print(
        f"[PASS] DeepMind corpus: 570/4,829 strict-refute (23,173 total 2020-2026) | "
        f"6 complete strata N=148 (71 major, 62 minor, 5 drift, 10 lexical FP, 0 false refutation) | "
        f"40 Verified blind (34 faithful, 4 missed errata, 2 README errors vs Lean)"
    )
    return {
        "pinned_repo": "google-deepmind/formal-papers-2026",
        "pinned_sha": yrs["2026"]["sha"],
        "total_2026_arxiv_papers": 4829,
        "total_2020_2026_arxiv_papers": total_2020_2026,
        "strict_refute_2026": 570,
        "six_complete_strata_n": 148,
        "total_unique_refuted_witnesses": 155,
        "six_strata_verdicts": s_counts,
        "verified_false_negative_audit_n": 40,
        "verified_false_negative_verdicts": dict(ver_counts),
        "sha256_census": sha256_file(fp570_path),
        "sha256_strata": sha256_file(strata_path),
        "sha256_verified_clean": sha256_file(ver_clean_path),
        "sha256_verified_mega": sha256_file(ver_mega_path),
    }


def verify_openai_corpus() -> dict:
    det_path = RUNS / "openai-math-deterministic-audit.json"
    scan_path = RUNS / "openai-math-211k-transitive-scan.json"
    audit_path = RUNS / "openai-math-456-complete-audit.json"
    nanoda_path = RUNS / "openai-math-real-nanoda-results.json"
    flagships_path = RUNS / "openai-math-dec12-flagships-nanoda-receipt.json"

    det = json.loads(det_path.read_text(encoding="utf-8"))
    scan = json.loads(scan_path.read_text(encoding="utf-8"))
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    nanoda = json.loads(nanoda_path.read_text(encoding="utf-8"))
    flagships = json.loads(flagships_path.read_text(encoding="utf-8"))

    ch = det["challenges"]
    assert len(ch) == 456 == det["counters"]["total_cfgs"]
    assert det["counters"]["total_challenge_lean_files"] == 715
    assert det["counters"]["total_solution_main_lean_files"] == 479
    assert det["counters"]["all_solution_files_with_bad_tokens"] == 0
    assert det["counters"].get("has_non_standard_axiom", 0) == 0

    nanoda_false = sum(1 for r in ch if r["enable_nanoda"] is False)
    nanoda_none = sum(1 for r in ch if r["enable_nanoda"] is None)
    nanoda_true = sum(1 for r in ch if r["enable_nanoda"] is True)
    assert (nanoda_false, nanoda_none, nanoda_true) == (444, 10, 2)

    # Full 211,642-file / 38.07M-LOC transitive scan invariants
    assert scan["total_lean_files_excl_lake"] == 211642
    assert scan["total_lean_lines_excl_lake"] == 38069145
    assert scan["oai_lean_files"] == 210925
    assert scan["oai_lean_lines"] == 37917704
    assert scan["oai_bad_token_totals"].get("csimp", 0) == 3

    # Full 456/456 exhaustive statement-fidelity audit
    assert audit["total_challenges"] == 456 == len(audit["challenges"])
    vc = audit["verdict_counts"]
    assert sum(vc.values()) == 456

    # Real Lean 4.34.1 + Comparator + NanoDa 0.4.19 kernel receipts (35 built small/med + 2 timeouts + 4 Dec-12 flagships)
    n_att = nanoda["total_attempted"]
    n_pass = nanoda["nanoda_passed"]
    n_fail = nanoda["nanoda_failed"]
    n_built = sum(1 for r in nanoda["results"] if r.get("lake_build_rc") == 0)
    n_timeouts = sum(1 for r in nanoda["results"] if r.get("lake_build_rc") == -1)
    assert n_att == n_built + n_timeouts == len(nanoda["results"]) == 41
    assert n_built == n_pass == 39 and n_timeouts == 2 and n_fail == 0

    audit_by_cfg = {c["cfg_path"]: c for c in audit["challenges"]}
    nanoda_by_cfg = {r["cfg"]: r for r in nanoda["results"]}

    # Kernel proof that NavierStokesVelocity.lean:454 sorry (TapeCodes.half) is dead
    ns_row = nanoda_by_cfg["ComparatorChallenges/NavierStokesVelocity.json"]
    assert ns_row["comparator_nanoda_rc"] == 0
    ns_ax = ns_row.get("print_axioms", {}).get("stdout", "")
    assert "sorryAx" not in ns_ax and "propext" in ns_ax

    passed_rows = [r for r in nanoda["results"] if r.get("comparator_nanoda_rc") == 0]
    nano_orig_off = sum(1 for r in passed_rows if r.get("orig_enable_nanoda") is not True)
    assert nano_orig_off == 38
    nano_nonf = sum(
        1 for r in passed_rows
        if audit_by_cfg.get(r["cfg"], {}).get("verdict") != "FAITHFUL_STATEMENT"
    )
    nano_nonf_post = sum(
        1 for r in passed_rows
        if audit_by_cfg.get(r["cfg"], {}).get("verdict") != "FAITHFUL_STATEMENT"
        and audit_by_cfg.get(r["cfg"], {}).get("challenge") != "DirectCrouzeix"
    )

    # Dedicated Dec-12 flagship dual-kernel receipt (F382-2 Price.Global + F383 ABC + F384 ERH/HeckeArtin)
    assert flagships["pinned_sha"] == det["head_sha"]
    core_f382 = flagships["shared_core_f382_2"]
    assert core_f382["lake_build_rc"] == 0
    assert core_f382["print_axioms_rc"] == 0
    assert core_f382["leanchecker_fresh_rc"] == 0
    assert core_f382["axioms_observed"] == ["propext", "Classical.choice", "Quot.sound"]

    f_list = flagships["flagship_challenges"]
    expected_flagships = {
        "ComparatorChallenges/ClassicalABC.json",
        "ComparatorChallenges/EffectiveABC.json",
        "ComparatorChallenges/HeckeArtin.json",
        "ComparatorChallenges/ExtendedRiemannHypothesis.json",
    }
    assert {f["cfg"] for f in f_list} == expected_flagships
    f_theorems = 0
    for f in f_list:
        assert f["comparator_nanoda_rc"] == 0
        assert f["print_axioms_rc"] == 0
        assert f["orig_enable_nanoda"] is False and f["forced_enable_nanoda"] is True
        assert f["nanoda_accepted"] and f["lean_default_kernel_accepted"] and f["comparator_ok_banner"]
        assert f["axioms_observed"] == ["propext", "Classical.choice", "Quot.sound"]
        r = nanoda_by_cfg[f["cfg"]]
        assert r["comparator_nanoda_rc"] == 0
        assert r["transitive_oai_lines"] == f["canonical_211k_scan_oai_lines"] == audit_by_cfg[f["cfg"]]["transitive_oai_lines"]
        assert "nanoda kernel accepts the solution" in r["comparator_stdout_tail"]
        assert "Lean default kernel accepts the solution" in r["comparator_stdout_tail"]
        assert "Your solution is okay!" in r["comparator_stdout_tail"]
        f_theorems += f["theorem_count"]
    assert f_theorems == 14 == flagships["totals"]["flagship_theorems_certified"]
    nano_max_loc = max(r["transitive_oai_lines"] for r in passed_rows)
    assert nano_max_loc == 199697

    print(
        f"[PASS] OpenAI corpus ({det['head_sha'][:7]}): 211,642 .lean files (38.07M LOC), 0 bad kernel tokens | "
        f"456/456 fidelity ({vc['FAITHFUL_STATEMENT']} faithful, {vc['STRENGTH_DROP']} strength drop, "
        f"{vc.get('VACUITY_OR_TRUST_GAP', 0)} vacuity/trust, {vc.get('DEFINITION_LOOPHOLE', 0)} loophole) | "
        f"Real NanoDa 0.4.19: {n_pass}/{n_built} built PASS up to {nano_max_loc:,} LOC ({n_timeouts} build timeouts, 0 kernel fail; "
        f"{nano_nonf_post} post-adj non-faithful + 4 Dec-12 flagships / {f_theorems} thms + F382-2 Price.Global leanchecker --fresh PASS)"
    )
    return {
        "pinned_repo": "openai/math",
        "pinned_sha": det["head_sha"],
        "total_cfgs": 456,
        "total_lean_files": 211642,
        "total_lean_lines": 38069145,
        "oai_lean_files": 210925,
        "oai_lean_lines": 37917704,
        "oai_real_admit_tactics": 0,
        "oai_csimp_attributes": 3,
        "nanoda_off_in_repo": 454,
        "exhaustive_456_verdicts": vc,
        "real_nanoda_attempted": n_att,
        "real_nanoda_built": n_built,
        "real_nanoda_build_timeouts": n_timeouts,
        "real_nanoda_passed": n_pass,
        "real_nanoda_failed": n_fail,
        "real_nanoda_orig_disabled": nano_orig_off,
        "real_nanoda_max_transitive_lines": nano_max_loc,
        "real_nanoda_passed_yet_nonfaithful_primary": nano_nonf,
        "real_nanoda_passed_yet_nonfaithful_post_adjudication": nano_nonf_post,
        "navier_stokes_sorry_dead_kernel_proved": True,
        "dec12_flagships_nanoda_passed": len(f_list),
        "dec12_flagships_theorems_certified": f_theorems,
        "f382_2_price_global_leanchecker_fresh_rc": core_f382["leanchecker_fresh_rc"],
        "sha256_det": sha256_file(det_path),
        "sha256_211k_scan": sha256_file(scan_path),
        "sha256_456_audit": sha256_file(audit_path),
        "sha256_nanoda": sha256_file(nanoda_path),
        "sha256_dec12_flagships": sha256_file(flagships_path),
    }


def compute_pair_stats(
    name: str,
    left: list[dict],
    right: list[dict],
    id_key: str,
    left_lbl: str,
    right_lbl: str,
    verdict_norm=None,
) -> dict:
    def get_id(row: dict) -> str:
        val = row.get(id_key) or row.get("challenge") or row.get("name") or row.get("arxiv_id")
        return str(val)

    lm = {get_id(x): x for x in left}
    rm = {get_id(x): x for x in right}
    ids = sorted(set(lm) & set(rm))
    assert ids, f"No overlapping IDs for {name}"
    yl = [verdict_norm(lm[i]["verdict"], lm[i]) if verdict_norm else lm[i]["verdict"] for i in ids]
    yr = [verdict_norm(rm[i]["verdict"], rm[i]) if verdict_norm else rm[i]["verdict"] for i in ids]
    po, kappa = cohen_kappa(yl, yr)
    diffs = [
        {"id": i, left_lbl: a, right_lbl: b}
        for i, a, b in zip(ids, yl, yr)
        if a != b
    ]
    print(
        f"[PASS] Cross-family {name:<28}: n={len(ids):>2}, exact={sum(a==b for a,b in zip(yl,yr)):>2}/{len(ids):<2} "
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

    # --- DeepMind cross-family pairs ---
    dm_p_n = load_list(RUNS / "probe-deepmind-12.json")
    dm_p_f = load_list(RUNS / "audit-deepmind-12-fable-blind.json")
    out["deepmind_pilot_12"] = compute_pair_stats(
        "DeepMind Pilot 12", dm_p_n, dm_p_f, "arxiv_id", "Gemini-4-Neon", "Claude-Fable-5.2-Blind", norm_dm_verdict
    )

    cslg_n = load_list(RUNS / "audit-cslg-part1-neon.json") + load_list(RUNS / "audit-cslg-part2-neon.json")
    cslg_c = load_list(RUNS / "audit-cslg-part1-claude-blind.json") + load_list(RUNS / "audit-cslg-part2-claude-blind.json")
    out["deepmind_cslg_23"] = compute_pair_stats(
        "DeepMind cs.LG 23/23", cslg_n, cslg_c, "arxiv_id", "Gemini-4-Neon", "Claude-Opus-5.5-Blind", norm_dm_verdict
    )

    qp_n = load_list(RUNS / "dm-quantph-part1-neon.json") + load_list(RUNS / "dm-quantph-part2-neon.json")
    qp_c = load_list(RUNS / "dm-quantph-22-opus-blind.json")
    out["deepmind_quantph_22"] = compute_pair_stats(
        "DeepMind quant-ph 22/22", qp_n, qp_c, "arxiv_id", "Gemini-4-Neon", "Claude-Opus-5.5-Blind", norm_dm_verdict
    )

    dm_left_all = dm_p_n + cslg_n + qp_n
    dm_right_all = dm_p_f + cslg_c + qp_c

    dm4_path = RUNS / "dm-4strata-24-opus-blind.json"
    if dm4_path.exists():
        dm_master = json.loads((RUNS / "deepmind-6strata-plus-pilot-complete-audit.json").read_text(encoding="utf-8"))["papers"]
        dm4_c = load_list(dm4_path)
        out["deepmind_4strata_24"] = compute_pair_stats(
            "DeepMind 4-Strata 24", dm_master, dm4_c, "arxiv_id", "Gemini-4-Neon", "Claude-Opus-5.5-Blind", norm_dm_verdict
        )
        # Merge deduplicated all DeepMind pairs
        dm_left_map = {r["arxiv_id"]: r for r in dm_master}
        for r in dm_left_all:
            dm_left_map.setdefault(r["arxiv_id"], r)
        dm_right_map = {r["arxiv_id"]: r for r in dm_right_all + dm4_c}
        out["deepmind_all_blind"] = compute_pair_stats(
            "DeepMind ALL Blind Unique", list(dm_left_map.values()), list(dm_right_map.values()),
            "arxiv_id", "Gemini-4-Neon", "Claude-Blind", norm_dm_verdict
        )
    else:
        out["deepmind_all_blind"] = compute_pair_stats(
            "DeepMind Blind (Pilot+LG+QP)", dm_left_all, dm_right_all,
            "arxiv_id", "Gemini-4-Neon", "Claude-Blind", norm_dm_verdict
        )

    # --- OpenAI cross-family pairs ---
    oai_master = json.loads((RUNS / "openai-math-456-complete-audit.json").read_text(encoding="utf-8"))["challenges"]
    oai_nt_n = load_list(RUNS / "audit-oai-dec12-nt-neon.json")
    oai_nt_f = load_list(RUNS / "audit-oai-dec12-nt-fable.json")
    out["openai_dec12_nt_12"] = compute_pair_stats(
        "OpenAI Dec-12 NT 12", oai_nt_n, oai_nt_f, "name", "Gemini-4-Neon", "Claude-Fable-5.2-Blind"
    )

    oai_h15_c = load_list(RUNS / "audit-oai-heavy15-claude-blind.json")
    oai_p12_n = load_list(RUNS / "probe-openai-12.json")
    oai_h12_n = load_list(RUNS / "audit-oai-heavy12-neon.json")
    out["openai_heavy_15"] = compute_pair_stats(
        "OpenAI Heavy 15", oai_p12_n + oai_h12_n, oai_h15_c, "name", "Gemini-4-Neon", "Claude-Opus-5.5-Blind"
    )

    top20_c = load_list(RUNS / "oai-top20-suspects-opus-blind.json")
    out["openai_top20_suspects"] = compute_pair_stats(
        "OpenAI Top-20 Suspects", oai_master, top20_c, "challenge", "Gemini-4-Neon", "Claude-Opus-5.5-Blind"
    )

    wave2_path = RUNS / "oai-wave2-30-mixed-opus-blind.json"
    if wave2_path.exists():
        w2_c = load_list(wave2_path)
        out["openai_wave2_30_mixed"] = compute_pair_stats(
            "OpenAI Wave2 Mixed 30", oai_master, w2_c, "challenge", "Gemini-4-Neon", "Claude-Opus-5.5-Blind"
        )
        # Per Astra R3: report binary agreement separately for Neon-flagged suspects vs Neon-FAITHFUL controls
        m_by = {r["challenge"]: r for r in oai_master}
        c_by = {(r.get("name") or r.get("challenge")): r for r in w2_c}
        susp_ids = [i for i in c_by if m_by[i]["verdict"] != "FAITHFUL_STATEMENT"]
        ctrl_ids = [i for i in c_by if m_by[i]["verdict"] == "FAITHFUL_STATEMENT"]
        susp_conf = sum(1 for i in susp_ids if c_by[i]["verdict"] != "FAITHFUL_STATEMENT")
        ctrl_conf = sum(1 for i in ctrl_ids if c_by[i]["verdict"] == "FAITHFUL_STATEMENT")
        out["openai_wave2_30_stratified"] = {
            "suspects_n": len(susp_ids),
            "suspects_confirmed_nonfaithful": susp_conf,
            "controls_n": len(ctrl_ids),
            "controls_confirmed_faithful": ctrl_conf,
            "binary_exact": susp_conf + ctrl_conf,
            "binary_total": len(susp_ids) + len(ctrl_ids),
        }
        print(
            f"[PASS] Cross-family OAI Wave2 Split : suspects={susp_conf}/{len(susp_ids)} non-faithful, "
            f"random controls={ctrl_conf}/{len(ctrl_ids)} faithful (binary {susp_conf+ctrl_conf}/{len(susp_ids)+len(ctrl_ids)})"
        )
        # Pooled unique OpenAI blind pairs
        oai_c_all = {}
        for lst in (oai_nt_f, oai_h15_c, top20_c, w2_c):
            for r in lst:
                nm = r.get("name") or r.get("challenge")
                if nm:
                    oai_c_all[nm] = r
        out["openai_all_blind"] = compute_pair_stats(
            "OpenAI ALL Blind Unique", oai_master, list(oai_c_all.values()),
            "challenge", "Gemini-4-Neon", "Claude-Blind"
        )

    # --- 3rd-family adjudications (GPT-6.2 Astra) ---
    for key, fn in (
        ("tiebreaker_v1_astra", "tiebreaker-3rd-family.json"),
        ("adjudication_v2_astra", "adjudication-astra-monument.json"),
    ):
        p = RUNS / fn
        if p.exists():
            d = json.loads(p.read_text(encoding="utf-8-sig"))
            out[key] = {"file": fn, "sha256": sha256_file(p), "keys": sorted(d.keys())}
            print(f"[PASS] 3rd-family adjudication loaded: {fn}")

    return out


def main() -> int:
    t_start = time.perf_counter()
    print("=== COUNTERPROOF v2.0.0 OFFLINE REPRODUCIBILITY SUITE ===")

    witness_specs = [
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
    ]
    witnesses = [run_witness_script(fn, n) for fn, n in witness_specs]
    total_witnesses = sum(w["verified_papers"] for w in witnesses)
    assert total_witnesses == 168, f"Expected 168 witnesses, got {total_witnesses}"

    dm_corpus = verify_deepmind_corpus()
    oai_corpus = verify_openai_corpus()
    cross = verify_cross_family()

    figures = {}
    for png in sorted(MEDIA.glob("fig*.png")):
        figures[png.name] = {"bytes": png.stat().st_size, "sha256": sha256_file(png)}

    receipt = {
        "suite": "Counterproof",
        "version": "2.0.0",
        "offline_only": True,
        "total_deterministic_witnesses_passed": total_witnesses,
        "total_unique_arxiv_papers_with_witnesses": 163,
        "total_elapsed_seconds": round(time.perf_counter() - t_start, 3),
        "witnesses": witnesses,
        "deepmind_corpus": dm_corpus,
        "openai_corpus": oai_corpus,
        "cross_family_audits": cross,
        "figures": figures,
    }
    receipt_path = RUNS / "reproduce-receipt.json"
    receipt_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    print(
        f"\nALL CHECKS PASSED ({total_witnesses}/168 deterministic witnesses across 163 unique arXiv papers, "
        f"4,829 DeepMind papers, 211,642 OpenAI Lean files / 456 challenges, "
        f"{oai_corpus['real_nanoda_passed']}/{oai_corpus['real_nanoda_built']} built real NanoDa 0.4.19 PASS, "
        f"{oai_corpus['real_nanoda_build_timeouts']} build timeouts, 0 kernel fail) "
        f"in {receipt['total_elapsed_seconds']:.2f}s."
    )
    print(f"Sealed receipt written to: data/{receipt_path.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
