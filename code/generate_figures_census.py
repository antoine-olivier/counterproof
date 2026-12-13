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
    "font.size": 10.5,
    "axes.titlesize": 12,
    "axes.titleweight": "bold",
    "axes.labelsize": 10.5,
    "xtick.labelsize": 9.8,
    "ytick.labelsize": 9.8,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
})

# --- FIGURE 1: DeepMind formal-papers-2026 (4,829 papers / 570 strict-refute) ---
fp = json.loads((RUNS / "fp26-570-refuted-census.json").read_text(encoding="utf-8"))
summary = fp["summary"]
total_fp26 = summary["total_fp26_arxiv_papers"]
n_ref = summary["strict_refute_papers"]
top_cats = summary["top_20_categories"][:12]
c = summary["counters"]

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.6), gridspec_kw={"width_ratios": [1.15, 1.0]})

cats = [x[0] for x in reversed(top_cats)]
vals = [x[1] for x in reversed(top_cats)]
colors = ["#D95F02" if cat == "cs.LG" else "#2B5C8F" for cat in cats]
bars = ax1.barh(cats, vals, color=colors, height=0.68, edgecolor="none")
ax1.set_xlabel("Strict-refute papers (count)")
ax1.set_title("A. Top 12 arXiv categories (n = 570 strict-refute)", loc="left", pad=10)
ax1.set_xlim(0, max(vals) * 1.24)
ax1.grid(axis="x", linestyle="--", alpha=0.3)
ax1.set_axisbelow(True)
for bar, cat, v in zip(bars, cats, vals):
    tag = f"{v} (100% audited)" if cat == "cs.LG" else f"{v}"
    ax1.text(v + 1.2, bar.get_y() + bar.get_height() / 2, tag,
             va="center", ha="left", fontsize=9.5,
             fontweight="bold" if cat == "cs.LG" else "normal",
             color="#A63603" if cat == "cs.LG" else "#1F2937")

ind_labels = [
    "Matches live latest\narXiv version",
    "Explicit Lean refute\nsymbol in README",
    "Non-vacuity check\nmentioned",
    "Mentions unproven\nmegatheorem axiom",
    "Standing hypothesis\nmentioned",
    "Version drift\n(newer arXiv exists)",
]
ind_counts = [
    c["matches_latest_arxiv"],
    c["has_explicit_lean_refute_symbol"],
    c["mentions_nonvacuity"],
    c["mentions_megatheorem"],
    c["mentions_standing_hyp"],
    c["version_drift_newer_on_arxiv"],
]
ind_pcts = [100.0 * v / n_ref for v in ind_counts]
ind_colors = ["#1B9E77", "#2B5C8F", "#4E79A7", "#E6AB02", "#7570B3", "#D95F02"]

y_pos = np.arange(len(ind_labels))[::-1]
bars2 = ax2.barh(y_pos, ind_pcts, color=ind_colors, height=0.62)
ax2.set_yticks(y_pos)
ax2.set_yticklabels(ind_labels)
ax2.set_xlabel("Share of strict-refute papers (%)")
ax2.set_title("B. Structural & version-drift indicators (n = 570)", loc="left", pad=10)
ax2.set_xlim(0, 118)
ax2.grid(axis="x", linestyle="--", alpha=0.3)
ax2.set_axisbelow(True)
for bar, cnt, pct in zip(bars2, ind_counts, ind_pcts):
    ax2.text(pct + 1.8, bar.get_y() + bar.get_height() / 2,
             f"{pct:.1f}% ({cnt})", va="center", ha="left", fontsize=9.5, color="#1F2937")

fig.suptitle(
    f"DeepMind formal-papers-2026 Census: {n_ref} / {total_fp26:,} arXiv papers ({100*n_ref/total_fp26:.1f}%) strictly flagged Refuted",
    fontsize=13, fontweight="bold", y=0.98
)
fig.text(
    0.5, 0.01,
    "Source: google-deepmind/formal-papers-2026 commit 704d409 (2026-12-11) + live arXiv API query (570/570 matched, 2026-12-12). Highlight: cs.LG (23/23 deeply audited).",
    ha="center", fontsize=8.8, color="#4B5563"
)
plt.tight_layout(rect=[0, 0.04, 1, 0.93])
fig1_path = MEDIA / "fig1_deepmind_570_census.png"
fig.savefig(fig1_path, dpi=300)
plt.close(fig)

# --- FIGURE 2: OpenAI openai/math (456 ComparatorChallenges) ---
oai = json.loads((RUNS / "openai-math-deterministic-audit.json").read_text(encoding="utf-8"))
oc = oai["counters"]
n_cfg = oc["total_cfgs"]
no_nanoda = oc["enable_nanoda_False"] + oc["enable_nanoda_None"]

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.8, 5.6), gridspec_kw={"width_ratios": [1.15, 1.0]})

metrics = [
    ("Standard axioms only\n(propext, Quot.sound, Choice)", n_cfg - oc.get("has_non_standard_axiom", 0), "#1B9E77"),
    ("Zero bad tokens in\ntop-level solutions (479 files)", oc["total_solution_main_lean_files"] - oc["all_solution_files_with_bad_tokens"], "#1B9E77"),
    ("NanoDa external kernel OFF\n(444 false + 10 omitted)", no_nanoda, "#D95F02"),
    ("Empty definition_names\n(statements unpinned by name)", oc["definition_names_empty"], "#E6AB02"),
    ("Config omitted from\nformalization.yaml", oc["cfg_not_in_formalization_yaml"], "#7570B3"),
    ("YAML file-path mismatch\nvs Comparator config", oc["flag_YAML_FILE_MISMATCH"], "#4E79A7"),
    ("YAML omits >=1 theorem\nrequired by config", oc["flag_YAML_OMITS_CFG_THEOREM"], "#E7298A"),
    ("Challenge imports OAI.*\n(non-self-contained)", oc["flag_CHALLENGE_IMPORTS_OAI"], "#C0392B"),
    ("Accidental sorry in def\n(NavierStokesVelocity:454)", 1, "#C0392B"),
]

labels_m = [m[0] for m in reversed(metrics)]
counts_m = [m[1] for m in reversed(metrics)]
colors_m = [m[2] for m in reversed(metrics)]
denoms_m = [oc["total_solution_main_lean_files"] if "479" in m[0] else n_cfg for m in reversed(metrics)]
pcts_m = [100.0 * cnt / den for cnt, den in zip(counts_m, denoms_m)]

y_pos = np.arange(len(labels_m))
bars = ax1.barh(y_pos, pcts_m, color=colors_m, height=0.66)
ax1.set_yticks(y_pos)
ax1.set_yticklabels(labels_m, fontsize=9.2)
ax1.set_xlabel("Share of challenges / solution files (%)")
ax1.set_title("A. Mechanical trust-boundary & catalog checks", loc="left", pad=10)
ax1.set_xlim(0, 125)
ax1.grid(axis="x", linestyle="--", alpha=0.3)
ax1.set_axisbelow(True)
for bar, cnt, den, pct in zip(bars, counts_m, denoms_m, pcts_m):
    ax1.text(pct + 1.8, bar.get_y() + bar.get_height() / 2,
             f"{pct:.1f}% ({cnt}/{den})", va="center", ha="left", fontsize=9.0, color="#1F2937")

# Panel B: Custom definitions histogram across all 456 challenges
defs_arr = np.array([ch["challenge_custom_defs"] for ch in oai["challenges"]])
bins = [-0.5, 0.5, 5.5, 15.5, 30.5, 60.5, 100.5, np.inf]
bin_labels = ["0", "1–5", "6–15", "16–30", "31–60", "61–100", ">100"]
hist_vals, _ = np.histogram(defs_arr, bins=bins)
assert int(hist_vals.sum()) == n_cfg, f"Histogram sum mismatch: {hist_vals.sum()} != {n_cfg}"
x_pos = np.arange(len(bin_labels))
bar_cols = ["#1B9E77", "#4E79A7", "#4E79A7", "#7570B3", "#E6AB02", "#D95F02", "#C0392B"]
bars_h = ax2.bar(x_pos, hist_vals, color=bar_cols, width=0.68)
ax2.set_xticks(x_pos)
ax2.set_xticklabels(bin_labels)
ax2.set_xlabel("Custom definitions per challenge file\n(def, abbrev, structure, inductive, class)")
ax2.set_ylabel("Number of challenges")
ax2.set_title("B. Formalization surface complexity (n = 456)", loc="left", pad=10)
ax2.set_ylim(0, max(hist_vals) * 1.22)
ax2.grid(axis="y", linestyle="--", alpha=0.3)
ax2.set_axisbelow(True)
for bar, v in zip(bars_h, hist_vals):
    ax2.text(bar.get_x() + bar.get_width() / 2, v + 3, f"{v}",
             ha="center", va="bottom", fontsize=9.5, fontweight="bold", color="#1F2937")

med = float(np.median(defs_arr))
p90 = float(np.percentile(defs_arr, 90))
mx = int(np.max(defs_arr))
ax2.annotate(
    f"Median: {med:.0f} | P90: {p90:.0f} | Max: {mx:,}\nTop 3: EditApproximation (1,140),\nSnakyCertificate (668), ThorpRouting (330)",
    xy=(6, hist_vals[-1] + 8), xytext=(2.45, max(hist_vals) * 0.84),
    fontsize=8.8, color="#1F2937",
    bbox=dict(boxstyle="round,pad=0.4", facecolor="#FEF3C7", edgecolor="#D97706", lw=0.9),
    arrowprops=dict(arrowstyle="->", color="#B45309", lw=1.1, connectionstyle="arc3,rad=-0.12")
)

fig.suptitle(
    f"OpenAI openai/math Structural Audit: {n_cfg} ComparatorChallenges, 715 challenge & 479 solution files",
    fontsize=13, fontweight="bold", y=0.98
)
fig.text(
    0.5, 0.01,
    f"Source: github.com/openai/math commit {oai['head_sha'][:7]} ({oai['head_date'][:10]}). Note: leanprover/comparator defaults omitted enable_nanoda to false (getD false).",
    ha="center", fontsize=8.8, color="#4B5563"
)
plt.tight_layout(rect=[0, 0.04, 1, 0.93])
fig2_path = MEDIA / "fig2_openai_456_trust_boundaries.png"
fig.savefig(fig2_path, dpi=300)
plt.close(fig)

print("Generated:", fig1_path)
print("Generated:", fig2_path)
