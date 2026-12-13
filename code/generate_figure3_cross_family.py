import json
import pathlib
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = pathlib.Path(__file__).resolve().parent.parent
RUNS = ROOT / "data"
MEDIA = ROOT / "figures"
MEDIA.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10.2,
    "axes.titlesize": 11.8,
    "axes.titleweight": "bold",
    "axes.labelsize": 10.2,
    "xtick.labelsize": 9.5,
    "ytick.labelsize": 9.5,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
})

receipt = json.loads((RUNS / "reproduce-receipt.json").read_text(encoding="utf-8"))
cross = receipt["cross_family_audits"]

assert "deepmind_all_35" in cross, "Run reproduce.py after both cs.LG Claude blind audits land."
assert "openai_all_27" in cross, "Run reproduce.py after OpenAI Heavy15 Claude blind audit lands."

dm35 = cross["deepmind_all_35"]
dm_p12 = cross["deepmind_pilot_12"]
dm_ml23 = cross["deepmind_cslg_23"]
oai27 = cross["openai_all_27"]
oai_nt12 = cross["openai_dec12_nt_12"]
oai_h15 = cross["openai_heavy_15"]

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.4, 6.6))

# --- Panel A: DeepMind 35 papers (Pilot 12 + cs.LG 23) ---
dm_cats = [
    ("TRUE_MAJOR_ERRATUM", "True major erratum", "#C0392B"),
    ("TRUE_MINOR_OR_TYPO", "True minor / typo", "#E6AB02"),
    ("VERSION_DRIFT", "Version drift (v1->v2)", "#7570B3"),
    ("AMBIGUOUS", "Ambiguous", "#9CA3AF"),
    ("GEMINI_FALSE_REFUTATION", "Gemini false refutation", "#1B9E77"),
]

dm_groups = [
    ("Pilot 12\nGemini 4 Neon", dm_p12["left_counts"], 12),
    ("Pilot 12\nClaude Fable 5.2 (blind)", dm_p12["right_counts"], 12),
    ("cs.LG 23 (100% ML)\nGemini 4 Neon", dm_ml23["left_counts"], 23),
    ("cs.LG 23 (100% ML)\nClaude Opus 5.5 (blind)", dm_ml23["right_counts"], 23),
    ("ALL 35 DeepMind\nGemini 4 Neon", dm35["left_counts"], 35),
    ("ALL 35 DeepMind\nClaude Blind (Fable+Opus)", dm35["right_counts"], 35),
]

y_a = np.arange(len(dm_groups))[::-1]
left_acc = np.zeros(len(dm_groups))
for key, label, col in dm_cats:
    widths = np.array([100.0 * grp[1].get(key, 0) / grp[2] for grp in dm_groups])
    counts = [grp[1].get(key, 0) for grp in dm_groups]
    if np.all(widths == 0) and key == "GEMINI_FALSE_REFUTATION":
        # Add dummy 0-width entry so legend clearly displays 0% False Refutation!
        ax1.barh(y_a, widths, left=left_acc, color=col, height=0.60, label=f"{label} (0/35)")
        continue
    ax1.barh(y_a, widths, left=left_acc, color=col, height=0.60, label=label)
    for idx, (w, cnt) in enumerate(zip(widths, counts)):
        if w >= 9.0:
            txt_col = "white" if col in ("#C0392B", "#7570B3") else "#111827"
            ax1.text(left_acc[idx] + w / 2, y_a[idx], f"{cnt}",
                     ha="center", va="center", fontsize=9.2, fontweight="bold", color=txt_col)
    left_acc += widths

ax1.set_yticks(y_a)
ax1.set_yticklabels([g[0] for g in dm_groups], fontsize=8.9)
ax1.set_xlim(0, 102)
ax1.set_xlabel("Share of audited papers (%) — bar numbers show exact counts")
ax1.set_title(
    f"A. DeepMind formal-papers-2026 (n = 35)\nExact match: {dm35['exact_matches']}/35 ({dm35['exact_rate']:.1%}), κ = {dm35['cohen_kappa']:.2f}",
    loc="left", pad=10
)
ax1.legend(loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=2, frameon=False, fontsize=8.9)
ax1.axhline(1.5, color="#D1D5DB", linestyle=":", linewidth=1.0)
ax1.axhline(3.5, color="#D1D5DB", linestyle=":", linewidth=1.0)

# --- Panel B: OpenAI 27 challenges (Dec-12 NT 12 + Heavy/Flagged 15) ---
oai_cats = [
    ("FAITHFUL_STATEMENT", "Faithful statement", "#1B9E77"),
    ("STRENGTH_DROP", "Strength / scope drop", "#E6AB02"),
    ("VACUITY_OR_TRUST_GAP", "Vacuity or trust gap", "#D95F02"),
    ("DEFINITION_LOOPHOLE", "Definition loophole", "#C0392B"),
]

oai_groups = [
    ("Dec-12 NT 12\nGemini 4 Neon", oai_nt12["left_counts"], oai_nt12["n"]),
    ("Dec-12 NT 12\nClaude Fable 5.2 (blind)", oai_nt12["right_counts"], oai_nt12["n"]),
    ("Heavy & Flagged 15\nGemini 4 Neon", oai_h15["left_counts"], oai_h15["n"]),
    ("Heavy & Flagged 15\nClaude Opus 5.5 (blind)", oai_h15["right_counts"], oai_h15["n"]),
    ("ALL 27 OpenAI\nGemini 4 Neon", oai27["left_counts"], oai27["n"]),
    ("ALL 27 OpenAI\nClaude Blind (Fable+Opus)", oai27["right_counts"], oai27["n"]),
]

y_b = np.arange(len(oai_groups))[::-1]
left_b = np.zeros(len(oai_groups))
for key, label, col in oai_cats:
    widths = np.array([100.0 * grp[1].get(key, 0) / grp[2] for grp in oai_groups])
    counts = [grp[1].get(key, 0) for grp in oai_groups]
    if np.all(widths == 0) and key == "DEFINITION_LOOPHOLE":
        ax2.barh(y_b, widths, left=left_b, color=col, height=0.60, label=f"{label} (0/27)")
        continue
    ax2.barh(y_b, widths, left=left_b, color=col, height=0.60, label=label)
    for idx, (w, cnt) in enumerate(zip(widths, counts)):
        if w >= 8.0:
            txt_col = "white" if col in ("#1B9E77", "#D95F02", "#C0392B") else "#111827"
            ax2.text(left_b[idx] + w / 2, y_b[idx], f"{cnt}",
                     ha="center", va="center", fontsize=9.2, fontweight="bold", color=txt_col)
    left_b += widths

ax2.set_yticks(y_b)
ax2.set_yticklabels([g[0] for g in oai_groups], fontsize=8.9)
ax2.set_xlim(0, 102)
ax2.set_xlabel("Share of audited challenges (%) — bar numbers show exact counts")
ax2.set_title(
    f"B. OpenAI openai/math Statement Fidelity (n = 27)\nExact match: {oai27['exact_matches']}/27 ({oai27['exact_rate']:.1%}), κ = {oai27['cohen_kappa']:.2f}",
    loc="left", pad=10
)
ax2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=2, frameon=False, fontsize=8.9)
ax2.axhline(1.5, color="#D1D5DB", linestyle=":", linewidth=1.0)
ax2.axhline(3.5, color="#D1D5DB", linestyle=":", linewidth=1.0)

fig.suptitle(
    "Cross-Family Blind Audit Agreement (62 Independent Pairs: Gemini 4 Neon vs Blind Anthropic Claude)",
    fontsize=13, fontweight="bold", y=0.98
)
fig.text(
    0.5, 0.015,
    "DeepMind audited blind outside Gemini (Claude Fable 5.2 + Opus 5.5 + 35/35 offline SymPy/Z3/mpmath witnesses; 3 severity splits adjudicated by GPT-6.2 Astra). OpenAI audited outside OpenAI.",
    ha="center", fontsize=8.6, color="#4B5563"
)
plt.tight_layout(rect=[0, 0.14, 1, 0.93])
out_path = MEDIA / "fig3_cross_family_audit_matrix.png"
fig.savefig(out_path, dpi=300)
plt.close(fig)
print("Generated:", out_path)
