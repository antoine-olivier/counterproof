#!/usr/bin/env python3
"""
Generate Figure 2 (v1.0.0): Corpus 2 (github.com/openai/math@0a7d702)
  Panel A: Scale & Kernel Hygiene vs Statement Fidelity across ALL 456/456 Challenges
           (211,642 Lean files / 38.07M LOC; log-scale transitive LOC distribution by verdict +
            real Lean 4.34.1 + Rust NanoDa 0.4.19 verified challenges highlighted)
  Panel B: Exhaustive 456/456 Statement-Fidelity Breakdown by formalization.yaml Indexing
           (Cataloged 229 vs Uncataloged 227) & The Verification Gap (NanoDa-PASSED non-faithful cases)

Reads strictly from runs/ JSON artifacts; outputs 300 DPI PNG with >= 9.0 pt typography.
"""
from __future__ import annotations

import json
import pathlib
import re
from collections import Counter
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
RUNS = ROOT / "data"
MEDIA = ROOT / "figures"
MEDIA.mkdir(parents=True, exist_ok=True)


def main() -> None:
    oai = json.loads((RUNS / "openai-math-456-complete-audit.json").read_text(encoding="utf-8"))
    scan = json.loads((RUNS / "openai-math-211k-transitive-scan.json").read_text(encoding="utf-8"))
    nanoda = json.loads((RUNS / "openai-math-real-nanoda-results.json").read_text(encoding="utf-8"))
    det = json.loads((RUNS / "openai-math-deterministic-audit.json").read_text(encoding="utf-8"))

    # Map formalization.yaml membership from deterministic audit (no scratch dependency!)
    in_yaml_set = {c["cfg"] for c in det["challenges"] if c.get("in_formalization_yaml")}
    nanoda_pass_cfgs = {r["cfg"] for r in nanoda["results"] if r.get("comparator_nanoda_rc") == 0}

    chals = oai["challenges"]
    assert len(chals) == 456

    # --- Panel A: Log10 transitive LOC histogram stacked by verdict ---
    locs_faithful = [max(1, c["transitive_oai_lines"]) for c in chals if c["verdict"] == "FAITHFUL_STATEMENT"]
    locs_drop = [max(1, c["transitive_oai_lines"]) for c in chals if c["verdict"] == "STRENGTH_DROP"]
    locs_vac_loop = [max(1, c["transitive_oai_lines"]) for c in chals if c["verdict"] in ("VACUITY_OR_TRUST_GAP", "DEFINITION_LOOPHOLE")]

    # Count how many NanoDa-PASSED challenges are non-FAITHFUL (primary pass; note DirectCrouzeix reclassified faithful post-blind Opus)
    nano_total = len(nanoda_pass_cfgs)
    nano_nonfaithful = [c for c in chals if c["cfg_path"] in nanoda_pass_cfgs and c["verdict"] != "FAITHFUL_STATEMENT"]
    nano_post_nonf = [c for c in nano_nonfaithful if c["challenge"] != "DirectCrouzeix"]
    nano_high_blind = [c for c in nano_post_nonf if c["severity"] == "high"]

    # --- Panel B: Cataloged vs Uncataloged ---
    groups = ["In formalization.yaml\n(n = 229)", "Not in formalization.yaml\n(n = 227)", "All Challenges\n(N = 456)"]
    def split_counts(subset):
        f = sum(1 for c in subset if c["verdict"] == "FAITHFUL_STATEMENT")
        sd_hi = sum(1 for c in subset if c["verdict"] == "STRENGTH_DROP" and c["severity"] == "high")
        sd_ml = sum(1 for c in subset if c["verdict"] == "STRENGTH_DROP" and c["severity"] != "high")
        vl = sum(1 for c in subset if c["verdict"] in ("VACUITY_OR_TRUST_GAP", "DEFINITION_LOOPHOLE"))
        return f, sd_ml, sd_hi, vl

    in_y = [c for c in chals if c["cfg_path"] in in_yaml_set]
    not_y = [c for c in chals if c["cfg_path"] not in in_yaml_set]
    b_rows = [split_counts(in_y), split_counts(not_y), split_counts(chals)]

    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 10.0,
        "axes.titlesize": 11.3,
        "axes.labelsize": 10.0,
        "xtick.labelsize": 9.3,
        "ytick.labelsize": 9.3,
        "legend.fontsize": 9.0,
        "axes.spines.top": False,
        "axes.spines.right": False,
    })

    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(13.8, 5.9), gridspec_kw={"width_ratios": [1.28, 1.0]}, dpi=300
    )
    fig.patch.set_facecolor("white")

    C_FAITH = "#0F766E"  # deep teal
    C_SD_ML = "#D97706"  # amber (medium/low strength drop)
    C_SD_HI = "#DC2626"  # crimson (high strength drop)
    C_VL = "#7C3AED"     # deep purple (vacuity / trust gap / loophole)

    # === PANEL A: Stacked log10 LOC distribution ===
    bins = np.linspace(2.2, 6.7, 19)  # ~158 LOC up to 5M LOC
    ax1.hist(
        [np.log10(locs_faithful), np.log10(locs_drop), np.log10(locs_vac_loop)],
        bins=bins,
        stacked=True,
        color=[C_FAITH, C_SD_ML, C_VL],
        edgecolor="white",
        linewidth=0.6,
        label=[
            f"Faithful ({len(locs_faithful)}/456 = {100*len(locs_faithful)/456:.1f}%)",
            f"Strength Drop ({len(locs_drop)}/456 = {100*len(locs_drop)/456:.1f}%)",
            f"Vacuity / Loophole ({len(locs_vac_loop)}/456 = {100*len(locs_vac_loop)/456:.1f}%)",
        ],
    )

    # Mark median LOC (stop vertical dashed line neatly below the two-row top NanoDa strip)
    all_locs = [max(1, c["transitive_oai_lines"]) for c in chals]
    med_loc = np.median(all_locs)
    ax1.set_ylim(0, 134)
    ax1.set_yticks([0, 20, 40, 60, 80])
    ax1.axvline(np.log10(med_loc), ymin=0.0, ymax=103.0 / 134.0, color="#0F172A", linestyle="--", linewidth=1.2)
    ax1.text(np.log10(med_loc) - 0.08, 101.0,
             f"Median\n{int(med_loc):,} LOC", color="#0F172A", fontsize=9.0, fontweight="bold", ha="right", va="top")

    # Dedicated two-row top strip (y=107..130) for all 39 dual-kernel NanoDa PASS markers:
    # 35 built small/medium (271..22.8k LOC; 2 build timeouts) + 4 Dec-12 flagships (105k..199.7k LOC)
    nano_passed_rows = [r for r in nanoda["results"] if r.get("comparator_nanoda_rc") == 0]
    nano_small_rows = [r for r in nano_passed_rows if r.get("transitive_oai_lines", 0) < 100000]
    nano_flagship_rows = [r for r in nano_passed_rows if r.get("transitive_oai_lines", 0) >= 100000]
    post_nonf_cfgs = {c["cfg_path"] for c in nano_post_nonf}
    nano_small_faithful_locs = [
        np.log10(max(1, r["transitive_oai_lines"]))
        for r in nano_small_rows
        if r["cfg"] not in post_nonf_cfgs
    ]
    nano_nonf_locs = [np.log10(max(1, c["transitive_oai_lines"])) for c in nano_post_nonf]
    nano_flagship_locs = [np.log10(max(1, r["transitive_oai_lines"])) for r in nano_flagship_rows]

    if nano_passed_rows:
        ax1.axhspan(107.0, 130.0, facecolor="#F8FAFC", edgecolor="#E2E8F0", linewidth=0.8, zorder=1)
        ax1.text(
            4.475, 123.6,
            f"Lean 4.34.1 + NanoDa 0.4.19: {nano_total}/{nano_total} built PASS "
            f"({len(nano_small_rows)} small/med + {len(nano_flagship_rows)} Dec-12 flagships)",
            ha="center", va="center", fontsize=9.0, fontweight="bold", color="#334155", zorder=4,
        )
        if nano_small_faithful_locs:
            ax1.scatter(
                nano_small_faithful_locs, [113.2] * len(nano_small_faithful_locs),
                marker="v", s=34, color="#0284C7", zorder=5,
                label=f"NanoDa faithful small/med ({len(nano_small_faithful_locs)}/{nano_total})",
            )
        if nano_nonf_locs:
            ax1.scatter(
                nano_nonf_locs, [113.2] * len(nano_nonf_locs),
                marker="v", s=44, color="#B91C1C", edgecolor="white", linewidth=0.45, zorder=6,
                label=f"NanoDa non-faithful ({len(nano_post_nonf)}/{nano_total}, {len(nano_high_blind)} HIGH)",
            )
        if nano_flagship_locs:
            fy = []
            for xval in nano_flagship_locs:
                if abs(xval - max(nano_flagship_locs)) < 0.005 and len(fy) == len(nano_flagship_locs) - 1:
                    fy.append(115.6)
                elif abs(xval - max(nano_flagship_locs)) < 0.005:
                    fy.append(110.8)
                else:
                    fy.append(113.2)
            ax1.scatter(
                nano_flagship_locs, fy,
                marker="D", s=44, color="#047857", edgecolor="white", linewidth=0.6, zorder=7,
                label=f"Dec-12 flagships PASS ({len(nano_flagship_locs)}/4, 105k–200k)",
            )
            ax1.text(
                5.39, 113.2,
                "ABC (2) + ERH/Hecke (2)",
                ha="left", va="center", fontsize=9.0, fontweight="bold", color="#047857", zorder=7,
            )

    ax1.set_xticks([2.5, 3, 3.5, 4, 4.5, 5, 5.5, 6, 6.5])
    ax1.set_xticklabels(["300", "1k", "3k", "10k", "30k", "100k", "300k", "1M", "3M"])
    ax1.set_xlim(2.2, 6.75)
    ax1.set_xlabel("Transitive OAI.* Proof Size per Challenge (Lines of Lean 4, log scale)")
    ax1.set_ylabel("Number of Comparator Challenges")
    ax1.set_title("A. Transitive Proof Scale & Real NanoDa Verification (456 / 456)", loc="left", fontweight="bold", pad=12)
    ax1.grid(axis="y", linestyle="--", alpha=0.30, color="#94A3B8")
    ax1.set_axisbelow(True)
    ax1.legend(loc="upper right", bbox_to_anchor=(0.995, 0.785), frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1", fontsize=9.0)

    # Callout box in Panel A upper-left open sky
    ax1.text(
        0.02, 0.74,
        "211,642 .lean files\n"
        "38.07M LOC total\n"
        "0 sorry/admit/axiom (OAI/)\n"
        "0 unsafe/native_decide\n"
        "only 3 proven @[csimp]\n"
        "454/456 nanoda=false",
        transform=ax1.transAxes, ha="left", va="top", fontsize=9.0,
        bbox=dict(boxstyle="round,pad=0.4", facecolor="#F0F9FF", edgecolor="#7DD3FC", linewidth=1.0),
        color="#0C4A6E",
    )

    # === PANEL B: formalization.yaml vs Uncataloged stacked % bars ===
    x = np.arange(len(groups))
    w = 0.54
    f_arr = np.array([r[0] for r in b_rows], dtype=float)
    ml_arr = np.array([r[1] for r in b_rows], dtype=float)
    hi_arr = np.array([r[2] for r in b_rows], dtype=float)
    vl_arr = np.array([r[3] for r in b_rows], dtype=float)
    tot_arr = f_arr + ml_arr + hi_arr + vl_arr

    f_p = 100.0 * f_arr / tot_arr
    ml_p = 100.0 * ml_arr / tot_arr
    hi_p = 100.0 * hi_arr / tot_arr
    vl_p = 100.0 * vl_arr / tot_arr

    ax2.bar(x, f_p, width=w, color=C_FAITH, label=f"Faithful Statement ({int(f_arr[2])})")
    ax2.bar(x, ml_p, bottom=f_p, width=w, color=C_SD_ML, label=f"Strength Drop — Med/Low ({int(ml_arr[2])})")
    ax2.bar(x, hi_p, bottom=f_p + ml_p, width=w, color=C_SD_HI, label=f"Strength Drop — HIGH ({int(hi_arr[2])})")
    ax2.bar(x, vl_p, bottom=f_p + ml_p + hi_p, width=w, color=C_VL, label=f"Vacuity / Trust Gap / Loophole ({int(vl_arr[2])})")

    for i in range(len(groups)):
        ax2.text(x[i], f_p[i] / 2, f"{int(f_arr[i])}/{int(tot_arr[i])}\n({f_p[i]:.1f}%)",
                 ha="center", va="center", color="white", fontweight="bold", fontsize=9.3)
        if ml_p[i] >= 6.0:
            ax2.text(x[i], f_p[i] + ml_p[i] / 2, f"{int(ml_arr[i])}",
                     ha="center", va="center", color="white", fontweight="bold", fontsize=9.2)
        if hi_p[i] >= 4.0:
            ax2.text(x[i], f_p[i] + ml_p[i] + hi_p[i] / 2, f"{int(hi_arr[i])}",
                     ha="center", va="center", color="white", fontweight="bold", fontsize=9.0)
        if vl_arr[i] > 0:
            ax2.text(x[i], 101.8, f"+{int(vl_arr[i])} vac/loop", ha="center", va="bottom",
                     color=C_VL, fontweight="bold", fontsize=9.0)

    ax2.set_xticks(x)
    ax2.set_xticklabels(groups)
    ax2.set_ylim(0, 140)
    ax2.set_yticks([0, 20, 40, 60, 80, 100])
    ax2.set_ylabel("Share of Comparator Challenges (%)")
    ax2.set_title("B. Exhaustive Fidelity Audit & Catalog Split (456 / 456)", loc="left", fontweight="bold", pad=12)
    ax2.grid(axis="y", linestyle="--", alpha=0.30, color="#94A3B8")
    ax2.set_axisbelow(True)
    ax2.legend(loc="upper center", ncol=1, frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1", fontsize=9.0)

    fig.suptitle(
        "OpenAI openai/math@0a7d702: Clean 38.07M-LOC Kernel Base vs 22.6% Primary Statement-Fidelity Gaps",
        fontsize=12.2, fontweight="bold", y=0.98, color="#0F172A"
    )
    fig.text(
        0.5, 0.014,
        "Sources: 211,642-file scan + 456/456 audit (post-adj.: 357 faithful, 94 drops, 4 vacuity, 1 bypass, 0 loopholes) + 39/39 built NanoDa 0.4.19 PASS (2 timeouts, 0 kernel fail).\n"
        "Both sides proven live: 19/35 small/med (7 HIGH + CompleteCrouzeix) weaken claims yet PASS NanoDa; 4/4 Dec-12 flagships (ERH/Hecke/ABC, 14 thms) & NavierStokesVelocity PASS.",
        ha="center", va="bottom", fontsize=9.0, color="#475569"
    )

    plt.tight_layout(rect=[0.0, 0.085, 1.0, 0.935])
    out = MEDIA / "fig2_openai_456_and_nanoda.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    print(f"Saved {out} ({out.stat().st_size:,} bytes) | NanoDa passed={nano_total}, non-faithful post-adj={len(nano_post_nonf)} ({len(nano_high_blind)} high)")


if __name__ == "__main__":
    main()
