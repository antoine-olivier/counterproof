#!/usr/bin/env python3
"""
Counterproof v1.0.0 — Figure 4: Multi-Ecosystem Audit, Dual-Kernel Negative Control (C2-04),
and Kernel-Calibrated Blind Auditor Sensitivity (C2-05).

All font sizes >= 9.0 pt; 300 DPI; zero network access.
"""
from __future__ import annotations

import pathlib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np

OUT = pathlib.Path(__file__).resolve().parent.parent / "figures" / "fig4_multi_ecosystem.png"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9.5,
    "axes.titlesize": 11.0,
    "axes.labelsize": 9.5,
    "xtick.labelsize": 9.0,
    "ytick.labelsize": 9.0,
    "legend.fontsize": 9.0,
    "figure.facecolor": "#ffffff",
    "axes.facecolor": "#fbfcfe",
    "axes.edgecolor": "#cbd5e1",
})

fig = plt.figure(figsize=(13.5, 6.8), dpi=300)
gs = fig.add_gridspec(2, 2, width_ratios=[1.22, 1.0], height_ratios=[1.0, 1.0], wspace=0.28, hspace=0.44)

# ---------------------------------------------------------------------------
# Panel A (left column spanning both rows): 7 Public 2026 Ecosystems Scorecard
# ---------------------------------------------------------------------------
ax_a = fig.add_subplot(gs[:, 0])
ax_a.set_xlim(0, 10)
ax_a.set_ylim(0, 7.6)
ax_a.axis("off")
ax_a.set_title("A. Multi-Ecosystem Audit Across 8 Public 2026 Formal Repositories (7 Units)", loc="left", fontweight="bold", pad=10, color="#0f172a")

rows = [
    ("google-deepmind/formal-papers-2026", "4,829 papers · 168 offline witnesses", "71 major · 62 minor · 0 false refutes · 4/40 missed", "#1d4ed8"),
    ("openai/math (0a7d702)", "38.07M LOC · 456/456 audited", "39/41 NanoDa PASS · 99/456 non-faithful · 5 CP004", "#0f766e"),
    ("sunblaze-ucb/verina (66b3ce5)", "189 Lean 4 code-verif specs", "5 postcond + 1 precond bugs (7/7 Lean kernel)", "#b91c1c"),
    ("trishullab/PutnamBench (5fb50bb)", "672 Lean 4 math problems", "4 newly filed bugs certified (4/4 Lean kernel)", "#c2410c"),
    ("AxiomMath/IMO2026 (c5a6a08)", "6 problems · Lean v4.31.0", "4+1 faithful · Q3 disclosed shortcut · cached API", "#7c3aed"),
    ("sunblaze-ucb/vero (0a7325d)", "43 repos · 2,956 specs", "84 axioms · 21 opaques · 215 _impl-free", "#475569"),
    ("formal-conjectures + erdosproblems", "8,353 git commits (C1-05)", "21 status reversions · 90 cross-ref edits", "#0369a1"),
]

y_positions = np.linspace(6.85, 0.55, len(rows))
for y, (repo, scope, finding, col) in zip(y_positions, rows):
    # Card background
    rect = patches.FancyBboxPatch(
        (0.08, y - 0.38), 9.84, 0.78,
        boxstyle="round,pad=0.04,rounding_size=0.10",
        facecolor="#f8fafc", edgecolor="#cbd5e1", linewidth=0.9
    )
    ax_a.add_patch(rect)
    # Left color accent bar
    bar = patches.FancyBboxPatch(
        (0.08, y - 0.38), 0.16, 0.78,
        boxstyle="round,pad=0.01,rounding_size=0.06",
        facecolor=col, edgecolor="none"
    )
    ax_a.add_patch(bar)
    ax_a.text(0.42, y + 0.14, repo, fontsize=9.5, fontweight="bold", color="#0f172a", va="center")
    ax_a.text(9.72, y + 0.14, scope, fontsize=9.0, color="#475569", va="center", ha="right")
    ax_a.text(0.42, y - 0.16, finding, fontsize=9.0, color=col, fontweight="bold", va="center")

# ---------------------------------------------------------------------------
# Panel B (top right): C2-04 NanoDa 0.4.19 Negative Control (70/70, 0 parse err)
# ---------------------------------------------------------------------------
ax_b = fig.add_subplot(gs[0, 1])
cats = [
    "Ill-typed proof swap\n(n = 30)",
    "Smuggled axiom\n(n = 10)",
    "Type -> Sort 0\n(n = 8)",
    "Dropped dependency\n(n = 7)",
    "Neutral alpha-rename\n(control, n = 15)",
]
rejected = [100.0, 100.0, 100.0, 100.0, 0.0]
accepted = [0.0, 0.0, 0.0, 0.0, 100.0]
y_b = np.arange(len(cats))

ax_b.barh(y_b, rejected, height=0.56, color="#dc2626", alpha=0.88, label="Rejected by nanoda_bin")
ax_b.barh(y_b, accepted, left=rejected, height=0.56, color="#059669", alpha=0.88, label="Accepted by nanoda_bin")
ax_b.set_yticks(y_b)
ax_b.set_yticklabels(cats, fontsize=9.0)
ax_b.invert_yaxis()
ax_b.set_xlim(0, 128)
ax_b.set_xticks([0, 25, 50, 75, 100])
ax_b.set_xlabel("Outcome (% of well-formed exports; 0 parse errors)", fontsize=9.0)
ax_b.set_title("B. Kernel Negative Control (nanoda_bin 0.4.19, 70/70)", loc="left", fontsize=10.5, fontweight="bold", pad=26, color="#0f172a")
ax_b.spines["top"].set_visible(False)
ax_b.spines["right"].set_visible(False)
ax_b.grid(axis="x", linestyle="--", alpha=0.35)

labels_b = ["30/30 REJ", "10/10 REJ", "8/8 REJ", "7/7 REJ", "15/15 PASS"]
for i, lbl in enumerate(labels_b):
    ax_b.text(102.5, i, lbl, va="center", ha="left", fontsize=9.0, fontweight="bold",
              color="#991b1b" if "REJ" in lbl else "#065f46")
ax_b.legend(loc="lower center", bbox_to_anchor=(0.48, 1.01), ncol=2, frameon=False, fontsize=9.0)

# ---------------------------------------------------------------------------
# Panel C (bottom right): C2-05 Blind Auditor Kernel Calibration (24 x 2 = 48)
# ---------------------------------------------------------------------------
ax_c = fig.add_subplot(gs[1, 1])
metrics = ["Defect Recall\n(16 kernel mutants)", "Operator Exact\n(on 16 TPs)", "False-Positive Rate\n(8 intact controls)"]
claude_vals = [100.0, 87.5, 0.0]
neon_vals = [100.0, 93.8, 0.0]
claude_lo = [19.4, 23.5, 0.0]
claude_hi = [0.0, 8.9, 32.4]
neon_lo = [19.4, 22.1, 0.0]
neon_hi = [0.0, 5.1, 32.4]

x_c = np.arange(len(metrics))
w = 0.34
b1 = ax_c.bar(x_c - w/2, claude_vals, width=w, color="#2563eb", alpha=0.90, label="Claude Sonnet 5.5 (blind)")
b2 = ax_c.bar(x_c + w/2, neon_vals, width=w, color="#d97706", alpha=0.90, label="Gemini 4 Neon (blind)")
ax_c.errorbar(x_c - w/2, claude_vals, yerr=[claude_lo, claude_hi], fmt="none", ecolor="#1e293b", capsize=4, linewidth=1.2)
ax_c.errorbar(x_c + w/2, neon_vals, yerr=[neon_lo, neon_hi], fmt="none", ecolor="#1e293b", capsize=4, linewidth=1.2)

for bar, val, hi in zip(b1, claude_vals, claude_hi):
    y_txt = val + hi + 3.0
    ax_c.text(bar.get_x() + bar.get_width()/2, y_txt, f"{val:.1f}%", ha="center", va="bottom", fontsize=9.0, fontweight="bold", color="#1e3a8a")
for bar, val, hi in zip(b2, neon_vals, neon_hi):
    y_txt = val + hi + 3.0
    ax_c.text(bar.get_x() + bar.get_width()/2, y_txt, f"{val:.1f}%", ha="center", va="bottom", fontsize=9.0, fontweight="bold", color="#92400e")

ax_c.set_xticks(x_c)
ax_c.set_xticklabels(metrics, fontsize=9.0)
ax_c.set_ylim(0, 122)
ax_c.set_yticks([0, 25, 50, 75, 100])
ax_c.set_ylabel("Percentage (95% Wilson CI)", fontsize=9.0)
ax_c.set_title("C. Blind Auditor Calibration (Lean Mutants, κ = 1.0)", loc="left", fontsize=10.5, fontweight="bold", pad=26, color="#0f172a")
ax_c.spines["top"].set_visible(False)
ax_c.spines["right"].set_visible(False)
ax_c.grid(axis="y", linestyle="--", alpha=0.35)
ax_c.legend(loc="lower center", bbox_to_anchor=(0.48, 1.01), ncol=2, frameon=False, fontsize=9.0)

fig.suptitle("Counterproof v1.0.0 — Multi-Ecosystem Audit, External Kernel Negative Control, and Blind Calibration",
             fontsize=12.2, fontweight="bold", color="#0f172a", y=0.98)

fig.subplots_adjust(left=0.025, right=0.98, top=0.88, bottom=0.08)
fig.savefig(OUT, dpi=300)
plt.close(fig)
print("SAVED_FIG4:", OUT, OUT.stat().st_size)
