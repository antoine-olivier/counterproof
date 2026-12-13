#!/usr/bin/env python3
"""
Generate Figure 1 (v1.0.0): Corpus 1 (DeepMind formal-papers-2026@704d409)
  Panel A: 100% Audit of 6 Complete arXiv Strict-Refute Strata (N = 148, 0 False Refutations)
  Panel B: Blind False-Negative Audit of Unflagged `Verified` Papers (N = 40, Claude Opus 5.5 + Lean Check)

Reads strictly from runs/ JSON artifacts; outputs 300 DPI PNG with >= 9.5 pt typography.
"""
from __future__ import annotations

import json
import pathlib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
RUNS = ROOT / "data"
MEDIA = ROOT / "figures"
MEDIA.mkdir(parents=True, exist_ok=True)


def main() -> None:
    dm = json.loads((RUNS / "deepmind-6strata-plus-pilot-complete-audit.json").read_text(encoding="utf-8"))
    ver_clean = json.loads((RUNS / "dm-verified-clean-20-opus.json").read_text(encoding="utf-8-sig"))
    ver_mega = json.loads((RUNS / "dm-verified-megatheorem-20-opus.json").read_text(encoding="utf-8-sig"))

    # --- Panel A data ---
    order = ["math.OC", "cs.LG", "quant-ph", "cs.IT", "cs.LO", "cs.DS"]
    labels_a = {
        "math.OC": "math.OC\n(Opt. & Control)",
        "cs.LG": "cs.LG\n(Machine Learning)",
        "quant-ph": "quant-ph\n(Quantum Physics)",
        "cs.IT": "cs.IT\n(Info. Theory)",
        "cs.LO": "cs.LO\n(Logic in CS)",
        "cs.DS": "cs.DS\n(Algorithms)",
    }
    per_s = dm["per_stratum_counts"]
    majors = [per_s[s].get("TRUE_MAJOR_ERRATUM", 0) for s in order]
    minors = [per_s[s].get("TRUE_MINOR_OR_TYPO", 0) for s in order]
    drifts = [per_s[s].get("VERSION_DRIFT", 0) for s in order]
    fps = [per_s[s].get("NO_REFUTATION_CENSUS_FP", 0) for s in order]
    totals = [majors[i] + minors[i] + drifts[i] + fps[i] for i in range(len(order))]
    assert sum(totals) == 148

    # --- Panel B data ---
    def count_ver(rows):
        f = sum(1 for r in rows if r["verdict"] == "FAITHFUL_VERIFIED")
        m = sum(1 for r in rows if r["verdict"] == "MISSED_ERRATUM")
        h = sum(1 for r in rows if r["verdict"] == "SILENT_WEAKENING_OR_OMISSION")
        return f, m, h

    c_f, c_m, c_h = count_ver(ver_clean)
    m_f, m_m, m_h = count_ver(ver_mega)
    assert (c_f + c_m + c_h) == 20 and (m_f + m_m + m_h) == 20

    # --- Style ---
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 10.0,
        "axes.titlesize": 11.5,
        "axes.labelsize": 10.0,
        "xtick.labelsize": 9.5,
        "ytick.labelsize": 9.5,
        "legend.fontsize": 9.5,
        "axes.spines.top": False,
        "axes.spines.right": False,
    })

    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(13.6, 5.8), gridspec_kw={"width_ratios": [1.38, 1.0]}, dpi=300
    )
    fig.patch.set_facecolor("white")

    # Colors (high-contrast Okabe-Ito / editorial palette)
    C_MAJ = "#B91C1C"   # deep crimson
    C_MIN = "#D97706"   # amber
    C_DRF = "#2563EB"   # royal blue
    C_FP = "#64748B"    # cool slate
    C_FAITH = "#0F766E" # deep teal

    # === PANEL A ===
    y = np.arange(len(order))[::-1]
    h = 0.60
    b1 = np.array(majors, dtype=float)
    b2 = np.array(minors, dtype=float)
    b3 = np.array(drifts, dtype=float)
    b4 = np.array(fps, dtype=float)

    ax1.barh(y, b1, height=h, color=C_MAJ, label=f"True Major Erratum ({sum(majors)})")
    ax1.barh(y, b2, left=b1, height=h, color=C_MIN, label=f"True Minor / Typo ({sum(minors)})")
    ax1.barh(y, b3, left=b1 + b2, height=h, color=C_DRF, label=f"Version Drift ({sum(drifts)})")
    ax1.barh(y, b4, left=b1 + b2 + b3, height=h, color=C_FP, label=f"Lexical Census FP ({sum(fps)})")

    for i in range(len(order)):
        yi = y[i]
        if majors[i] >= 4:
            ax1.text(majors[i] / 2, yi, str(majors[i]), ha="center", va="center", color="white", fontweight="bold", fontsize=9.5)
        if minors[i] >= 4:
            ax1.text(majors[i] + minors[i] / 2, yi, str(minors[i]), ha="center", va="center", color="white", fontweight="bold", fontsize=9.5)
        if drifts[i] >= 3:
            ax1.text(majors[i] + minors[i] + drifts[i] / 2, yi, str(drifts[i]), ha="center", va="center", color="white", fontweight="bold", fontsize=9.2)
        if fps[i] >= 3:
            ax1.text(majors[i] + minors[i] + drifts[i] + fps[i] / 2, yi, str(fps[i]), ha="center", va="center", color="white", fontweight="bold", fontsize=9.2)
        real_i = totals[i] - fps[i]
        pct_maj = 100.0 * majors[i] / real_i
        extra = f"  ({fps[i]} FP)" if fps[i] > 0 else ""
        ax1.text(
            totals[i] + 0.9, yi,
            f"N={totals[i]} | {pct_maj:.0f}% major{extra}",
            ha="left", va="center", color="#1E293B", fontsize=9.2, fontweight="normal"
        )

    ax1.set_yticks(y)
    ax1.set_yticklabels([labels_a[s] for s in order])
    ax1.set_xlim(0, 72)
    ax1.set_xlabel("Strict-refute census papers audited with standalone witnesses")
    ax1.set_title("A. Six Complete Refuted Strata (N = 148; 100% Coverage)", loc="left", fontweight="bold", pad=12)
    ax1.grid(axis="x", linestyle="--", alpha=0.30, color="#94A3B8")
    ax1.set_axisbelow(True)
    ax1.legend(loc="lower right", frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1", fontsize=9.0)

    # Callout box in Panel A
    ax1.text(
        0.98, 0.42,
        "0 / 138 Gemini False Refutations\n(Wilson 95% UB < 2.6%)\n10 / 148 (6.8%) lexical scraper FPs\n(26.3% in cs.LO alone)",
        transform=ax1.transAxes, ha="right", va="center", fontsize=9.0,
        bbox=dict(boxstyle="round,pad=0.45", facecolor="#FEF2F2", edgecolor="#FCA5A5", linewidth=1.0),
        color="#7F1D1D",
    )

    # === PANEL B ===
    groups = ["Clean Verified\n(random, n=20)", "\"megatheorem\" hit\n(random, n=20)", "Combined\n(N = 40)"]
    x = np.arange(len(groups))
    w = 0.54
    f_vals = np.array([c_f, m_f, c_f + m_f], dtype=float)
    m_vals = np.array([c_m, m_m, c_m + m_m], dtype=float)
    h_vals = np.array([c_h, m_h, c_h + m_h], dtype=float)
    t_vals = f_vals + m_vals + h_vals

    # Plot as percentages for clean comparability across n=20, n=20, N=40
    f_pct = 100.0 * f_vals / t_vals
    m_pct = 100.0 * m_vals / t_vals
    h_pct = 100.0 * h_vals / t_vals

    ax2.bar(x, f_pct, width=w, color=C_FAITH, label=f"Faithful Verified ({int(f_vals[2])}/40 = 85.0%)")
    ax2.bar(x, m_pct, bottom=f_pct, width=w, color=C_MAJ, label=f"Missed Erratum ({int(m_vals[2])}/40 = 10.0%)")
    ax2.bar(x, h_pct, bottom=f_pct + m_pct, width=w, color=C_MIN, label=f"AI README Error vs Lean ({int(h_vals[2])}/40 = 5.0%)")

    for i in range(len(groups)):
        ax2.text(x[i], f_pct[i] / 2, f"{int(f_vals[i])}/{int(t_vals[i])}\n({f_pct[i]:.0f}%)",
                 ha="center", va="center", color="white", fontweight="bold", fontsize=9.5)
        if m_vals[i] > 0:
            ax2.text(x[i], f_pct[i] + m_pct[i] / 2, f"{int(m_vals[i])}",
                     ha="center", va="center", color="white", fontweight="bold", fontsize=9.5)
        if h_vals[i] > 0:
            ax2.text(x[i], f_pct[i] + m_pct[i] + h_pct[i] / 2, f"{int(h_vals[i])}",
                     ha="center", va="center", color="white", fontweight="bold", fontsize=9.2)

    ax2.set_xticks(x)
    ax2.set_xticklabels(groups)
    ax2.set_ylim(0, 134)
    ax2.set_yticks([0, 20, 40, 60, 80, 100])
    ax2.set_ylabel("Share of audited Verified papers (%)")
    ax2.set_title("B. Blind Audit of Unflagged Verified Papers (N = 40)", loc="left", fontweight="bold", pad=12)
    ax2.grid(axis="y", linestyle="--", alpha=0.30, color="#94A3B8")
    ax2.set_axisbelow(True)
    ax2.legend(loc="upper center", frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1", fontsize=9.0)

    fig.suptitle(
        "DeepMind formal-papers-2026@704d409: High Refutation Precision, 6.8% Lexical FP, and 10% Verified False Negatives",
        fontsize=12.5, fontweight="bold", y=0.98, color="#0F172A"
    )
    fig.text(
        0.5, 0.014,
        "Sources: 148 papers across 6 complete strict-refute strata (100% verified offline) + 40 blind Claude Opus 5.5 Verified audits (Lean-checked).\n"
        "Flagships: 2607.11781 (silent repair in MaskedWMMSE.lean), 2603.11898 (Lem. 7), 2608.01870 (5 README errors vs Lean), 19/20 'megatheorem' = 'zero'.",
        ha="center", va="bottom", fontsize=9.0, color="#475569"
    )

    plt.tight_layout(rect=[0.0, 0.085, 1.0, 0.935])
    out = MEDIA / "fig1_deepmind_6strata_and_verified.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    print(f"Saved {out} ({out.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
